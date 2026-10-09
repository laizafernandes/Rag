# 📊 Relatório Executivo: Estimativa de Custos de API e Projeção de Acervo

**Para:** Felipe & Liderança da Consultoria  
**De:** Time de Engenharia RAG  
**Data:** Sprint 2 (Fase de Fundação & Ingestão)  
**Status:** Validado com 12 Documentos Reais da Operação  

---

## 🎯 Resumo Executivo

O custo de consumo de APIs de IA (LLM e Embeddings) para a indexação no grafo de conhecimento LightRAG e busca vetorial densa é **extremamente baixo**. 
- A indexação dos **12 documentos de teste** custou **menos de 1 centavo de dólar** (~R$ 0,011).
- Indexar um acervo corporativo completo de **2.000 documentos** (cerca de 10.000 páginas) tem um custo único estimado de apenas **US$ 2,99 (~R$ 17,34)** utilizando `gpt-4o-mini` e `text-embedding-3-small`.
- O custo operacional mensal para suportar **10.000 perguntas de usuários** por mês fica em torno de **US$ 6,16 (~R$ 35,70)**.

Isso significa que **a viabilidade financeira do projeto é total**, com margem bruta superior a 99% em relação ao valor cobrado pelo projeto de consultoria.

---

## 1. Custo Real da Indexação dos Documentos de Teste (Sprint 2)

Na Sprint 2, indexamos 12 documentos cobrindo todos os tipos de entidade da ontologia (*Pessoa, Área, Processo, Documento, Norma, Equipamento, Indicador*):

| Componente | Volume Processado | Modelo Utilizado | Custo Unitário (por 1M tokens) | Custo Total (USD) | Custo em Reais (BRL) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Embeddings** | 4.550 tokens | `text-embedding-3-small` (1536 dim) | $0.02 / 1M | $0.000091 | R$ 0,0005 |
| **LLM (Extração de Grafo)** | 5.850 tokens (input) + 1.625 tokens (output) | `gpt-4o-mini` | In: $0.15 / Out: $0.60 | $0.001852 | R$ 0,0108 |
| **TOTAL (12 Documentos)** | **12.025 tokens gerados** | — | — | **$0.001943 USD** | **~R$ 0,011 BRL** |

---

## 2. Projeção de Custos de Ingestão (One-off) para o Acervo do Cliente

Considerando a média padrão da indústria de consultoria:
- **1 documento corporativo médio:** ~5 páginas, ~2.500 tokens de texto (~10.000 caracteres).

| Cenário de Acervo | Nº de Documentos | Páginas Estimadas | Tokens Brutos | Custo com `gpt-4o-mini` (Recomendado) | Custo com `claude-3-5-sonnet` (Premium) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Piloto / MVP** | 100 documentos | ~500 páginas | 250.000 | **US$ 0,15** (~R$ 0,87) | US$ 3,25 (~R$ 18,85) |
| **Setor / Departamento** | 500 documentos | ~2.500 páginas | 1.250.000 | **US$ 0,75** (~R$ 4,34) | US$ 16,25 (~R$ 94,25) |
| **Acervo Corporativo** | 2.000 documentos | ~10.000 páginas | 5.000.000 | **US$ 2,99** (~R$ 17,34) | US$ 65,00 (~R$ 377,00) |
| **Empresa Inteira (Full)** | 10.000 documentos | ~50.000 páginas | 25.000.000 | **US$ 14,95** (~R$ 86,71) | US$ 325,00 (~R$ 1.885,00) |

---

## 3. Custo Recorrente Mensal de Consultas (Queries RAG modo mix)

Cada consulta de usuário aciona a travessia no grafo de ontologia do LightRAG e recupera os trechos mais relevantes do PostgreSQL/pgvector:
- Média de tokens por pergunta: ~30 tokens de embedding, ~2.500 tokens de contexto recuperado e ~400 tokens de resposta sintetizada com fontes.

| Volume Mensal de Consultas | Perfil de Acesso | Custo Mensal (gpt-4o-mini) | Custo Mensal em BRL (Câmbio 5,80) |
| :--- | :--- | :--- | :--- |
| **500 consultas/mês** | Pequena equipe (5 a 10 consultores) | **US$ 0,31** | **R$ 1,79** |
| **2.000 consultas/mês** | Equipe média (20 a 50 usuários) | **US$ 1,23** | **R$ 7,14** |
| **10.000 consultas/mês** | Operação diária intensa | **US$ 6,16** | **R$ 35,70** |
| **50.000 consultas/mês** | Integrações massivas / Claude Desktop MCP | **US$ 30,78** | **R$ 178,52** |

---

## 4. Recomendações Técnicas para a Consultoria

1. **Adotar `gpt-4o-mini` como padrão para Ingestão e Consultas Operacionais:**
   Oferece velocidade de extração instantânea, formatação JSON estrita compatível com a ontologia e um custo 20x menor que modelos de topo.
2. **Reservar `claude-3-5-sonnet` apenas para Auditorias Complexas ou Pareceres Finais:**
   O sistema permite alternar a variável `LLM_MODEL` nas configurações por projeto sem alterar a arquitetura.
3. **Custo de Infraestrutura Fixo:**
   - **Supabase:** Plano Free atende até 500 MB de banco e 1 GB de storage; Plano Pro ($25/mês) atende todo o acervo.
   - **Neo4j AuraDB:** Plano Free tier suporta até 200.000 nós e 400.000 relacionamentos (mais que suficiente para até 1.500 documentos).
