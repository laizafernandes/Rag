# Checklist e Procedimentos de Homologação — Pipeline RAG Katalisis

Este documento estabelece o roteiro técnico e o checklist de segurança para a transição dos componentes das **Etapas 1–4** (Chunking Estruturado, Busca Híbrida RRF, Reranking e Síntese Executiva) do ambiente de testes determinístico local para homologação (staging) e produção.

---

## 1. Regras de Segurança e Infraestrutura

- [ ] **Ambiente Isolado (Branch / Staging)**:
  - **NUNCA** aplique migrações ou novos índices diretamente na base de produção.
  - Utilize uma branch de preview do Supabase (`supabase db branch`) ou um projeto de staging dedicado para validar migrações.
- [ ] **Extensão `pgvector` e `unaccent` Habilitadas**:
  - Antes de aplicar `20261016000001_hybrid_search.sql`, confirme que as extensões estão ativas no banco:
    ```sql
    CREATE EXTENSION IF NOT EXISTS vector WITH SCHEMA extensions;
    CREATE EXTENSION IF NOT EXISTS unaccent WITH SCHEMA extensions;
    ```
- [ ] **Governança de Credenciais e Segredos**:
  - A `SUPABASE_SERVICE_ROLE_KEY` deve ser mantida **estritamente em ambiente de backend/worker**. Nunca deve vazar para bundles de frontend (`NEXT_PUBLIC_*`).
  - As requisições de clientes no frontend devem operar apenas com JWT de usuário autenticado (`get_current_user`) e respeitar o Row Level Security (RLS).
  - **Pendência Técnica**: atualizar `supabase-py` para suportar as novas chaves (`sb_secret_...`) antes da descontinuação das chaves legadas pelo Supabase (a versão atual `2.11.0` exige estritamente chaves em formato JWT).
  - **Pendência de CI/CD**: adicionar etapa de CI que aplica todas as migrações do zero num Postgres com pgvector, para detectar erros de SQL que os testes com mocks não pegam.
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
   - Criação de wrapper `immutable_unaccent` com especificação explícita do dicionário (`public.unaccent`::regdictionary) e `search_path = ''`.
   - Criação de índices GIN (`idx_trechos_busca_gin`) e vetorial (`idx_trechos_embedding_hnsw` / `ivfflat`).
   - Criação da função RPC `busca_hibrida_trechos(...)` que executa a fusão Reciprocal Rank Fusion ($k=60$) diretamente no Postgres com schemas qualificados.

---

## 3. Reprocessamento do Acervo Existente e Estimativa de Custo

Como os documentos ingeridos antes desta migração possuem a coluna `embedding` nula (`IS NULL`), é necessário executar a rotina de backfill para gerar os embeddings reais na tabela `trechos`:

- [ ] **Contagem e Recalculo Prévio**:
  - Contar os trechos reais após a ingestão e recalcular a projeção de custo antes de disparar o backfill completo:
    ```sql
    SELECT 
        count(*) AS total_trechos,
        count(*) FILTER (WHERE embedding IS NULL) AS trechos_sem_embedding,
        pg_size_pretty(pg_total_relation_size('public.trechos')) AS tamanho_tabela
    FROM public.trechos;
    ```
- [ ] Executar script de migração/backfill em lote com paginação (`WHERE embedding IS NULL`).
- **Estimativa de Custo com OpenAI `text-embedding-3-small`**:
  - Preço oficial de referência: **\$0,02 por 1.000.000 de tokens**.
  - **Volume Inicial do Piloto (~15.000 trechos)**:
    - *Origem do número*: Projeção baseada nos projetos iniciais piloto da plataforma (conjunto de ~300 a 500 documentos corporativos com média de 30 a 50 slides/páginas por documento, gerando cerca de 15.000 chunks estruturados na tabela `trechos`).
    - Média estimada de 450 tokens por trecho = ~6.750.000 tokens.
    - **Custo total estimado do piloto: ~\$0,14 USD** (menos de R\$ 1,00).
  - **Acervo Histórico Integral (~133 GB $\rightarrow$ 100M tokens)**:
    - *Premissa a ser validada após a Etapa 5 (Triagem de Acervo)*: Conforme a diretriz estratégica da liderança, a triagem do acervo bruto de 133 GB (deduplicação de versões v1/v2/final, exclusão de cópias e catalogação de bases tabulares pesadas em fichas de metadados) deve reduzir o volume para 10.000–15.000 documentos e aproximadamente 100 milhões de tokens úteis.
    - **Esta premissa deve ser obrigatoriamente validada e auditada ao término da Etapa 5**, antes da indexação definitiva.
    - 100.000.000 tokens $\times$ \$0,02 / 1M tokens.
    - **Custo total estimado do acervo total: ~\$2,00 USD** (~R\$ 11,50).
  - *Conclusão*: O custo financeiro de gerar embeddings vetoriais reais para todo o acervo da consultoria é insignificante comparado aos ganhos de precisão e recuperação.

