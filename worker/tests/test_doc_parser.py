import pytest
import tempfile
import os
import zipfile
from worker.app.doc_parser import DoclingParser

def test_parse_markdown_file():
    parser = DoclingParser()
    with tempfile.NamedTemporaryFile("w+", suffix=".md", delete=False) as f:
        f.write("# Tese Estratégica\n\nCliente: Distribuidora Sudeste.")
        f_path = f.name

    try:
        content = parser.parse_document(f_path)
        assert "Tese Estratégica" in content
        assert "Distribuidora Sudeste" in content
    finally:
        os.remove(f_path)

def test_parse_text_file():
    parser = DoclingParser()
    with tempfile.NamedTemporaryFile("w+", suffix=".txt", delete=False) as f:
        f.write("Entrevistas Primárias conduzidas para validação de hipóteses.")
        f_path = f.name

    try:
        content = parser.parse_document(f_path)
        assert "Entrevistas Primárias" in content
        assert "hipóteses" in content
    finally:
        os.remove(f_path)

def test_parse_file_not_found():
    parser = DoclingParser()
    with pytest.raises(FileNotFoundError):
        parser.parse_document("/tmp/inexistent_file_9999.pdf")

def test_parse_pptx_slide_by_slide():
    parser = DoclingParser()
    with tempfile.NamedTemporaryFile(suffix=".pptx", delete=False) as f:
        pptx_path = f.name

    try:
        # Cria arquivo PPTX sintético com slide 1, slide 2 e notas
        with zipfile.ZipFile(pptx_path, "w") as z:
            slide1_xml = (
                '<p:sld xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
                'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
                '<a:t>Visão Geral de Mercado</a:t>'
                '<a:t>Tamanho de mercado estimado em R$ 180M</a:t>'
                '</p:sld>'
            )
            slide2_xml = (
                '<p:sld xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
                'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
                '<a:t>Recomendações Estratégicas</a:t>'
                '<a:t>Foco em clientes industriais no Sudeste</a:t>'
                '</p:sld>'
            )
            notes1_xml = (
                '<p:notes xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
                'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
                '<a:t>Enfatizar para o conselho o retorno de 4,2 anos</a:t>'
                '</p:notes>'
            )
            z.writestr("ppt/slides/slide1.xml", slide1_xml)
            z.writestr("ppt/slides/slide2.xml", slide2_xml)
            z.writestr("ppt/notesSlides/notesSlide1.xml", notes1_xml)

        content = parser.parse_document(pptx_path)
        assert "## [Slide 1]" in content
        assert "Visão Geral de Mercado" in content
        assert "Tamanho de mercado estimado em R$ 180M" in content
        assert "Notas do Apresentador: Enfatizar para o conselho o retorno de 4,2 anos" in content
        assert "## [Slide 2]" in content
        assert "Recomendações Estratégicas" in content
    finally:
        if os.path.exists(pptx_path):
            os.remove(pptx_path)

def test_parse_xlsx_tab_by_tab():
    parser = DoclingParser()
    with tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False) as f:
        xlsx_path = f.name

    try:
        # Cria arquivo XLSX sintético com duas abas: Preços e Custos
        with zipfile.ZipFile(xlsx_path, "w") as z:
            workbook_xml = (
                '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
                '<sheets>'
                '<sheet name="Precos" sheetId="1"/>'
                '<sheet name="Projecao_EBITDA" sheetId="2"/>'
                '</sheets>'
                '</workbook>'
            )
            shared_strings_xml = (
                '<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
                '<si><t>Volume_M3</t></si>'
                '<si><t>Preco_Medio</t></si>'
                '<si><t>Margem_Percentual</t></si>'
                '</sst>'
            )
            sheet1_xml = (
                '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
                '<row><c t="s"><v>0</v></c><c t="s"><v>1</v></c></row>'
                '<row><c><v>150000</v></c><c><v>4.85</v></c></row>'
                '</worksheet>'
            )
            sheet2_xml = (
                '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
                '<row><c t="s"><v>2</v></c></row>'
                '<row><c><v>24.5</v></c></row>'
                '</worksheet>'
            )
            z.writestr("xl/workbook.xml", workbook_xml)
            z.writestr("xl/sharedStrings.xml", shared_strings_xml)
            z.writestr("xl/worksheets/sheet1.xml", sheet1_xml)
            z.writestr("xl/worksheets/sheet2.xml", sheet2_xml)

        content = parser.parse_document(xlsx_path)
        assert "## [Aba: Precos]" in content
        assert "Volume_M3 | Preco_Medio" in content
        assert "150000 | 4.85" in content
        assert "## [Aba: Projecao_EBITDA]" in content
        assert "Margem_Percentual" in content
        assert "24.5" in content
    finally:
        if os.path.exists(xlsx_path):
            os.remove(xlsx_path)

def test_parse_docx_paragraphs():
    parser = DoclingParser()
    with tempfile.NamedTemporaryFile(suffix=".docx", delete=False) as f:
        docx_path = f.name

    try:
        # Cria arquivo DOCX sintético
        with zipfile.ZipFile(docx_path, "w") as z:
            doc_xml = (
                '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
                '<w:body>'
                '<w:p><w:r><w:t>Proposta Comercial Katalisis</w:t></w:r></w:p>'
                '<w:p><w:r><w:t>Escopo: Diagnóstico Outside-in do Setor Farmacêutico</w:t></w:r></w:p>'
                '</w:body>'
                '</w:document>'
            )
            z.writestr("word/document.xml", doc_xml)

        content = parser.parse_document(docx_path)
        assert "Proposta Comercial Katalisis" in content
        assert "Escopo: Diagnóstico Outside-in do Setor Farmacêutico" in content
    finally:
        if os.path.exists(docx_path):
            os.remove(docx_path)
