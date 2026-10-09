import pytest
import tempfile
import os
from worker.app.doc_parser import DoclingParser

def test_parse_markdown_file():
    parser = DoclingParser()
    with tempfile.NamedTemporaryFile("w+", suffix=".md", delete=False) as f:
        f.write("# Norma de Segurança\n\nEquipamento: Caldeira B4.")
        f_path = f.name

    try:
        content = parser.parse_document(f_path)
        assert "Norma de Segurança" in content
        assert "Caldeira B4" in content
    finally:
        os.remove(f_path)

def test_parse_text_file():
    parser = DoclingParser()
    with tempfile.NamedTemporaryFile("w+", suffix=".txt", delete=False) as f:
        f.write("Processo de Auditoria Interna conduzido pela Área de Qualidade.")
        f_path = f.name

    try:
        content = parser.parse_document(f_path)
        assert "Auditoria Interna" in content
        assert "Qualidade" in content
    finally:
        os.remove(f_path)

def test_parse_file_not_found():
    parser = DoclingParser()
    with pytest.raises(FileNotFoundError):
        parser.parse_document("/tmp/inexistent_file_9999.pdf")
