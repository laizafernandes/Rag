import os
import logging
from typing import Optional, Dict, Any, List
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.enum.shapes import MSO_SHAPE

from backend.app.config import settings
from backend.app.schemas.deck import PresentationDeck, PresentationType, SlideData

logger = logging.getLogger("PPTXDeckRenderer")

# ==============================================================================
# Paleta Institucional e Cores Executivas Katalisis
# ==============================================================================
COLOR_PRIMARY_NAVY = RGBColor(15, 42, 74)       # #0F2A4A - Azul Marinho Institucional Katalisis
COLOR_ACCENT_MINT = RGBColor(0, 196, 140)       # #00C48C - Verde Menta Katalisis
COLOR_TEXT_MAIN = RGBColor(30, 41, 59)          # #1E293B - Slate 800 para texto principal
COLOR_TEXT_MUTED = RGBColor(100, 116, 139)      # #64748B - Slate 500 para notas e metadados
COLOR_BG_CARD = RGBColor(248, 250, 252)         # #F8FAFC - Fundo de cartões Slate 50
COLOR_CARD_BORDER = RGBColor(226, 232, 240)     # #E2E8F0 - Borda sutil de cartões Slate 200
COLOR_ALERT_RED = RGBColor(225, 29, 72)         # #E11D48 - Alertas de lacunas Rose 600
COLOR_ALERT_BG = RGBColor(255, 241, 242)        # #FFF1F2 - Fundo de alerta Rose 50
COLOR_ALERT_BORDER = RGBColor(254, 205, 211)    # #FECDD3 - Borda de alerta Rose 200
COLOR_AMBER = RGBColor(217, 119, 6)             # #D97706 - Âmbar para premissas estimadas
COLOR_AMBER_BG = RGBColor(254, 243, 199)        # #FEF3C7 - Fundo âmbar suave
COLOR_WHITE = RGBColor(255, 255, 255)           # Branco
COLOR_DIVIDER = RGBColor(226, 232, 240)         # #E2E8F0 - Linha divisória horizontal
COLOR_TABLE_HEADER_BG = RGBColor(15, 42, 74)    # #0F2A4A - Fundo cabeçalho de tabela
COLOR_TABLE_ROW_ALT = RGBColor(248, 250, 252)   # #F8FAFC - Linha alternada de tabela

FONT_PRIMARY = "Calibri"

TEMPLATE_FILENAMES = {
    PresentationType.PROPOSTA_COMERCIAL: "template_proposta_comercial.pptx",
    PresentationType.KICKOFF: "template_kickoff.pptx",
    PresentationType.FOLLOWUP_SEMANAL: "template_followup_semanal.pptx",
    PresentationType.ENTREGA_FINAL: "template_entrega_final.pptx",
}


