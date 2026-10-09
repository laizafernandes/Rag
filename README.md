# Plataforma de RAG com Ontologia para Consultoria

Plataforma de **Retrieval-Augmented Generation (RAG)** potencializada por **Grafos de Conhecimento** (HKUDS LightRAG modo `mix`) e **Ontologia Específica** para auditorias corporativas, laudos e documentos regulatórios.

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
│  - Whisper API (Transcrição de MP3, WAV, M4A, MP4)     │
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

## 🧭 Resumo das Entregas por Sprint

| Sprint | Foco | Status | Principais Entregáveis |
| :--- | :--- | :---: | :--- |
| **Sprint 1** | Fundação | ✅ Concluída | Monorepo (`frontend/`, `backend/`, `worker/`), Supabase RLS, Storage, Neo4j AuraDB e 5 docs de teste. |
| **Sprint 2** | Ingestão e Consulta | ✅ Concluída | Pipeline assíncrono do Worker, Docling com OCR, RAG modo mix com fontes auditadas, isolamento por projeto e relatório de custos. |
| **Sprint 3** | MCP e Interface | ✅ Concluída | Servidor FastMCP com 5 ferramentas oficiais, autenticação por chaves hash SHA-256 e revogação imediata, abas no Next.js (Grafo SVG e Entidades). |
| **Sprint 4** | Produção e Entrega | ✅ Concluída | Middlewares de rate limiting (120 req/min), limite de 50MB (HTTP 413), logs JSON estruturados, áudio/vídeo via Whisper, homologação do acervo real (18 perguntas, 100% aprovado), configs de deploy (Vercel, Render, Railway) e guia de passagem para o Felipe. |

---

## 🏷️ Ontologia Estrita

A plataforma extrai **exclusivamente os 7 tipos de entidade acordados com o cliente**:
- **Pessoa**: Nomes de operadores, consultores, peritos e diretores (ex: *Carlos Souza*, *Roberto Albuquerque*).
- **Área**: Setores da fábrica e departamentos corporativos (ex: *Área de Operações*, *Engenharia*, *Suprimentos*).
- **Processo**: Procedimentos operacionais e rotinas (ex: *Manutenção Preventiva*, *Homologação de Fornecedores*).
- **Documento**: Atas, laudos, manuais e contratos (ex: *Laudo de Inspeção*, *Ata de Diretoria*).
- **Norma**: Regulamentações e normas técnicas (ex: *NR-12*, *NR-13*, *ISO 9001*, *ISO 27001*).
- **Equipamento**: Máquinas e ativos industriais/TI (ex: *Caldeira B4*, *Torno CNC Titan*, *Servidor Dell R740*).
- **Indicador**: Métricas de confiabilidade e desempenho (ex: *OEE Caldeira*, *MTBF*, *MTTR*).

---

## 🚀 Como Rodar Localmente

### 1. Clonar e Configurar Variáveis
```bash
git clone https://github.com/laizafernandes/Rag.git
cd Rag
cp .env.example .env
```

### 2. Subir com Docker Compose
```bash
docker compose up -d --build
```
- **Frontend Next.js**: `http://localhost:3000`
- **Backend FastAPI**: `http://localhost:8000/docs`
- **Servidor FastMCP**: `http://localhost:8000/mcp`

### 3. Rodar a Suíte Completa de Testes
```bash
# Ativar venv e rodar pytest (39 testes cobrindo toda a plataforma)
pytest -v
```

---

## 🔌 Conexão com Assistentes de IA (Claude Desktop via MCP)

O servidor FastMCP expõe 5 ferramentas para assistentes de IA:
1. `listar_projetos`
2. `listar_documentos`
3. `buscar` (RAG mix mode com fontes e trechos)
4. `listar_entidades` (filtro por tipo de ontologia)
5. `ver_entidade` (relações e proveniência de dados)

Consulte o [GUIA_CLAUDE_DESKTOP_MCP.md](GUIA_CLAUDE_DESKTOP_MCP.md) para o passo a passo completo no macOS e Windows.

Para validar o funcionamento do MCP pelo terminal:
```bash
python scripts/test_mcp_client.py
```

---

## 📊 Homologação com o Acervo Real (18 Perguntas)

O script automatizado avaliou o acervo de 12 documentos de teste da consultoria com **100% de precisão e fontes citadas**:
```bash
python scripts/test_acervo_real_benchmark.py
```
O relatório executivo está disponível em [RELATORIO_HOMOLOGACAO_ACERVO_REAL.md](RELATORIO_HOMOLOGACAO_ACERVO_REAL.md).

---

## ☁️ Deploy em Produção

- **Frontend**: Deploy na Vercel utilizando a configuração [frontend/vercel.json](frontend/vercel.json).
- **Backend & Worker**: Deploy no Render via Blueprint [render.yaml](render.yaml) ou no Railway via [railway.json](railway.json).
- **Guia de Passagem Técnica e Operacional**: Consulte o documento [GUIA_PASSAGEM_FELIPE.md](GUIA_PASSAGEM_FELIPE.md).
