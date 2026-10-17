"use client";

import { useEffect, useState, useCallback, Suspense } from "react";
import { useParams, useSearchParams } from "next/navigation";
import Link from "next/link";
import {
  ArrowLeft,
  Send,
  Sparkles,
  Loader2,
  Bot,
  BookOpen,
  Tag,
  Files,
  Share2,
  Key,
  Layers,
  HelpCircle,
  ShieldAlert,
  Presentation,
} from "lucide-react";
import FileUploader from "@/components/FileUploader";
import DocumentList, { DocumentItem } from "@/components/DocumentList";
import GraphVisualizer from "@/components/GraphVisualizer";
import EntityExplorer from "@/components/EntityExplorer";
import ApiKeyManager from "@/components/ApiKeyManager";
import EncerramentoPanel from "@/components/EncerramentoPanel";
import DeckGeneratorPanel from "@/components/DeckGeneratorPanel";
import {
  fetchProject,
  fetchDocuments,
  queryProject,
  retryDocument,
  deleteDocument,
} from "@/lib/api";

type TabType = "docs" | "query" | "decks" | "graph" | "mcp" | "encerramento";

export default function ProjectDetailsPage() {
  const params = useParams();
  const searchParams = useSearchParams();
  const projectId = params?.id as string;
  const initialTab = (searchParams?.get("tab") as TabType) || "docs";

  const [activeTab, setActiveTab] = useState<TabType>(
    ["docs", "query", "decks", "graph", "mcp", "encerramento"].includes(initialTab) ? initialTab : "docs"
  );
  const [project, setProject] = useState<any>(null);
  const [documents, setDocuments] = useState<DocumentItem[]>([]);
  const [loadingDocs, setLoadingDocs] = useState(true);
  const [queryInput, setQueryInput] = useState("");
  const [queryLoading, setQueryLoading] = useState(false);
  const [queryResult, setQueryResult] = useState<any>(null);
  const [error, setError] = useState<string | null>(null);

  const loadProjectData = useCallback(async () => {
    if (!projectId) return;
    try {
      const proj = await fetchProject(projectId);
      setProject(proj);
    } catch (err: any) {
      setError(err.message || "Erro ao carregar detalhes do projeto");
    }
  }, [projectId]);

  const loadDocuments = useCallback(async () => {
    if (!projectId) return;
    setLoadingDocs(true);
    try {
      const data = await fetchDocuments(projectId);
      setDocuments(data.documentos || []);
    } catch (err: any) {
      console.error(err);
    } finally {
      setLoadingDocs(false);
    }
  }, [projectId]);

  useEffect(() => {
    loadProjectData();
    loadDocuments();

    // Polling a cada 4s para atualizar status de processamento de documentos
    const interval = setInterval(() => {
      loadDocuments();
    }, 4000);

    return () => clearInterval(interval);
  }, [loadProjectData, loadDocuments]);

  const handleRetryDocument = async (docId: string) => {
    try {
      await retryDocument(projectId, docId);
      await loadDocuments();
    } catch (err: any) {
      alert(`Erro ao reprocessar: ${err.message}`);
    }
  };

  const handleDeleteDocument = async (docId: string) => {
    try {
      await deleteDocument(projectId, docId);
      await loadDocuments();
    } catch (err: any) {
      alert(`Erro ao excluir: ${err.message}`);
    }
  };

  const handleQuery = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!queryInput.trim()) return;

    setQueryLoading(true);
    setQueryResult(null);
    try {
      const res = await queryProject(projectId, queryInput, "mix");
      setQueryResult(res);
    } catch (err: any) {
      setQueryResult({
        resposta: `Erro ao realizar consulta: ${err.message}`,
        fontes: [],
      });
    } finally {
      setQueryLoading(false);
    }
  };

  const tabs: { id: TabType; label: string; icon: any; count?: number }[] = [
    { id: "docs", label: "Documentos & Ingestão", icon: Files, count: documents.length },
    { id: "query", label: "Consulta RAG", icon: Sparkles },
    { id: "decks", label: "Decks Executivos (PPTX)", icon: Presentation },
    { id: "graph", label: "Grafo & Ontologia", icon: Share2 },
    { id: "mcp", label: "Chaves MCP (Claude)", icon: Key },
    { id: "encerramento", label: "Encerramento & Acervo (Líder)", icon: ShieldAlert },
  ];

  return (
    <div className="space-y-6">
      {/* Header com Navegação */}
      <div>
        <Link
          href="/projects"
          className="inline-flex items-center space-x-1 text-xs font-semibold text-text-secondary hover:text-text-primary mb-3 transition"
        >
          <ArrowLeft className="w-3.5 h-3.5" />
          <span>Voltar para Lista de Projetos</span>
        </Link>
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold text-text-primary tracking-tight">
              {project ? project.nome : "Carregando..."}
            </h1>
            <p className="text-sm text-text-secondary mt-1">
              {project?.descricao || "Base de conhecimento e ontologia isolada."}
            </p>
          </div>
          <div className="flex items-center space-x-2">
            <span className="text-xs bg-tag-bg text-brand-navy-700 px-3 py-1 rounded-full font-medium border border-border flex items-center space-x-1.5">
              <Layers className="w-3.5 h-3.5" />
              <span>Workspace: {projectId ? `proj_${projectId.substring(0, 8)}` : "..."}</span>
            </span>
          </div>
        </div>
      </div>

      {error && (
        <div className="p-4 bg-tag-bg border border-border rounded-lg text-sm text-text-primary">
          {error}
        </div>
      )}

      {/* Barra de Abas (com rolagem horizontal suave no mobile sem quebra) */}
      <div className="flex border-b border-border gap-1 bg-surface px-2 pt-2 rounded-t-xl border-x overflow-x-auto scrollbar-none">
        {tabs.map((tab) => {
          const Icon = tab.icon;
          const isActive = activeTab === tab.id;
          return (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id)}
              className={`flex items-center space-x-2 px-4 py-3 text-xs font-semibold rounded-t-lg transition border-b-2 -mb-[2px] whitespace-nowrap flex-shrink-0 ${
                isActive
                  ? "border-brand-navy-700 text-brand-navy-700 bg-tag-bg"
                  : "border-transparent text-text-secondary hover:text-text-primary hover:bg-tag-bg/50"
              }`}
            >
              <Icon className={`w-4 h-4 ${isActive ? "text-brand-navy-700" : "text-text-muted"}`} />
              <span>{tab.label}</span>
              {typeof tab.count === "number" && (
                <span
                  className={`text-[10px] px-1.5 py-0.5 rounded-full ${
                    isActive ? "bg-brand-navy-700 text-white" : "bg-tag-bg text-text-secondary"
                  }`}
                >
                  {tab.count}
                </span>
              )}
            </button>
          );
        })}
      </div>

      {/* Conteúdo da Aba Ativa */}
      <div className="pt-2">
        {/* ABA 1: DOCUMENTOS & INGESTÃO */}
        {activeTab === "docs" && (
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
            <div className="lg:col-span-1">
              <FileUploader projectId={projectId} onUploadSuccess={loadDocuments} />
            </div>
            <div className="lg:col-span-2">
              <DocumentList
                documents={documents}
                loading={loadingDocs}
                onRefresh={loadDocuments}
                onRetry={handleRetryDocument}
                onDelete={handleDeleteDocument}
              />
            </div>
          </div>
        )}

        {/* ABA 2: CONSULTA RAG */}
        {activeTab === "query" && (
          <div className="bg-surface rounded-2xl border border-border p-6 shadow-sm space-y-6">
            <div>
              <div className="flex items-center space-x-2 mb-1">
                <Sparkles className="w-5 h-5 text-brand-navy-700" />
                <h3 className="text-base font-semibold text-text-primary">
                  Consulta RAG com Ontologia (Modo Mix: Grafo + Vetores)
                </h3>
              </div>
              <p className="text-xs text-text-secondary">
                Faça perguntas em linguagem natural. O LightRAG combina conexões ontológicas no Neo4j com trechos semânticos vetoriais, citando as fontes exatas.
              </p>
            </div>

            <form onSubmit={handleQuery} className="flex gap-2">
              <input
                type="text"
                value={queryInput}
                onChange={(e) => setQueryInput(e.target.value)}
                placeholder="Ex: Quais as principais recomendações para otimização de precificação B2B e quais evidências sustentam o impacto na margem?"
                className="flex-1 px-4 py-2.5 text-sm border border-border rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-navy-700 bg-surface text-text-primary"
              />
              <button
                type="submit"
                disabled={queryLoading}
                className="px-5 py-2.5 bg-brand-navy hover:bg-brand-navy-700 text-white font-medium text-sm rounded-lg transition flex items-center space-x-2 disabled:opacity-50 shadow-sm"
              >
                {queryLoading ? (
                  <Loader2 className="w-4 h-4 animate-spin" />
                ) : (
                  <Send className="w-4 h-4" />
                )}
                <span>Perguntar</span>
              </button>
            </form>

            {queryResult && (
              <div className="p-6 bg-tag-bg rounded-xl border border-border space-y-4">
                <div className="flex items-center space-x-2 text-xs font-semibold uppercase text-brand-navy-700">
                  <Bot className="w-4 h-4" />
                  <span>Resposta Sintetizada</span>
                </div>
                <div className="text-sm text-text-primary whitespace-pre-line leading-relaxed bg-surface p-4 rounded-lg border border-border shadow-xs">
                  {queryResult.resposta}
                </div>

                {queryResult.fontes && queryResult.fontes.length > 0 && (
                  <div className="pt-2 border-t border-border space-y-3">
                    <div className="flex items-center space-x-2 text-xs font-semibold text-text-primary">
                      <BookOpen className="w-4 h-4 text-brand-navy-700" />
                      <span>Fontes Auditadas ({queryResult.fontes.length} documento(s) citado(s)):</span>
                    </div>

                    <div className="grid grid-cols-1 gap-3">
                      {queryResult.fontes.map((f: any, idx: number) => (
                        <div
                          key={idx}
                          className="bg-surface border border-border p-3.5 rounded-lg text-xs space-y-2 shadow-xs"
                        >
                          <div className="flex items-center justify-between font-semibold text-text-primary">
                            <span className="flex items-center space-x-1.5 text-brand-navy-700">
                              <span>📄</span>
                              <span>{f.documento}</span>
                            </span>
                            <span className="text-[10px] uppercase tracking-wider px-2 py-0.5 bg-tag-bg rounded text-text-secondary">
                              {f.tipo}
                            </span>
                          </div>

                          <p className="text-text-secondary italic bg-tag-bg/50 p-2.5 rounded border border-border">
                            "{f.trecho}"
                          </p>

                          {f.entidades && f.entidades.length > 0 && (
                            <div className="flex items-center space-x-1.5 flex-wrap pt-1">
                              <Tag className="w-3 h-3 text-text-muted" />
                              <span className="text-[11px] text-text-secondary mr-1">Entidades:</span>
                              {f.entidades.map((ent: string, entIdx: number) => (
                                <span
                                  key={entIdx}
                                  className="px-2 py-0.5 bg-tag-bg text-brand-navy-700 border border-border rounded-full text-[10px] font-medium"
                                >
                                  {ent}
                                </span>
                              ))}
                            </div>
                          )}
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            )}
          </div>
        )}

        {/* ABA: DECKS EXECUTIVOS (PPTX) */}
        {activeTab === "decks" && (
          <DeckGeneratorPanel projectId={projectId} />
        )}

        {/* ABA 3: GRAFO & ONTOLOGIA */}
        {activeTab === "graph" && (
          <div className="space-y-8">
            <GraphVisualizer projectId={projectId} />
            <EntityExplorer projectId={projectId} />
          </div>
        )}

        {/* ABA 4: CHAVES MCP */}
        {activeTab === "mcp" && (
          <ApiKeyManager projectId={projectId} />
        )}

        {/* ABA 5: ENCERRAMENTO & CURADORIA (LÍDER) */}
        {activeTab === "encerramento" && (
          <EncerramentoPanel projectId={projectId} />
        )}
      </div>
    </div>
  );
}
