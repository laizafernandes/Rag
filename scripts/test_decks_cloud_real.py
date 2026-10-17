#!/usr/bin/env python3
"""
Script de Validação Real End-to-End da Etapa 5:
Persistência Cloud dos Decks e Hardening Operacional (Supabase Storage Real)
"""
import os
import io
import hashlib
import uuid
from datetime import datetime
from pptx import Presentation

from backend.app.database import get_supabase_admin
from backend.app.config import settings
from backend.app.schemas.deck import (
    PresentationType,
    DeckReviewStatus,
    PresentationDeck,
    SlideData,
)
from backend.app.services.deck_renderer import PPTXDeckRenderer
from backend.app.services.deck_repository import DeckRepository

def main():
    print("=" * 70)
    print("KATALISIS — ETAPA 5: VALIDAÇÃO REAL CONTRA SUPABASE STORAGE REMOTO")
    print("=" * 70)

    sb = get_supabase_admin()
    renderer = PPTXDeckRenderer()
    bucket_name = settings.DECKS_STORAGE_BUCKET_NAME

    # 1. Verificar conectividade e existência do bucket privado
    print("\n[1/7] Verificando existência e privacidade do bucket 'apresentacoes'...")
    buckets = sb.storage.list_buckets()
    bucket_map = {b.name: b for b in buckets}
    assert bucket_name in bucket_map, f"Bucket '{bucket_name}' não encontrado no Supabase Storage!"
    target_bucket = bucket_map[bucket_name]
    print(f"  -> Bucket '{bucket_name}' localizado com sucesso!")
    print(f"  -> Privado (public == False): {target_bucket.public is False}")
    assert target_bucket.public is False, f"Bucket '{bucket_name}' NÃO deve ser público!"

    # 2. Criar fixtures sintéticos isolados para o teste
    test_id = str(uuid.uuid4())[:8]
    test_email = f"deck_test_{test_id}@katalisis.ai"
    test_pwd = f"KatalisisTest!{test_id}987"
    
    print(f"\n[2/7] Criando fixtures sintéticos isolados (teste {test_id})...")
    user_res = sb.auth.admin.create_user({
        "email": test_email,
        "password": test_pwd,
        "email_confirm": True,
        "user_metadata": {"nome": f"Tester Deck {test_id}"}
    })
    test_user_id = str(user_res.user.id)
    test_proj_id = str(uuid.uuid4())
    deck_id = str(uuid.uuid4())

    # Perfil de teste
    sb.table("perfis").upsert({
        "id": test_user_id,
        "nome": f"Tester Deck {test_id}",
        "cargo": "Consultor Líder",
        "papel": "consultor",
        "ativo": True
    }).execute()

    # Projeto de teste
    sb.table("projetos").insert({
        "id": test_proj_id,
        "codinome": f"PROJ_DECK_{test_id}",
        "titulo": f"Projeto Teste Storage {test_id}",
        "cliente": "Katalisis Test Lab",
        "setor": "Tecnologia",
        "natureza": "Transformação Digital",
        "criado_por": test_user_id
    }).execute()

    # Membro (upsert para ser idempotente com o trigger de criação do projeto)
    sb.table("projeto_membros").upsert({
        "projeto_id": test_proj_id,
        "usuario_id": test_user_id,
        "papel": "lider",
        "funcao": "Líder do Projeto"
    }).execute()

    try:
        # 3. Gerar apresentação e renderizar PPTX
        print("\n[3/7] Renderizando PPTX e validando integridade estrutural...")
        deck = PresentationDeck(
            deck_id=deck_id,
            project_id=test_proj_id,
            project_title=f"Projeto Teste Storage {test_id}",
            presentation_type=PresentationType.KICKOFF,
            slides=[
                SlideData(
                    slide_number=1,
                    slide_type="TITLE",
                    action_title="Alinhamento Estratégico de Kickoff",
                    key_message="Definição de metas, escopo e rituais operacionais.",
                    takeaway="Início imediato das atividades com governança estabelecida."
                ),
                SlideData(
                    slide_number=2,
                    slide_type="CONTENT",
                    action_title="Diagnóstico Preliminar e Árvore de Hipóteses",
                    key_message="Três frentes de trabalho identificadas com alto impacto financeiro.",
                    evidence=["Gargalo logístico mapeado", "Oportunidade de otimização tributária"],
                    takeaway="Potencial de redução de custos estimado em R$ 12M/ano."
                )
            ],
            created_at=datetime.utcnow(),
            download_filename=f"Deck_Kickoff_{test_id}.pptx",
            created_by=test_user_id,
            version_number=1,
            week_number=1,
        )

        file_path = renderer.render_deck(deck)
        assert os.path.exists(file_path), "Arquivo PPTX não gerado no disco local."

        with open(file_path, "rb") as f:
            pptx_bytes = f.read()

        prs = Presentation(io.BytesIO(pptx_bytes))
        assert len(prs.slides) == 2, f"Esperado 2 slides, obtido {len(prs.slides)}"
        hash_sha256 = hashlib.sha256(pptx_bytes).hexdigest()
        tamanho_bytes = len(pptx_bytes)
        storage_path = f"{test_proj_id}/{deck_id}.pptx"

        print(f"  -> PPTX válido com {len(prs.slides)} slides.")
        print(f"  -> Tamanho: {tamanho_bytes} bytes | SHA-256: {hash_sha256[:16]}...")

        # 4. Upload para o Supabase Storage Real
        print(f"\n[4/7] Upload determinístico para Supabase Storage '{bucket_name}/{storage_path}'...")
        upload_res = sb.storage.from_(bucket_name).upload(
            path=storage_path,
            file=pptx_bytes,
            file_options={
                "content-type": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
                "upsert": "true"
            }
        )
        print("  -> Upload concluído com sucesso!")

        # Confirmar listagem do objeto no bucket remoto
        remote_files = sb.storage.from_(bucket_name).list(path=test_proj_id)
        remote_names = [f["name"] for f in remote_files] if remote_files else []
        assert f"{deck_id}.pptx" in remote_names, "Arquivo não listado no bucket remoto!"
        print(f"  -> Verificação de persistência confirmada: {f'{deck_id}.pptx'} listado no storage remoto.")

        # 5. Persistir metadados no PostgreSQL
        print("\n[5/7] Persistindo metadados duráveis na tabela 'decks'...")
        deck.caminho_storage = storage_path
        deck.tamanho_bytes = tamanho_bytes
        deck.hash_sha256 = hash_sha256

        DeckRepository.save_deck(
            supabase=sb,
            deck=deck,
            file_path=file_path,
            storage_path=storage_path,
            tamanho_bytes=tamanho_bytes,
            hash_sha256=hash_sha256
        )

        persisted_raw = DeckRepository.get_deck_raw(sb, deck_id, test_proj_id)
        assert persisted_raw is not None, "Deck não encontrado na tabela 'decks'!"
        assert persisted_raw["caminho_storage"] == storage_path
        assert persisted_raw["hash_sha256"] == hash_sha256
        assert persisted_raw["tamanho_bytes"] == tamanho_bytes
        print("  -> Metadados de linhagem, hash e storage gravados no PostgreSQL com sucesso.")

        # 6. Simular reinicialização do backend (apagar arquivo do disco local) e download do Storage
        print("\n[6/7] Simulando reinicialização (wipe de disco efêmero) e download do Storage...")
        if os.path.exists(file_path):
            os.remove(file_path)
            print(f"  -> Arquivo local '{file_path}' removido propositalmente.")

        download_bytes = sb.storage.from_(bucket_name).download(storage_path)
        assert isinstance(download_bytes, bytes)
        download_hash = hashlib.sha256(download_bytes).hexdigest()
        assert download_hash == hash_sha256, f"Hash divergente! Esperado {hash_sha256}, obtido {download_hash}"

        # Validar que o PPTX baixado abre perfeitamente com python-pptx
        download_prs = Presentation(io.BytesIO(download_bytes))
        assert len(download_prs.slides) == 2
        slide_texts = [shape.text for shape in download_prs.slides[0].shapes if shape.has_text_frame]
        assert any("Alinhamento Estratégico" in t for t in slide_texts)
        print("  -> Download do Supabase Storage executado com sucesso!")
        print("  -> Validação de integridade SHA-256 e python-pptx 100% APROVADA.")

        # 7. Exclusão segura e limpeza
        print("\n[7/7] Testando exclusão segura no Storage e no Banco...")
        del_success = DeckRepository.delete_deck(sb, deck_id, test_proj_id)
        assert del_success is True, "Falha na exclusão do deck!"

        # Confirmar que o objeto foi removido do Storage
        after_files = sb.storage.from_(bucket_name).list(path=test_proj_id)
        after_names = [f["name"] for f in after_files] if after_files else []
        assert f"{deck_id}.pptx" not in after_names, "Objeto ainda presente no Storage após exclusão!"

        # Confirmar que o registro foi removido da tabela decks
        assert DeckRepository.get_deck_raw(sb, deck_id, test_proj_id) is None
        print("  -> Exclusão atômica (Storage + PostgreSQL) validada com sucesso!")

    finally:
        # Limpeza hermética dos fixtures de teste sintético
        print("\n[Limpeza Hermética] Removendo fixtures de teste sintético...")
        try:
            sb.table("projeto_membros").delete().eq("projeto_id", test_proj_id).execute()
            sb.table("projetos").delete().eq("id", test_proj_id).execute()
            sb.table("perfis").delete().eq("id", test_user_id).execute()
            sb.auth.admin.delete_user(test_user_id)
            print("  -> Fixtures e usuário de autenticação removidos com sucesso.")
        except Exception as cleanup_err:
            print(f"  -> Aviso na limpeza: {cleanup_err}")

    print("\n" + "=" * 70)
    print("ETAPA 5 CONCLUÍDA COM SUCESSO: SUPABASE STORAGE 100% OPERACIONAL!")
    print("=" * 70)

if __name__ == "__main__":
    main()
