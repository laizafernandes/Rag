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

# Paleta Institucional Katalisis
COLOR_PRIMARY_NAVY = RGBColor(15, 42, 74)       # #0F2A4A - Azul Marinho Institucional
COLOR_ACCENT_MINT = RGBColor(0, 196, 140)       # #00C48C - Verde Menta Katalisis
COLOR_TEXT_MAIN = RGBColor(33, 37, 41)          # #212529 - Cinza Carvão para texto
COLOR_TEXT_MUTED = RGBColor(108, 117, 125)      # #6C757D - Cinza Médio para notas
COLOR_BG_CARD = RGBColor(248, 249, 250)         # #F8F9FA - Fundo de cartões
COLOR_ALERT_RED = RGBColor(192, 41, 43)         # #C0292B - Alertas de lacunas
COLOR_WHITE = RGBColor(255, 255, 255)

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
    de alta fidelidade visual com separação rigorosa entre conteúdo e renderização.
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
        Garante limpeza de arquivos corrompidos em caso de falha.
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
        # Testar abertura do arquivo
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
            # Se o template tiver slides pré-definidos, aproveita ou duplica
            if slide_idx < len(prs.slides):
                slide = prs.slides[slide_idx]
            else:
                # Usa o layout padrão de conteúdo do template (índice 1 ou 0)
                layout_idx = 1 if len(prs.slide_layouts) > 1 else 0
                slide = prs.slides.add_slide(prs.slide_layouts[layout_idx])

            # Injetar título e textos nos placeholders existentes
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
                shape.text_frame.text = slide_data.action_title[:160]  # Limite de segurança de caracteres
                title_injected = True
                continue

            # Identificar caixa principal de conteúdo
            if not content_injected and len(slide_data.evidence) > 0:
                tf = shape.text_frame
                tf.clear()
                for ev in slide_data.evidence[:6]:  # Limite MECE de itens por slide
                    p = tf.add_paragraph()
                    p.text = f"• {ev[:220]}"
                    p.level = 0
                content_injected = True

        # Se o slide do template não tiver shapes de texto suficientes, adiciona caixa de apoio
        if not title_injected:
            tx_box = slide.shapes.add_textbox(Inches(0.8), Inches(0.6), Inches(11.5), Inches(1.0))
            tf = tx_box.text_frame
            tf.text = slide_data.action_title[:160]

    def _render_contingency_presentation(self, deck: PresentationDeck) -> Presentation:
        """
        Cria apresentação 16:9 widescreen limpa, elegante e editável com a identidade visual Katalisis,
        quando o arquivo de template oficial ainda não tiver sido carregado.
        """
        prs = Presentation()
        # Formato 16:9 Widescreen (13.33 x 7.5 polegadas)
        prs.slide_width = Inches(13.333)
        prs.slide_height = Inches(7.5)

        blank_layout = prs.slide_layouts[6]  # Layout em branco para controle posicional preciso

        for idx, slide_data in enumerate(deck.slides):
            slide = prs.slides.add_slide(blank_layout)
            if idx == 0 and slide_data.slide_type == "TITLE":
                self._draw_contingency_cover_slide(slide, slide_data, deck)
            else:
                self._draw_contingency_content_slide(slide, slide_data, deck)

        return prs

    def _draw_contingency_cover_slide(self, slide, slide_data: SlideData, deck: PresentationDeck):
        """Desenha a capa executiva Katalisis."""
        # Barra lateral decorativa azul marinho
        bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(0.4), Inches(7.5))
        bar.fill.solid()
        bar.fill.fore_color.rgb = COLOR_ACCENT_MINT
        bar.line.fill.background()

        # Logo text Katalisis
        brand_box = slide.shapes.add_textbox(Inches(1.2), Inches(1.0), Inches(8.0), Inches(0.6))
        b_p = brand_box.text_frame.paragraphs[0]
        b_p.text = "KATALISIS // CONSULTORIA ESTRATÉGICA"
        b_p.font.name = FONT_PRIMARY
        b_p.font.size = Pt(13)
        b_p.font.bold = True
        b_p.font.color.rgb = COLOR_PRIMARY_NAVY

        # Título Principal (Action Title do Deck)
        title_box = slide.shapes.add_textbox(Inches(1.2), Inches(2.2), Inches(11.0), Inches(2.0))
        title_tf = title_box.text_frame
        title_tf.word_wrap = True
        t_p = title_tf.paragraphs[0]
        t_p.text = slide_data.action_title
        t_p.font.name = FONT_PRIMARY
        t_p.font.size = Pt(28)
        t_p.font.bold = True
        t_p.font.color.rgb = COLOR_PRIMARY_NAVY

        # Subtítulo com metadados do projeto
        if slide_data.key_message:
            sub_p = title_tf.add_paragraph()
            sub_p.text = slide_data.key_message
            sub_p.font.name = FONT_PRIMARY
            sub_p.font.size = Pt(16)
            sub_p.font.color.rgb = COLOR_TEXT_MUTED

        # Rodapé da Capa
        footer_box = slide.shapes.add_textbox(Inches(1.2), Inches(5.8), Inches(10.5), Inches(1.0))
        f_p = footer_box.text_frame.paragraphs[0]
        f_p.text = f"Projeto: {deck.project_title}  |  Modelo: {deck.presentation_type.value.replace('_', ' ').title()}"
        f_p.font.name = FONT_PRIMARY
        f_p.font.size = Pt(12)
        f_p.font.color.rgb = COLOR_TEXT_MUTED

        # Aviso de template de contingência
        warn_p = footer_box.text_frame.add_paragraph()
        warn_p.text = "ℹ️ Documento gerado em modo de contingência estrutural. A fidelidade visual oficial requer upload do template PPTX."
        warn_p.font.name = FONT_PRIMARY
        warn_p.font.size = Pt(10)
        warn_p.font.italic = True
        warn_p.font.color.rgb = COLOR_TEXT_MUTED

    def _draw_contingency_content_slide(self, slide, slide_data: SlideData, deck: PresentationDeck):
        """Desenha um slide de conteúdo executivo com Action Title, Evidências, Métricas e Fontes."""
        # Cabeçalho: Header com Action Title (conclusão principal)
        header_box = slide.shapes.add_textbox(Inches(0.8), Inches(0.5), Inches(11.7), Inches(1.2))
        htf = header_box.text_frame
        htf.word_wrap = True

        # Tag de seção/tipo do slide
        tag_p = htf.paragraphs[0]
        tag_p.text = f"{deck.project_title.upper()}  //  SLIDE {slide_data.slide_number} — {slide_data.slide_type.replace('_', ' ')}"
        tag_p.font.name = FONT_PRIMARY
        tag_p.font.size = Pt(10)
        tag_p.font.bold = True
        tag_p.font.color.rgb = COLOR_ACCENT_MINT

        # Action Title
        act_p = htf.add_paragraph()
        act_p.text = slide_data.action_title
        act_p.font.name = FONT_PRIMARY
        act_p.font.size = Pt(20)
        act_p.font.bold = True
        act_p.font.color.rgb = COLOR_PRIMARY_NAVY

        # Key Message de apoio
        if slide_data.key_message:
            km_p = htf.add_paragraph()
            km_p.text = slide_data.key_message
            km_p.font.name = FONT_PRIMARY
            km_p.font.size = Pt(13)
            km_p.font.color.rgb = COLOR_TEXT_MUTED

        # Linha divisória horizontal sutil
        line = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.8), Inches(1.8), Inches(11.7), Inches(0.02))
        line.fill.solid()
        line.fill.fore_color.rgb = RGBColor(220, 224, 230)
        line.line.fill.background()

        # Corpo do Slide: Cartão de Evidências (Lado Esquerdo / Central)
        evidence_width = Inches(8.0) if slide_data.metrics or slide_data.missing_data_warnings else Inches(11.7)
        ev_box = slide.shapes.add_textbox(Inches(0.8), Inches(2.0), evidence_width, Inches(3.8))
        ev_tf = ev_box.text_frame
        ev_tf.word_wrap = True

        for idx, ev in enumerate(slide_data.evidence):
            p = ev_tf.paragraphs[0] if idx == 0 else ev_tf.add_paragraph()
            p.text = f"•  {ev}"
            p.font.name = FONT_PRIMARY
            p.font.size = Pt(13)
            p.font.color.rgb = COLOR_TEXT_MAIN
            p.space_after = Pt(10)

        # Coluna Lateral Direita: Métricas / KPIs ou Alertas de Lacunas
        if slide_data.metrics or slide_data.missing_data_warnings:
            right_col_left = Inches(9.1)
            right_col_top = Inches(2.0)

            # Cartão de Métricas
            if slide_data.metrics:
                m_card = slide.shapes.add_shape(
                    MSO_SHAPE.ROUNDED_RECTANGLE, right_col_left, right_col_top, Inches(3.4), Inches(2.0)
                )
                m_card.fill.solid()
                m_card.fill.fore_color.rgb = COLOR_BG_CARD
                m_card.line.color.rgb = RGBColor(210, 215, 222)

                mtf = m_card.text_frame
                mtf.word_wrap = True
                mp_header = mtf.paragraphs[0]
                if slide_data.layout_hint == "FINANCIAL_FOCUS" or slide_data.financial_breakdown:
                    mp_header.text = "INDICADORES & MODELO FINANCEIRO"
                else:
                    mp_header.text = "DADOS QUANTITATIVOS & KPIS"
                mp_header.font.name = FONT_PRIMARY
                mp_header.font.size = Pt(10)
                mp_header.font.bold = True
                mp_header.font.color.rgb = COLOR_PRIMARY_NAVY

                for k, v in list(slide_data.metrics.items())[:4]:
                    mp = mtf.add_paragraph()
                    # Identificar se é estimativa
                    is_estim = "estimativa" in k.lower() or "cenário" in k.lower()
                    prefix = "[ESTIMATIVA] " if is_estim else ""
                    mp.text = f"{prefix}{k}: {v}"
                    mp.font.name = FONT_PRIMARY
                    mp.font.size = Pt(11)
                    mp.font.bold = not is_estim
                    mp.font.color.rgb = COLOR_TEXT_MAIN if not is_estim else COLOR_TEXT_MUTED

            # Cartão de Alerta de Informações Faltantes (Lacunas)
            if slide_data.missing_data_warnings:
                warn_top = right_col_top + (Inches(2.2) if slide_data.metrics else Inches(0))
                w_card = slide.shapes.add_shape(
                    MSO_SHAPE.ROUNDED_RECTANGLE, right_col_left, warn_top, Inches(3.4), Inches(1.6)
                )
                w_card.fill.solid()
                w_card.fill.fore_color.rgb = RGBColor(254, 243, 242)
                w_card.line.color.rgb = RGBColor(254, 205, 202)

                wtf = w_card.text_frame
                wtf.word_wrap = True
                wp_h = wtf.paragraphs[0]
                wp_h.text = "⚠️ LACUNAS DE INFORMAÇÃO"
                wp_h.font.name = FONT_PRIMARY
                wp_h.font.size = Pt(10)
                wp_h.font.bold = True
                wp_h.font.color.rgb = COLOR_ALERT_RED

                for w in slide_data.missing_data_warnings[:2]:
                    wp = wtf.add_paragraph()
                    wp.text = f"• {w}"
                    wp.font.name = FONT_PRIMARY
                    wp.font.size = Pt(10)
                    wp.font.color.rgb = COLOR_TEXT_MAIN

        # Rodapé: Takeaway Executivo e Fontes Auditadas
        bottom_y = Inches(6.0)
        footer_box = slide.shapes.add_textbox(Inches(0.8), bottom_y, Inches(11.7), Inches(1.1))
        ftf = footer_box.text_frame
        ftf.word_wrap = True

        if slide_data.takeaway:
            take_p = ftf.paragraphs[0]
            take_p.text = f"Conclusão Executiva: {slide_data.takeaway}"
            take_p.font.name = FONT_PRIMARY
            take_p.font.size = Pt(12)
            take_p.font.bold = True
            take_p.font.color.rgb = COLOR_PRIMARY_NAVY

        # Fontes citadas
        if slide_data.source_references:
            src_p = ftf.add_paragraph()
            src_list = [
                f"{s.documento}" + (f" ({s.local})" if s.local else "")
                for s in slide_data.source_references[:3]
            ]
            src_p.text = f"Fontes Auditadas: {' | '.join(src_list)}"
            src_p.font.name = FONT_PRIMARY
            src_p.font.size = Pt(9)
            src_p.font.color.rgb = COLOR_TEXT_MUTED
