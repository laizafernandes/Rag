# Checklist e Procedimentos de Homologação — Pipeline RAG Katalisis

Este documento estabelece o roteiro técnico e o checklist de segurança para a transição dos componentes das **Etapas 1–4** (Chunking Estruturado, Busca Híbrida RRF, Reranking e Síntese Executiva) do ambiente de testes determinístico local para homologação (staging) e produção.

---

## 1. Regras de Segurança e Infraestrutura

- [ ] **Ambiente Isolado (Branch / Staging)**:
  - **NUNCA** aplique migrações ou novos índices diretamente na base de produção.
  - Utilize uma branch de preview do Supabase (`supabase db branch`) ou um projeto de staging dedicado para validar migrações.
- [ ] **Extensão `pgvector` Habilitada**:
  - Antes de aplicar `20261016000001_hybrid_search.sql`, confirme que a extensão `vector` está ativa no banco:
    ```sql
    CREATE EXTENSION IF NOT EXISTS vector WITH SCHEMA extensions;
    ```
- [ ] **Governança de Credenciais e Segredos**:
  - A `SUPABASE_SERVICE_ROLE_KEY` deve ser mantida **estritamente em ambiente de backend/worker**. Nunca deve vazar para bundles de frontend (`NEXT_PUBLIC_*`).
  - As requisições de clientes no frontend devem operar apenas com JWT de usuário autenticado (`get_current_user`) e respeitar o Row Level Security (RLS).
- [ ] **Políticas de RLS na tabela `trechos`**:
  - Valide se as políticas de RLS garantem o isolamento rigoroso por projeto:
    - Leitura/escrita permitida apenas quando o usuário autenticado for membro do projeto (`projetos_usuarios.usuario_id = auth.uid()`).
    - Service role possui bypass autorizado para as rotinas de ingestão em lote do worker.

---

## 2. Sequência de Aplicação das Migrações SQL

Execute as migrações na ordem estrita:

1. **`supabase/migrations/20261016000000_trechos_chunking.sql`**:
   - Criação/adequação da tabela `trechos`.
   - Adição das colunas de rastreabilidade: `chunk_index`, `local`, `tipo_conteudo`, `documento_versao`, `metadados` (JSONB).
   - Definição de índices por `(projeto_id, documento_id)` e policies RLS.

2. **`supabase/migrations/20261016000001_hybrid_search.sql`**:
   - Adição da coluna vetorial `embedding vector(1536)`.
   - Adição da coluna gerada de busca textual `busca tsvector` em português (`portuguese`).
   - Criação de índices GIN (`idx_trechos_busca_fts`) e vetorial (`idx_trechos_embedding_hnsw` / `ivfflat`).
   - Criação da função RPC `busca_hibrida_trechos(...)` que executa a fusão Reciprocal Rank Fusion ($k=60$) diretamente no Postgres.

---

## 3. Checklist de Validação do Golden Dataset Real

- [ ] Configurar `.env` no ambiente de staging com credenciais ativas:
  - `OPENAI_API_KEY=sk-proj-...`
  - `SUPABASE_URL=https://<project-ref>.supabase.co`
  - `SUPABASE_SERVICE_ROLE_KEY=eyJh...`
- [ ] Ingestão inicial de documentos de teste nos projetos Alpha, Beta e Gamma.
- [ ] Executar o script de validação real:
  ```bash
  python scripts/eval_golden_real.py
  ```
- [ ] Comparar métricas reais vs baseline simulado:
  - **Fidelidade factual** esperada: $\ge 75\%$ (com `gpt-4o-mini`).
  - **Recall@K**: $\ge 0.85$ (com embeddings reais `text-embedding-3-small`).
  - **Acurácia de citação**: $100\%$ das respostas contendo `[Documento - Local]`.
  - **Acurácia de recusa**: $100\%$ de recusa em perguntas sem dados indexados.
  - **Latência média**: $\le 1.800$ ms com streaming ou geração de síntese.
