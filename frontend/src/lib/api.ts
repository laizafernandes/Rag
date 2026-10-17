import { supabase } from "./supabase";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

async function getAuthHeaders(): Promise<HeadersInit> {
  const { data: { session } } = await supabase.auth.getSession();
  const token = session?.access_token;
  return {
    "Authorization": token ? `Bearer ${token}` : "Bearer mock-dev-token",
  };
}

export async function fetchProjects() {
  const headers = await getAuthHeaders();
  const res = await fetch(`${API_BASE_URL}/projects`, {
    headers: {
      ...headers,
      "Content-Type": "application/json",
    },
  });
  if (!res.ok) throw new Error("Falha ao carregar projetos");
  return res.json();
}

export async function createProject(nome: string, descricao?: string) {
  const headers = await getAuthHeaders();
  const res = await fetch(`${API_BASE_URL}/projects`, {
    method: "POST",
    headers: {
      ...headers,
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ nome, descricao }),
  });
  if (!res.ok) throw new Error("Falha ao criar projeto");
  return res.json();
}

export async function fetchProject(projectId: string) {
  const headers = await getAuthHeaders();
  const res = await fetch(`${API_BASE_URL}/projects/${projectId}`, {
    headers: {
      ...headers,
      "Content-Type": "application/json",
    },
  });
  if (!res.ok) throw new Error("Falha ao carregar detalhes do projeto");
  return res.json();
}

export async function fetchDocuments(projectId: string) {
  const headers = await getAuthHeaders();
  const res = await fetch(`${API_BASE_URL}/projects/${projectId}/documents`, {
    headers: {
      ...headers,
      "Content-Type": "application/json",
    },
  });
  if (!res.ok) throw new Error("Falha ao listar documentos");
  return res.json();
}

export async function uploadDocument(projectId: string, file: File) {
  const headers = await getAuthHeaders();
  const formData = new FormData();
  formData.append("file", file);

  const res = await fetch(`${API_BASE_URL}/projects/${projectId}/documents/upload`, {
    method: "POST",
    headers: {
      ...headers,
    },
    body: formData,
  });

  if (!res.ok) {
    const errorData = await res.json().catch(() => ({ detail: "Erro desconhecido" }));
    throw new Error(errorData.detail || "Falha no upload do arquivo");
  }
  return res.json();
}

export async function queryProject(projectId: string, query: string, mode: string = "mix") {
  const headers = await getAuthHeaders();
  const res = await fetch(`${API_BASE_URL}/projects/${projectId}/query`, {
    method: "POST",
    headers: {
      ...headers,
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ query, mode }),
  });
  if (!res.ok) throw new Error("Falha ao consultar o projeto");
  return res.json();
}

export async function retryDocument(projectId: string, documentId: string) {
  const headers = await getAuthHeaders();
  const res = await fetch(`${API_BASE_URL}/projects/${projectId}/documents/${documentId}/retry`, {
    method: "POST",
    headers: {
      ...headers,
      "Content-Type": "application/json",
    },
  });
  if (!res.ok) throw new Error("Falha ao reenviar documento para a fila");
  return res.json();
}

export async function deleteDocument(projectId: string, documentId: string) {
  const headers = await getAuthHeaders();
  const res = await fetch(`${API_BASE_URL}/projects/${projectId}/documents/${documentId}`, {
    method: "DELETE",
    headers: {
      ...headers,
    },
  });
  if (!res.ok) throw new Error("Falha ao excluir documento do projeto");
  return true;
}

export async function fetchApiKeys(projectId: string) {
  const headers = await getAuthHeaders();
  const res = await fetch(`${API_BASE_URL}/projects/${projectId}/api-keys`, {
    headers: {
      ...headers,
      "Content-Type": "application/json",
    },
  });
  if (!res.ok) throw new Error("Falha ao carregar chaves de API");
  return res.json();
}

export async function createApiKey(projectId: string, nome?: string) {
  const headers = await getAuthHeaders();
  const res = await fetch(`${API_BASE_URL}/projects/${projectId}/api-keys`, {
    method: "POST",
    headers: {
      ...headers,
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ nome: nome || "Chave Claude Desktop" }),
  });
  if (!res.ok) throw new Error("Falha ao gerar nova chave de API");
  return res.json();
}

