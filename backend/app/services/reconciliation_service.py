"""
Serviço de Reconciliação e Integridade Operacional (Etapa 9 - Tarefa 9.6)
Verifica consistência entre metadados no banco, arquivos nos buckets de Storage,
chunks na tabela trechos e publicações/despublicações no Acervo Corporativo.
Executa em modo estritamente READ-ONLY por padrão.
"""

from datetime import datetime, timezone
from typing import Dict, Any, List, Optional
from backend.app import database
from backend.app.config import settings

class ReconciliationService:
    def __init__(self):
        pass

    def run_diagnostic(self, projeto_id: Optional[str] = None) -> Dict[str, Any]:
        """
        Executa auditoria de integridade em modo SOMENTE LEITURA.
        Retorna relatório detalhado de divergências sem alterar nenhum registro.
        """
        sb = database.get_supabase_admin()
        divergencias: List[Dict[str, Any]] = []
        agora = datetime.now(timezone.utc).isoformat()

        # 1. Obter documentos
        doc_query = sb.table("documentos").select("id, projeto_id, nome, caminho_storage, status, tamanho")
        if projeto_id:
            doc_query = doc_query.eq("projeto_id", projeto_id)
        docs = doc_query.execute().data or []

        # 2. Obter lista de arquivos no bucket de documentos
        try:
            storage_files_res = sb.storage.from_(settings.STORAGE_BUCKET_NAME).list()
            storage_file_names = {f.get("name") for f in (storage_files_res or []) if isinstance(f, dict)}
        except Exception:
            storage_file_names = set()

        # 3. Verificar cada documento contra o Storage e contra os trechos
        for doc in docs:
            doc_id = doc["id"]
            p_id = doc["projeto_id"]
            caminho = doc.get("caminho_storage") or ""
            status_doc = doc.get("status")

            # 3.1 Checa se arquivo existe no storage
            # O nome do arquivo no storage pode ser o caminho completo ou o basename
            storage_key = caminho.split("/")[-1] if "/" in caminho else caminho
            if storage_file_names and storage_key and storage_key not in storage_file_names:
                divergencias.append({
                    "tipo": "arquivo_storage_ausente",
                    "severidade": "alta",
                    "recurso": "documento",
                    "recurso_id": doc_id,
                    "projeto_id": p_id,
                    "descricao": f"Documento '{doc.get('nome')}' registrado no banco mas arquivo '{storage_key}' ausente no Storage.",
                    "detectado_em": agora,
                    "resolvido": False
                })

            # 3.2 Checa integridade de chunks para documentos com status 'concluido' ou 'pronto'
            if status_doc in ("concluido", "pronto"):
                trechos_res = sb.table("trechos").select("id, zona, chunk_index").eq("documento_id", doc_id).execute()
                trechos = trechos_res.data or []

                if len(trechos) == 0:
                    divergencias.append({
                        "tipo": "documento_sem_chunks",
                        "severidade": "media",
                        "recurso": "documento",
                        "recurso_id": doc_id,
                        "projeto_id": p_id,
                        "descricao": f"Documento '{doc.get('nome')}' marcado como '{status_doc}' mas sem chunks indexados na tabela trechos.",
                        "detectado_em": agora,
                        "resolvido": False
                    })
                else:
                    # Checa por chunks duplicados pelo chunk_index
                    indexes = [t.get("chunk_index") for t in trechos if t.get("chunk_index") is not None]
                    if len(indexes) != len(set(indexes)):
                        divergencias.append({
                            "tipo": "chunks_duplicados",
                            "severidade": "media",
                            "recurso": "trechos",
                            "recurso_id": doc_id,
                            "projeto_id": p_id,
                            "descricao": f"Documento '{doc.get('nome')}' possui {len(indexes) - len(set(indexes))} chunk_indexes duplicados.",
                            "detectado_em": agora,
                            "resolvido": False
                        })

        # 4. Verificar Integridade do Acervo Corporativo
        acervo_projs = sb.table("acervo_projetos").select("id, projeto_origem, titulo").execute().data or []
        acervo_ids = {ap["id"] for ap in acervo_projs if ap.get("id")}

        acervo_docs = sb.table("acervo_documentos").select("id, acervo_id, nome, caminho_storage").execute().data or []
        for ad in acervo_docs:
            a_id = ad.get("acervo_id")
            if a_id and a_id not in acervo_ids:
                divergencias.append({
                    "tipo": "acervo_documento_orfa",
                    "severidade": "critica",
                    "recurso": "acervo_documentos",
                    "recurso_id": ad.get("id"),
                    "projeto_id": None,
                    "descricao": f"Documento de acervo '{ad.get('nome')}' referencia acervo_id {a_id} inexistente em acervo_projetos.",
                    "detectado_em": agora,
                    "resolvido": False
                })

        # 5. Verificar se há trechos com zona = 'acervo' cujo acervo_id seja órfão ou nulo
        trechos_acervo = sb.table("trechos").select("id, documento_id, projeto_id, acervo_id").eq("zona", "acervo").execute().data or []
        for ta in trechos_acervo:
            t_acervo_id = ta.get("acervo_id")
            if not t_acervo_id or t_acervo_id not in acervo_ids:
                divergencias.append({
                    "tipo": "trecho_acervo_orfa_ou_despublicado",
                    "severidade": "critica",
                    "recurso": "trechos",
                    "recurso_id": ta.get("id"),
                    "projeto_id": ta.get("projeto_id"),
                    "descricao": f"Trecho {ta.get('id')} possui zona 'acervo' mas seu acervo_id ({t_acervo_id}) não consta ativo em acervo_projetos.",
                    "detectado_em": agora,
                    "resolvido": False
                })

        # 6. Integridade das Apresentações Executivas (decks)
        deck_query = sb.table("decks").select("id, projeto_id, titulo_projeto, caminho_arquivo, status_revisao")
        if projeto_id:
            deck_query = deck_query.eq("projeto_id", projeto_id)
        decks = deck_query.execute().data or []

        try:
            apresentacoes_files = sb.storage.from_(settings.DECKS_STORAGE_BUCKET_NAME).list()
            deck_file_names = {f.get("name") for f in (apresentacoes_files or []) if isinstance(f, dict)}
        except Exception:
            deck_file_names = set()

        for d in decks:
            caminho_deck = d.get("caminho_arquivo") or ""
            filename = caminho_deck.split("/")[-1] if "/" in caminho_deck else caminho_deck
            if deck_file_names and filename and filename not in deck_file_names:
                divergencias.append({
                    "tipo": "apresentacao_storage_ausente",
                    "severidade": "media",
                    "recurso": "deck",
                    "recurso_id": d.get("id"),
                    "projeto_id": d.get("projeto_id"),
                    "descricao": f"Apresentação '{d.get('titulo_projeto')}' (status: {d.get('status_revisao')}) registrada mas arquivo ausente no bucket '{settings.DECKS_STORAGE_BUCKET_NAME}'.",
                    "detectado_em": agora,
                    "resolvido": False
                })

        return {
            "status": "ok" if len(divergencias) == 0 else "divergencias_encontradas",
            "executado_em": agora,
            "modo": "somente_leitura",
            "total_documentos_auditados": len(docs),
            "total_apresentacoes_auditadas": len(decks),
            "total_divergencias": len(divergencias),
            "divergencias": divergencias
        }


reconciliation_service = ReconciliationService()
