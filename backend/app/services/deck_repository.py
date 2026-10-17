import os
import logging
from datetime import datetime
from typing import List, Dict, Any, Optional
from uuid import UUID

from backend.app.config import settings
from backend.app.schemas.deck import (
    PresentationDeck,
    PresentationType,
    DeckReviewStatus,
    SlideData,
    DeckVersionHistoryItem,
)

logger = logging.getLogger("DeckRepository")


class DeckPersistenceError(Exception):
    """Exceção levantada em falhas de persistência ou integridade de apresentações."""
    pass


class DeckRepository:
    """
    Repositório de persistência durável para decks executivos e versionamento.
    Usa o Supabase/PostgreSQL (tabela 'decks') como única fonte de verdade.
    """

    TABLE_NAME = "decks"

    @classmethod
    def serialize_deck(
        cls,
        deck: PresentationDeck,
        file_path: str,
        storage_path: Optional[str] = None,
        tamanho_bytes: Optional[int] = None,
        hash_sha256: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Serializa o modelo PresentationDeck para o esquema relacional do banco."""
        return {
            "id": deck.deck_id,
            "projeto_id": deck.project_id,
            "tipo": deck.presentation_type.value,
            "versao": deck.version_number,
            "semana": deck.week_number,
            "deck_anterior_id": deck.previous_deck_id,
            "titulo_projeto": deck.project_title,
            "caminho_arquivo": file_path,
            "caminho_storage": storage_path or deck.caminho_storage,
            "tamanho_bytes": tamanho_bytes or deck.tamanho_bytes,
            "hash_sha256": hash_sha256 or deck.hash_sha256,
            "nome_arquivo_download": deck.download_filename,
            "template_usado": deck.template_used,
            "is_template_oficial": deck.is_official_template,
            "status": "concluido",
            "status_revisao": deck.review_status.value,
            "notas_revisao": deck.review_notes,
            "resumo_mudancas": deck.change_summary,
            "alertas": deck.warnings,
            "slides": [s.model_dump() for s in deck.slides],
            "metadados": {
                "total_slides": len(deck.slides),
                "is_official_template": deck.is_official_template,
                "financial_model_summary": deck.financial_model_summary,
                "narrative_plan_summary": deck.narrative_plan_summary,
            },
            "criado_por": deck.created_by,
            "revisado_por": deck.reviewed_by,
            "criado_em": deck.created_at.isoformat() if isinstance(deck.created_at, datetime) else str(deck.created_at),
            "revisado_em": deck.reviewed_at.isoformat() if deck.reviewed_at else None,
        }

    @classmethod
    def deserialize_deck(cls, record: Dict[str, Any]) -> PresentationDeck:
        """Reconstrói um PresentationDeck a partir do registro do banco de dados."""
        # Tratar created_at
        created_at_val = record.get("criado_em")
        if isinstance(created_at_val, str):
            try:
                created_at = datetime.fromisoformat(created_at_val.replace("Z", "+00:00"))
            except Exception:
                created_at = datetime.utcnow()
        elif isinstance(created_at_val, datetime):
            created_at = created_at_val
        else:
            created_at = datetime.utcnow()

        # Tratar reviewed_at
        reviewed_at_val = record.get("revisado_em")
        reviewed_at = None
        if isinstance(reviewed_at_val, str):
            try:
                reviewed_at = datetime.fromisoformat(reviewed_at_val.replace("Z", "+00:00"))
            except Exception:
                reviewed_at = None
        elif isinstance(reviewed_at_val, datetime):
            reviewed_at = reviewed_at_val

        slides_raw = record.get("slides") or []
        slides = [SlideData(**s) for s in slides_raw]
        metadados = record.get("metadados") or {}

        return PresentationDeck(
            deck_id=str(record["id"]),
            project_id=str(record["projeto_id"]),
            project_title=record.get("titulo_projeto") or f"Projeto {str(record['projeto_id'])[:8]}",
            presentation_type=PresentationType(record["tipo"]),
            slides=slides,
            created_at=created_at,
            template_used=record.get("template_usado"),
            is_official_template=bool(record.get("is_template_oficial", False)),
            warnings=record.get("alertas") or [],
            download_filename=record.get("nome_arquivo_download") or f"Deck_{str(record['id'])[:8]}.pptx",
            version_number=int(record.get("versao", 1)),
            week_number=record.get("semana"),
            previous_deck_id=str(record["deck_anterior_id"]) if record.get("deck_anterior_id") else None,
            change_summary=record.get("resumo_mudancas"),
            created_by=str(record["criado_por"]) if record.get("criado_por") else None,
            review_status=DeckReviewStatus(record.get("status_revisao", "rascunho")),
            review_notes=record.get("notas_revisao"),
            reviewed_by=str(record["revisado_por"]) if record.get("revisado_por") else None,
            reviewed_at=reviewed_at,
            financial_model_summary=metadados.get("financial_model_summary"),
            narrative_plan_summary=metadados.get("narrative_plan_summary"),
            caminho_storage=record.get("caminho_storage"),
            tamanho_bytes=record.get("tamanho_bytes"),
            hash_sha256=record.get("hash_sha256"),
        )

    @classmethod
    def get_next_version(
        cls,
        supabase: Any,
        project_id: str,
        presentation_type: PresentationType,
        base_deck_id: Optional[str] = None
    ) -> int:
        """
        Calcula de forma atômica e segura o próximo número de versão.
        Se base_deck_id for informado, valida o deck base e retorna base.versao + 1.
        Caso contrário, busca o maior número de versão existente para aquele projeto e tipo.
        """
        if base_deck_id:
            res = (
                supabase.table(cls.TABLE_NAME)
                .select("versao, projeto_id")
                .eq("id", base_deck_id)
                .execute()
            )
            if not res.data:
                raise DeckPersistenceError(f"Deck base '{base_deck_id}' não encontrado para cálculo de versão.")
            base = res.data[0]
            if str(base["projeto_id"]) != str(project_id):
                raise DeckPersistenceError("Violação de isolamento: deck base pertence a outro projeto.")
            return int(base["versao"]) + 1

        res = (
            supabase.table(cls.TABLE_NAME)
            .select("versao")
            .eq("projeto_id", str(project_id))
            .eq("tipo", presentation_type.value)
            .order("versao", desc=True)
            .limit(1)
            .execute()
        )
        if res.data and len(res.data) > 0:
            return int(res.data[0]["versao"]) + 1
        return 1

    @classmethod
    def save_deck(
        cls,
        supabase: Any,
        deck: PresentationDeck,
        file_path: str,
        storage_path: Optional[str] = None,
        tamanho_bytes: Optional[int] = None,
        hash_sha256: Optional[str] = None,
    ) -> PresentationDeck:
        """
        Salva o deck no banco de dados com tratamento rigoroso de falhas parciais:
        se a gravação no banco falhar, o arquivo renderizado local é removido e
        qualquer objeto enviado para o Supabase Storage é removido para evitar arquivos órfãos.
        """
        record = cls.serialize_deck(
            deck=deck,
            file_path=file_path,
            storage_path=storage_path,
            tamanho_bytes=tamanho_bytes,
            hash_sha256=hash_sha256,
        )
        try:
            insert_res = supabase.table(cls.TABLE_NAME).insert(record).execute()
            if not insert_res.data:
                raise DeckPersistenceError("Falha na inserção no banco: retorno vazio.")
            logger.info(f"Deck '{deck.deck_id}' persistido com sucesso na tabela '{cls.TABLE_NAME}' (v{deck.version_number}).")
            return deck
        except Exception as e:
            logger.error(f"Erro ao persistir deck '{deck.deck_id}' no banco. Executando rollback de arquivos e storage: {e}")
            # 1. Rollback do arquivo local
            if os.path.exists(file_path):
                try:
                    os.remove(file_path)
                    logger.info(f"Arquivo temporário/inconsistente '{file_path}' removido após falha de banco.")
                except OSError as cleanup_err:
                    logger.warning(f"Não foi possível remover arquivo órfão '{file_path}': {cleanup_err}")

            # 2. Rollback do objeto no Supabase Storage para evitar órfãos
            st_path = storage_path or deck.caminho_storage
            if st_path and hasattr(supabase, "storage"):
                try:
                    bucket_name = settings.DECKS_STORAGE_BUCKET_NAME
                    supabase.storage.from_(bucket_name).remove([st_path])
                    logger.info(f"Objeto órfão '{st_path}' removido do bucket '{bucket_name}' após falha de banco.")
                except Exception as st_cleanup_err:
                    logger.warning(f"Não foi possível remover objeto órfão no storage '{st_path}': {st_cleanup_err}")

            raise DeckPersistenceError(f"Falha ao persistir metadados do deck no banco de dados: {str(e)}") from e

    @classmethod
    def delete_deck(cls, supabase: Any, deck_id: str, project_id: str) -> bool:
        """
        Exclui de forma atômica e segura a apresentação:
        1. Remove o objeto do bucket privado de Storage se existir.
        2. Remove o arquivo local se existir (para compatibilidade com legados).
        3. Remove o registro na tabela 'decks' do banco.
        """
        target = cls.get_deck_raw(supabase, deck_id, project_id)
        if not target:
            return False

        # 1. Remover do Storage se houver caminho_storage
        storage_path = target.get("caminho_storage")
        if storage_path and hasattr(supabase, "storage"):
            try:
                bucket_name = settings.DECKS_STORAGE_BUCKET_NAME
                supabase.storage.from_(bucket_name).remove([storage_path])
                logger.info(f"Objeto de apresentação '{storage_path}' removido do bucket '{bucket_name}'.")
            except Exception as st_err:
                logger.warning(f"Erro ao remover objeto '{storage_path}' do bucket '{settings.DECKS_STORAGE_BUCKET_NAME}': {st_err}")

        # 2. Remover arquivo local se existir (respeitando fronteira de diretório)
        local_path = target.get("caminho_arquivo")
        if local_path and os.path.exists(local_path):
            try:
                real_target = os.path.realpath(local_path)
                expected_base = os.path.realpath(os.path.join(settings.DECKS_OUTPUT_DIR, str(project_id)))
                if real_target.startswith(expected_base):
                    os.remove(real_target)
                    logger.info(f"Arquivo local legado '{real_target}' removido com sucesso.")
            except Exception as loc_err:
                logger.warning(f"Não foi possível remover arquivo local '{local_path}': {loc_err}")

        # 3. Remover registro do banco
        del_res = (
            supabase.table(cls.TABLE_NAME)
            .delete()
            .eq("id", str(deck_id))
            .eq("projeto_id", str(project_id))
            .execute()
        )
        return bool(del_res.data)

    @classmethod
    def get_deck(cls, supabase: Any, deck_id: str, project_id: str) -> Optional[PresentationDeck]:
        """Recupera um deck pelo ID com garantia de isolamento do projeto."""
        res = (
            supabase.table(cls.TABLE_NAME)
            .select("*")
            .eq("id", str(deck_id))
            .eq("projeto_id", str(project_id))
            .execute()
        )
        if not res.data:
            return None
        return cls.deserialize_deck(res.data[0])

    @classmethod
    def get_deck_raw(cls, supabase: Any, deck_id: str, project_id: str) -> Optional[Dict[str, Any]]:
        """Recupera os dados brutos de um deck, incluindo caminho de arquivo e metadados."""
        res = (
            supabase.table(cls.TABLE_NAME)
            .select("*")
            .eq("id", str(deck_id))
            .eq("projeto_id", str(project_id))
            .execute()
        )
        if not res.data:
            return None
        return res.data[0]

    @classmethod
    def list_project_decks(cls, supabase: Any, project_id: str) -> List[PresentationDeck]:
        """Lista todas as apresentações geradas para o projeto em ordem de versão/criação decrescente."""
        res = (
            supabase.table(cls.TABLE_NAME)
            .select("*")
            .eq("projeto_id", str(project_id))
            .order("versao", desc=True)
            .execute()
        )
        records = res.data or []
        return [cls.deserialize_deck(r) for r in records]

    @classmethod
    def update_review_status(
        cls,
        supabase: Any,
        deck_id: str,
        project_id: str,
        status: DeckReviewStatus,
        notes: Optional[str],
        reviewed_by: str
    ) -> Optional[PresentationDeck]:
        """Atualiza o estado de revisão humana de forma atômica no banco de dados."""
        update_data = {
            "status_revisao": status.value,
            "notas_revisao": notes,
            "revisado_por": reviewed_by,
            "revisado_em": datetime.utcnow().isoformat(),
        }
        res = (
            supabase.table(cls.TABLE_NAME)
            .update(update_data)
            .eq("id", str(deck_id))
            .eq("projeto_id", str(project_id))
            .execute()
        )
        if not res.data:
            return None
        return cls.deserialize_deck(res.data[0])

    @classmethod
    def get_version_history(
        cls,
        supabase: Any,
        deck_id: str,
        project_id: str
    ) -> List[DeckVersionHistoryItem]:
        """
        Recupera o histórico completo da linhagem de versões (v1 -> v2 -> v3)
        diretamente da base de dados, permitindo auditar a evolução após qualquer reinicialização.
        """
        target = cls.get_deck_raw(supabase, deck_id, project_id)
        if not target:
            return []

        # Recuperar todos os decks daquele projeto e tipo para reconstrução rápida e determinística
        tipo = target["tipo"]
        res = (
            supabase.table(cls.TABLE_NAME)
            .select("id, versao, semana, status_revisao, criado_em, criado_por, revisado_por, resumo_mudancas, deck_anterior_id")
            .eq("projeto_id", str(project_id))
            .eq("tipo", tipo)
            .order("versao", desc=False)
            .execute()
        )
        records = res.data or []
        deck_map = {str(r["id"]): r for r in records}

        # Traçar a árvore de ancestrais a partir do deck solicitado
        history: List[DeckVersionHistoryItem] = []
        curr_id = str(deck_id)
        visited = set()

        while curr_id and curr_id not in visited and curr_id in deck_map:
            visited.add(curr_id)
            rec = deck_map[curr_id]
            created_at_val = rec.get("criado_em")
            if isinstance(created_at_val, str):
                try:
                    c_at = datetime.fromisoformat(created_at_val.replace("Z", "+00:00"))
                except Exception:
                    c_at = datetime.utcnow()
            elif isinstance(created_at_val, datetime):
                c_at = created_at_val
            else:
                c_at = datetime.utcnow()

            history.append(
                DeckVersionHistoryItem(
                    deck_id=str(rec["id"]),
                    version_number=int(rec.get("versao", 1)),
                    week_number=rec.get("semana"),
                    review_status=DeckReviewStatus(rec.get("status_revisao", "rascunho")),
                    created_at=c_at,
                    created_by=str(rec["criado_por"]) if rec.get("criado_por") else None,
                    reviewed_by=str(rec["revisado_por"]) if rec.get("revisado_por") else None,
                    change_summary=rec.get("resumo_mudancas"),
                    download_url=f"/projetos/{project_id}/decks/{rec['id']}/download"
                )
            )
            curr_id = str(rec["deck_anterior_id"]) if rec.get("deck_anterior_id") else None

        # Ordenar por versão crescente (v1, v2, v3...)
        history.sort(key=lambda x: x.version_number)
        return history
