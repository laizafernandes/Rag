# Guia de Passagem Técnica e Operacional — Felipe & Equipe

**Projeto**: Plataforma de RAG com Ontologia para Consultoria  
**Responsável pelo Desenvolvimento**: Laiza Fernandes Guimarães  
**Status**: MVP Completo e Homologado (Sprints 1, 2, 3 e 4 Concluídas)  
**Data**: Outubro/2026  

---

## 1. Visão Geral da Plataforma

A plataforma foi construída especificamente para consultorias corporativas que realizam auditorias industriais, operacionais e de conformidade regulatória. O sistema resolve o problema de busca fragmentada e alucinação de LLMs combinando **Ontologia em Grafo (Neo4j AuraDB)** com **Busca Vetorial Densa (Supabase PgVector)** através do motor **LightRAG** em modo `mix`.

### Principais Capacidades:
1. **Isolamento Absoluto por Projeto**: Cada cliente/projeto possui um namespace e workspace próprio (`proj_<uuid>`). Documentos e grafos de um projeto nunca se misturam a outros.
2. **Ingestão Multiformato com OCR e Áudio/Vídeo**: Leitura de PDFs escaneados, DOCX, PPTX, TXT, MD (via Docling) e transcrição automática de arquivos MP3, WAV, M4A e MP4 (via OpenAI Whisper).
3. **Ontologia Estrita (7 Tipos)**: `Pessoa`, `Área`, `Processo`, `Documento`, `Norma`, `Equipamento`, `Indicador`.
4. **Respostas Fundamentadas com Auditoria de Fontes**: Nenhuma afirmação é feita sem indicar o documento e o trecho correspondente.
5. **Servidor FastMCP Oficial para Claude Desktop**: Expõe 5 ferramentas para assistentes de IA interagirem com o acervo com controle de chaves de API e revogação imediata.
6. **Interface Moderna e Intuitiva**: Next.js 14 com abas de Ingestão, Consulta RAG, Grafo Interativo em SVG e Gerenciamento de Chaves MCP.

---

## 2. Arquitetura da Solução

```
[ Usuário Web / Consultor ]       [ Claude Desktop / Assistentes ]
            │                                     │
    (Next.js 14 / Vercel)              (FastMCP Streamable HTTP)
            │                                     │
            └───────────────┬─────────────────────┘
                            ▼
           [ Backend FastAPI (Railway / Render) ]
            ├─ Autenticação (Supabase Auth / JWT)
            ├─ Middlewares: Rate Limiter (120 req/min) + Logs JSON
            ├─ FastMCP Server (5 ferramentas oficiais)
            ├─ API Keys com Hash SHA-256
            └─ Endpoints de Entidades e Grafo SVG
                            │
            ┌───────────────┴─────────────────────┐
            ▼                                     ▼
    [ Supabase Cloud ]                    [ Neo4j AuraDB ]
     ├─ PostgreSQL (Projetos, Metadados)   └─ Grafo de Conhecimento
     ├─ PgVector (Embeddings 1536d)            (Entidades e Relações)
     ├─ Storage (Bucket 'documentos')
     └─ RLS (Isolamento por Usuário)
            ▲
            │ (Consumo assíncrono da fila)
  [ Worker de Ingestão (Railway / Render) ]
   ├─ Docling Parser (PDF/OCR, DOCX, PPTX)
   ├─ Audio Transcriber (Whisper API para áudio/vídeo)
   └─ LightRAG Engine (Extração ontológica e indexação)
```

---

## 3. Roteiro de Deploy em Produção

### 3.1 Frontend (Vercel)
1. Conecte o repositório GitHub `laizafernandes/Rag` na Vercel.
2. Defina o **Root Directory** como `frontend`.
3. Configure as variáveis de ambiente:
   - `NEXT_PUBLIC_SUPABASE_URL`: `https://<seu-projeto>.supabase.co`
   - `NEXT_PUBLIC_SUPABASE_ANON_KEY`: `<sua-anon-key>`
   - `NEXT_PUBLIC_API_URL`: URL do backend (ex: `https://rag-backend.onrender.com` ou `https://rag-backend.up.railway.app`)
