"""
Módulo de parsing e extração de documentos para a Plataforma Katalisis.
Suporta:
- PPTX: extração estruturada slide a slide com notas do apresentador e marcação de localização (ex: 'slide 14').
- XLSX: extração aba por aba com nomes de planilhas e linhas (ex: 'aba Preços').
- DOCX: extração parágrafo a parágrafo.
- PDF: extração com Docling ou leitor estruturado.
- Áudio / Vídeo: transcrição via Whisper API.
- TXT / Markdown: leitura direta com suporte a UTF-8 e Latin-1.
"""
import os
import logging
import zipfile
import xml.etree.ElementTree as ET
from typing import Optional, List, Dict, Any

logger = logging.getLogger(__name__)

class DoclingParser:
    def __init__(self):
        self._converter = None

    def _get_converter(self):
        """Lazy loading do DocumentConverter para otimizar tempo de inicialização."""
        if self._converter is None:
            try:
                from docling.document_converter import DocumentConverter
                self._converter = DocumentConverter()
            except ImportError:
                logger.info("Docling completo não instalado no ambiente local. Utilizando parsers nativos especializados.")
                self._converter = "FALLBACK"
        return self._converter

    def parse_pptx_slides(self, file_path: str) -> str:
        """Extrai conteúdo de decks PowerPoint slide a slide preservando notas de apresentador e numeração."""
        try:
            with zipfile.ZipFile(file_path, "r") as z:
                slide_files = [f for f in z.namelist() if f.startswith("ppt/slides/slide") and f.endswith(".xml")]

                def slide_sort_key(name: str) -> int:
                    base = name.split("/")[-1].replace("slide", "").replace(".xml", "")
                    return int(base) if base.isdigit() else 9999

                slide_files.sort(key=slide_sort_key)
                slides_md: List[str] = []

                for idx, slide_file in enumerate(slide_files, 1):
                    xml_content = z.read(slide_file)
                    tree = ET.fromstring(xml_content)
                    texts = []
                    for elem in tree.iter():
                        if elem.tag.endswith("}t") and elem.text:
                            t = elem.text.strip()
                            if t:
                                texts.append(t)
                    slide_body = "\n".join(texts)

                    # Buscar notas do apresentador associadas
                    notes_file = f"ppt/notesSlides/notesSlide{idx}.xml"
                    notes_text = ""
                    if notes_file in z.namelist():
                        notes_xml = z.read(notes_file)
                        notes_tree = ET.fromstring(notes_xml)
                        n_texts = [e.text.strip() for e in notes_tree.iter() if e.tag.endswith("}t") and e.text and e.text.strip()]
                        notes_text = " ".join(n_texts)

                    slide_md = f"## [Slide {idx}]\n{slide_body}"
                    if notes_text:
                        slide_md += f"\n\n> Notas do Apresentador: {notes_text}"
                    slides_md.append(slide_md)

                doc_name = os.path.basename(file_path)
                return f"# Apresentação: {doc_name}\n\n" + "\n\n---\n\n".join(slides_md)
        except Exception as e:
            logger.error(f"Erro ao extrair PPTX slide a slide ({file_path}): {e}")
            raise ValueError(f"Falha na extração de slides do PPTX {file_path}: {e}")

    def parse_xlsx_sheets(self, file_path: str) -> str:
        """Extrai planilhas Excel aba por aba, com identificação precisa do nome de cada aba."""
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
                sheets_md: List[str] = []

                for idx, ws_file in enumerate(worksheets):
                    name = sheet_names[idx] if idx < len(sheet_names) else f"Aba {idx+1}"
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

                    sheets_md.append(f"## [Aba: {name}]\n" + ("\n".join(rows) if rows else "(Aba sem registros tabulares)"))

                doc_name = os.path.basename(file_path)
                return f"# Planilha Analítica: {doc_name}\n\n" + "\n\n---\n\n".join(sheets_md)
        except Exception as e:
            logger.error(f"Erro ao extrair XLSX ({file_path}): {e}")
            raise ValueError(f"Falha na extração de abas do XLSX {file_path}: {e}")

    def parse_docx(self, file_path: str) -> str:
        """Extrai documento Word parágrafo a parágrafo."""
        try:
            with zipfile.ZipFile(file_path, "r") as z:
                if "word/document.xml" not in z.namelist():
                    raise ValueError("Documento DOCX inválido: estrutura XML ausente.")
                doc_tree = ET.fromstring(z.read("word/document.xml"))
                paras: List[str] = []
                for p in doc_tree.iter():
                    if p.tag.endswith("}p"):
                        texts = [t.text.strip() for t in p.iter() if t.tag.endswith("}t") and t.text and t.text.strip()]
                        if texts:
                            paras.append(" ".join(texts))
                doc_name = os.path.basename(file_path)
                return f"# Documento: {doc_name}\n\n" + "\n\n".join(paras)
        except Exception as e:
            logger.error(f"Erro ao extrair DOCX ({file_path}): {e}")
            raise ValueError(f"Falha na extração do DOCX {file_path}: {e}")

    def parse_document(self, file_path: str) -> str:
        """
        Converte o arquivo especificado em Markdown limpo e estruturado.
        Aplica extração específica para PPTX (slides), XLSX (abas) e DOCX.
        """
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"Arquivo não encontrado: {file_path}")

        ext = os.path.splitext(file_path)[1].lower()

        # Áudio e vídeo via transcrição
        if ext in [".mp3", ".wav", ".m4a", ".mp4"]:
            from worker.app.audio_transcriber import AudioTranscriber
            transcriber = AudioTranscriber()
            return transcriber.transcribe(file_path)

        # Arquivos de texto e markdown
        if ext in [".txt", ".md"]:
            try:
                with open(file_path, "r", encoding="utf-8") as f:
                    return f.read()
            except UnicodeDecodeError:
                with open(file_path, "r", encoding="latin-1") as f:
                    return f.read()

        # Apresentações PPTX (slide a slide)
        if ext == ".pptx":
            return self.parse_pptx_slides(file_path)

        # Planilhas XLSX (aba por aba)
        if ext in [".xlsx", ".xlsm"]:
            return self.parse_xlsx_sheets(file_path)

        # Documentos DOCX
        if ext == ".docx":
            return self.parse_docx(file_path)

        # Para PDF ou outros formatos com Docling instalado
        converter = self._get_converter()
        if converter != "FALLBACK":
            try:
                logger.info(f"Processando arquivo {file_path} com Docling...")
                conv_res = converter.convert(file_path)
                return conv_res.document.export_to_markdown()
            except Exception as e:
                logger.error(f"Erro no processamento Docling para {file_path}: {e}")
                raise e
        else:
            # Em ambiente sem Docling para PDF, tentar leitura estruturada de texto
            if ext == ".pdf":
                try:
                    with open(file_path, "rb") as f:
                        content = f.read().decode("latin-1", errors="ignore")
                    text_parts = [t.strip() for t in content.split("\n") if len(t.strip()) > 5 and not t.strip().startswith("%")]
                    return f"# Documento PDF: {os.path.basename(file_path)}\n\n" + "\n\n".join(text_parts[:50])
                except Exception as e:
                    raise ValueError(f"Não foi possível processar o PDF {file_path}: {e}")
            raise ValueError(f"Formato não suportado para extração: {ext}")
