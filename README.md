# Plataforma de RAG com Ontologia para Consultoria

MVP de uma plataforma de Retrieval-Augmented Generation (RAG) potencializada por **Grafos de Conhecimento** (HKUDS LightRAG modo mix) e **Ontologia Específica** para documentos corporativos de consultoria.

---

## 🏛️ Arquitetura do Sistema

```
                      ┌──────────────────────────────────────────────┐
                      │              Claude Desktop / MCP            │
                      └──────────────────────┬───────────────────────┘
                                             │ HTTP Streamable (FastMCP)
                                             ▼
┌──────────────────┐    REST     ┌───────────────────────┐
│ Next.js Frontend ├────────────►│  FastAPI Backend      │
└────────┬─────────┘             └───────────┬───────────┘
         │                                   │
         ▼ Supabase Auth                     ▼ Supabase Storage & DB
┌────────────────────────────────────────────────────────┐
│   Supabase (PostgreSQL + pgvector + RLS + Storage)     │
└────────────────────────────┬───────────────────────────┘
                             │
                             ▼ Ingestão assíncrona (na_fila)
┌────────────────────────────────────────────────────────┐
│                 Worker de Ingestão                     │
│  - Docling (PDF, DOCX, PPTX, TXT, MD com OCR)          │
│  - Ontologia Restrita (Pessoa, Norma, Equipamento...)   │
│  - LightRAG com isolamento hermético por Workspace     │
└────────┬───────────────────────────────────────────────┘
         │
         ▼
┌──────────────────────────┐    ┌────────────────────────┐
│  Neo4j AuraDB (Grafo)    │    │  pgvector (Embeddings) │
└──────────────────────────┘    └────────────────────────┘
```

---

## 🚀 Entregas da Sprint 1 (Fundação)

1. **Repositório Monorepo:**
   - `frontend/`: Next.js 14, Tailwind CSS, Supabase Auth.
   - `backend/`: FastAPI, validação JWT, rotas de projetos, documentos e FastMCP server.
   - `worker/`: Esteira de ingestão Docling + motor LightRAG com ontologia estrita.
   - `docker-compose.yml` e `.env.example`.

2. **Banco de Dados & Storage (Supabase):**
   - Migração SQL completa em `supabase/migrations/20261009000000_init_schema.sql`.
   - Tabelas: `projetos`, `documentos` (status: `na_fila`, `processando`, `pronto`, `erro`), `api_keys`.
   - Row Level Security (RLS) garantindo que cada usuário só acesse seus próprios recursos.
   - Políticas de Supabase Storage para isolamento dos arquivos.

3. **Validação com 5 Documentos do Domínio:**
   - Amostras em `samples/`:
     - `doc1_norma_seguranca.md`: Norma regulamentadora (NR-12, ISO 9001, Caldeira B4).
     - `doc2_procedimento_compras.txt`: POP de Suprimentos e homologação.
     - `doc3_manual_caldeira.md`: Manual operacional de equipamento crítico.
     - `doc4_kpis_operacionais.txt`: Relatório mensal de indicadores e métricas.
     - `doc5_ata_reuniao_diretoria.md`: Ata de diretoria e decisões estratégicas.
   - Script de teste: `python scripts/test_docling_5_docs.py` (5/5 lidos com sucesso).

4. **Teste Isolado do LightRAG (5 Perguntas no Modo Mix):**
   - Script: `python scripts/test_lightrag_5_queries.py` (indexação e respostas contextualizadas).

5. **Pauta da Reunião de Ontologia:**
   - Roteiro de 30 minutos em `REUNIAO_CLIENTE_ONTOLOGIA.md` para alinhamento nos Dias 2/3.

---

## 🔒 Decisão de Isolamento de Projetos no LightRAG

> **Análise Técnica Exigida:**
> 
> No LightRAG HKUDS, com os backends PostgreSQL e Neo4j AuraDB:
> - O PostgreSQL (`PGKVStorage`, `PGVectorStorage`, `PGDocStatusStorage`) implementa particionamento lógico através da coluna `workspace`.
> - O Neo4j AuraDB (plano standard/free com instância única de banco `neo4j`) realiza o isolamento através de labels por workspace (`proj_{project_id}`).
> 
> **Decisão Adotada:**
> Utilizamos uma **instância com namespace/workspace próprio por projeto** (`workspace=f"proj_{clean_project_id}"`). Essa abordagem garante isolamento duplo:
> 1. O LightRAG filtra nativamente por workspace nas consultas vetoriais e no status dos documentos.
> 2. No Neo4j, as travessias de grafo e queries Cypher operam estritamente sobre nós rotulados com o namespace do projeto, impedindo qualquer vazamento de dados entre projetos diferentes da consultoria.

---

## 🛠️ Como Executar Localmente

### Opção 1: Com Docker Compose
```bash
# 1. Copie o arquivo de variáveis
cp .env.example .env

# 2. Suba o Backend e o Worker
docker compose up --build
```
Acesse:
- Backend Swagger: [http://localhost:8000/docs](http://localhost:8000/docs)
- Servidor MCP: [http://localhost:8000/mcp](http://localhost:8000/mcp)
- Healthcheck: [http://localhost:8000/health](http://localhost:8000/health)

### Opção 2: Ambiente Local com Python 3.11
```bash
# Ativar virtualenv
source .venv/bin/activate

# Rodar os testes automatizados
pytest backend/tests/ worker/tests/ -v

# Rodar os testes de aceitação com documentos de amostra
python scripts/test_docling_5_docs.py
python scripts/test_lightrag_5_queries.py

# Iniciar o backend
uvicorn backend.app.main:app --reload --port 8000

# Iniciar o worker (em outro terminal)
python -m worker.app.worker
```

---

## 🧪 Testes Automatizados

O projeto conta com suíte de testes unitários e de integração em `pytest`:
- `backend/tests/test_api_projects.py`: CRUD e RLS de projetos
- `backend/tests/test_api_documents.py`: Upload de arquivo, validação de extensão e enfileiramento
- `backend/tests/test_mcp.py`: Ferramentas do FastMCP server
- `worker/tests/test_doc_parser.py`: Extração com Docling e fallbacks
- `worker/tests/test_rag_engine.py`: Ontologia estrita e isolamento de workspace
- `worker/tests/test_worker_queue.py`: Processamento assíncrono da fila de ingestão

Para rodar todos os testes:
```bash
.venv/bin/pytest -v
```
