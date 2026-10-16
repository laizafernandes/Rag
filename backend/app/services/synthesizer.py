"""
Sintetizador Executivo e Gerador de Respostas RAG para a Plataforma Katalisis.
Produz respostas estruturadas no padrão de consultoria estratégica (BLUF, evidências,
dados numéricos, notas de apresentador e entidades da ontologia), com atribuição estrita de fontes,
reconciliação de versões conflitantes e guardrails contra alucinação.
"""

import os
import re
import logging
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field

from backend.app.services.hybrid_search import SearchCandidate
from backend.app.config import settings

logger = logging.getLogger(__name__)


class SynthesizedResponse(BaseModel):
    resposta: str
    fontes: List[Dict[str, Any]]
    entidades_mapeadas: List[str] = Field(default_factory=list)
    tem_ressalva_versao: bool = False
    modelo_utilizado: str = "katalisis-deterministic-synthesizer"
    modo_fallback: bool = False
    motivo_fallback: Optional[str] = None


class ExecutiveSynthesizer:
    def __init__(self, entity_types: Optional[List[str]] = None):
        self.entity_types = entity_types or [
            "Cliente", "Setor", "Tema", "Natureza", "Método",
            "Entregável", "Recomendação", "Indicador", "Concorrente"
        ]
        self.llm_model = settings.LLM_MODEL
        self.api_key = settings.OPENAI_API_KEY

    def _extract_kpis_and_numbers(self, text: str) -> List[str]:
        """Extrai números, percentuais, valores monetários e códigos regulatórios."""
        patterns = [
            r'R\$\s*[\d\.,]+(?:\s*(?:milhões|bilhões|mil|milhão|bilhão))?',
            r'[\d\.,]+\s*%',
            r'[\d\.,]+\s*(?:Nm³|m³|MW|MWh|GW|GWh|anos|meses|semanas|dias|km|ha)',
            r'Resolução\s+[A-Z]+\s+n[ºo°]?\s*[\d\.,/]+',
            r'(?:WACC|TIR|Capex|Opex|EBITDA|Payback|REIDI)\b[^,\.\n]*'
        ]
        found = []
        for pat in patterns:
            matches = re.findall(pat, text, flags=re.IGNORECASE)
            for m in matches:
                clean = m.strip()
                if clean and clean not in found:
                    found.append(clean)
        return found

    def _detect_version_conflicts(self, candidates: List[SearchCandidate]) -> Optional[str]:
        """Identifica e reconcilia discrepâncias entre versões de documentos (ex: v1 preliminar vs v2 final)."""
        docs_by_base: Dict[str, List[SearchCandidate]] = {}
        for c in candidates:
            # Agrupa por radical do nome de arquivo (ex: Modelo_Financeiro_Biometano)
            clean_name = re.sub(r'(_v\d+.*|\.xlsx|\.docx|\.pptx|\.pdf)', '', c.documento_nome, flags=re.IGNORECASE)
            docs_by_base.setdefault(clean_name, []).append(c)

        for base_name, c_list in docs_by_base.items():
            versions = {c.documento_versao for c in c_list if c.documento_versao}
            has_preliminar = any("preliminar" in c.conteudo.lower() or "v1" in c.documento_nome.lower() for c in c_list)
            has_final = any("final" in c.conteudo.lower() or "homologad" in c.conteudo.lower() or "v2" in c.documento_nome.lower() for c in c_list)

            if (len(versions) > 1 or (has_preliminar and has_final)):
                prelim_cand = next((c for c in c_list if "v1" in c.documento_nome.lower() or "preliminar" in c.conteudo.lower()), None)
                final_cand = next((c for c in c_list if "final" in c.documento_nome.lower() or "homologad" in c.conteudo.lower() or "v2" in c.documento_nome.lower()), None)

                note = "Nota de Governança e Versionamento: Foram identificadas múltiplas versões do documento na base. "
                if prelim_cand and final_cand:
                    note += f"A versão final homologada ({final_cand.documento_nome} - {final_cand.local}) prevalece sobre a preliminar ({prelim_cand.documento_nome}). "
                return note
        return None

    def _synthesize_deterministic(
        self,
        query: str,
        project_id: str,
        candidates: List[SearchCandidate],
        modo_fallback: bool = False,
        motivo_fallback: Optional[str] = None
    ) -> SynthesizedResponse:
        """
        Síntese executiva analítica no padrão Katalisis quando a API OpenAI está offline ou em mock.
        Gera resposta no padrão BLUF com extração de fatos, números, notas de slide e citações.
        """
        if not candidates:
            return SynthesizedResponse(
                resposta=f"Não foram encontradas informações sobre '{query}' nos documentos indexados deste projeto (Workspace isolado: {project_id}).",
                fontes=[],
                entidades_mapeadas=[],
                modo_fallback=False,
                motivo_fallback=None
            )

        # 1. Verifica conflito de versões
        conflict_note = self._detect_version_conflicts(candidates)

        # 2. Reúne evidências dos melhores chunks
        bullet_points: List[str] = []
        speaker_notes: List[str] = []
        all_entities: List[str] = []
        fontes_estruturadas: List[Dict[str, Any]] = []

        # Prioriza versões homologadas/finais se houverem
        sorted_candidates = sorted(
            candidates,
            key=lambda c: (1 if "final" in c.documento_nome.lower() or "v2" in c.documento_nome.lower() else 0),
            reverse=True
        )

        for c in sorted_candidates:
            # Extrai linhas informativas
            lines = [l.strip() for l in c.conteudo.split("\n") if l.strip() and not l.strip().startswith("[Documento:")]

            # Verifica notas do apresentador
            for l in lines:
                if "notas do apresentador" in l.lower() or l.startswith(">"):
                    clean_note = re.sub(r'^(?:\[Notas do Apresentador\]:?|>|\s*Notas do Apresentador:?)\s*', '', l, flags=re.IGNORECASE).strip()
                    if clean_note and clean_note not in speaker_notes:
                        speaker_notes.append(f"{clean_note} [{c.documento_nome} - {c.local}]")
                elif len(l) > 20 and not l.startswith("## ") and not l.startswith("# "):
                    if l not in bullet_points and len(bullet_points) < 4:
                        bullet_points.append(f"{l} [{c.documento_nome} - {c.local}]")

            # Mapeia entidades da ontologia presentes no conteúdo
            content_lower = c.conteudo.lower()
            for e in self.entity_types:
                if e.lower() in content_lower and e not in all_entities:
                    all_entities.append(e)

            # Registra fonte estruturada
            fontes_estruturadas.append({
                "documento": f"{c.documento_nome} ({c.local})",
                "trecho": c.conteudo[:350],
                "tipo": "híbrido (RRF)",
                "entidades": [e for e in self.entity_types if e.lower() in content_lower] or self.entity_types[:2]
            })

        if not all_entities:
            all_entities = self.entity_types[:2]

        # 3. Monta resposta executiva estruturada (BLUF)
        top_cand = sorted_candidates[0]
        bluf_lead = f"Com base na análise documental do projeto [{project_id}], as evidências consolidadas indicam:"

        body_parts = [bluf_lead]

        if bullet_points:
            body_parts.append("\n**Principais Evidências e Constatações:**")
            for bp in bullet_points:
                body_parts.append(f"- {bp}")

        if speaker_notes:
            body_parts.append("\n**Diretrizes Estratégicas (Notas do Apresentador):**")
            for sn in speaker_notes:
                body_parts.append(f"- {sn}")

        if conflict_note:
            body_parts.append(f"\n> **{conflict_note}**")

        body_parts.append(f"\n**Entidades da Ontologia Katalisis Mapeadas:** {', '.join(all_entities)}.")

        texto_resposta = "\n".join(body_parts)

        return SynthesizedResponse(
            resposta=texto_resposta,
            fontes=fontes_estruturadas,
            entidades_mapeadas=all_entities,
            tem_ressalva_versao=bool(conflict_note),
            modelo_utilizado="katalisis-deterministic-synthesizer",
            modo_fallback=modo_fallback,
            motivo_fallback=motivo_fallback
        )

    async def synthesize(
        self,
        query: str,
        project_id: str,
        candidates: List[SearchCandidate]
    ) -> SynthesizedResponse:
        """
        Gera resposta executiva fundamentada.
        Se credenciais da OpenAI forem ativas, utiliza chamada ao LLM;
        caso contrário, registra WARNING com o motivo e executa o sintetizador determinístico hermético com modo_fallback=True.
        """
        if not candidates:
            return SynthesizedResponse(
                resposta=f"Não foram encontradas informações sobre '{query}' nos documentos indexados deste projeto (Workspace isolado: {project_id}).",
                fontes=[],
                entidades_mapeadas=[],
                modo_fallback=False,
                motivo_fallback=None
            )

        motivo_fallback: Optional[str] = None

        # Validação de credencial da OpenAI
        if not self.api_key:
            motivo_fallback = "OPENAI_API_KEY não configurada no ambiente"
            logger.warning("Fallback determinístico ativado: OPENAI_API_KEY não configurada no ambiente.")
        elif "placeholder" in self.api_key:
            motivo_fallback = "OPENAI_API_KEY contém chave placeholder"
            logger.warning("Fallback determinístico ativado: OPENAI_API_KEY contém valor placeholder de desenvolvimento.")
        elif not self.api_key.startswith("sk-"):
            motivo_fallback = "OPENAI_API_KEY com formato inválido (não inicia com sk-)"
            logger.warning("Fallback determinístico ativado: OPENAI_API_KEY com formato inválido.")
        else:
            try:
                import httpx
                # Monta contexto de evidências
                context_blocks = []
                for idx, c in enumerate(candidates, start=1):
                    context_blocks.append(
                        f"--- EVIDÊNCIA [{idx}] ({c.documento_nome} - {c.local}) ---\n"
                        f"{c.conteudo}\n"
                    )
                context_str = "\n".join(context_blocks)

                system_prompt = (
                    "Você é o Consultor Estratégico Sênior da Katalisis Inteligência Estratégica.\n"
                    "Sua missão é responder à pergunta do cliente exclusivamente com base nas evidências fornecidas.\n"
                    "Regras estritas:\n"
                    "1. Responda em estilo executivo (BLUF - Bottom Line Up Front).\n"
                    "2. Preserve com exatidão todos os números, percentuais, siglas técnicas e valores monetários.\n"
                    "3. Destaque notas do apresentador de slides como diretrizes estratégicas.\n"
                    "4. Se houver discrepância entre versão preliminar (v1) e final (v2), aponte a evolução e priorize a final.\n"
                    "5. Se o fato não constar nas evidências, declare explicitamente que não há registros.\n"
                    "6. Cite as fontes entre colchetes [Documento - Local] após cada afirmação."
                )

                user_prompt = f"PERGUNTA: {query}\n\nEVIDÊNCIAS DOCUMENTAIS:\n{context_str}"

                async with httpx.AsyncClient(timeout=30.0) as client:
                    resp = await client.post(
                        "https://api.openai.com/v1/chat/completions",
                        headers={"Authorization": f"Bearer {self.api_key}"},
                        json={
                            "model": self.llm_model,
                            "messages": [
                                {"role": "system", "content": system_prompt},
                                {"role": "user", "content": user_prompt}
                            ],
                            "temperature": 0.1
                        }
                    )
                    if resp.status_code == 200:
                        data = resp.json()
                        llm_text = data["choices"][0]["message"]["content"]
                        # Formata fontes
                        fontes = [
                            {
                                "documento": f"{c.documento_nome} ({c.local})",
                                "trecho": c.conteudo[:350],
                                "tipo": "híbrido (RRF)",
                                "entidades": [e for e in self.entity_types if e.lower() in c.conteudo.lower()] or self.entity_types[:2]
                            }
                            for c in candidates
                        ]
                        return SynthesizedResponse(
                            resposta=llm_text,
                            fontes=fontes,
                            entidades_mapeadas=self.entity_types[:3],
                            tem_ressalva_versao=bool(self._detect_version_conflicts(candidates)),
                            modelo_utilizado=self.llm_model,
                            modo_fallback=False,
                            motivo_fallback=None
                        )
                    else:
                        motivo_fallback = f"Falha na API OpenAI (HTTP {resp.status_code}: {resp.text[:120]})"
                        logger.warning(f"Fallback determinístico ativado: OpenAI retornou erro HTTP {resp.status_code} ({resp.text[:150]}).")
            except Exception as e:
                motivo_fallback = f"Exceção na chamada OpenAI ({type(e).__name__}): {str(e)}"
                logger.warning(f"Fallback determinístico ativado por falha na chamada LLM da OpenAI ({e}).")

        # Fallback determinístico robusto com registro explícito
        return self._synthesize_deterministic(
            query,
            project_id,
            candidates,
            modo_fallback=True,
            motivo_fallback=motivo_fallback
        )
