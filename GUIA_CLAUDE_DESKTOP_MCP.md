# Guia de Integração: Claude Desktop + Servidor FastMCP

Este guia orienta o cliente e a equipe da consultoria na conexão do **Claude Desktop** à plataforma de RAG com Ontologia via **Model Context Protocol (MCP)**.

---

## 1. O que o Claude Desktop ganha com essa conexão?

O assistente Claude passa a ter acesso direto a **5 ferramentas oficiais** especializadas no projeto de consultoria:

| Ferramenta MCP | Finalidade |
| :--- | :--- |
| `listar_projetos` | Descobre quais projetos de consultoria estão acessíveis e seus IDs. |
| `listar_documentos` | Lista os documentos indexados (manuais, laudos, contratos) e seus status. |
| `buscar` | Realiza consultas no modo **LightRAG mix** (grafo + vetor) e retorna resposta com **fontes auditadas**. |
| `listar_entidades` | Filtra entidades da ontologia (`Pessoa`, `Área`, `Processo`, `Documento`, `Norma`, `Equipamento`, `Indicador`). |
| `ver_entidade` | Inspeciona conexões da entidade (ex: quem opera, qual norma regulamenta) e os documentos de origem. |

---

## 2. Passo a Passo de Configuração

### Passo 1: Obter a Chave de API do Projeto na Plataforma Web
1. Acesse o frontend da plataforma em `http://localhost:3000` (ou na URL de produção).
2. Abra o projeto desejado.
3. Clique na aba **"Chaves MCP (Claude)"**.
4. Clique em **"Nova Chave MCP"**, dê um nome descritivo (ex: *Claude Desktop Laiza Mac*) e confirme.
5. Copie a chave secreta gerada (formato: `onto_live_...`). **Guarde-a com segurança, pois ela não será exibida novamente.**

---

### Passo 2: Localizar o arquivo de configuração do Claude Desktop

O arquivo de configuração chama-se `claude_desktop_config.json`:

- **macOS:**
  `~/Library/Application Support/Claude/claude_desktop_config.json`
  *(Atalho no Terminal: `nano ~/Library/Application\ Support/Claude/claude_desktop_config.json`)*

- **Windows:**
  `%APPDATA%\Claude\claude_desktop_config.json`

---

### Passo 3: Inserir a configuração MCP

Edite ou crie o `claude_desktop_config.json` adicionando o servidor de RAG:

#### Opção A: Conexão via FastMCP Streamable HTTP (Recomendado)
```json
{
  "mcpServers": {
    "consultoria-rag": {
      "command": "npx",
      "args": [
        "-y",
        "mcp-remote-client",
        "http://localhost:8000/mcp"
      ],
      "env": {
        "MCP_PROJECT_ID": "<SEU_ID_DO_PROJETO>",
        "MCP_API_KEY": "<SUA_CHAVE_ONTO_LIVE_...>"
      }
    }
  }
}
```

#### Opção B: Conexão direta via Python (Ambiente Local/Docker)
```json
{
  "mcpServers": {
    "consultoria-rag": {
      "command": "/Users/laizafernandesguimaraes/Documents/RAG/.venv/bin/python",
      "args": [
        "-m",
        "backend.app.mcp_server"
      ],
      "env": {
        "PROJECT_ID": "<SEU_ID_DO_PROJETO>",
        "API_KEY": "<SUA_CHAVE_ONTO_LIVE_...>"
      }
    }
  }
}
```

> **Dica:** Na própria tela de Chaves MCP da plataforma, há um botão **"Copiar Config JSON"** que já gera o bloco acima com o ID do seu projeto preenchido.

---

### Passo 4: Reiniciar o Claude Desktop

1. Feche completamente o Claude Desktop (`Cmd + Q` no Mac ou feche pela bandeja no Windows).
2. Abra o Claude Desktop novamente.
3. No canto inferior direito da caixa de chat, observe o ícone de martelo (Ferramentas MCP) indicando `consultoria-rag (5 tools)`.

---

## 3. Exemplos de Perguntas para Testar no Claude Desktop

### Exemplo 1: Busca com Citação de Fontes
> *"Claude, consulte o projeto de auditoria e me informe: quais são os procedimentos e restrições para a inicialização da Caldeira B4? Cite os documentos e trechos de onde você extraiu isso."*

O Claude invocará automaticamente a ferramenta `buscar(project_id, pergunta)` e responderá fundamentado nos laudos e manuais.

---

### Exemplo 2: Exploração Ontológica
> *"Quais normas e equipamentos estão cadastrados no grafo deste projeto?"*

O Claude invocará `listar_entidades(project_id, tipo="Norma")` e `listar_entidades(project_id, tipo="Equipamento")`.

---

### Exemplo 3: Rastreamento de Relações e Responsabilidades
> *"Quem é a pessoa responsável por operar a Caldeira B4 e quais são as normas vinculadas a esse processo?"*

O Claude invocará `ver_entidade(project_id, nome_entidade="Caldeira B4")` e explicará a rede de relações direcionadas.

---

## 4. Segurança e Revogação Imediata

- Cada chave de API é gravada como **hash SHA-256** no banco de dados Supabase (`api_keys`).
- Se um analista perder o acesso ou uma máquina for descontinuada:
  1. Acesse a aba **"Chaves MCP"** na plataforma web.
  2. Clique em **"Revogar"** ao lado da chave.
  3. No mesmo segundo, todas as requisições subsequentes do Claude Desktop com essa chave serão rejeitadas com erro `403 / Acesso negado: API Key inválida ou revogada`.

---

## 5. Validação Automatizada

Para testar o funcionamento das 5 ferramentas sem precisar abrir o Claude Desktop, execute o simulador incluído no repositório:

```bash
python scripts/test_mcp_client.py
```
Saída esperada:
```
=================================================================
  TODAS AS 5 FERRAMENTAS MCP FORAM VALIDADAS COM SUCESSO! 🚀
  Isolamento, fontes auditadas e autenticação por chave 100% OK.
=================================================================
```
