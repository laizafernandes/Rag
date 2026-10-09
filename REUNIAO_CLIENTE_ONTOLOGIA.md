# 📋 Pauta de Reunião com o Cliente: Alinhamento de Ontologia (Sprint 1 - Dia 2/3)

**Duração:** 30 minutos  
**Participantes:** Desenvolvedora Líder + Stakeholders / Especialistas de Domínio da Consultoria  
**Objetivo:** Congelar a lista de tipos de entidades e relações chave para a indexação no grafo do LightRAG.

---

## 🎯 Por que esta reunião é crítica?
O LightRAG precisa de tipos de entidade fixos para construir um grafo de conhecimento limpo e direcionado. Sem esse alinhamento, o modelo extrai conceitos genéricos ou difusos, poluindo as respostas e os relacionamentos.

---

## ⏱️ Cronograma da Reunião (30 min)

### 1. Abertura e Contexto (5 min)
- Apresentação rápida do funcionamento do MVP: Como os documentos viram um grafo de conhecimento interconectado.
- Explicar por que limitamos a 7 tipos essenciais no MVP (evitar complexidade de OWL/ontologia formal e manter alta precisão).

### 2. Validação dos Tipos Propostos (15 min)
Apresentar a proposta inicial e validar a relevância para os casos de uso reais da consultoria:

| Tipo Proposto | O que representa | Exemplos no cliente | Decisão (Aprovar / Modificar / Remover) |
| :--- | :--- | :--- | :--- |
| **Pessoa** | Responsáveis, autores, líderes, especialistas | *Ex: Gerente de Operações, Consultor Líder* | [ ] Mantido [ ] Ajustado |
| **Área** | Departamentos, squads, setores | *Ex: Suprimentos, Engenharia, RH* | [ ] Mantido [ ] Ajustado |
| **Processo** | Fluxos de trabalho, metodologias, POPs | *Ex: Homologação de Fornecedores, Auditoria* | [ ] Mantido [ ] Ajustado |
| **Documento** | Políticas, relatórios, atas, contratos | *Ex: Política de Segurança v3, Relatório Anual* | [ ] Mantido [ ] Ajustado |
| **Norma** | Leis, regulamentos, ISOs, compliance | *Ex: ISO 9001, NR-10, LGPD* | [ ] Mantido [ ] Ajustado |
| **Equipamento** | Maquinários, ativos físicos ou sistemas | *Ex: ERP SAP, Prensa Hidráulica P-02* | [ ] Mantido [ ] Ajustado |
| **Indicador** | KPIs, métricas de desempenho, metas | *Ex: SLA de Atendimento, Taxa de Refugo* | [ ] Mantido [ ] Ajustado |

### 3. Principais Relações de Interesse (5 min)
Perguntar: *"Quais perguntas vocês mais precisam responder no dia a dia?"*
Exemplos:
- Quem é o responsável pelo *Processo X*? (`Pessoa` -> `RESPONSAVEL_POR` -> `Processo`)
- Qual *Norma* rege o *Equipamento Y*? (`Equipamento` -> `REGULADO_POR` -> `Norma`)
- Qual *Indicador* mede o sucesso do *Processo Z*? (`Indicador` -> `METRIFICA` -> `Processo`)

### 4. Encerramento e Próximos Passos (5 min)
- Confirmação formal da lista congelada de entidades.
- Solicitação dos 5 documentos representativos (incluindo 1 PDF escaneado/OCR se houver) para os testes de aceitação da Sprint 1.

---

## 📌 Template de Convite (para envio no calendário)
```text
Assunto: [Projeto RAG] Alinhamento dos Tipos de Entidades do Grafo (30 min)
Data sugerida: Dia 2 ou 3 da Sprint 1

Olá time,

Para calibrar o motor de inteligência artificial e grafo de conhecimento (LightRAG) com o vocabulário exato da sua operação, teremos uma rápida sessão de 30 minutos para aprovar os tipos de entidades que o sistema irá extrair automaticamente dos documentos (ex: Pessoa, Processo, Norma, Indicador, etc.).

Pauta:
1. Apresentação do modelo de grafo (5 min)
2. Validação dos 7 tipos de entidades chave (15 min)
3. Casos de perguntas frequentes do negócio (5 min)
4. Definição dos 5 documentos de teste (5 min)
```
