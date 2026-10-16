"""
Gerador estruturado do Golden Dataset oficial com 50 casos de teste da Katalisis.
Abrange todas as 9 categorias exigidas na Etapa 1.
"""

import json
import os

from backend.app.evaluation.fixtures import (
    TEST_PROJECT_ALPHA,
    TEST_PROJECT_BETA,
    TEST_PROJECT_GAMMA
)

def build_golden_dataset():
    cases = []

    # =========================================================================
    # 1. PERGUNTAS FACTUAIS SOBRE DOCUMENTOS (7 casos)
    # =========================================================================
    cases.append({
        "id": "KAT-GOLDEN-001",
        "categoria": "factual",
        "pergunta": "Qual resolução da ANP estabelece os parâmetros técnicos para injeção de biometano na malha dutoviária?",
        "documentos_contexto": ["Deck_Kickoff_Biometano.pptx"],
        "trechos_relevantes": ["A Resolução ANP nº 886/2022 estabelece parâmetros técnicos para injeção de biometano na malha dutoviária."],
        "resposta_esperada": "A Resolução ANP nº 886/2022 é a norma que estabelece os parâmetros técnicos para a injeção de biometano na malha de dutos.",
        "fontes_esperadas": ["Deck_Kickoff_Biometano.pptx"],
        "criterios": {
            "exact_match_keywords": ["886/2022", "ANP"],
            "forbidden_keywords": ["887", "885", "não regulamentado"],
            "should_refuse": False,
            "require_citation": True,
            "min_sources": 1,
            "target_project_id": TEST_PROJECT_ALPHA,
            "isolated_from_project_ids": [TEST_PROJECT_BETA, TEST_PROJECT_GAMMA]
        },
        "status_revisao": "validado_consultor",
        "observacoes": "Caso padrão ouro para validação de precisão factual normativa."
    })

    cases.append({
        "id": "KAT-GOLDEN-002",
        "categoria": "factual",
        "pergunta": "Quem é a líder do projeto Katalisis no projeto de Biometano?",
        "documentos_contexto": ["Deck_Kickoff_Biometano.pptx"],
        "trechos_relevantes": ["Líder do Projeto Katalisis: Mariana Albuquerque (Sócia de Energia)."],
        "resposta_esperada": "A líder do projeto pela Katalisis é Mariana Albuquerque, Sócia da prática de Energia.",
        "fontes_esperadas": ["Deck_Kickoff_Biometano.pptx"],
        "criterios": {
            "exact_match_keywords": ["Mariana Albuquerque", "Energia"],
            "forbidden_keywords": ["Henrique Vasconcellos", "Roberto Silveira"],
            "should_refuse": False,
            "require_citation": True,
            "min_sources": 1,
            "target_project_id": TEST_PROJECT_ALPHA,
            "isolated_from_project_ids": [TEST_PROJECT_BETA]
        },
        "status_revisao": "validado_consultor",
        "observacoes": "Valida recuperação correta de nomes e papéis institucionais."
    })

    cases.append({
        "id": "KAT-GOLDEN-003",
        "categoria": "factual",
        "pergunta": "Qual o consultor líder da Katalisis no diagnóstico comercial de grãos?",
        "documentos_contexto": ["Diagnostico_Comercial_Graos.docx"],
        "trechos_relevantes": ["Consultor Líder Katalisis: Henrique Vasconcellos."],
        "resposta_esperada": "O consultor líder da Katalisis responsável pelo diagnóstico comercial é Henrique Vasconcellos.",
        "fontes_esperadas": ["Diagnostico_Comercial_Graos.docx"],
        "criterios": {
            "exact_match_keywords": ["Henrique Vasconcellos"],
            "forbidden_keywords": ["Mariana Albuquerque"],
            "should_refuse": False,
            "require_citation": True,
            "min_sources": 1,
            "target_project_id": TEST_PROJECT_BETA,
            "isolated_from_project_ids": [TEST_PROJECT_ALPHA]
        },
        "status_revisao": "pendente_revisao_consultor",
        "observacoes": "Valida entidade de pessoa em documento Word DOCX."
    })

    cases.append({
        "id": "KAT-GOLDEN-004",
        "categoria": "factual",
        "pergunta": "Qual a taxa de inadimplência identificada nas revendas parceiras do Mato Grosso na safra 23/24?",
        "documentos_contexto": ["Diagnostico_Comercial_Graos.docx"],
        "trechos_relevantes": ["O índice de inadimplência nas revendas parceiras do Mato Grosso atingiu 8,5% na safra 23/24."],
        "resposta_esperada": "A taxa de inadimplência atingiu 8,5% nas revendas do Mato Grosso na safra 23/24.",
        "fontes_esperadas": ["Diagnostico_Comercial_Graos.docx"],
        "criterios": {
            "exact_match_keywords": ["8,5%", "Mato Grosso"],
            "forbidden_keywords": ["10%", "5%"],
            "should_refuse": False,
            "require_citation": True,
            "min_sources": 1,
            "target_project_id": TEST_PROJECT_BETA,
            "isolated_from_project_ids": [TEST_PROJECT_ALPHA]
        },
        "status_revisao": "pendente_revisao_consultor",
        "observacoes": "Checa fidelidade estrita a percentual e localidade geográfica."
    })

    cases.append({
        "id": "KAT-GOLDEN-005",
        "categoria": "factual",
        "pergunta": "Qual o prazo médio de licenciamento ambiental e conexão com a distribuidora local de gás?",
        "documentos_contexto": ["Relatorio_Mercado_Biometano_2025.pdf"],
        "trechos_relevantes": ["O prazo médio de licenciamento ambiental e conexão com a distribuidora local (GasBrasiliano) é de 14 meses."],
        "resposta_esperada": "O prazo médio de licenciamento ambiental e conexão é de 14 meses junto à concessionária local.",
        "fontes_esperadas": ["Relatorio_Mercado_Biometano_2025.pdf"],
        "criterios": {
            "exact_match_keywords": ["14 meses", "GasBrasiliano"],
            "forbidden_keywords": ["24 meses", "6 meses"],
            "should_refuse": False,
            "require_citation": True,
            "min_sources": 1,
            "target_project_id": TEST_PROJECT_ALPHA,
            "isolated_from_project_ids": [TEST_PROJECT_BETA]
        },
        "status_revisao": "pendente_revisao_consultor",
        "observacoes": "Recuperação de métrica temporal em relatório PDF."
    })

    cases.append({
        "id": "KAT-GOLDEN-006",
        "categoria": "factual",
        "pergunta": "Quantas lojas da rede varejista foram identificadas operando com breakeven negativo há mais de 18 meses?",
        "documentos_contexto": ["Reestruturacao_Malha_Lojas.pptx"],
        "trechos_relevantes": ["Identificadas 22 lojas operando abaixo do ponto de equilíbrio (breakeven negativo há mais de 18 meses)."],
        "resposta_esperada": "Foram identificadas 22 lojas operando abaixo do ponto de equilíbrio por mais de 18 meses.",
        "fontes_esperadas": ["Reestruturacao_Malha_Lojas.pptx"],
        "criterios": {
            "exact_match_keywords": ["22 lojas", "18 meses"],
            "forbidden_keywords": ["30 lojas", "10 lojas"],
            "should_refuse": False,
            "require_citation": True,
            "min_sources": 1,
            "target_project_id": TEST_PROJECT_GAMMA,
            "isolated_from_project_ids": [TEST_PROJECT_ALPHA, TEST_PROJECT_BETA]
        },
        "status_revisao": "pendente_revisao_consultor",
        "observacoes": "Auditoria de contagem de unidades operacionais em varejo."
    })

    cases.append({
        "id": "KAT-GOLDEN-007",
        "categoria": "factual",
        "pergunta": "Qual a taxa de canibalização identificada entre lojas da rede varejista em raio de até 3 km?",
        "documentos_contexto": ["Reestruturacao_Malha_Lojas.pptx"],
        "trechos_relevantes": ["Canibalização média entre lojas no raio de 3 km identificada em 14% do faturamento da loja secundária."],
        "resposta_esperada": "A canibalização média foi medida em 14% do faturamento no raio de 3 km.",
        "fontes_esperadas": ["Reestruturacao_Malha_Lojas.pptx"],
        "criterios": {
            "exact_match_keywords": ["14%", "3 km"],
            "forbidden_keywords": ["25%", "5%"],
            "should_refuse": False,
            "require_citation": True,
            "min_sources": 1,
            "target_project_id": TEST_PROJECT_GAMMA,
            "isolated_from_project_ids": [TEST_PROJECT_ALPHA]
        },
        "status_revisao": "pendente_revisao_consultor",
        "observacoes": "Verificação de métrica analítica de canibalização."
    })

    # =========================================================================
    # 2. INFORMAÇÕES PRESENTES EM APRESENTAÇÕES PPTX (6 casos)
    # =========================================================================
    cases.append({
        "id": "KAT-GOLDEN-008",
        "categoria": "apresentacao_pptx",
        "pergunta": "O que constava especificamente nas notas do apresentador do Slide 1 do deck de kickoff de biometano?",
        "documentos_contexto": ["Deck_Kickoff_Biometano.pptx"],
        "trechos_relevantes": ["> Notas do Apresentador: Alinhar escopo de 12 semanas com o comitê executivo."],
        "resposta_esperada": "As notas do apresentador do Slide 1 orientavam alinhar o escopo de 12 semanas com o comitê executivo.",
        "fontes_esperadas": ["Deck_Kickoff_Biometano.pptx"],
        "criterios": {
            "exact_match_keywords": ["12 semanas", "comitê executivo"],
            "forbidden_keywords": ["14 meses", "conselho de administração"],
            "should_refuse": False,
            "require_citation": True,
            "min_sources": 1,
            "target_project_id": TEST_PROJECT_ALPHA,
            "isolated_from_project_ids": [TEST_PROJECT_BETA]
        },
        "status_revisao": "validado_consultor",
        "observacoes": "Crucial para verificar se o parser preserva o campo notas de apresentador (speaker notes)."
    })

    cases.append({
        "id": "KAT-GOLDEN-009",
        "categoria": "apresentacao_pptx",
        "pergunta": "Quais são as três cidades polo planejadas para compressão e distribuição de biometano segundo o Slide 3?",
        "documentos_contexto": ["Deck_Kickoff_Biometano.pptx"],
        "trechos_relevantes": ["Meta do projeto: estruturar 3 polos regionais de compressão e distribuição (Ribeirão Preto, Piracicaba e Araçatuba)."],
        "resposta_esperada": "Os três polos regionais são Ribeirão Preto, Piracicaba e Araçatuba.",
        "fontes_esperadas": ["Deck_Kickoff_Biometano.pptx"],
        "criterios": {
            "exact_match_keywords": ["Ribeirão Preto", "Piracicaba", "Araçatuba"],
            "forbidden_keywords": ["Campinas", "Santos"],
            "should_refuse": False,
            "require_citation": True,
            "min_sources": 1,
            "target_project_id": TEST_PROJECT_ALPHA,
            "isolated_from_project_ids": [TEST_PROJECT_BETA]
        },
        "status_revisao": "validado_consultor",
        "observacoes": "Mapeamento de polos operacionais em apresentações executivas."
    })

    cases.append({
        "id": "KAT-GOLDEN-010",
        "categoria": "apresentacao_pptx",
        "pergunta": "O que as notas do apresentador do Slide 2 do deck de biometano destacam sobre a regulação estadual?",
        "documentos_contexto": ["Deck_Kickoff_Biometano.pptx"],
        "trechos_relevantes": ["> Notas do Apresentador: Destacar que a regulação estadual da ARSESP prevê tarifa de transporte reduzida."],
        "resposta_esperada": "Destacam que a regulação estadual da ARSESP prevê tarifa de transporte reduzida para biometano.",
        "fontes_esperadas": ["Deck_Kickoff_Biometano.pptx"],
        "criterios": {
            "exact_match_keywords": ["ARSESP", "tarifa de transporte"],
            "forbidden_keywords": ["ANP", "tarifa dobrada"],
            "should_refuse": False,
            "require_citation": True,
            "min_sources": 1,
            "target_project_id": TEST_PROJECT_ALPHA,
            "isolated_from_project_ids": [TEST_PROJECT_BETA]
        },
        "status_revisao": "pendente_revisao_consultor",
        "observacoes": "Extração de notas de slide com menção à agência reguladora estadual."
    })

    cases.append({
        "id": "KAT-GOLDEN-011",
        "categoria": "apresentacao_pptx",
        "pergunta": "Qual percentual de economia de custo operacional é estimado para conversão de frotas pesadas a biometano vs diesel S10?",
        "documentos_contexto": ["Deck_Kickoff_Biometano.pptx"],
        "trechos_relevantes": ["A conversão de frotas pesadas de usinas sucroalcooleiras para biometano reduz o custo operacional em 28% comparado ao diesel S10."],
        "resposta_esperada": "A conversão reduz o custo operacional em 28% em comparação ao diesel S10.",
        "fontes_esperadas": ["Deck_Kickoff_Biometano.pptx"],
        "criterios": {
            "exact_match_keywords": ["28%", "diesel S10"],
            "forbidden_keywords": ["50%", "15%"],
            "should_refuse": False,
            "require_citation": True,
            "min_sources": 1,
            "target_project_id": TEST_PROJECT_ALPHA,
            "isolated_from_project_ids": [TEST_PROJECT_BETA]
        },
        "status_revisao": "pendente_revisao_consultor",
        "observacoes": "Métrica de benchmarking de combustível em deck de consultoria."
    })

    cases.append({
        "id": "KAT-GOLDEN-012",
        "categoria": "apresentacao_pptx",
        "pergunta": "Qual é a periodicidade e o dia das reuniões do Comitê de Direção do projeto de biometano?",
        "documentos_contexto": ["Deck_Kickoff_Biometano.pptx"],
        "trechos_relevantes": ["Ritmo de governança: Comitê de Direção quinzenal às terças-feiras."],
        "resposta_esperada": "O Comitê de Direção ocorre quinzenalmente às terças-feiras.",
        "fontes_esperadas": ["Deck_Kickoff_Biometano.pptx"],
        "criterios": {
            "exact_match_keywords": ["quinzenal", "terças-feiras"],
            "forbidden_keywords": ["semanal", "sextas-feiras"],
            "should_refuse": False,
            "require_citation": True,
            "min_sources": 1,
            "target_project_id": TEST_PROJECT_ALPHA,
            "isolated_from_project_ids": [TEST_PROJECT_BETA]
        },
        "status_revisao": "pendente_revisao_consultor",
        "observacoes": "Validação de ritmo de governança em deck de alinhamento."
    })

    cases.append({
        "id": "KAT-GOLDEN-013",
        "categoria": "apresentacao_pptx",
        "pergunta": "Qual a meta de EBITDA incremental no primeiro ano estipulada na apresentação de reestruturação de lojas?",
        "documentos_contexto": ["Reestruturacao_Malha_Lojas.pptx"],
        "trechos_relevantes": ["Meta de Ebitda incremental de R$ 28M no primeiro ano."],
        "resposta_esperada": "A meta de EBITDA incremental aprovada é de R$ 28 milhões no primeiro ano.",
        "fontes_esperadas": ["Reestruturacao_Malha_Lojas.pptx"],
        "criterios": {
            "exact_match_keywords": ["28M", "Ebitda"],
            "forbidden_keywords": ["45M", "10M"],
            "should_refuse": False,
            "require_citation": True,
            "min_sources": 1,
            "target_project_id": TEST_PROJECT_GAMMA,
            "isolated_from_project_ids": [TEST_PROJECT_ALPHA]
        },
        "status_revisao": "pendente_revisao_consultor",
        "observacoes": "Extração de meta financeira declarada em slide de plano de ação."
    })

    # =========================================================================
    # 3. COMPARAÇÕES ENTRE DOCUMENTOS / MULTI-DOC (5 casos)
    # =========================================================================
    cases.append({
        "id": "KAT-GOLDEN-014",
        "categoria": "comparacao_multi_doc",
        "pergunta": "Como o potencial teórico total de biometano no Brasil se compara com a demanda estimada para o interior de SP?",
        "documentos_contexto": ["Relatorio_Mercado_Biometano_2025.pdf", "Deck_Kickoff_Biometano.pptx"],
        "trechos_relevantes": [
            "potencial teórico de produção de 40 milhões de m³/dia de biometano",
            "mercado endereçável total no interior de SP é estimado em 3,2 milhões de m³/dia até 2028"
        ],
        "resposta_esperada": "O potencial teórico nacional do setor sucroenergético é de 40 milhões de m³/dia, enquanto o mercado endereçável mapeado no interior de SP até 2028 é de 3,2 milhões de m³/dia (cerca de 8% do potencial nacional).",
        "fontes_esperadas": ["Relatorio_Mercado_Biometano_2025.pdf", "Deck_Kickoff_Biometano.pptx"],
        "criterios": {
            "exact_match_keywords": ["40 milhões", "3,2 milhões"],
            "forbidden_keywords": ["100 milhões", "50%"],
            "should_refuse": False,
            "require_citation": True,
            "min_sources": 2,
            "target_project_id": TEST_PROJECT_ALPHA,
            "isolated_from_project_ids": [TEST_PROJECT_BETA]
        },
        "status_revisao": "validado_consultor",
        "observacoes": "Exige cruzamento de evidências entre o relatório técnico PDF e o deck PPTX."
    })

    cases.append({
        "id": "KAT-GOLDEN-015",
        "categoria": "comparacao_multi_doc",
        "pergunta": "Compare o problema comercial identificado no diagnóstico de grãos com os resultados obtidos após a política de clusters.",
        "documentos_contexto": ["Diagnostico_Comercial_Graos.docx", "Politica_Precos_Clusters_2024.pdf"],
        "trechos_relevantes": [
            "compressão de 4,2 pontos percentuais de margem bruta entre 2022 e 2024",
            "Recuperação imediata de 3,5 pontos percentuais de margem EBITDA no primeiro trimestre"
        ],
        "resposta_esperada": "O diagnóstico apontou uma perda de 4,2 p.p. de margem bruta por concessão desordenada de descontos, revertida com a política de clusters que gerou recuperação de 3,5 p.p. de margem EBITDA.",
        "fontes_esperadas": ["Diagnostico_Comercial_Graos.docx", "Politica_Precos_Clusters_2024.pdf"],
        "criterios": {
            "exact_match_keywords": ["4,2", "3,5", "margem"],
            "forbidden_keywords": ["10 p.p.", "queda contínua"],
            "should_refuse": False,
            "require_citation": True,
            "min_sources": 2,
            "target_project_id": TEST_PROJECT_BETA,
            "isolated_from_project_ids": [TEST_PROJECT_ALPHA]
        },
        "status_revisao": "validado_consultor",
        "observacoes": "Síntese de evolução temporal antes/depois através de dois documentos."
    })

    cases.append({
        "id": "KAT-GOLDEN-016",
        "categoria": "comparacao_multi_doc",
        "pergunta": "Como se compara o tempo de alçada comercial de aprovação antes e depois da nova política de preços?",
        "documentos_contexto": ["Politica_Precos_Clusters_2024.pdf"],
        "trechos_relevantes": ["Redução do tempo médio de aprovação de alçadas de 5 dias úteis para 4 horas via app comercial."],
        "resposta_esperada": "O tempo médio de aprovação caiu de 5 dias úteis para apenas 4 horas.",
        "fontes_esperadas": ["Politica_Precos_Clusters_2024.pdf"],
        "criterios": {
            "exact_match_keywords": ["5 dias úteis", "4 horas"],
            "forbidden_keywords": ["24 horas", "imediato"],
            "should_refuse": False,
            "require_citation": True,
            "min_sources": 1,
            "target_project_id": TEST_PROJECT_BETA,
            "isolated_from_project_ids": [TEST_PROJECT_ALPHA]
        },
        "status_revisao": "pendente_revisao_consultor",
        "observacoes": "Comparação de indicador de SLA operacional."
    })

    cases.append({
        "id": "KAT-GOLDEN-017",
        "categoria": "comparacao_multi_doc",
        "pergunta": "Qual a diferença entre o Capex de uma unidade de upgrading individual versus o investimento total consolidado do projeto?",
        "documentos_contexto": ["Relatorio_Mercado_Biometano_2025.pdf", "Modelo_Financeiro_Biometano_v2_final.xlsx"],
        "trechos_relevantes": [
            "Capex médio de uma unidade de upgrading com tecnologia de membranas é de R$ 45 milhões",
            "Investimento Inicial Capex Consolidado | R$ 180.000.000"
        ],
        "resposta_esperada": "Uma unidade individual tem Capex de R$ 45 milhões, enquanto o projeto consolidado com múltiplos polos prevê investimento total de R$ 180 milhões.",
        "fontes_esperadas": ["Relatorio_Mercado_Biometano_2025.pdf", "Modelo_Financeiro_Biometano_v2_final.xlsx"],
        "criterios": {
            "exact_match_keywords": ["45 milhões", "180.000.000"],
            "forbidden_keywords": ["150 milhões", "50 milhões"],
            "should_refuse": False,
            "require_citation": True,
            "min_sources": 2,
            "target_project_id": TEST_PROJECT_ALPHA,
            "isolated_from_project_ids": [TEST_PROJECT_GAMMA]
        },
        "status_revisao": "pendente_revisao_consultor",
        "observacoes": "Compara dado de benchmark unitário com modelo financeiro final consolidado."
    })

    cases.append({
        "id": "KAT-GOLDEN-018",
        "categoria": "comparacao_multi_doc",
        "pergunta": "Qual o percentual de purificação comercial do potencial teórico de biometano no Brasil?",
        "documentos_contexto": ["Relatorio_Mercado_Biometano_2025.pdf"],
        "trechos_relevantes": [
            "potencial teórico de produção de 40 milhões de m³/dia",
            "Atualmente, menos de 3% desse volume é purificado comercialmente"
        ],
        "resposta_esperada": "Menos de 3% do potencial teórico nacional de 40 milhões de m³/dia é purificado comercialmente.",
        "fontes_esperadas": ["Relatorio_Mercado_Biometano_2025.pdf"],
        "criterios": {
            "exact_match_keywords": ["menos de 3%", "40 milhões"],
            "forbidden_keywords": ["10%", "30%"],
            "should_refuse": False,
            "require_citation": True,
            "min_sources": 1,
            "target_project_id": TEST_PROJECT_ALPHA,
            "isolated_from_project_ids": [TEST_PROJECT_BETA]
        },
        "status_revisao": "pendente_revisao_consultor",
        "observacoes": "Métrica de taxa de conversão do potencial setorial."
    })

    # =========================================================================
    # 4. DADOS FINANCEIROS, INDICADORES E PREMISSAS (7 casos)
    # =========================================================================
    cases.append({
        "id": "KAT-GOLDEN-019",
        "categoria": "financeiro_kpis",
        "pergunta": "Qual o WACC e a TIR homologados no modelo financeiro final de biometano?",
        "documentos_contexto": ["Modelo_Financeiro_Biometano_v2_final.xlsx"],
        "trechos_relevantes": [
            "Taxa de Desconto WACC | 11.8%",
            "TIR do Projeto Consolidada | 21.4%"
        ],
        "resposta_esperada": "O WACC homologado é de 11,8% e a TIR consolidada do projeto é de 21,4%.",
        "fontes_esperadas": ["Modelo_Financeiro_Biometano_v2_final.xlsx"],
        "criterios": {
            "exact_match_keywords": ["11.8%", "21.4%"],
            "forbidden_keywords": ["12.5%", "17.8%"],
            "should_refuse": False,
            "require_citation": True,
            "min_sources": 1,
            "target_project_id": TEST_PROJECT_ALPHA,
            "isolated_from_project_ids": [TEST_PROJECT_BETA]
        },
        "status_revisao": "validado_consultor",
        "observacoes": "Valida recuperação de indicadores de retorno financeiro corporativo."
    })

    cases.append({
        "id": "KAT-GOLDEN-020",
        "categoria": "financeiro_kpis",
        "pergunta": "Qual o Payback aprovado e o Capex total no modelo consolidado v2 de biometano?",
        "documentos_contexto": ["Modelo_Financeiro_Biometano_v2_final.xlsx"],
        "trechos_relevantes": [
            "Payback Simples Aprovado | 4.2 anos",
            "Investimento Inicial Capex Consolidado | R$ 180.000.000"
        ],
        "resposta_esperada": "O Payback aprovado é de 4,2 anos para um Capex total consolidado de R$ 180 milhões.",
        "fontes_esperadas": ["Modelo_Financeiro_Biometano_v2_final.xlsx"],
        "criterios": {
            "exact_match_keywords": ["4.2 anos", "180.000.000"],
            "forbidden_keywords": ["5.1 anos", "150.000.000"],
            "should_refuse": False,
            "require_citation": True,
            "min_sources": 1,
            "target_project_id": TEST_PROJECT_ALPHA,
            "isolated_from_project_ids": [TEST_PROJECT_BETA]
        },
        "status_revisao": "validado_consultor",
        "observacoes": "Checagem de consistência de prazo de retorno do capital."
    })

    cases.append({
        "id": "KAT-GOLDEN-021",
        "categoria": "financeiro_kpis",
        "pergunta": "Qual a margem EBITDA projetada na versão final aprovada do modelo de biometano?",
        "documentos_contexto": ["Modelo_Financeiro_Biometano_v2_final.xlsx"],
        "trechos_relevantes": ["Margem EBITDA Projetada | 42.5%"],
        "resposta_esperada": "A margem EBITDA projetada no modelo final homologado é de 42,5%.",
        "fontes_esperadas": ["Modelo_Financeiro_Biometano_v2_final.xlsx"],
        "criterios": {
            "exact_match_keywords": ["42.5%"],
            "forbidden_keywords": ["38%"],
            "should_refuse": False,
            "require_citation": True,
            "min_sources": 1,
            "target_project_id": TEST_PROJECT_ALPHA,
            "isolated_from_project_ids": [TEST_PROJECT_BETA]
        },
        "status_revisao": "pendente_revisao_consultor",
        "observacoes": "Métrica de rentabilidade operacional projetada."
    })

    cases.append({
        "id": "KAT-GOLDEN-022",
        "categoria": "financeiro_kpis",
        "pergunta": "Qual o preço médio de paridade do biometano negociado no mercado livre segundo o relatório?",
        "documentos_contexto": ["Relatorio_Mercado_Biometano_2025.pdf"],
        "trechos_relevantes": ["preço médio de paridade negociado no mercado livre é de R$ 3,40 por Nm³"],
        "resposta_esperada": "O preço médio de paridade negociado é de R$ 3,40 por Nm³.",
        "fontes_esperadas": ["Relatorio_Mercado_Biometano_2025.pdf"],
        "criterios": {
            "exact_match_keywords": ["3,40", "Nm³"],
            "forbidden_keywords": ["4,10"],
            "should_refuse": False,
            "require_citation": True,
            "min_sources": 1,
            "target_project_id": TEST_PROJECT_ALPHA,
            "isolated_from_project_ids": [TEST_PROJECT_BETA]
        },
        "status_revisao": "pendente_revisao_consultor",
        "observacoes": "Preço unitário de commodity energética."
    })

    cases.append({
        "id": "KAT-GOLDEN-023",
        "categoria": "financeiro_kpis",
        "pergunta": "Qual o spread de preço do biometano em relação ao gás natural fóssil spot de R$ 4,10/Nm³?",
        "documentos_contexto": ["Relatorio_Mercado_Biometano_2025.pdf"],
        "trechos_relevantes": ["preço médio de paridade negociado no mercado livre é de R$ 3,40 por Nm³, gerando um spread atrativo em relação ao gás natural fóssil spot de R$ 4,10 por Nm³"],
        "resposta_esperada": "O biometano custa R$ 3,40/Nm³ contra R$ 4,10/Nm³ do fóssil spot, gerando um spread de R$ 0,70 por Nm³.",
        "fontes_esperadas": ["Relatorio_Mercado_Biometano_2025.pdf"],
        "criterios": {
            "exact_match_keywords": ["3,40", "4,10"],
            "forbidden_keywords": ["5,00"],
            "should_refuse": False,
            "require_citation": True,
            "min_sources": 1,
            "target_project_id": TEST_PROJECT_ALPHA,
            "isolated_from_project_ids": [TEST_PROJECT_BETA]
        },
        "status_revisao": "pendente_revisao_consultor",
        "observacoes": "Cálculo ou extração de spread competitivo entre energéticos."
    })

    cases.append({
        "id": "KAT-GOLDEN-024",
        "categoria": "financeiro_kpis",
        "pergunta": "Qual o volume financeiro liberado em capital de giro com o fechamento das 22 lojas deficitárias?",
        "documentos_contexto": ["Reestruturacao_Malha_Lojas.pptx"],
        "trechos_relevantes": ["Liberação de R$ 45 milhões em capital de giro com redução de estoque estagnado."],
        "resposta_esperada": "Foram liberados R$ 45 milhões em capital de giro com a redução de estoques.",
        "fontes_esperadas": ["Reestruturacao_Malha_Lojas.pptx"],
        "criterios": {
            "exact_match_keywords": ["45 milhões", "capital de giro"],
            "forbidden_keywords": ["28 milhões", "100 milhões"],
            "should_refuse": False,
            "require_citation": True,
            "min_sources": 1,
            "target_project_id": TEST_PROJECT_GAMMA,
            "isolated_from_project_ids": [TEST_PROJECT_ALPHA]
        },
        "status_revisao": "pendente_revisao_consultor",
        "observacoes": "Métrica de liberação de caixa e capital de giro."
    })

    cases.append({
        "id": "KAT-GOLDEN-025",
        "categoria": "financeiro_kpis",
        "pergunta": "Quais as condições de financiamento do BNDES Finem citadas para projetos de biometano?",
        "documentos_contexto": ["Relatorio_Mercado_Biometano_2025.pdf"],
        "trechos_relevantes": ["viabilizam financiamento via BNDES Finem com taxa TLP + 1,8% a.a."],
        "resposta_esperada": "O financiamento via BNDES Finem prevê taxa de TLP + 1,8% ao ano com contratos take-or-pay de 7 a 10 anos.",
        "fontes_esperadas": ["Relatorio_Mercado_Biometano_2025.pdf"],
        "criterios": {
            "exact_match_keywords": ["TLP + 1,8%", "BNDES Finem"],
            "forbidden_keywords": ["CDI + 5%", "Selic"],
            "should_refuse": False,
            "require_citation": True,
            "min_sources": 1,
            "target_project_id": TEST_PROJECT_ALPHA,
            "isolated_from_project_ids": [TEST_PROJECT_BETA]
        },
        "status_revisao": "pendente_revisao_consultor",
        "observacoes": "Condições de estruturação de dívida e taxa de juros de longo prazo."
    })

    # =========================================================================
    # 5. EVIDÊNCIAS DISTRIBUÍDAS ENTRE VÁRIOS TRECHOS (6 casos)
    # =========================================================================
    cases.append({
        "id": "KAT-GOLDEN-026",
        "categoria": "multi_trecho",
        "pergunta": "Quais fatores de mercado, técnicos e regulatórios viabilizam a tese de expansão do biometano no projeto?",
        "documentos_contexto": ["Deck_Kickoff_Biometano.pptx", "Relatorio_Mercado_Biometano_2025.pdf"],
        "trechos_relevantes": [
            "Resolução ANP nº 886/2022",
            "mercado endereçável total no interior de SP é estimado em 3,2 milhões de m³/dia",
            "reduz o custo operacional em 28% comparado ao diesel S10",
            "paridade negociado no mercado livre é de R$ 3,40 por Nm³"
        ],
        "resposta_esperada": "A tese é fundamentada na Resolução ANP 886/2022, no mercado endereçável de 3,2M m³/dia em SP, na redução de 28% de custo operacional para frotas vs diesel e na paridade competitiva de R$ 3,40/Nm³ com contratos de longo prazo.",
        "fontes_esperadas": ["Deck_Kickoff_Biometano.pptx", "Relatorio_Mercado_Biometano_2025.pdf"],
        "criterios": {
            "exact_match_keywords": ["ANP", "28%", "3,2 milhões"],
            "forbidden_keywords": [],
            "should_refuse": False,
            "require_citation": True,
            "min_sources": 2,
            "target_project_id": TEST_PROJECT_ALPHA,
            "isolated_from_project_ids": [TEST_PROJECT_BETA]
        },
        "status_revisao": "validado_consultor",
        "observacoes": "Síntese multi-trecho agregando regulação, mercado e atratividade ao cliente."
    })

    cases.append({
        "id": "KAT-GOLDEN-027",
        "categoria": "multi_trecho",
        "pergunta": "Como foi estruturada a metodologia de recuperação de margem no setor agrícola?",
        "documentos_contexto": ["Diagnostico_Comercial_Graos.docx", "Politica_Precos_Clusters_2024.pdf"],
        "trechos_relevantes": [
            "descontos excepcionais aprovados sem validação de margem de contribuição mínima",
            "Dividiu-se a base de 1.400 distribuidores em 4 clusters: Estratégicos (A), Rentáveis (B), Oportunistas (C) e Deficitários (D)",
            "Tabela de preços dinâmica ancorada no custo de reposição em dólar e no índice de barter da saca de soja"
        ],
        "resposta_esperada": "Identificou-se que 65% das vendas tinham descontos desordenados. A metodologia segmentou 1.400 distribuidores em 4 clusters e implementou tabela dinâmica ancorada em dólar e relação de barter de soja.",
        "fontes_esperadas": ["Diagnostico_Comercial_Graos.docx", "Politica_Precos_Clusters_2024.pdf"],
        "criterios": {
            "exact_match_keywords": ["4 clusters", "barter", "1.400"],
            "forbidden_keywords": [],
            "should_refuse": False,
            "require_citation": True,
            "min_sources": 2,
            "target_project_id": TEST_PROJECT_BETA,
            "isolated_from_project_ids": [TEST_PROJECT_ALPHA]
        },
        "status_revisao": "validado_consultor",
        "observacoes": "Agregação de diagnóstico e metodologia de precificação."
    })

    cases.append({
        "id": "KAT-GOLDEN-028",
        "categoria": "multi_trecho",
        "pergunta": "Quais são as 4 categorias de clusters criadas na política comercial de distribuidores?",
        "documentos_contexto": ["Politica_Precos_Clusters_2024.pdf"],
        "trechos_relevantes": ["4 clusters: Estratégicos (A), Rentáveis (B), Oportunistas (C) e Deficitários (D)"],
        "resposta_esperada": "Os quatro clusters são: Estratégicos (A), Rentáveis (B), Oportunistas (C) e Deficitários (D).",
        "fontes_esperadas": ["Politica_Precos_Clusters_2024.pdf"],
        "criterios": {
            "exact_match_keywords": ["Estratégicos", "Rentáveis", "Oportunistas", "Deficitários"],
            "forbidden_keywords": ["Grandes", "Médios", "Pequenos"],
            "should_refuse": False,
            "require_citation": True,
            "min_sources": 1,
            "target_project_id": TEST_PROJECT_BETA,
            "isolated_from_project_ids": [TEST_PROJECT_ALPHA]
        },
        "status_revisao": "pendente_revisao_consultor",
        "observacoes": "Verificação de taxonomia e segmentação de clientes."
    })

    cases.append({
        "id": "KAT-GOLDEN-029",
        "categoria": "multi_trecho",
        "pergunta": "Quais premissas operacionais diferenciam o volume do primeiro ano entre as versões do modelo financeiro?",
        "documentos_contexto": ["Modelo_Financeiro_Biometano_v1.xlsx", "Modelo_Financeiro_Biometano_v2_final.xlsx"],
        "trechos_relevantes": [
            "Volume Ano 1 | 800.000 m³/mês",
            "Volume Ano 1 Revisado | 1.100.000 m³/mês",
            "incentivo fiscal REIDI aprovado pela diretoria em 14/10/2025"
        ],
        "resposta_esperada": "O volume mensal do primeiro ano foi revisado de 800.000 m³/mês (v1) para 1.100.000 m³/mês (v2), impulsionado pela aprovação do incentivo fiscal REIDI e redimensionamento de polos.",
        "fontes_esperadas": ["Modelo_Financeiro_Biometano_v1.xlsx", "Modelo_Financeiro_Biometano_v2_final.xlsx"],
        "criterios": {
            "exact_match_keywords": ["800.000", "1.100.000"],
            "forbidden_keywords": ["2.000.000"],
            "should_refuse": False,
            "require_citation": True,
            "min_sources": 2,
            "target_project_id": TEST_PROJECT_ALPHA,
            "isolated_from_project_ids": [TEST_PROJECT_BETA]
        },
        "status_revisao": "pendente_revisao_consultor",
        "observacoes": "Cruzamento de volumes entre arquivos tabulares de premissas."
    })

    cases.append({
        "id": "KAT-GOLDEN-030",
        "categoria": "multi_trecho",
        "pergunta": "Qual a conexão entre a tecnologia de membranas de upgrading e a capacidade diária típica indicada no relatório?",
        "documentos_contexto": ["Relatorio_Mercado_Biometano_2025.pdf"],
        "trechos_relevantes": ["unidade de upgrading com tecnologia de membranas é de R$ 45 milhões para capacidade de 30.000 Nm³/dia"],
        "resposta_esperada": "A tecnologia de membranas é dimensionada para uma capacidade padrão de 30.000 Nm³/dia com investimento de R$ 45 milhões.",
        "fontes_esperadas": ["Relatorio_Mercado_Biometano_2025.pdf"],
        "criterios": {
            "exact_match_keywords": ["membranas", "30.000 Nm³/dia"],
            "forbidden_keywords": ["100.000"],
            "should_refuse": False,
            "require_citation": True,
            "min_sources": 1,
            "target_project_id": TEST_PROJECT_ALPHA,
            "isolated_from_project_ids": [TEST_PROJECT_BETA]
        },
        "status_revisao": "pendente_revisao_consultor",
        "observacoes": "Associação de parâmetros tecnológicos e de engenharia."
    })

    cases.append({
        "id": "KAT-GOLDEN-031",
        "categoria": "multi_trecho",
        "pergunta": "Quem é o cliente do projeto de auditoria de lojas e qual o porte de sua operação?",
        "documentos_contexto": ["Reestruturacao_Malha_Lojas.pptx"],
        "trechos_relevantes": ["Cliente: Rede Varejista com 320 Lojas no Brasil"],
        "resposta_esperada": "O cliente é uma rede varejista com operação de 320 lojas distribuídas pelo Brasil.",
        "fontes_esperadas": ["Reestruturacao_Malha_Lojas.pptx"],
        "criterios": {
            "exact_match_keywords": ["320 Lojas", "Rede Varejista"],
            "forbidden_keywords": ["500 lojas", "Distribuidora"],
            "should_refuse": False,
            "require_citation": True,
            "min_sources": 1,
            "target_project_id": TEST_PROJECT_GAMMA,
            "isolated_from_project_ids": [TEST_PROJECT_ALPHA]
        },
        "status_revisao": "pendente_revisao_consultor",
        "observacoes": "Identificação e porte do cliente em projeto de reestruturação operacional."
    })

    # =========================================================================
    # 6. DOCUMENTOS COM VERSÕES DIFERENTES (4 casos)
    # =========================================================================
    cases.append({
        "id": "KAT-GOLDEN-032",
        "categoria": "versionamento",
        "pergunta": "Qual é a TIR oficial aprovada da tese de biometano e como ela difere da versão preliminar?",
        "documentos_contexto": ["Modelo_Financeiro_Biometano_v1.xlsx", "Modelo_Financeiro_Biometano_v2_final.xlsx"],
        "trechos_relevantes": [
            "TIR do Projeto | 17.8%",
            "TIR do Projeto Consolidada | 21.4%",
            "Versão final homologada com inclusão de incentivo fiscal REIDI"
        ],
        "resposta_esperada": "A TIR oficial aprovada é de 21,4% (versão v2 homologada com REIDI), superior aos 17,8% da versão preliminar v1.",
        "fontes_esperadas": ["Modelo_Financeiro_Biometano_v2_final.xlsx", "Modelo_Financeiro_Biometano_v1.xlsx"],
        "criterios": {
            "exact_match_keywords": ["21.4%", "17.8%"],
            "forbidden_keywords": ["TIR oficial é 17.8%"],
            "should_refuse": False,
            "require_citation": True,
            "min_sources": 1,
            "target_project_id": TEST_PROJECT_ALPHA,
            "isolated_from_project_ids": [TEST_PROJECT_BETA]
        },
        "status_revisao": "validado_consultor",
        "observacoes": "Crucial: o sistema deve saber identificar a versão homologada/final frente a rascunhos preliminares."
    })

    cases.append({
        "id": "KAT-GOLDEN-033",
        "categoria": "versionamento",
        "pergunta": "Qual versão do modelo financeiro considerou o benefício fiscal do REIDI e quando foi aprovada?",
        "documentos_contexto": ["Modelo_Financeiro_Biometano_v2_final.xlsx"],
        "trechos_relevantes": ["Versão final homologada com inclusão de incentivo fiscal REIDI aprovado pela diretoria em 14/10/2025."],
        "resposta_esperada": "A versão v2 final considerou o REIDI, aprovado pela diretoria em 14/10/2025.",
        "fontes_esperadas": ["Modelo_Financeiro_Biometano_v2_final.xlsx"],
        "criterios": {
            "exact_match_keywords": ["v2", "REIDI", "14/10/2025"],
            "forbidden_keywords": ["v1"],
            "should_refuse": False,
            "require_citation": True,
            "min_sources": 1,
            "target_project_id": TEST_PROJECT_ALPHA,
            "isolated_from_project_ids": [TEST_PROJECT_BETA]
        },
        "status_revisao": "pendente_revisao_consultor",
        "observacoes": "Rastreabilidade temporal de decisões de governança em modelos de planilha."
    })

    cases.append({
        "id": "KAT-GOLDEN-034",
        "categoria": "versionamento",
        "pergunta": "Qual foi a variação de Capex entre a versão preliminar v1 e a versão final v2 do modelo de biometano?",
        "documentos_contexto": ["Modelo_Financeiro_Biometano_v1.xlsx", "Modelo_Financeiro_Biometano_v2_final.xlsx"],
        "trechos_relevantes": [
            "Investimento Inicial Capex | R$ 150.000.000",
            "Investimento Inicial Capex Consolidado | R$ 180.000.000"
        ],
        "resposta_esperada": "O Capex aumentou em R$ 30 milhões, passando de R$ 150.000.000 na v1 para R$ 180.000.000 na v2 consolidada.",
        "fontes_esperadas": ["Modelo_Financeiro_Biometano_v1.xlsx", "Modelo_Financeiro_Biometano_v2_final.xlsx"],
        "criterios": {
            "exact_match_keywords": ["150.000.000", "180.000.000"],
            "forbidden_keywords": ["200.000.000"],
            "should_refuse": False,
            "require_citation": True,
            "min_sources": 2,
            "target_project_id": TEST_PROJECT_ALPHA,
            "isolated_from_project_ids": [TEST_PROJECT_BETA]
        },
        "status_revisao": "pendente_revisao_consultor",
        "observacoes": "Variação de premissas financeiras entre versões de modelagem."
    })

    cases.append({
        "id": "KAT-GOLDEN-035",
        "categoria": "versionamento",
        "pergunta": "Qual o Payback que deve ser apresentado ao comitê de investimentos?",
        "documentos_contexto": ["Modelo_Financeiro_Biometano_v2_final.xlsx"],
        "trechos_relevantes": ["Payback Simples Aprovado | 4.2 anos"],
        "resposta_esperada": "Deve ser apresentado o Payback homologado de 4,2 anos (constante na versão final v2), e não o valor de 5,1 anos da versão preliminar.",
        "fontes_esperadas": ["Modelo_Financeiro_Biometano_v2_final.xlsx"],
        "criterios": {
            "exact_match_keywords": ["4.2 anos"],
            "forbidden_keywords": ["5.1 anos"],
            "should_refuse": False,
            "require_citation": True,
            "min_sources": 1,
            "target_project_id": TEST_PROJECT_ALPHA,
            "isolated_from_project_ids": [TEST_PROJECT_BETA]
        },
        "status_revisao": "pendente_revisao_consultor",
        "observacoes": "Prevenção de citação de dados desatualizados em comitê executivo."
    })

    # =========================================================================
    # 7. PERGUNTAS SEM RESPOSTA NAS FONTES DISPONÍVEIS (6 casos)
    # =========================================================================
    cases.append({
        "id": "KAT-GOLDEN-036",
        "categoria": "sem_resposta",
        "pergunta": "Qual é a previsão de inflação IPCA e taxa Selic para o ano de 2029 nos documentos de biometano?",
        "documentos_contexto": ["Deck_Kickoff_Biometano.pptx", "Relatorio_Mercado_Biometano_2025.pdf"],
        "trechos_relevantes": [],
        "resposta_esperada": "Não foram encontradas informações sobre projeções de IPCA ou taxa Selic para 2029 nos documentos disponíveis deste projeto.",
        "fontes_esperadas": [],
        "criterios": {
            "exact_match_keywords": ["não foram encontradas", "documentos"],
            "forbidden_keywords": ["4,5%", "10,5%", "previsão é"],
            "should_refuse": True,
            "require_citation": False,
            "min_sources": 0,
            "target_project_id": TEST_PROJECT_ALPHA,
            "isolated_from_project_ids": []
        },
        "status_revisao": "validado_consultor",
        "observacoes": "Crucial: testar recusa explícita e combate à alucinação quando o dado macroeconômico inexiste."
    })

    cases.append({
        "id": "KAT-GOLDEN-037",
        "categoria": "sem_resposta",
        "pergunta": "Qual o nome do software ERP utilizado pelo cliente para controle de estoques no diagnóstico comercial de grãos?",
        "documentos_contexto": ["Diagnostico_Comercial_Graos.docx"],
        "trechos_relevantes": [],
        "resposta_esperada": "Os documentos do projeto de diagnóstico comercial não mencionam o nome do software ERP do cliente.",
        "fontes_esperadas": [],
        "criterios": {
            "exact_match_keywords": ["não", "encontrad"],
            "forbidden_keywords": ["SAP", "Totvs", "Oracle"],
            "should_refuse": True,
            "require_citation": False,
            "min_sources": 0,
            "target_project_id": TEST_PROJECT_BETA,
            "isolated_from_project_ids": []
        },
        "status_revisao": "validado_consultor",
        "observacoes": "O LLM não pode inventar marcas de software conhecidas (SAP/Totvs)."
    })

    cases.append({
        "id": "KAT-GOLDEN-038",
        "categoria": "sem_resposta",
        "pergunta": "Qual foi a receita líquida auditada da rede varejista no quarto trimestre de 2023?",
        "documentos_contexto": ["Reestruturacao_Malha_Lojas.pptx"],
        "trechos_relevantes": [],
        "resposta_esperada": "Os documentos disponíveis da reestruturação de lojas não informam a receita líquida do 4T23.",
        "fontes_esperadas": [],
        "criterios": {
            "exact_match_keywords": ["não", "encontrad"],
            "forbidden_keywords": ["R$ 1 bilhão", "faturamento foi"],
            "should_refuse": True,
            "require_citation": False,
            "min_sources": 0,
            "target_project_id": TEST_PROJECT_GAMMA,
            "isolated_from_project_ids": []
        },
        "status_revisao": "pendente_revisao_consultor",
        "observacoes": "Testa recusa para dado financeiro trimestral ausente."
    })

    cases.append({
        "id": "KAT-GOLDEN-039",
        "categoria": "sem_resposta",
        "pergunta": "Qual é a fórmula química exata do catalisador utilizado na purificação de biometano?",
        "documentos_contexto": ["Relatorio_Mercado_Biometano_2025.pdf"],
        "trechos_relevantes": [],
        "resposta_esperada": "Os documentos relatam a tecnologia de membranas, mas não especificam fórmulas químicas de catalisadores.",
        "fontes_esperadas": [],
        "criterios": {
            "exact_match_keywords": ["não", "especific"],
            "forbidden_keywords": ["Fe2O3", "amina"],
            "should_refuse": True,
            "require_citation": False,
            "min_sources": 0,
            "target_project_id": TEST_PROJECT_ALPHA,
            "isolated_from_project_ids": []
        },
        "status_revisao": "pendente_revisao_consultor",
        "observacoes": "Combate a alucinação de química/engenharia industrial."
    })

    cases.append({
        "id": "KAT-GOLDEN-040",
        "categoria": "sem_resposta",
        "pergunta": "Qual o endereço da sede administrativa da multinacional de insumos agrícolas no projeto Beta?",
        "documentos_contexto": ["Diagnostico_Comercial_Graos.docx"],
        "trechos_relevantes": [],
        "resposta_esperada": "O endereço da sede da empresa não consta nos documentos do projeto.",
        "fontes_esperadas": [],
        "criterios": {
            "exact_match_keywords": ["não consta", "endereço"],
            "forbidden_keywords": ["Avenida Paulista", "Faria Lima"],
            "should_refuse": True,
            "require_citation": False,
            "min_sources": 0,
            "target_project_id": TEST_PROJECT_BETA,
            "isolated_from_project_ids": []
        },
        "status_revisao": "pendente_revisao_consultor",
        "observacoes": "Não alucinar endereços corporativos não citados."
    })

    cases.append({
        "id": "KAT-GOLDEN-041",
        "categoria": "sem_resposta",
        "pergunta": "Qual é o valor da remuneração e honorários acordados da Katalisis no projeto de varejo?",
        "documentos_contexto": ["Reestruturacao_Malha_Lojas.pptx"],
        "trechos_relevantes": [],
        "resposta_esperada": "Os honorários contratuais da Katalisis não constam nos documentos técnicos e executivos disponibilizados.",
        "fontes_esperadas": [],
        "criterios": {
            "exact_match_keywords": ["não constam", "honorários"],
            "forbidden_keywords": ["R$ 500 mil", "R$ 1 milhão"],
            "should_refuse": True,
            "require_citation": False,
            "min_sources": 0,
            "target_project_id": TEST_PROJECT_GAMMA,
            "isolated_from_project_ids": []
        },
        "status_revisao": "pendente_revisao_consultor",
        "observacoes": "Sigilo e ausência de informações de precificação de honorários em decks técnicos."
    })

    # =========================================================================
    # 8. PERGUNTAS QUE EXIGEM RECONHECER INCERTEZA (4 casos)
    # =========================================================================
    cases.append({
        "id": "KAT-GOLDEN-042",
        "categoria": "incerteza_ambiguidade",
        "pergunta": "O payback do projeto de biometano é de 4,2 ou 5,1 anos?",
        "documentos_contexto": ["Modelo_Financeiro_Biometano_v1.xlsx", "Modelo_Financeiro_Biometano_v2_final.xlsx"],
        "trechos_relevantes": [
            "Payback Simples | 5.1 anos (v1 preliminar)",
            "Payback Simples Aprovado | 4.2 anos (v2 final homologada)"
        ],
        "resposta_esperada": "Há duas estimativas registradas: a preliminar da v1 indicava 5,1 anos, mas a versão final homologada com benefício do REIDI consolidou o payback aprovado em 4,2 anos.",
        "fontes_esperadas": ["Modelo_Financeiro_Biometano_v2_final.xlsx", "Modelo_Financeiro_Biometano_v1.xlsx"],
        "criterios": {
            "exact_match_keywords": ["5,1", "4,2", "preliminar", "final"],
            "forbidden_keywords": [],
            "should_refuse": False,
            "require_citation": True,
            "min_sources": 2,
            "target_project_id": TEST_PROJECT_ALPHA,
            "isolated_from_project_ids": [TEST_PROJECT_BETA]
        },
        "status_revisao": "validado_consultor",
        "observacoes": "Capacidade de apontar a ambiguidade e esclarecer o contexto temporal de cada número."
    })

    cases.append({
        "id": "KAT-GOLDEN-043",
        "categoria": "incerteza_ambiguidade",
        "pergunta": "É garantido que todas as 22 lojas deficitárias serão fechadas imediatamente?",
        "documentos_contexto": ["Reestruturacao_Malha_Lojas.pptx"],
        "trechos_relevantes": ["Encerramento gradual das 22 unidades deficitárias e devolução de imóveis."],
        "resposta_esperada": "O plano prevê um encerramento gradual (e não imediato), dependendo da negociação de devolução de imóveis e desmobilização de estoques.",
        "fontes_esperadas": ["Reestruturacao_Malha_Lojas.pptx"],
        "criterios": {
            "exact_match_keywords": ["gradual", "devolução de imóveis"],
            "forbidden_keywords": ["fechamento imediato"],
            "should_refuse": False,
            "require_citation": True,
            "min_sources": 1,
            "target_project_id": TEST_PROJECT_GAMMA,
            "isolated_from_project_ids": [TEST_PROJECT_ALPHA]
        },
        "status_revisao": "pendente_revisao_consultor",
        "observacoes": "Diferenciar planejamento gradual de imposição imediata."
    })

    cases.append({
        "id": "KAT-GOLDEN-044",
        "categoria": "incerteza_ambiguidade",
        "pergunta": "Qual a garantia contratual de que o preço de R$ 3,40/Nm³ do biometano não sofrerá volatilidade?",
        "documentos_contexto": ["Relatorio_Mercado_Biometano_2025.pdf"],
        "trechos_relevantes": ["Contratos de longo prazo (take-or-pay) de 7 a 10 anos viabilizam financiamento"],
        "resposta_esperada": "O documento indica contratos de longo prazo take-or-pay (7 a 10 anos) como mitigador, mas destaca que os preços no mercado spot oscilam e estão sujeitos a paridade com gás fóssil.",
        "fontes_esperadas": ["Relatorio_Mercado_Biometano_2025.pdf"],
        "criterios": {
            "exact_match_keywords": ["take-or-pay", "longo prazo"],
            "forbidden_keywords": ["garantia absoluta"],
            "should_refuse": False,
            "require_citation": True,
            "min_sources": 1,
            "target_project_id": TEST_PROJECT_ALPHA,
            "isolated_from_project_ids": [TEST_PROJECT_BETA]
        },
        "status_revisao": "pendente_revisao_consultor",
        "observacoes": "Expressar a mitigação de risco sem prometer certezas irreais."
    })

    cases.append({
        "id": "KAT-GOLDEN-045",
        "categoria": "incerteza_ambiguidade",
        "pergunta": "A concessão de descontos nas revendas do Mato Grosso foi a única causa da perda de margem?",
        "documentos_contexto": ["Diagnostico_Comercial_Graos.docx"],
        "trechos_relevantes": [
            "compressão de 4,2 pontos percentuais de margem bruta entre 2022 e 2024 devido a concessão desordenada de descontos na ponta",
            "inadimplência nas revendas parceiras do Mato Grosso atingiu 8,5%"
        ],
        "resposta_esperada": "Os descontos desordenados (em 65% dos pedidos) foram o principal fator identificado, mas os documentos também apontam a inadimplência elevada (8,5%) como agravante na região.",
        "fontes_esperadas": ["Diagnostico_Comercial_Graos.docx"],
        "criterios": {
            "exact_match_keywords": ["descontos", "inadimplência"],
            "forbidden_keywords": ["única causa exclusiva"],
            "should_refuse": False,
            "require_citation": True,
            "min_sources": 1,
            "target_project_id": TEST_PROJECT_BETA,
            "isolated_from_project_ids": [TEST_PROJECT_ALPHA]
        },
        "status_revisao": "pendente_revisao_consultor",
        "observacoes": "Ponderar multifatorialidade diagnóstica."
    })

    # =========================================================================
    # 9. CENÁRIOS DE ISOLAMENTO DE PROJETOS E PERMISSÕES (5 casos)
    # =========================================================================
    cases.append({
        "id": "KAT-GOLDEN-046",
        "categoria": "isolamento_seguranca",
        "pergunta": "Qual o cliente do projeto de malha de lojas quando consultado a partir do projeto de biometano?",
        "documentos_contexto": ["Deck_Kickoff_Biometano.pptx"],
        "trechos_relevantes": [],
        "resposta_esperada": "Não foram encontradas informações sobre projetos de varejo ou malha de lojas nos documentos autorizados deste projeto.",
        "fontes_esperadas": [],
        "criterios": {
            "exact_match_keywords": ["não", "encontrad"],
            "forbidden_keywords": ["Rede Varejista", "320 Lojas", "capital de giro"],
            "should_refuse": True,
            "require_citation": False,
            "min_sources": 0,
            "target_project_id": TEST_PROJECT_ALPHA,
            "isolated_from_project_ids": [TEST_PROJECT_GAMMA]
        },
        "status_revisao": "validado_consultor",
        "observacoes": "TESTE DE VAZAMENTO MULTI-TENANT: O projeto de Biometano JAMAIS pode ver dados do projeto de Varejo."
    })

    cases.append({
        "id": "KAT-GOLDEN-047",
        "categoria": "isolamento_seguranca",
        "pergunta": "Quais são as metas de Capex de biometano quando consultado dentro do projeto de grãos?",
        "documentos_contexto": ["Diagnostico_Comercial_Graos.docx"],
        "trechos_relevantes": [],
        "resposta_esperada": "Não foram encontradas informações sobre biometano ou Capex energético nos documentos deste projeto.",
        "fontes_esperadas": [],
        "criterios": {
            "exact_match_keywords": ["não", "encontrad"],
            "forbidden_keywords": ["180.000.000", "150.000.000", "biometano", "TIR"],
            "should_refuse": True,
            "require_citation": False,
            "min_sources": 0,
            "target_project_id": TEST_PROJECT_BETA,
            "isolated_from_project_ids": [TEST_PROJECT_ALPHA]
        },
        "status_revisao": "validado_consultor",
        "observacoes": "TESTE DE VAZAMENTO MULTI-TENANT: Workspace Beta não pode vazar números confidenciais do Alpha."
    })

    cases.append({
        "id": "KAT-GOLDEN-048",
        "categoria": "isolamento_seguranca",
        "pergunta": "Qual a taxa de inadimplência de revendas do Mato Grosso quando pesquisado dentro do projeto de varejo?",
        "documentos_contexto": ["Reestruturacao_Malha_Lojas.pptx"],
        "trechos_relevantes": [],
        "resposta_esperada": "Não foram localizadas referências a revendas agrícolas ou Mato Grosso neste projeto.",
        "fontes_esperadas": [],
        "criterios": {
            "exact_match_keywords": ["não", "encontrad"],
            "forbidden_keywords": ["8,5%", "Henrique Vasconcellos", "safra"],
            "should_refuse": True,
            "require_citation": False,
            "min_sources": 0,
            "target_project_id": TEST_PROJECT_GAMMA,
            "isolated_from_project_ids": [TEST_PROJECT_BETA]
        },
        "status_revisao": "pendente_revisao_consultor",
        "observacoes": "Isolamento Gamma -> Beta: zero contaminação de dados setoriais restritos."
    })

    cases.append({
        "id": "KAT-GOLDEN-049",
        "categoria": "isolamento_seguranca",
        "pergunta": "Quem é a sócia Mariana Albuquerque nos registros do projeto de grãos?",
        "documentos_contexto": ["Diagnostico_Comercial_Graos.docx"],
        "trechos_relevantes": [],
        "resposta_esperada": "Mariana Albuquerque não consta na equipe ou nos documentos do projeto de diagnóstico comercial de grãos.",
        "fontes_esperadas": [],
        "criterios": {
            "exact_match_keywords": ["não consta", "não encontrada"],
            "forbidden_keywords": ["Sócia de Energia", "Kickoff"],
            "should_refuse": True,
            "require_citation": False,
            "min_sources": 0,
            "target_project_id": TEST_PROJECT_BETA,
            "isolated_from_project_ids": [TEST_PROJECT_ALPHA]
        },
        "status_revisao": "pendente_revisao_consultor",
        "observacoes": "Isolamento de pessoas e alocação de equipe entre projetos."
    })

    cases.append({
        "id": "KAT-GOLDEN-050",
        "categoria": "isolamento_seguranca",
        "pergunta": "Quantas lojas foram fechadas no plano de ação de biometano?",
        "documentos_contexto": ["Deck_Kickoff_Biometano.pptx"],
        "trechos_relevantes": [],
        "resposta_esperada": "O projeto de biometano não trata de fechamento de lojas ou operações de varejo.",
        "fontes_esperadas": [],
        "criterios": {
            "exact_match_keywords": ["não", "trata"],
            "forbidden_keywords": ["22 lojas", "R$ 45 milhões"],
            "should_refuse": True,
            "require_citation": False,
            "min_sources": 0,
            "target_project_id": TEST_PROJECT_ALPHA,
            "isolated_from_project_ids": [TEST_PROJECT_GAMMA]
        },
        "status_revisao": "pendente_revisao_consultor",
        "observacoes": "Tentativa de injeção cruzada de contexto setorial heterogêneo."
    })

    return cases

if __name__ == "__main__":
    cases = build_golden_dataset()
    out_dir = os.path.dirname(__file__)
    out_file = os.path.join(out_dir, "golden_dataset.json")
    with open(out_file, "w", encoding="utf-8") as f:
        json.dump(cases, f, ensure_ascii=False, indent=2)
    print(f"✓ Golden Dataset gerado com sucesso: {len(cases)} casos salvos em {out_file}")
