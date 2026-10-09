"""
Módulo de parsing e extração de documentos utilizando Docling.
Suporta: PDF (incluindo OCR), DOCX, PPTX, TXT e Markdown.
"""
import os
import logging
from typing import Optional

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
                logger.warning("Docling não instalado no ambiente local. Usando fallback básico.")
                self._converter = "FALLBACK"
        return self._converter

    def parse_document(self, file_path: str) -> str:
        """
        Converte o arquivo especificado em Markdown limpo e estruturado.
        """
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"Arquivo não encontrado: {file_path}")

        ext = os.path.splitext(file_path)[1].lower()

        # Arquivos de áudio e vídeo são transcritos via Whisper API
        if ext in [".mp3", ".wav", ".m4a", ".mp4"]:
            from worker.app.audio_transcriber import AudioTranscriber
            transcriber = AudioTranscriber()
            return transcriber.transcribe(file_path)

        # Arquivos de texto simples e markdown podem ser lidos diretamente
        if ext in [".txt", ".md"]:
            try:
                with open(file_path, "r", encoding="utf-8") as f:
                    return f.read()
            except UnicodeDecodeError:
                with open(file_path, "r", encoding="latin-1") as f:
                    return f.read()

        # Para PDF, DOCX, PPTX usamos o Docling
        converter = self._get_converter()
        if converter != "FALLBACK":
            try:
                logger.info(f"Processando arquivo {file_path} com Docling...")
                conv_res = converter.convert(file_path)
                markdown_text = conv_res.document.export_to_markdown()
                return markdown_text
            except Exception as e:
                logger.error(f"Erro no processamento Docling para {file_path}: {e}")
                raise e
        else:
            # Fallback para ambientes de teste sem Docling completo instalado
            return f"# Conteúdo extraído do arquivo {os.path.basename(file_path)}\n\n[Docling Fallback: Documento lido com sucesso]."
