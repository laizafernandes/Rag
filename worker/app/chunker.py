"""
Módulo de Chunking Estruturado para a Plataforma Katalisis.
Divide documentos respeitando limites semânticos, numeração de slides,
notas de apresentador, abas de planilhas e referências de origem.
Garante rastreabilidade total de cada chunk até o documento e projeto de origem.
"""

import os
import re
import zipfile
import xml.etree.ElementTree as ET
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field


class DocumentChunk(BaseModel):
    id: Optional[str] = None
    documento_id: str
    projeto_id: str
    local: str = Field(..., description="Localização exata: 'Slide 14', 'p. 3', 'Aba Preços'")
    conteudo: str = Field(..., description="Texto do chunk enriquecido com contexto de documento e origem")
    chunk_index: int = Field(default=0, description="Posição sequencial do chunk no documento")
    tipo_conteudo: str = Field(default="slide", description="slide | nota_apresentador | tabela | planilha_aba | secao_texto")
    documento_versao: str = Field(default="1.0")
    metadados: Dict[str, Any] = Field(default_factory=dict)


class StructuredChunker:
    """
    Gera chunks estruturados e contextualizados para PPTX, XLSX, DOCX, PDF e Markdown/TXT.
    Preserva números de slide, notas do apresentador, cabeçalhos de tabela e unidades.
    """
    def __init__(self, max_chunk_chars: int = 1500, min_chunk_chars: int = 40):
        self.max_chunk_chars = max_chunk_chars
        self.min_chunk_chars = min_chunk_chars

    def _split_long_text(self, text: str, max_chars: int) -> List[str]:
        """Divide texto longo respeitando limites de parágrafo ou sentença."""
        if len(text) <= max_chars:
            return [text]

        paragraphs = text.split("\n\n")
        chunks: List[str] = []
        current: List[str] = []
        current_len = 0

        for p in paragraphs:
            p_len = len(p)
            if current_len + p_len + 2 > max_chars and current:
                chunks.append("\n\n".join(current))
                current = [p]
                current_len = p_len
            else:
                current.append(p)
                current_len += p_len + 2

        if current:
            chunks.append("\n\n".join(current))

        # Se algum bloco individual ainda for maior que max_chars, divide por sentenças ou linhas
        final_chunks: List[str] = []
        for c in chunks:
            if len(c) <= max_chars:
                final_chunks.append(c)
            else:
                # Tenta dividir primeiro por sentenças terminadas em pontuação (. ! ?)
                sentences = re.split(r'(?<=[.!?])\s+', c)
                if len(sentences) <= 1:
                    sentences = c.split("\n")

                sub_c: List[str] = []
                sub_len = 0
                for s in sentences:
                    s_clean = s.strip()
                    if not s_clean:
                        continue
                    if sub_len + len(s_clean) + 1 > max_chars and sub_c:
                        final_chunks.append(" ".join(sub_c))
                        sub_c = [s_clean]
                        sub_len = len(s_clean)
                    else:
                        sub_c.append(s_clean)
                        sub_len += len(s_clean) + 1
                if sub_c:
                    final_chunks.append(" ".join(sub_c))

        return final_chunks or [text]

    def chunk_pptx(
        self,
        file_path: str,
        doc_id: str,
        project_id: str,
        doc_name: str,
        versao: str = "1.0"
    ) -> List[DocumentChunk]:
        """
        Extrai chunks de apresentações PPTX slide por slide.
        Preserva título, corpo textual, tabelas e notas do apresentador.
        """
        chunks: List[DocumentChunk] = []
        chunk_idx = 0

        try:
            with zipfile.ZipFile(file_path, "r") as z:
                slide_files = [f for f in z.namelist() if f.startswith("ppt/slides/slide") and f.endswith(".xml")]

                def slide_sort_key(name: str) -> int:
                    base = name.split("/")[-1].replace("slide", "").replace(".xml", "")
                    return int(base) if base.isdigit() else 9999

                slide_files.sort(key=slide_sort_key)

                for idx, slide_file in enumerate(slide_files, start=1):
                    xml_content = z.read(slide_file)
                    tree = ET.fromstring(xml_content)

                    # Extrai textos do slide
                    texts: List[str] = []
                    for elem in tree.iter():
                        if elem.tag.endswith("}t") and elem.text:
                            t = elem.text.strip()
                            if t:
                                texts.append(t)

                    title = texts[0] if texts else f"Slide {idx}"
                    body_text = "\n".join(texts)

                    # Extrai notas do apresentador associadas
                    notes_file = f"ppt/notesSlides/notesSlide{idx}.xml"
                    notes_text = ""
                    if notes_file in z.namelist():
                        notes_xml = z.read(notes_file)
                        notes_tree = ET.fromstring(notes_xml)
                        n_texts = [
                            e.text.strip() for e in notes_tree.iter()
                            if e.tag.endswith("}t") and e.text and e.text.strip()
                        ]
                        notes_text = " ".join(n_texts)

                    # Monta o conteúdo contextualizado do slide
                    slide_core = f"Slide {idx}: {title}\n{body_text}"
                    if notes_text:
                        slide_core += f"\n\n[Notas do Apresentador]:\n{notes_text}"

                    header = f"[Documento: {doc_name} | Slide {idx} | Versão: {versao}]"

                    # Se o slide for muito grande, divide sem perder o cabeçalho contextual
                    sub_parts = self._split_long_text(slide_core, self.max_chunk_chars - len(header) - 50)
                    total_parts = len(sub_parts)

                    for part_i, part_text in enumerate(sub_parts, start=1):
                        part_label = f"Slide {idx}" if total_parts == 1 else f"Slide {idx} (Parte {part_i}/{total_parts})"
                        content_final = f"[Documento: {doc_name} | {part_label} | Versão: {versao}]\n{part_text}"

                        tipo = "slide"
                        if notes_text and ("[Notas do Apresentador]" in part_text or total_parts == 1):
                            tipo = "slide_notas"

                        chunks.append(DocumentChunk(
                            documento_id=doc_id,
                            projeto_id=project_id,
                            local=part_label,
                            conteudo=content_final,
                            chunk_index=chunk_idx,
                            tipo_conteudo=tipo,
                            documento_versao=versao,
                            metadados={
                                "doc_name": doc_name,
                                "slide_number": idx,
                                "total_slides": len(slide_files),
                                "has_speaker_notes": bool(notes_text),
                                "part": part_i,
                                "total_parts": total_parts,
                                "title": title[:100]
                            }
                        ))
                        chunk_idx += 1

        except Exception as e:
            raise ValueError(f"Falha ao realizar chunking do PPTX '{doc_name}': {e}")

        return chunks

    def chunk_xlsx(
        self,
        file_path: str,
        doc_id: str,
        project_id: str,
        doc_name: str,
        versao: str = "1.0"
    ) -> List[DocumentChunk]:
        """
        Extrai chunks de planilhas Excel aba por aba.
        Preserva cabeçalhos, unidades de medida e linhas de dados associadas.
        """
        chunks: List[DocumentChunk] = []
        chunk_idx = 0

        try:
            with zipfile.ZipFile(file_path, "r") as z:
                shared_strings: List[str] = []
                if "xl/sharedStrings.xml" in z.namelist():
                    ss_tree = ET.fromstring(z.read("xl/sharedStrings.xml"))
                    for si in ss_tree.iter():
                        if si.tag.endswith("}t") and si.text:
                            shared_strings.append(si.text)

                sheet_names: List[str] = []
                if "xl/workbook.xml" in z.namelist():
                    wb_tree = ET.fromstring(z.read("xl/workbook.xml"))
                    for sheet in wb_tree.iter():
                        if sheet.tag.endswith("}sheet"):
                            sheet_names.append(sheet.attrib.get("name", f"Aba {len(sheet_names)+1}"))

                worksheets = [f for f in z.namelist() if f.startswith("xl/worksheets/sheet") and f.endswith(".xml")]

                for idx, ws_file in enumerate(worksheets):
                    sheet_name = sheet_names[idx] if idx < len(sheet_names) else f"Aba {idx+1}"
                    ws_tree = ET.fromstring(z.read(ws_file))
                    rows: List[str] = []

                    for row_elem in ws_tree.iter():
                        if row_elem.tag.endswith("}row"):
                            cells: List[str] = []
                            for c in row_elem.iter():
                                if c.tag.endswith("}c"):
                                    cell_type = c.attrib.get("t")
                                    val_elem = next((v for v in c if v.tag.endswith("}v")), None)
                                    if val_elem is not None and val_elem.text:
                                        if cell_type == "s" and val_elem.text.isdigit() and int(val_elem.text) < len(shared_strings):
                                            cells.append(shared_strings[int(val_elem.text)])
                                        else:
                                            cells.append(val_elem.text)
                            if cells:
                                rows.append(" | ".join(cells))

                    if not rows:
                        rows = ["(Aba sem registros numéricos ou tabulares)"]

                    header_row = rows[0] if rows else ""
                    # Agrupa linhas da aba respeitando o tamanho máximo
                    row_blocks: List[List[str]] = []
                    current_block: List[str] = []
                    current_len = 0

                    for r in rows:
                        r_len = len(r) + 1
                        if current_len + r_len > (self.max_chunk_chars - 200) and current_block:
                            row_blocks.append(current_block)
                            # Se não for o primeiro bloco, repete o cabeçalho no topo
                            current_block = [header_row, r] if r != header_row else [r]
                            current_len = sum(len(x) + 1 for x in current_block)
                        else:
                            current_block.append(r)
                            current_len += r_len

                    if current_block:
                        row_blocks.append(current_block)

                    total_parts = len(row_blocks)
                    for part_i, block in enumerate(row_blocks, start=1):
                        part_label = f"Aba: {sheet_name}" if total_parts == 1 else f"Aba: {sheet_name} (Parte {part_i}/{total_parts})"
                        content = f"[Documento: {doc_name} | {part_label} | Versão: {versao}]\n" + "\n".join(block)

                        chunks.append(DocumentChunk(
                            documento_id=doc_id,
                            projeto_id=project_id,
                            local=part_label,
                            conteudo=content,
                            chunk_index=chunk_idx,
                            tipo_conteudo="planilha_aba",
                            documento_versao=versao,
                            metadados={
                                "doc_name": doc_name,
                                "sheet_name": sheet_name,
                                "rows_count": len(block),
                                "part": part_i,
                                "total_parts": total_parts
                            }
                        ))
                        chunk_idx += 1

        except Exception as e:
            raise ValueError(f"Falha ao realizar chunking do XLSX '{doc_name}': {e}")

        return chunks

    def chunk_markdown_or_text(
        self,
        raw_text: str,
        doc_id: str,
        project_id: str,
        doc_name: str,
        versao: str = "1.0",
        default_local_prefix: str = "Seção"
    ) -> List[DocumentChunk]:
        """
        Divide documentos Markdown, DOCX ou texto plano por seções ('#', '##', '###' ou '1.', '2.')
        ou parágrafos, contextualizando cada chunk com o cabeçalho da seção.
        """
        chunks: List[DocumentChunk] = []
        chunk_idx = 0

        # Divide por seções marcadas com markdown headings ou divisórias
        sections = re.split(r'\n(?=#{1,3}\s+)', raw_text)
        if len(sections) <= 1:
            sections = re.split(r'\n(?=\d+\.\s+[A-Z])', raw_text)

        for s_idx, sec in enumerate(sections, start=1):
            sec_clean = sec.strip()
            if not sec_clean:
                continue

            first_line = sec_clean.split("\n")[0].strip("# ").strip()
            local_title = first_line[:60] if first_line else f"{default_local_prefix} {s_idx}"

            sub_parts = self._split_long_text(sec_clean, self.max_chunk_chars - 150)
            total_parts = len(sub_parts)

            for part_i, part in enumerate(sub_parts, start=1):
                part_label = f"{default_local_prefix}: {local_title}" if total_parts == 1 else f"{default_local_prefix}: {local_title} (p. {part_i}/{total_parts})"
                content = f"[Documento: {doc_name} | {part_label} | Versão: {versao}]\n{part}"

                chunks.append(DocumentChunk(
                    documento_id=doc_id,
                    projeto_id=project_id,
                    local=part_label,
                    conteudo=content,
                    chunk_index=chunk_idx,
                    tipo_conteudo="secao_texto",
                    documento_versao=versao,
                    metadados={
                        "doc_name": doc_name,
                        "section_title": local_title,
                        "part": part_i,
                        "total_parts": total_parts
                    }
                ))
                chunk_idx += 1

        return chunks

    def chunk_document(
        self,
        file_path: str,
        doc_id: str,
        project_id: str,
        doc_name: Optional[str] = None,
        versao: str = "1.0"
    ) -> List[DocumentChunk]:
        """
        Ponto de entrada único para chunking estruturado de qualquer documento suportado.
        Garante que instruções internas não sejam introduzidas no conteúdo.
        """
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"Arquivo para chunking não encontrado: {file_path}")

        name = doc_name or os.path.basename(file_path)
        ext = os.path.splitext(file_path)[1].lower()

        if ext == ".pptx":
            return self.chunk_pptx(file_path, doc_id, project_id, name, versao=versao)

        if ext in [".xlsx", ".xlsm"]:
            return self.chunk_xlsx(file_path, doc_id, project_id, name, versao=versao)

        # Para formatos de texto, DOCX ou PDF com parser
        from worker.app.doc_parser import DoclingParser
        parser = DoclingParser()
        raw_markdown = parser.parse_document(file_path)

        local_prefix = "p." if ext == ".pdf" else "Seção"
        return self.chunk_markdown_or_text(
            raw_text=raw_markdown,
            doc_id=doc_id,
            project_id=project_id,
            doc_name=name,
            versao=versao,
            default_local_prefix=local_prefix
        )