4. O arquivo [frontend/vercel.json](file:///Users/laizafernandesguimaraes/Documents/RAG/frontend/vercel.json) já contém os headers de proteção (`X-Frame-Options`, `X-Content-Type-Options`).

### 3.2 Backend e Worker (Render via Blueprint)
1. No dashboard do Render, clique em **New > Blueprint**.
2. Conecte o repositório `laizafernandes/Rag`.
3. O Render lerá o arquivo [render.yaml](file:///Users/laizafernandesguimaraes/Documents/RAG/render.yaml) e provisionará automaticamente:
   - `rag-backend` (Web Service com Dockerfile)
   - `rag-worker` (Background Worker contínuo)
4. Preencha as credenciais secretas solicitadas no painel do Render (`OPENAI_API_KEY`, `NEO4J_PASSWORD`, etc.).

*(Alternativamente, para o **Railway**, use o arquivo [railway.json](file:///Users/laizafernandesguimaraes/Documents/RAG/railway.json)).*

---

## 4. Variáveis de Ambiente de Produção

Todas as variáveis estão documentadas no [.env.example](file:///Users/laizafernandesguimaraes/Documents/RAG/.env.example). Principais:

| Variável | Finalidade | Exemplo / Valor Padrão |
| :--- | :--- | :--- |
| `ENVIRONMENT` | Identifica ambiente de execução | `production` |
| `MAX_UPLOAD_SIZE_MB` | Limite de upload por documento | `50` |
| `RATE_LIMIT_PER_MINUTE` | Proteção contra abuso na API | `120` |
| `SUPABASE_URL` | Endpoint da API Supabase | `https://xxxx.supabase.co` |
| `SUPABASE_SERVICE_ROLE_KEY` | Chave de administração (Backend/Worker) | `eyJ...` (Manter em segredo) |
| `NEO4J_URI` | Conexão Neo4j AuraDB | `neo4j+s://xxxx.databases.neo4j.io` |
| `OPENAI_API_KEY` | Modelos de Embedding, Síntese e Whisper | `sk-proj-...` |
| `LLM_MODEL` | Modelo padrão de extração | `gpt-4o-mini` |
| `EMBEDDING_MODEL` | Modelo de embedding | `text-embedding-3-small` (1536 dim) |

---

## 5. Resiliência, Segurança e Logs

1. **Proteção de Upload**: Arquivos acima de 50 MB são rejeitados com `HTTP 413 Payload Too Large` tanto no cliente quanto no servidor.
2. **Rate Limiting**: Janela deslizante de 60 segundos limitando requisições abusivas com `HTTP 429 Too Many Requests` e cabeçalho `Retry-After`.
3. **Logs Estruturados**: O middleware [StructuredLoggingMiddleware](file:///Users/laizafernandesguimaraes/Documents/RAG/backend/app/middleware/structured_logging.py) grava eventos em formato JSON contendo `correlation_id`, `method`, `path`, `status_code`, `duration_ms` e `client_ip`.
4. **Tratamento de Erros no Worker**: Se um documento falhar na leitura (arquivo corrompido, formato inválido), o erro detalhado é gravado no campo `erro` da tabela `documentos`, o status muda para `erro` e um botão **Reprocessar** fica disponível na tela para o consultor.

---

## 6. Resultados da Homologação com Acervo Real

O script automatizado [scripts/test_acervo_real_benchmark.py](file:///Users/laizafernandesguimaraes/Documents/RAG/scripts/test_acervo_real_benchmark.py) executou **18 perguntas de auditoria real** contra o acervo de 12 documentos de teste:
- **Taxa de Sucesso**: **100% (18/18 perguntas aprovadas)**
- **Fontes Citadas**: 100% das respostas apontaram os documentos e trechos de origem.
- **Relatório Completo**: Disponível em [RELATORIO_HOMOLOGACAO_ACERVO_REAL.md](file:///Users/laizafernandesguimaraes/Documents/RAG/RELATORIO_HOMOLOGACAO_ACERVO_REAL.md).

---

## 7. Custos de Operação

Conforme documentado em [ESTIMATIVA_CUSTO_API.md](file:///Users/laizafernandesguimaraes/Documents/RAG/ESTIMATIVA_CUSTO_API.md):
- **Custo por Documento Indexado**: ~$0,004 (R$ 0,02).
- **Custo por Pergunta Respondida**: ~$0,001 (menos de R$ 0,01).
- **Projeção para Acervo de 1.000 Documentos**: ~$4,26 (R$ 23,43) para indexação completa.
- **Nível Gratuito / Básico do Supabase + Neo4j Aura Free**: Cobre integralmente a fase de piloto sem custos fixos de infraestrutura.

---

## 8. Como Conectar o Claude Desktop via MCP

Entregue ao cliente o [GUIA_CLAUDE_DESKTOP_MCP.md](file:///Users/laizafernandesguimaraes/Documents/RAG/GUIA_CLAUDE_DESKTOP_MCP.md):
1. O usuário cria uma chave na aba **"Chaves MCP"** do projeto.
2. Copia o bloco JSON gerado.
3. Cola no arquivo `claude_desktop_config.json` e reinicia o Claude Desktop.
4. As 5 ferramentas ficam ativas imediatamente com isolamento garantido por chave.

---

## 9. Procedimento de Suporte e Rollback

- **Rollback de Deploy**: Todas as alterações estão organizadas em commits semânticos rastreáveis na branch `main`. No Render ou Vercel, basta clicar em **Rollback** para qualquer commit anterior em caso de incidente.
- **Suporte Rápido**:
  - Verificar saúde do backend: `GET /health`
  - Checar fila de documentos pendentes: `SELECT count(*) FROM documentos WHERE status = 'na_fila';`
  - Re-executar bateria de testes: `pytest -v` (39 testes).