---

## 4. Auditoria de Logs e Verificação de Fallback Determinístico

Para garantir que o ambiente de staging está operando de forma 100% autêntica com as APIs externas:

- [ ] **Monitoramento de Logs**:
  - Inspecionar os logs do backend procurando avisos de nível `WARNING`:
    ```text
    Fallback determinístico ativado: ...
    ```
  - Nenhuma resposta de homologação pode conter o gatilho de fallback.
- [ ] **Auditoria da Flag de API**:
  - Inspecionar as respostas HTTP do endpoint `POST /projects/{project_id}/query`.
  - A propriedade `modo_fallback` no payload JSON deve ser obrigatoriamente `false`.
  - Se `modo_fallback == true`, verificar imediatamente:
    1. Se a variável `OPENAI_API_KEY` foi carregada corretamente pelo container.
    2. Se há créditos/quota disponível na conta da OpenAI.
    3. Se há bloqueios de firewall/DNS impedindo o acesso a `https://api.openai.com`.

---

## 5. Checklist de Validação do Golden Dataset Real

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

---

## 6. Procedimento de Teste de Isolamento Estrito no Staging (Multi-Inquilino e RLS)

Antes de aprovar a homologação, deve-se validar o isolamento ponta a ponta com dois usuários e dois projetos reais:

- [ ] **Configuração do Cenário de Teste**:
  - Criar dois usuários autenticados no Supabase Auth: `usuario_a@katalisis.test` e `usuario_b@katalisis.test`.
  - Criar dois projetos distintos:
    - **Projeto A** (`id_A`): criado por `usuario_a`. Ingerir documento confidencial exclusivo do Projeto A.
    - **Projeto B** (`id_B`): criado por `usuario_b`. Ingerir documento confidencial exclusivo do Projeto B.
- [ ] **Teste 1: Acesso Anônimo (Sem JWT)**:
  - Executar chamada REST na tabela `trechos` e na RPC `match_trechos_hybrid`:
    ```bash
    curl -H "apikey: $SUPABASE_ANON_KEY" "$SUPABASE_URL/rest/v1/rpc/match_trechos_hybrid"
    ```
  - **Critério de Sucesso**: Retorno `401 Unauthorized` ou erro de permissão. Zero trechos retornados.
- [ ] **Teste 2: Tentativa de Acesso Cruzado via Rota Backend (`POST /projects/{id_B}/query`)**:
  - `usuario_a` tenta consultar o Projeto B enviando seu JWT de usuário autenticado no cabeçalho `Authorization: Bearer <jwt_usuario_a>`.
  - **Critério de Sucesso**: O backend barra a requisição na camada de autorização (`verify_project_ownership`) retornando `HTTP 404 Not Found` ("Projeto não encontrado ou acesso não autorizado"). Nenhuma busca é executada.
- [ ] **Teste 3: Tentativa de Acesso Cruzado Direto via RPC PostgREST (Bypass do Backend)**:
  - `usuario_a` chama a RPC `match_trechos_hybrid` diretamente via PostgREST com seu JWT de `usuario_a`, passando o parâmetro `p_projeto_id = id_B`:
    ```bash
    curl -X POST "$SUPABASE_URL/rest/v1/rpc/match_trechos_hybrid" \
      -H "apikey: $SUPABASE_ANON_KEY" \
      -H "Authorization: Bearer <jwt_usuario_a>" \
      -H "Content-Type: application/json" \
      -d '{"p_projeto_id": "<id_B>", "p_query": "segredo"}'
    ```
  - **Critério de Sucesso**: Como a função opera como `SECURITY INVOKER`, o Postgres aplica o RLS da tabela `trechos`. Como `is_member(id_B)` retorna `false` para `usuario_a`, o Postgres retorna uma lista vazia `[]`. Zero vazamento de dados.
