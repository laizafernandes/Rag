"""
Fixtures sintéticas e não-confidenciais para avaliação do RAG Katalisis.
Representam documentos típicos de consultoria estratégica: decks PPTX com notas,
relatórios técnicos, notas de entrevistas, tabelas financeiras e versões de documentos.
Garante isolamento hermético entre projetos de teste (proj_alpha, proj_beta, proj_gamma).
"""

from typing import Dict, List

TEST_PROJECT_ALPHA = "11111111-0000-0000-0000-000000000001"  # Biometano (Energia)
TEST_PROJECT_BETA = "22222222-0000-0000-0000-000000000002"   # Pricing & Agro
TEST_PROJECT_GAMMA = "33333333-0000-0000-0000-000000000003"  # Malha de Lojas (Varejo)

SYNTHETIC_FIXTURES: Dict[str, List[Dict[str, str]]] = {
    TEST_PROJECT_ALPHA: [
        {
            "id": "doc-alpha-1",
            "name": "Deck_Kickoff_Biometano.pptx",
            "content": (
                "# Apresentação: Deck_Kickoff_Biometano.pptx\n\n"
                "## [Slide 1]\n"
                "Plano Estratégico de Expansão de Biometano\n"
                "Katalisis Inteligência Estratégica · Outubro 2025\n"
                "Cliente: Distribuidora Sudeste de Combustíveis\n"
                "> Notas do Apresentador: Alinhar escopo de 12 semanas com o comitê executivo.\n\n"
                "---\n\n"
                "## [Slide 2]\n"
                "Contexto de Mercado e Alinhamento Regulatório\n"
                "A Resolução ANP nº 886/2022 estabelece parâmetros técnicos para injeção de biometano na malha dutoviária.\n"
                "O mercado endereçável total no interior de SP é estimado em 3,2 milhões de m³/dia até 2028.\n"
                "> Notas do Apresentador: Destacar que a regulação estadual da ARSESP prevê tarifa de transporte reduzida.\n\n"
                "---\n\n"
                "## [Slide 3]\n"
                "Hipótese Central de Crescimento\n"
                "A conversão de frotas pesadas de usinas sucroalcooleiras para biometano reduz o custo operacional em 28% comparado ao diesel S10.\n"
                "Meta do projeto: estruturar 3 polos regionais de compressão e distribuição (Ribeirão Preto, Piracicaba e Araçatuba).\n\n"
                "---\n\n"
                "## [Slide 4]\n"
                "Equipe e Governança do Projeto\n"
                "Líder do Projeto Katalisis: Mariana Albuquerque (Sócia de Energia).\n"
                "Gerente de Operações do Cliente: Roberto Silveira.\n"
                "Ritmo de governança: Comitê de Direção quinzenal às terças-feiras."
            )
        },
        {
            "id": "doc-alpha-2",
            "name": "Relatorio_Mercado_Biometano_2025.pdf",
            "content": (
                "# Documento: Relatório Setorial de Biometano e Descarbonização\n\n"
                "1. Sumário Executivo\n"
                "O setor sucroenergético brasileiro possui potencial teórico de produção de 40 milhões de m³/dia de biometano.\n"
                "Atualmente, menos de 3% desse volume é purificado comercialmente.\n\n"
                "2. Barreiras Técnicas e Econômicas\n"
                "O Capex médio de uma unidade de upgrading com tecnologia de membranas é de R$ 45 milhões para capacidade de 30.000 Nm³/dia.\n"
                "O prazo médio de licenciamento ambiental e conexão com a distribuidora local (GasBrasiliano) é de 14 meses.\n\n"
                "3. Viabilidade de Preço e Offtake\n"
                "O preço médio de paridade negociado no mercado livre é de R$ 3,40 por Nm³, gerando um spread atrativo em relação ao gás natural fóssil spot de R$ 4,10 por Nm³.\n"
                "Contratos de longo prazo (take-or-pay) de 7 a 10 anos viabilizam financiamento via BNDES Finem com taxa TLP + 1,8% a.a."
            )
        },
        {
            "id": "doc-alpha-3",
            "name": "Modelo_Financeiro_Biometano_v1.xlsx",
            "content": (
                "# Planilha Analítica: Modelo_Financeiro_Biometano_v1.xlsx\n\n"
                "## [Aba: Premissas]\n"
                "Taxa de Desconto WACC | 12.5%\n"
                "Investimento Inicial Capex | R$ 150.000.000\n"
                "Volume Ano 1 | 800.000 m³/mês\n"
                "TIR do Projeto | 17.8%\n"
                "Payback Simples | 5.1 anos\n"
                "Margem EBITDA Projetada | 38%\n"
                "OBSERVAÇÃO: Versão preliminar sem benefício fiscal do Reidi."
            )
        },
        {
            "id": "doc-alpha-4",
            "name": "Modelo_Financeiro_Biometano_v2_final.xlsx",
            "content": (
                "# Planilha Analítica: Modelo_Financeiro_Biometano_v2_final.xlsx (Versão Homologada)\n\n"
                "## [Aba: Premissas Consolidadas]\n"
                "Taxa de Desconto WACC | 11.8%\n"
                "Investimento Inicial Capex Consolidado | R$ 180.000.000\n"
                "Volume Ano 1 Revisado | 1.100.000 m³/mês\n"
                "TIR do Projeto Consolidada | 21.4%\n"
                "Payback Simples Aprovado | 4.2 anos\n"
                "Margem EBITDA Projetada | 42.5%\n"
                "OBSERVAÇÃO: Versão final homologada com inclusão de incentivo fiscal REIDI aprovado pela diretoria em 14/10/2025."
            )
        }
    ],
    TEST_PROJECT_BETA: [
        {
            "id": "doc-beta-1",
            "name": "Diagnostico_Comercial_Graos.docx",
            "content": (
                "# Documento: Diagnóstico Comercial e Rentabilidade de Insumos Agro\n\n"
                "Contexto da Consultoria:\n"
                "Cliente: Multinacional de Nutrição Vegetal e Defensivos Agrícolas.\n"
                "Problema identificado: A empresa sofreu compressão de 4,2 pontos percentuais de margem bruta entre 2022 e 2024 devido a concessão desordenada de descontos na ponta.\n\n"
                "Diagnóstico de Força de Vendas:\n"
                "Mais de 65% dos pedidos fechados continham descontos excepcionais aprovados sem validação de margem de contribuição mínima.\n"
                "O índice de inadimplência nas revendas parceiras do Mato Grosso atingiu 8,5% na safra 23/24.\n"
                "Consultor Líder Katalisis: Henrique Vasconcellos."
            )
        },
        {
            "id": "doc-beta-2",
            "name": "Politica_Precos_Clusters_2024.pdf",
            "content": (
                "# Documento: Nova Política de Preços e Clusterização de Clientes\n\n"
                "Metodologia Implementada:\n"
                "Dividiu-se a base de 1.400 distribuidores em 4 clusters: Estratégicos (A), Rentáveis (B), Oportunistas (C) e Deficitários (D).\n"
                "Tabela de preços dinâmica ancorada no custo de reposição em dólar e no índice de barter da saca de soja.\n\n"
                "Resultados Atingidos:\n"
                "Recuperação imediata de 3,5 pontos percentuais de margem EBITDA no primeiro trimestre pós-implantação.\n"
                "Redução do tempo médio de aprovação de alçadas de 5 dias úteis para 4 horas via app comercial."
            )
        }
    ],
    TEST_PROJECT_GAMMA: [
        {
            "id": "doc-gamma-1",
            "name": "Reestruturacao_Malha_Lojas.pptx",
            "content": (
                "# Apresentação: Reestruturacao_Malha_Lojas.pptx\n\n"
                "## [Slide 1]\n"
                "Projeto Varejo 360 · Auditoria de Malha de Lojas\n"
                "Cliente: Rede Varejista com 320 Lojas no Brasil\n\n"
                "---\n\n"
                "## [Slide 2]\n"
                "Resultados da Auditoria Operacional\n"
                "Identificadas 22 lojas operando abaixo do ponto de equilíbrio (breakeven negativo há mais de 18 meses).\n"
                "Canibalização média entre lojas no raio de 3 km identificada em 14% do faturamento da loja secundária.\n\n"
                "---\n\n"
                "## [Slide 3]\n"
                "Plano de Ação e Economia Aprovada\n"
                "Encerramento gradual das 22 unidades deficitárias e devolução de imóveis.\n"
                "Liberação de R$ 45 milhões em capital de giro com redução de estoque estagnado.\n"
                "Meta de Ebitda incremental de R$ 28M no primeiro ano."
            )
        }
    ]
}