export async function revokeApiKey(projectId: string, keyId: string) {
  const headers = await getAuthHeaders();
  const res = await fetch(`${API_BASE_URL}/projects/${projectId}/api-keys/${keyId}`, {
    method: "DELETE",
    headers: {
      ...headers,
    },
  });
  if (!res.ok) throw new Error("Falha ao revogar chave de API");
  return true;
}

export async function fetchEntities(projectId: string, tipo?: string) {
  const headers = await getAuthHeaders();
  const url = tipo
    ? `${API_BASE_URL}/projects/${projectId}/entities?tipo=${encodeURIComponent(tipo)}`
    : `${API_BASE_URL}/projects/${projectId}/entities`;
  const res = await fetch(url, {
    headers: {
      ...headers,
      "Content-Type": "application/json",
    },
  });
  if (!res.ok) throw new Error("Falha ao carregar entidades da ontologia");
  return res.json();
}

export async function fetchEntityDetail(projectId: string, entityName: string) {
  const headers = await getAuthHeaders();
  const res = await fetch(`${API_BASE_URL}/projects/${projectId}/entities/${encodeURIComponent(entityName)}`, {
    headers: {
      ...headers,
      "Content-Type": "application/json",
    },
  });
  if (!res.ok) throw new Error("Falha ao carregar detalhes da entidade");
  return res.json();
}

export async function fetchGraphVisualization(projectId: string) {
  const headers = await getAuthHeaders();
  const res = await fetch(`${API_BASE_URL}/projects/${projectId}/entities/graph/visualization`, {
    headers: {
      ...headers,
      "Content-Type": "application/json",
    },
  });
  if (!res.ok) throw new Error("Falha ao carregar visualização do grafo");
  return res.json();
}

export const api = {
  async get(path: string) {
    const headers = await getAuthHeaders();
    const url = path.startsWith("http") ? path : `${API_BASE_URL}${path}`;
    const res = await fetch(url, {
      headers: { ...headers, "Content-Type": "application/json" },
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: "Erro na requisição" }));
      throw new Error(err.detail || "Erro na requisição");
    }
    return res.json();
  },

  async post(path: string, body?: any) {
    const headers = await getAuthHeaders();
    const url = path.startsWith("http") ? path : `${API_BASE_URL}${path}`;
    const res = await fetch(url, {
      method: "POST",
      headers: { ...headers, "Content-Type": "application/json" },
      body: body ? JSON.stringify(body) : undefined,
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: "Erro na requisição" }));
      throw new Error(err.detail || "Erro na requisição");
    }
    return res.json();
  },

  async put(path: string, body?: any) {
    const headers = await getAuthHeaders();
    const url = path.startsWith("http") ? path : `${API_BASE_URL}${path}`;
    const res = await fetch(url, {
      method: "PUT",
      headers: { ...headers, "Content-Type": "application/json" },
      body: body ? JSON.stringify(body) : undefined,
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: "Erro na requisição" }));
      throw new Error(err.detail || "Erro na requisição");
    }
    return res.json();
  },

  async patch(path: string, body?: any) {
    const headers = await getAuthHeaders();
    const url = path.startsWith("http") ? path : `${API_BASE_URL}${path}`;
    const res = await fetch(url, {
      method: "PATCH",
      headers: { ...headers, "Content-Type": "application/json" },
      body: body ? JSON.stringify(body) : undefined,
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: "Erro na requisição" }));
      throw new Error(err.detail || "Erro na requisição");
    }
    return res.json();
  },

  async delete(path: string) {
    const headers = await getAuthHeaders();
    const url = path.startsWith("http") ? path : `${API_BASE_URL}${path}`;
    const res = await fetch(url, {
      method: "DELETE",
      headers: { ...headers, "Content-Type": "application/json" },
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: "Erro na requisição" }));
      throw new Error(err.detail || "Erro na requisição");
    }
    return res.json();
  },
};

// --- APRESENTAÇÕES EXECUTIVAS (PPTX & JEV) ---
export async function fetchDeckTemplates() {
  const headers = await getAuthHeaders();
  const res = await fetch(`${API_BASE_URL}/templates/decks`, {
    headers: { ...headers, "Content-Type": "application/json" },
  });
  if (!res.ok) throw new Error("Falha ao listar templates de apresentações");
  return res.json();
}