class PPTXDeckRenderer:
    """
    Renderizador de apresentações PowerPoint para a Plataforma Katalisis.
    Utiliza templates oficiais .pptx quando presentes, ou produz layout estrutural
    de alta fidelidade visual de consultoria estratégica (16:9 Widescreen, Action Titles,
    tabelas nativas editáveis, cartões de KPIs e rodapés de governança).
    """

    def __init__(self, templates_dir: Optional[str] = None, output_dir: Optional[str] = None):
        self.templates_dir = templates_dir or settings.TEMPLATES_DIR
        self.output_dir = output_dir or settings.DECKS_OUTPUT_DIR
        os.makedirs(self.output_dir, exist_ok=True)

    def get_template_path(self, pres_type: PresentationType) -> Optional[str]:
        filename = TEMPLATE_FILENAMES.get(pres_type)
        if not filename:
            return None
        candidate = os.path.join(self.templates_dir, filename)
        return candidate if os.path.exists(candidate) else None

    def has_official_template(self, pres_type: PresentationType) -> bool:
        return self.get_template_path(pres_type) is not None

    def render_deck(self, deck: PresentationDeck) -> str:
        """
        Renderiza o deck em formato PPTX e retorna o caminho absoluto do arquivo salvo.
        Garante limpeza de arquivos temporários e validação de integridade.
        """
        project_dir = os.path.join(self.output_dir, str(deck.project_id))
        os.makedirs(project_dir, exist_ok=True)
        target_path = os.path.join(project_dir, f"{deck.deck_id}.pptx")
        temp_target_path = f"{target_path}.tmp"

        template_path = self.get_template_path(deck.presentation_type)

        try:
            if template_path:
                logger.info(f"Renderizando deck '{deck.deck_id}' usando template oficial: {template_path}")
                prs = self._render_from_official_template(template_path, deck)
                deck.is_official_template = True
                deck.template_used = os.path.basename(template_path)
            else:
                logger.warning(
                    f"Template oficial para '{deck.presentation_type.value}' não encontrado em '{self.templates_dir}'. "
                    f"Utilizando layout estrutural de contingência com identidade visual Katalisis."
                )
                prs = self._render_contingency_presentation(deck)
                deck.is_official_template = False
                deck.template_used = None
                warning_msg = (
                    f"Template oficial '{TEMPLATE_FILENAMES.get(deck.presentation_type)}' não encontrado na pasta de templates. "
                    f"Apresentação gerada com layout estrutural de contingência."
                )
                if warning_msg not in deck.warnings:
                    deck.warnings.append(warning_msg)

            # Salvar no arquivo temporário primeiro
            prs.save(temp_target_path)

            # Validar integridade reabrindo o arquivo gerado
            self._validate_pptx_integrity(temp_target_path)

            # Mover atomicamente para o arquivo definitivo
            os.replace(temp_target_path, target_path)
            logger.info(f"Deck PPTX gerado e validado com sucesso: {target_path}")
            return target_path

        except Exception as e:
            if os.path.exists(temp_target_path):
                try:
                    os.remove(temp_target_path)
                except Exception:
                    pass
            logger.error(f"Falha na renderização do PPTX para deck {deck.deck_id}: {e}", exc_info=True)
            raise ValueError(f"Erro ao renderizar apresentação PPTX: {e}") from e

    def _validate_pptx_integrity(self, file_path: str):
        """Verifica se o arquivo foi gravado corretamente e pode ser aberto pela biblioteca."""
        if not os.path.exists(file_path):
            raise ValueError("Arquivo PPTX de destino não foi criado.")
        size = os.path.getsize(file_path)
        if size < 512:
            raise ValueError(f"Arquivo PPTX corrompido ou vazio (tamanho: {size} bytes).")
        test_prs = Presentation(file_path)
        if len(test_prs.slides) == 0:
            raise ValueError("Arquivo PPTX gerado não contém nenhum slide.")

    def _render_from_official_template(self, template_path: str, deck: PresentationDeck) -> Presentation:
        """
        Carrega o template oficial e injeta o conteúdo mapeando placeholders existentes.
        Preserva layout mestre, temas, fontes e logotipos institucionais.
        """
        prs = Presentation(template_path)

        for slide_idx, slide_data in enumerate(deck.slides):
            if slide_idx < len(prs.slides):
                slide = prs.slides[slide_idx]
            else:
                layout_idx = 1 if len(prs.slide_layouts) > 1 else 0
                slide = prs.slides.add_slide(prs.slide_layouts[layout_idx])

            self._inject_into_slide_shapes(slide, slide_data)

        return prs

    def _inject_into_slide_shapes(self, slide, slide_data: SlideData):
        """Injeta o Action Title e evidências nos placeholders disponíveis do slide."""
        title_injected = False
        content_injected = False

        for shape in slide.shapes:
            if not shape.has_text_frame:
                continue

            # Identificar caixa de título
            if shape == slide.shapes.title or ("title" in shape.name.lower() and not title_injected):
                shape.text_frame.text = slide_data.action_title[:160]
                title_injected = True
                continue

            # Identificar caixa principal de conteúdo
            if not content_injected and len(slide_data.evidence) > 0:
                tf = shape.text_frame
                tf.clear()
                for ev in slide_data.evidence[:6]:
                    p = tf.add_paragraph()
                    p.text = f"• {ev[:220]}"
                    p.level = 0
                content_injected = True

        if not title_injected:
            tx_box = slide.shapes.add_textbox(Inches(0.8), Inches(0.6), Inches(11.5), Inches(1.0))
            tf = tx_box.text_frame
            tf.text = slide_data.action_title[:160]

    # ==============================================================================
    # Motor de Layout Estrutural de Contingência (16:9 Widescreen)
    # ==============================================================================

    def _render_contingency_presentation(self, deck: PresentationDeck) -> Presentation:
        """
        Cria apresentação 16:9 Widescreen (13.333 x 7.5 polegadas) de alta densidade e
        qualidade executiva com Action Titles, tabelas nativas, cartões e rastreabilidade.
        """
        prs = Presentation()
        prs.slide_width = Inches(13.333)
        prs.slide_height = Inches(7.5)

        blank_layout = prs.slide_layouts[6]
        total_slides = len(deck.slides)

        for idx, slide_data in enumerate(deck.slides, start=1):
            slide = prs.slides.add_slide(blank_layout)

            if idx == 1 and (slide_data.slide_type == "TITLE" or slide_data.layout_hint == "TITLE"):
                self._draw_contingency_cover_slide(slide, slide_data, deck, total_slides)
            elif slide_data.layout_hint == "FINANCIAL_FOCUS" or slide_data.financial_breakdown:
                self._draw_contingency_financial_slide(slide, slide_data, deck, idx, total_slides)
            elif slide_data.layout_hint == "WORKPLAN_ROADMAP":
                self._draw_contingency_roadmap_slide(slide, slide_data, deck, idx, total_slides)
            elif slide_data.layout_hint == "GOVERNANCE":
                self._draw_contingency_governance_slide(slide, slide_data, deck, idx, total_slides)
            elif slide_data.layout_hint == "DIAGNOSTIC_MATRIX":
                self._draw_contingency_diagnostic_slide(slide, slide_data, deck, idx, total_slides)
            else:
                self._draw_contingency_content_slide(slide, slide_data, deck, idx, total_slides)

        return prs

    # --------------------------------------------------------------------------
    # Componentes Visuais Comuns (Header, Footer, Takeaway Banner)
    # --------------------------------------------------------------------------

    def _draw_header(self, slide, slide_data: SlideData, deck: PresentationDeck):
        """Desenha cabeçalho padronizado: tag de seção, Action Title executivo e subtítulo."""
        # Barra de destaque horizontal Mint
        mint_bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.8), Inches(0.32), Inches(1.8), Inches(0.04))
        mint_bar.fill.solid()
        mint_bar.fill.fore_color.rgb = COLOR_ACCENT_MINT
        mint_bar.line.fill.background()

        # Caixa do cabeçalho
        header_box = slide.shapes.add_textbox(Inches(0.8), Inches(0.42), Inches(11.733), Inches(1.38))
        htf = header_box.text_frame
        htf.word_wrap = True
        htf.margin_left = Inches(0)
        htf.margin_right = Inches(0)
        htf.margin_top = Inches(0)
        htf.margin_bottom = Inches(0)

        # Tag de Seção / Tipo
        tag_p = htf.paragraphs[0]
        tag_text = f"{deck.project_title.upper()}  //  {slide_data.slide_type.replace('_', ' ').upper()}"
        tag_p.text = tag_text[:100]
        tag_p.font.name = FONT_PRIMARY
        tag_p.font.size = Pt(9)
        tag_p.font.bold = True
        tag_p.font.color.rgb = COLOR_ACCENT_MINT

        # Action Title (Título de Conclusão Executiva)
        act_p = htf.add_paragraph()
        act_title = slide_data.action_title.strip()
        act_p.text = act_title[:160]
        act_p.font.name = FONT_PRIMARY
        act_p.font.size = Pt(17) if len(act_title) > 90 else Pt(20)
        act_p.font.bold = True
        act_p.font.color.rgb = COLOR_PRIMARY_NAVY
        act_p.space_before = Pt(3)

        # Key Message de suporte (se presente)
        if slide_data.key_message:
            km_p = htf.add_paragraph()
            km_p.text = slide_data.key_message.strip()[:180]
            km_p.font.name = FONT_PRIMARY
            km_p.font.size = Pt(12)
            km_p.font.color.rgb = COLOR_TEXT_MUTED
            km_p.space_before = Pt(2)

        # Linha horizontal sutil divisória
        line = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.8), Inches(1.88), Inches(11.733), Inches(0.015))
        line.fill.solid()
        line.fill.fore_color.rgb = COLOR_DIVIDER
        line.line.fill.background()

    def _draw_takeaway_banner(self, slide, takeaway: str, top: float = Inches(5.95)):
        """Desenha cartão de conclusão executiva com destaque visual."""
        banner = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.8), top, Inches(11.733), Inches(0.50))
        banner.fill.solid()
        banner.fill.fore_color.rgb = COLOR_BG_CARD
        banner.line.color.rgb = COLOR_ACCENT_MINT
        banner.line.width = Pt(1.5)

        btf = banner.text_frame
        btf.word_wrap = True
        btf.margin_left = Inches(0.2)
        btf.margin_right = Inches(0.15)
        btf.margin_top = Inches(0.08)
        btf.margin_bottom = Inches(0.08)

        bp = btf.paragraphs[0]
        bp.text = f"Conclusão Executiva: {takeaway.strip()[:240]}"
        bp.font.name = FONT_PRIMARY
        bp.font.size = Pt(10.5)
        bp.font.bold = True
        bp.font.color.rgb = COLOR_PRIMARY_NAVY

    def _draw_footer(self, slide, slide_data: SlideData, deck: PresentationDeck, current_idx: int, total_slides: int):
        """Desenha rodapé institucional: fontes auditadas, aviso de confidencialidade e numeração de slides."""
        # Linha horizontal sutil divisória do rodapé
        footer_line = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.8), Inches(6.78), Inches(11.733), Inches(0.01))
        footer_line.fill.solid()
        footer_line.fill.fore_color.rgb = COLOR_DIVIDER
        footer_line.line.fill.background()

        # Fontes Auditadas
        if slide_data.source_references:
            src_box = slide.shapes.add_textbox(Inches(0.8), Inches(6.50), Inches(11.733), Inches(0.25))
            stf = src_box.text_frame
            stf.margin_left = Inches(0)
            stf.margin_top = Inches(0)
            stf.margin_bottom = Inches(0)
            sp = stf.paragraphs[0]
            src_list = [
                f"{s.documento}" + (f" ({s.local})" if s.local else "")
                for s in slide_data.source_references[:3]
            ]
            sp.text = f"Fontes Auditadas: {' | '.join(src_list)}"[:220]
            sp.font.name = FONT_PRIMARY
            sp.font.size = Pt(8.5)
            sp.font.color.rgb = COLOR_TEXT_MUTED

        # Rodapé Institucional Inferior
        footer_box = slide.shapes.add_textbox(Inches(0.8), Inches(6.85), Inches(11.733), Inches(0.35))
        ftf = footer_box.text_frame
        ftf.word_wrap = True
        ftf.margin_left = Inches(0)
        ftf.margin_right = Inches(0)
        ftf.margin_top = Inches(0)
        ftf.margin_bottom = Inches(0)

        fp = ftf.paragraphs[0]
        fp.text = (
            f"Katalisis // Projeto: {deck.project_title}  |  CONFIDENCIAL // USO RESTRITO  |  "
            f"Slide {current_idx} de {total_slides}  |  ℹ️ Modo estrutural de contingência"
        )
        fp.font.name = FONT_PRIMARY
        fp.font.size = Pt(8.5)
        fp.font.color.rgb = COLOR_TEXT_MUTED

    # --------------------------------------------------------------------------
    # 1. Capa Executiva (TITLE)
    # --------------------------------------------------------------------------

    def _draw_contingency_cover_slide(self, slide, slide_data: SlideData, deck: PresentationDeck, total_slides: int):
        """Desenha a capa executiva Katalisis com padrão visual de consultoria estratégica."""
        # Faixa lateral institucional verde menta (sem colisão horizontal)
        side_strip = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(0.35), Inches(7.5))
        side_strip.fill.solid()
        side_strip.fill.fore_color.rgb = COLOR_ACCENT_MINT
        side_strip.line.fill.background()

        # Marca textual Katalisis
        brand_box = slide.shapes.add_textbox(Inches(1.0), Inches(0.7), Inches(11.2), Inches(0.5))
        btf = brand_box.text_frame
        bp = btf.paragraphs[0]
        bp.text = "KATALISIS // CONSULTORIA ESTRATÉGICA"
        bp.font.name = FONT_PRIMARY
        bp.font.size = Pt(13)
        bp.font.bold = True
        bp.font.color.rgb = COLOR_PRIMARY_NAVY

        # Tag do Tipo de Apresentação
        tag_box = slide.shapes.add_textbox(Inches(1.0), Inches(1.4), Inches(11.2), Inches(0.4))
        tag_p = tag_box.text_frame.paragraphs[0]
        pres_name = deck.presentation_type.value.replace('_', ' ').upper()
        tag_p.text = f"DOCUMENTO EXECUTIVO  •  {pres_name}  •  CONFIDENCIAL"
        tag_p.font.name = FONT_PRIMARY
        tag_p.font.size = Pt(10)
        tag_p.font.bold = True
        tag_p.font.color.rgb = COLOR_ACCENT_MINT

        # Título Principal (Action Title da Apresentação)
        title_box = slide.shapes.add_textbox(Inches(1.0), Inches(1.95), Inches(11.2), Inches(2.3))
        ttf = title_box.text_frame
        ttf.word_wrap = True
        tp = ttf.paragraphs[0]
        tp.text = slide_data.action_title
        tp.font.name = FONT_PRIMARY
        tp.font.size = Pt(28)
        tp.font.bold = True
        tp.font.color.rgb = COLOR_PRIMARY_NAVY

        # Subtítulo Executivo
        if slide_data.key_message:
            sub_p = ttf.add_paragraph()
            sub_p.text = slide_data.key_message
            sub_p.font.name = FONT_PRIMARY
            sub_p.font.size = Pt(15)
            sub_p.font.color.rgb = COLOR_TEXT_MUTED
            sub_p.space_before = Pt(8)

        # Cartões de Metadados na Base da Capa (Top 4.6, Height 1.25)
        meta_top = Inches(4.6)
        meta_items = [
            ("PROJETO", deck.project_title),
            ("MODELO & VERSÃO", f"{deck.presentation_type.value.replace('_', ' ').title()} • v{deck.version_number}"),
            ("DATA DE GERAÇÃO", deck.created_at.strftime("%d/%m/%Y")),
        ]

        for i, (label, val) in enumerate(meta_items):
            m_left = Inches(1.0 + i * 3.8)
            card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, m_left, meta_top, Inches(3.6), Inches(1.25))
            card.fill.solid()
            card.fill.fore_color.rgb = COLOR_BG_CARD
            card.line.color.rgb = COLOR_CARD_BORDER

            ctf = card.text_frame
            ctf.word_wrap = True
            ctf.margin_top = Inches(0.15)
            ctf.margin_left = Inches(0.2)

            lp = ctf.paragraphs[0]
            lp.text = label
            lp.font.name = FONT_PRIMARY
            lp.font.size = Pt(9)
            lp.font.bold = True
            lp.font.color.rgb = COLOR_TEXT_MUTED

            vp = ctf.add_paragraph()
            vp.text = val[:35]
            vp.font.name = FONT_PRIMARY
            vp.font.size = Pt(13)
            vp.font.bold = True
            vp.font.color.rgb = COLOR_PRIMARY_NAVY
            vp.space_before = Pt(3)

        # Rodapé da Capa com Aviso de Contingência (Top 6.2)
        c_footer = slide.shapes.add_textbox(Inches(1.0), Inches(6.2), Inches(11.2), Inches(0.6))
        cf_p = c_footer.text_frame.paragraphs[0]
        cf_p.text = (
            "ℹ️ Documento gerado em modo estrutural de contingência Katalisis. "
            "A fidelidade visual oficial requer inclusão do template .pptx correspondente na pasta de templates."
        )
        cf_p.font.name = FONT_PRIMARY
        cf_p.font.size = Pt(9)
        cf_p.font.italic = True
        cf_p.font.color.rgb = COLOR_TEXT_MUTED

    # --------------------------------------------------------------------------
    # 2. Slide de Conteúdo & Diagnóstico (CONTENT / CONTEXT / RECOMMENDATIONS)
    # --------------------------------------------------------------------------

    def _draw_contingency_content_slide(self, slide, slide_data: SlideData, deck: PresentationDeck, current_idx: int, total_slides: int):
        """Desenha slide de conteúdo executivo com duas colunas equilibradas: Evidências e Cartões de Apoio."""
        self._draw_header(slide, slide_data, deck)

        has_right_col = bool(slide_data.metrics or slide_data.missing_data_warnings)
        evidence_width = Inches(7.5) if has_right_col else Inches(11.733)

        # Coluna Esquerda: Cartão de Evidências Auditadas
        ev_card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.8), Inches(2.05), evidence_width, Inches(3.75))
        ev_card.fill.solid()
        ev_card.fill.fore_color.rgb = COLOR_BG_CARD
        ev_card.line.color.rgb = COLOR_CARD_BORDER

        etf = ev_card.text_frame
        etf.word_wrap = True
        etf.margin_left = Inches(0.25)
        etf.margin_right = Inches(0.25)
        etf.margin_top = Inches(0.20)
        etf.margin_bottom = Inches(0.15)

        # Título da caixa de evidências
        eh_p = etf.paragraphs[0]
        eh_p.text = "EVIDÊNCIAS AUDITADAS & CONSTATAÇÕES"
        eh_p.font.name = FONT_PRIMARY
        eh_p.font.size = Pt(9.5)
        eh_p.font.bold = True
        eh_p.font.color.rgb = COLOR_PRIMARY_NAVY
        eh_p.space_after = Pt(8)

        # Bullets de Evidência
        for ev in slide_data.evidence[:5]:
            p = etf.add_paragraph()
            p.text = f"•  {ev.strip()}"
            p.font.name = FONT_PRIMARY
            p.font.size = Pt(11.5)
            p.font.color.rgb = COLOR_TEXT_MAIN
            p.space_after = Pt(6)

        # Coluna Direita: Métricas / KPIs ou Alertas de Lacunas
        if has_right_col:
            right_left = Inches(8.55)
            right_width = Inches(3.98)

            # Cartão de Métricas
            if slide_data.metrics:
                m_height = Inches(2.0) if slide_data.missing_data_warnings else Inches(3.75)
                m_card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, right_left, Inches(2.05), right_width, m_height)
                m_card.fill.solid()
                m_card.fill.fore_color.rgb = COLOR_BG_CARD
                m_card.line.color.rgb = COLOR_CARD_BORDER

                mtf = m_card.text_frame
                mtf.word_wrap = True
                mtf.margin_left = Inches(0.2)
                mtf.margin_top = Inches(0.15)
                mtf.margin_right = Inches(0.2)

                mp_h = mtf.paragraphs[0]
                mp_h.text = "DADOS QUANTITATIVOS & KPIS"
                mp_h.font.name = FONT_PRIMARY
                mp_h.font.size = Pt(9.5)
                mp_h.font.bold = True
                mp_h.font.color.rgb = COLOR_PRIMARY_NAVY
                mp_h.space_after = Pt(4)

                for k, v in list(slide_data.metrics.items())[:4]:
                    mp = mtf.add_paragraph()
                    is_estim = "estimativa" in k.lower() or "cenário" in k.lower() or "premissa" in k.lower()
                    prefix = "[ESTIMATIVA] " if is_estim else ""
                    mp.text = f"{prefix}{k}: {v}"
                    mp.font.name = FONT_PRIMARY
                    mp.font.size = Pt(10.5)
                    mp.font.bold = not is_estim
                    mp.font.color.rgb = COLOR_TEXT_MAIN if not is_estim else COLOR_AMBER
                    mp.space_after = Pt(3)

            # Cartão de Alertas de Lacunas de Informação
            if slide_data.missing_data_warnings:
                w_top = Inches(4.20) if slide_data.metrics else Inches(2.05)
                w_height = Inches(1.60) if slide_data.metrics else Inches(3.75)
                w_card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, right_left, w_top, right_width, w_height)
                w_card.fill.solid()
                w_card.fill.fore_color.rgb = COLOR_ALERT_BG
                w_card.line.color.rgb = COLOR_ALERT_BORDER

                wtf = w_card.text_frame
                wtf.word_wrap = True
                wtf.margin_left = Inches(0.2)
                wtf.margin_top = Inches(0.15)
                wtf.margin_right = Inches(0.2)

                wp_h = wtf.paragraphs[0]
                wp_h.text = "⚠️ LACUNAS DE INFORMAÇÃO"
                wp_h.font.name = FONT_PRIMARY
                wp_h.font.size = Pt(9.5)
                wp_h.font.bold = True
                wp_h.font.color.rgb = COLOR_ALERT_RED
                wp_h.space_after = Pt(3)

                for w in slide_data.missing_data_warnings[:2]:
                    wp = wtf.add_paragraph()
                    wp.text = f"• {w.strip()}"
                    wp.font.name = FONT_PRIMARY
                    wp.font.size = Pt(9.5)
                    wp.font.color.rgb = COLOR_TEXT_MAIN
                    wp.space_after = Pt(2)

        # Conclusão Executiva (Takeaway)
        if slide_data.takeaway:
            self._draw_takeaway_banner(slide, slide_data.takeaway, top=Inches(5.92))

        # Rodapé Institucional
        self._draw_footer(slide, slide_data, deck, current_idx, total_slides)

    # --------------------------------------------------------------------------
    # 3. Slide de Foco Financeiro (FINANCIAL_FOCUS) com Tabela Nativa Editável
    # --------------------------------------------------------------------------

    def _draw_contingency_financial_slide(self, slide, slide_data: SlideData, deck: PresentationDeck, current_idx: int, total_slides: int):
        """
        Desenha slide financeiro de alto padrão: cartões de KPIs executivos no topo
        e tabela nativa editável do PowerPoint na parte inferior.
        """
        self._draw_header(slide, slide_data, deck)

        # 1. Topo: Cartões de KPIs Financeiros em Grade Horizontal
        metrics_list = list(slide_data.metrics.items()) if slide_data.metrics else [
            ("Investimento Estimado", "Sob Análise"),
            ("Retorno Esperado", "Premissa Base"),
            ("Payback", "Cronograma"),
            ("Grau de Incerteza", "Moderado"),
        ]
        card_count = min(len(metrics_list), 4)
        card_w = Inches(11.733 / card_count - 0.15)

        for i, (kpi_label, kpi_val) in enumerate(metrics_list[:card_count]):
            c_left = Inches(0.8 + i * (11.733 / card_count))
            kpi_card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, c_left, Inches(2.05), card_w, Inches(1.20))
            kpi_card.fill.solid()
            kpi_card.fill.fore_color.rgb = COLOR_BG_CARD
            kpi_card.line.color.rgb = COLOR_CARD_BORDER

            ktf = kpi_card.text_frame
            ktf.word_wrap = True
            ktf.margin_left = Inches(0.15)
            ktf.margin_top = Inches(0.12)

            kp_lbl = ktf.paragraphs[0]
            kp_lbl.text = kpi_label.upper()[:28]
            kp_lbl.font.name = FONT_PRIMARY
            kp_lbl.font.size = Pt(8.5)
            kp_lbl.font.bold = True
            kp_lbl.font.color.rgb = COLOR_TEXT_MUTED

            kp_val = ktf.add_paragraph()
            kp_val.text = str(kpi_val)[:22]
            kp_val.font.name = FONT_PRIMARY
            kp_val.font.size = Pt(16)
            kp_val.font.bold = True
            kp_val.font.color.rgb = COLOR_PRIMARY_NAVY
            kp_val.space_before = Pt(2)

        # 2. Parte Inferior: Tabela Nativa Editável do PowerPoint (slide.shapes.add_table)
        table_top = Inches(3.40)
        table_width = Inches(11.733)
        table_height = Inches(2.35)

        # Definir linhas da tabela a partir de financial_breakdown ou das evidências
        table_rows_data = []
        if slide_data.financial_breakdown and isinstance(slide_data.financial_breakdown, dict):
            for k, v in slide_data.financial_breakdown.items():
                if isinstance(v, dict):
                    table_rows_data.append((k, v.get("tipo", "Premissa"), str(v.get("valor", "-")), v.get("fonte", "Estimativa")))
                else:
                    table_rows_data.append((k, "Parâmetro", str(v), "Modelo Financeiro"))

        if not table_rows_data:
            # Gerar linhas a partir de evidências disponíveis
            for idx, ev in enumerate(slide_data.evidence[:4], start=1):
                table_rows_data.append((f"Rubrica {idx}", "Evidência / Premissa", ev[:45], "Auditoria RAG"))

        if not table_rows_data:
            table_rows_data = [
                ("Receitas / Benefícios", "Estimativa Operacional", "Conforme Modelo", "Projeção"),
                ("Custos / Despesas (OPEX)", "Premissa Setorial", "Base Histórica", "Auditado"),
                ("Investimento Inicial (CAPEX)", "Alocação Prevista", "Em Detalhamento", "Estimativa"),
            ]

        # Criar tabela com N linhas + cabeçalho
        total_table_rows = min(len(table_rows_data), 5) + 1
        cols_count = 4
        tbl_shape = slide.shapes.add_table(total_table_rows, cols_count, Inches(0.8), table_top, table_width, table_height)
        table = tbl_shape.table

        # Ajustar proporções das colunas
        table.columns[0].width = Inches(3.50)
        table.columns[1].width = Inches(2.20)
        table.columns[2].width = Inches(2.50)
        table.columns[3].width = Inches(3.533)

        # Cabeçalhos da tabela
        headers = ["RUBRICA / COMPONENTE", "NATUREZA", "VALOR / IMPACTO", "FONTE / RACIONAL"]
        for col_idx, h_text in enumerate(headers):
            cell = table.cell(0, col_idx)
            cell.fill.solid()
            cell.fill.fore_color.rgb = COLOR_TABLE_HEADER_BG
            cp = cell.text_frame.paragraphs[0]
            cp.text = h_text
            cp.font.name = FONT_PRIMARY
            cp.font.size = Pt(9.5)
            cp.font.bold = True
            cp.font.color.rgb = COLOR_WHITE
            cp.alignment = PP_ALIGN.LEFT

        # Preencher linhas de dados com efeito zebra
        for row_idx, r_data in enumerate(table_rows_data[:5], start=1):
            bg_color = COLOR_WHITE if row_idx % 2 != 0 else COLOR_TABLE_ROW_ALT
            for col_idx in range(4):
                cell = table.cell(row_idx, col_idx)
                cell.fill.solid()
                cell.fill.fore_color.rgb = bg_color
                cp = cell.text_frame.paragraphs[0]
                cp.text = str(r_data[col_idx])[:55]
                cp.font.name = FONT_PRIMARY
                cp.font.size = Pt(9.5)
                cp.font.color.rgb = COLOR_TEXT_MAIN
                if col_idx == 0:
                    cp.font.bold = True

        # Conclusão Executiva e Rodapé
        if slide_data.takeaway:
            self._draw_takeaway_banner(slide, slide_data.takeaway, top=Inches(5.92))
        self._draw_footer(slide, slide_data, deck, current_idx, total_slides)

    # --------------------------------------------------------------------------
    # 4. Slide de Roadmap & Plano de Trabalho (WORKPLAN_ROADMAP)
    # --------------------------------------------------------------------------

    def _draw_contingency_roadmap_slide(self, slide, slide_data: SlideData, deck: PresentationDeck, current_idx: int, total_slides: int):
        """Desenha slide de roadmap com tabela nativa editável de entregáveis e cronograma."""
        self._draw_header(slide, slide_data, deck)

        # Construir linhas do roadmap a partir das evidências
        roadmap_rows = []
        for idx, ev in enumerate(slide_data.evidence[:5], start=1):
            parts = ev.split(":", 1)
            if len(parts) == 2:
                frente = parts[0].strip()
                entregavel = parts[1].strip()
            else:
                frente = f"Frente {idx}"
                entregavel = ev.strip()
            roadmap_rows.append((frente[:35], entregavel[:75], "Equipe Katalisis", f"Semana {idx}"))

        if not roadmap_rows:
            roadmap_rows = [
                ("Frente 1: Diagnóstico", "Mapeamento dos processos críticos e dados", "Consultor Líder", "Semana 1"),
                ("Frente 2: Modelagem", "Construção do modelo de negócio e premissas", "Especialista", "Semana 2"),
                ("Frente 3: Validação", "Testes de sensibilidade e alinhamento com clientes", "Sócio / Equipe", "Semana 3"),
                ("Frente 4: Conclusões", "Relatório final executivo e recomendações", "Liderança", "Semana 4"),
            ]

        # Tabela Nativa do Roadmap
        total_rows = len(roadmap_rows) + 1
        tbl_shape = slide.shapes.add_table(total_rows, 4, Inches(0.8), Inches(2.05), Inches(11.733), Inches(3.70))
        table = tbl_shape.table

        table.columns[0].width = Inches(2.80)
        table.columns[1].width = Inches(5.133)
        table.columns[2].width = Inches(2.10)
        table.columns[3].width = Inches(1.70)

        headers = ["FRENTE / MARCO", "ENTREGÁVEIS & ATIVIDADES PRINCIPAIS", "RESPONSÁVEL", "PRAZO"]
        for col_idx, h_text in enumerate(headers):
            cell = table.cell(0, col_idx)
            cell.fill.solid()
            cell.fill.fore_color.rgb = COLOR_TABLE_HEADER_BG
            cp = cell.text_frame.paragraphs[0]
            cp.text = h_text
            cp.font.name = FONT_PRIMARY
            cp.font.size = Pt(9.5)
            cp.font.bold = True
            cp.font.color.rgb = COLOR_WHITE

        for row_idx, r_data in enumerate(roadmap_rows, start=1):
            bg_color = COLOR_WHITE if row_idx % 2 != 0 else COLOR_TABLE_ROW_ALT
            for col_idx in range(4):
                cell = table.cell(row_idx, col_idx)
                cell.fill.solid()
                cell.fill.fore_color.rgb = bg_color
                cp = cell.text_frame.paragraphs[0]
                cp.text = str(r_data[col_idx])
                cp.font.name = FONT_PRIMARY
                cp.font.size = Pt(9.5)
                cp.font.color.rgb = COLOR_TEXT_MAIN
                if col_idx == 0:
                    cp.font.bold = True

        if slide_data.takeaway:
            self._draw_takeaway_banner(slide, slide_data.takeaway, top=Inches(5.92))
        self._draw_footer(slide, slide_data, deck, current_idx, total_slides)

    # --------------------------------------------------------------------------
    # 5. Slide de Governança & Rituais (GOVERNANCE)
    # --------------------------------------------------------------------------

    def _draw_contingency_governance_slide(self, slide, slide_data: SlideData, deck: PresentationDeck, current_idx: int, total_slides: int):
        """Desenha slide de governança estruturado em 3 blocos estratégicos: Rituais, Papéis e Decisão."""
        self._draw_header(slide, slide_data, deck)

        pillars = [
            ("RITUAIS DE ALINHAMENTO", [
                "Daily Check-in (15 min): Alinhamento operacional diário da equipe.",
                "Comitê Semanal (1h): Apresentação de progresso, marcos e bloqueios.",
                "Comitê Executivo (Quinzenal): Direcionamento estratégico e deliberações.",
            ]),
            ("MATRIZ DE PAPÉIS (RACI)", [
                "Patrocinador Executivo: Aprovação final e desbloqueio institucional.",
                "Equipe Katalisis: Condução metodológica, análises e entregáveis.",
                "Pontos Focais do Cliente: Fornecimento de dados e validações técnicas.",
            ]),
            ("CANAIS & GESTÃO DE RISCOS", [
                "Repositório Central: Controle de versão durável de documentos.",
                "Gestão de Bloqueios: Escalonamento em até 24h para itens críticos.",
                "Registro de Decisões: Ata formal e rastreabilidade semanal.",
            ]),
        ]

        # Se houver evidências específicas no slide, integra ao primeiro bloco
        if slide_data.evidence:
            pillars[0] = ("RITUAIS & ACORDOS DO PROJETO", [f"• {e}" for e in slide_data.evidence[:3]])

        card_w = Inches(3.73)
        for i, (title, items) in enumerate(pillars):
            c_left = Inches(0.8 + i * 4.0)
            card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, c_left, Inches(2.05), card_w, Inches(3.75))
            card.fill.solid()
            card.fill.fore_color.rgb = COLOR_BG_CARD
            card.line.color.rgb = COLOR_CARD_BORDER

            ctf = card.text_frame
            ctf.word_wrap = True
            ctf.margin_left = Inches(0.2)
            ctf.margin_top = Inches(0.18)
            ctf.margin_right = Inches(0.2)

            ch_p = ctf.paragraphs[0]
            ch_p.text = title
            ch_p.font.name = FONT_PRIMARY
            ch_p.font.size = Pt(10)
            ch_p.font.bold = True
            ch_p.font.color.rgb = COLOR_PRIMARY_NAVY
            ch_p.space_after = Pt(8)

            for item in items:
                p = ctf.add_paragraph()
                p.text = f"•  {item.replace('• ', '')}"
                p.font.name = FONT_PRIMARY
                p.font.size = Pt(10)
                p.font.color.rgb = COLOR_TEXT_MAIN
                p.space_after = Pt(8)

        if slide_data.takeaway:
            self._draw_takeaway_banner(slide, slide_data.takeaway, top=Inches(5.92))
        self._draw_footer(slide, slide_data, deck, current_idx, total_slides)

    # --------------------------------------------------------------------------
    # 6. Slide de Matriz de Diagnóstico / Árvore de Problemas (DIAGNOSTIC_MATRIX)
    # --------------------------------------------------------------------------

    def _draw_contingency_diagnostic_slide(self, slide, slide_data: SlideData, deck: PresentationDeck, current_idx: int, total_slides: int):
        """Desenha slide de diagnóstico em 3 colunas comparativas: Problema, Evidência e Ação Recomendada."""
        self._draw_header(slide, slide_data, deck)

        # 3 colunas no formato: Sintoma / Desafio, Evidências Auditadas, Hipótese / Recomendação
        evidences = slide_data.evidence or []
        col1_items = evidences[:2] if evidences else ["Gargalo operacional identificado nos processos atuais."]
        col2_items = evidences[2:4] if len(evidences) >= 4 else ["Dados históricos e entrevistas comprovam impacto."]
        col3_items = [slide_data.takeaway] if slide_data.takeaway else ["Implementação de plano de ação estruturado."]

        cols_data = [
            ("1. DESAFIO / SINTOMA", col1_items, COLOR_PRIMARY_NAVY),
            ("2. FATOS & EVIDÊNCIAS", col2_items, COLOR_PRIMARY_NAVY),
            ("3. HIPÓTESE & DIRECIONAMENTO", col3_items, COLOR_ACCENT_MINT),
        ]

        card_w = Inches(3.73)
        for i, (title, items, border_color) in enumerate(cols_data):
            c_left = Inches(0.8 + i * 4.0)
            card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, c_left, Inches(2.05), card_w, Inches(3.75))
            card.fill.solid()
            card.fill.fore_color.rgb = COLOR_BG_CARD
            card.line.color.rgb = COLOR_CARD_BORDER

            ctf = card.text_frame
            ctf.word_wrap = True
            ctf.margin_left = Inches(0.2)
            ctf.margin_top = Inches(0.18)
            ctf.margin_right = Inches(0.2)

            ch_p = ctf.paragraphs[0]
            ch_p.text = title
            ch_p.font.name = FONT_PRIMARY
            ch_p.font.size = Pt(10)
            ch_p.font.bold = True
            ch_p.font.color.rgb = COLOR_PRIMARY_NAVY
            ch_p.space_after = Pt(8)

            for item in items:
                p = ctf.add_paragraph()
                p.text = f"•  {item.replace('• ', '')}"
                p.font.name = FONT_PRIMARY
                p.font.size = Pt(10.5)
                p.font.color.rgb = COLOR_TEXT_MAIN
                p.space_after = Pt(8)

        if slide_data.takeaway:
            self._draw_takeaway_banner(slide, slide_data.takeaway, top=Inches(5.92))
        self._draw_footer(slide, slide_data, deck, current_idx, total_slides)