export async function generateDeck(
  projectId: string,
  presentationType: string,
  options?: {
    baseDeckId?: string;
    weekNumber?: number;
    focusAreas?: string[];
    customInstructions?: string;
    targetAudience?: string;
    financialModelMode?: string;
  }
) {
  const headers = await getAuthHeaders();
  const res = await fetch(`${API_BASE_URL}/projetos/${projectId}/decks/gerar`, {
    method: "POST",
    headers: { ...headers, "Content-Type": "application/json" },
    body: JSON.stringify({
      presentation_type: presentationType,
      base_deck_id: options?.baseDeckId,
      week_number: options?.weekNumber,
      focus_areas: options?.focusAreas,
      custom_instructions: options?.customInstructions,
      target_audience: options?.targetAudience,
      financial_model_mode: options?.financialModelMode || "auto",
    }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: "Falha na geração do deck" }));
    throw new Error(err.detail || "Falha na geração do deck");
  }
  return res.json();
}

export async function fetchProjectDecks(projectId: string) {
  const headers = await getAuthHeaders();
  const res = await fetch(`${API_BASE_URL}/projetos/${projectId}/decks`, {
    headers: { ...headers, "Content-Type": "application/json" },
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: "Falha ao listar apresentações do projeto" }));
    throw new Error(err.detail || "Falha ao listar apresentações do projeto");
  }
  return res.json();
}

export async function fetchDeckDetail(projectId: string, deckId: string) {
  const headers = await getAuthHeaders();
  const res = await fetch(`${API_BASE_URL}/projetos/${projectId}/decks/${deckId}`, {
    headers: { ...headers, "Content-Type": "application/json" },
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: "Falha ao carregar apresentação" }));
    throw new Error(err.detail || "Falha ao carregar apresentação");
  }
  return res.json();
}

export function getDeckDownloadUrl(projectId: string, deckId: string): string {
  return `${API_BASE_URL}/projetos/${projectId}/decks/${deckId}/download`;
}

export async function downloadDeckFile(
  projectId: string,
  deckId: string,
  defaultFilename: string = `Katalisis_Apresentacao_${deckId.slice(0, 8)}.pptx`
): Promise<void> {
  const headers = await getAuthHeaders();
  const res = await fetch(`${API_BASE_URL}/projetos/${projectId}/decks/${deckId}/download`, {
    method: "GET",
    headers,
  });

  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: "Falha no download da apresentação" }));
    throw new Error(err.detail || `Erro ${res.status} ao baixar apresentação.`);
  }

  // Extrair nome de arquivo do header Content-Disposition se fornecido pelo backend
  let filename = defaultFilename;
  const disposition = res.headers.get("Content-Disposition");
  if (disposition && disposition.includes("filename=")) {
    const match = disposition.match(/filename=["']?([^"';]+)["']?/);
    if (match && match[1]) {
      filename = match[1];
    }
  }

  const blob = await res.blob();
  const blobUrl = window.URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = blobUrl;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  window.URL.revokeObjectURL(blobUrl);
  document.body.removeChild(a);
}

export async function deleteDeck(projectId: string, deckId: string) {
  const headers = await getAuthHeaders();
  const res = await fetch(`${API_BASE_URL}/projetos/${projectId}/decks/${deckId}`, {
    method: "DELETE",
    headers: { ...headers, "Content-Type": "application/json" },
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: "Falha ao excluir apresentação" }));
    throw new Error(err.detail || "Falha ao excluir apresentação");
  }
  return res.json();
}

export async function migrateLegacyDeck(projectId: string, deckId: string) {
  const headers = await getAuthHeaders();
  const res = await fetch(`${API_BASE_URL}/projetos/${projectId}/decks/${deckId}/migrar-storage`, {
    method: "POST",
    headers: { ...headers, "Content-Type": "application/json" },
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: "Falha ao migrar apresentação para o Storage" }));
    throw new Error(err.detail || "Falha ao migrar apresentação para o Storage");
  }
  return res.json();
}

export async function updateDeckStatus(
  projectId: string,
  deckId: string,
  status: string,
  notes?: string
) {
  const headers = await getAuthHeaders();
  const res = await fetch(`${API_BASE_URL}/projetos/${projectId}/decks/${deckId}/status`, {
    method: "PATCH",
    headers: { ...headers, "Content-Type": "application/json" },
    body: JSON.stringify({ status, notes }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: "Falha ao atualizar status da apresentação" }));
    throw new Error(err.detail || "Falha ao atualizar status da apresentação");
  }
  return res.json();
}

export async function fetchDeckHistory(projectId: string, deckId: string) {
  const headers = await getAuthHeaders();
  const res = await fetch(`${API_BASE_URL}/projetos/${projectId}/decks/${deckId}/historico`, {
    headers: { ...headers, "Content-Type": "application/json" },
  });
  if (!res.ok) throw new Error("Falha ao carregar histórico da apresentação");
  return res.json();
}

export async function unpublishAcervoProject(projectId: string) {
  const headers = await getAuthHeaders();
  const res = await fetch(`${API_BASE_URL}/projetos/${projectId}/encerramento/despublicar`, {
    method: "POST",
    headers: { ...headers, "Content-Type": "application/json" },
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: "Falha ao despublicar projeto do acervo" }));
    throw new Error(err.detail || "Falha ao despublicar projeto do acervo");
  }
  return res.json();
}

export async function fetchAcervoDocuments(acervoId: string) {
  const headers = await getAuthHeaders();
  const res = await fetch(`${API_BASE_URL}/acervo/projetos/${acervoId}/documentos`, {
    headers: { ...headers, "Content-Type": "application/json" },
  });
  if (!res.ok) throw new Error("Falha ao listar documentos do acervo");
  return res.json();
}

export async function fetchAuditLogs(params: Record<string, any> = {}) {
  const headers = await getAuthHeaders();
  const searchParams = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== "") {
      searchParams.append(k, String(v));
    }
  });
  const res = await fetch(`${API_BASE_URL}/admin/audit-logs?${searchParams.toString()}`, {
    headers: { ...headers, "Content-Type": "application/json" },
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: "Falha ao carregar trilha de auditoria" }));
    throw new Error(err.detail || "Falha ao carregar trilha de auditoria");
  }
  return res.json();
}

export async function fetchAuditStatistics() {
  const headers = await getAuthHeaders();
  const res = await fetch(`${API_BASE_URL}/admin/audit-logs/estatisticas`, {
    headers: { ...headers, "Content-Type": "application/json" },
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: "Falha ao carregar estatísticas de auditoria" }));
    throw new Error(err.detail || "Falha ao carregar estatísticas de auditoria");
  }
  return res.json();
}

export async function exportAuditLogsCsv(params: Record<string, any> = {}) {
  const headers = await getAuthHeaders();
  const searchParams = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== "") {
      searchParams.append(k, String(v));
    }
  });
  const res = await fetch(`${API_BASE_URL}/admin/audit-logs/export?${searchParams.toString()}`, {
    headers,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: "Falha ao exportar auditoria em CSV" }));
    throw new Error(err.detail || "Falha ao exportar auditoria em CSV");
  }
  return res.blob();
}

export async function fetchSecurityAlerts(params: Record<string, any> = {}) {
  const headers = await getAuthHeaders();
  const searchParams = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== "") {
      searchParams.append(k, String(v));
    }
  });
  const res = await fetch(`${API_BASE_URL}/admin/alerts?${searchParams.toString()}`, {
    headers: { ...headers, "Content-Type": "application/json" },
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: "Falha ao carregar alertas operacionais" }));
    throw new Error(err.detail || "Falha ao carregar alertas operacionais");
  }
  return res.json();
}

export async function updateAlertStatus(alertId: number, status: string, notas?: string) {
  const headers = await getAuthHeaders();
  const res = await fetch(`${API_BASE_URL}/admin/alerts/${alertId}/status`, {
    method: "PATCH",
    headers: { ...headers, "Content-Type": "application/json" },
    body: JSON.stringify({ status, notas }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: "Falha ao atualizar status do alerta" }));
    throw new Error(err.detail || "Falha ao atualizar status do alerta");
  }
  return res.json();
}

export async function fetchReconciliationReport(projectId?: string) {
  const headers = await getAuthHeaders();
  const url = projectId 
    ? `${API_BASE_URL}/admin/reconciliation?projeto_id=${projectId}`
    : `${API_BASE_URL}/admin/reconciliation`;
  const res = await fetch(url, {
    headers: { ...headers, "Content-Type": "application/json" },
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: "Falha ao executar reconciliação operacional" }));
    throw new Error(err.detail || "Falha ao executar reconciliação operacional");
  }
  return res.json();
}

