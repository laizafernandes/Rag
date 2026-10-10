"use client";

import { useEffect, useState, useCallback } from "react";
import { useParams } from "next/navigation";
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
} from "lucide-react";
import FileUploader from "@/components/FileUploader";
import DocumentList, { DocumentItem } from "@/components/DocumentList";
import GraphVisualizer from "@/components/GraphVisualizer";
import EntityExplorer from "@/components/EntityExplorer";
import ApiKeyManager from "@/components/ApiKeyManager";
import EncerramentoPanel from "@/components/EncerramentoPanel";
import {
  fetchProject,
  fetchDocuments,
  queryProject,
  retryDocument,
  deleteDocument,
} from "@/lib/api";

type TabType = "docs" | "query" | "graph" | "mcp" | "encerramento";

export default function ProjectDetailsPage() {
  const params = useParams();
  const projectId = params?.id as string;

  const [activeTab, setActiveTab] = useState<TabType>("docs");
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
          className="inline-flex items-center space-x-1 text-xs font-semibold text-slate-500 hover:text-slate-800 mb-3 transition"
        >
          <ArrowLeft className="w-3.5 h-3.5" />
          <span>Voltar para Lista de Projetos</span>
        </Link>
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold text-slate-900 tracking-tight">
              {project ? project.nome : "Carregando..."}
            </h1>
            <p className="text-sm text-slate-500 mt-1">
              {project?.descricao || "Base de conhecimento e ontologia isolada."}
            </p>
          </div>
          <div className="flex items-center space-x-2">
            <span className="text-xs bg-brand-50 text-brand-700 px-3 py-1 rounded-full font-medium border border-brand-100 flex items-center space-x-1.5">
              <Layers className="w-3.5 h-3.5" />
              <span>Workspace: {projectId ? `proj_${projectId.substring(0, 8)}` : "..."}</span>
            </span>
          </div>
        </div>
      </div>

      {error && (
        <div className="p-4 bg-red-50 border border-red-200 rounded-lg text-sm text-red-700">
          {error}
        </div>
      )}

      {/* Barra de Abas */}
      <div className="flex border-b border-slate-200 gap-1 bg-white px-2 pt-2 rounded-t-xl border-x">
        {tabs.map((tab) => {
          const Icon = tab.icon;
          const isActive = activeTab === tab.id;
          return (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id)}
              className={`flex items-center space-x-2 px-4 py-3 text-xs font-semibold rounded-t-lg transition border-b-2 -mb-[2px] ${
                isActive
                  ? "border-brand-600 text-brand-700 bg-brand-50/40"
                  : "border-transparent text-slate-500 hover:text-slate-800 hover:bg-slate-50"
              }`}
            >
              <Icon className={`w-4 h-4 ${isActive ? "text-brand-600" : "text-slate-400"}`} />
              <span>{tab.label}</span>
              {typeof tab.count === "number" && (
                <span
                  className={`text-[10px] px-1.5 py-0.5 rounded-full ${
                    isActive ? "bg-brand-100 text-brand-800" : "bg-slate-100 text-slate-600"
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
          <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm space-y-6">
            <div>
              <div className="flex items-center space-x-2 mb-1">
                <Sparkles className="w-5 h-5 text-brand-600" />
                <h3 className="text-base font-semibold text-slate-900">
                  Consulta RAG com Ontologia (Modo Mix: Grafo + Vetores)
                </h3>
              </div>
              <p className="text-xs text-slate-500">
                Faça perguntas em linguagem natural. O LightRAG combina conexões ontológicas no Neo4j com trechos semânticos vetoriais, citando as fontes exatas.
              </p>
            </div>

            <form onSubmit={handleQuery} className="flex gap-2">
              <input
                type="text"
                value={queryInput}
                onChange={(e) => setQueryInput(e.target.value)}
                placeholder="Ex: Quais as principais recomendações para otimização de precificação B2B e quais evidências sustentam o impacto na margem?"
                className="flex-1 px-4 py-2.5 text-sm border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-500"
              />
              <button
                type="submit"
                disabled={queryLoading}
                className="px-5 py-2.5 bg-brand-600 hover:bg-brand-700 text-white font-medium text-sm rounded-lg transition flex items-center space-x-2 disabled:opacity-50 shadow-sm"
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
              <div className="p-6 bg-slate-50 rounded-xl border border-slate-200 space-y-4">
                <div className="flex items-center space-x-2 text-xs font-semibold uppercase text-brand-700">
                  <Bot className="w-4 h-4" />
                  <span>Resposta Sintetizada</span>
                </div>
                <div className="text-sm text-slate-800 whitespace-pre-line leading-relaxed bg-white p-4 rounded-lg border border-slate-200/60 shadow-xs">
                  {queryResult.resposta}
                </div>

                {queryResult.fontes && queryResult.fontes.length > 0 && (
                  <div className="pt-2 border-t border-slate-200/80 space-y-3">
                    <div className="flex items-center space-x-2 text-xs font-semibold text-slate-700">
                      <BookOpen className="w-4 h-4 text-brand-600" />
                      <span>Fontes Auditadas ({queryResult.fontes.length} documento(s) citado(s)):</span>
                    </div>

                    <div className="grid grid-cols-1 gap-3">
                      {queryResult.fontes.map((f: any, idx: number) => (
                        <div
                          key={idx}
                          className="bg-white border border-slate-200 p-3.5 rounded-lg text-xs space-y-2 shadow-xs"
                        >
                          <div className="flex items-center justify-between font-semibold text-slate-800">
                            <span className="flex items-center space-x-1.5 text-brand-700">
                              <span>📄</span>
                              <span>{f.documento}</span>
                            </span>
                            <span className="text-[10px] uppercase tracking-wider px-2 py-0.5 bg-slate-100 rounded text-slate-500">
                              {f.tipo}
                            </span>
                          </div>

                          <p className="text-slate-600 italic bg-slate-50/70 p-2.5 rounded border border-slate-100">
                            "{f.trecho}"
                          </p>

                          {f.entidades && f.entidades.length > 0 && (
                            <div className="flex items-center space-x-1.5 flex-wrap pt-1">
                              <Tag className="w-3 h-3 text-slate-400" />
                              <span className="text-[11px] text-slate-500 mr-1">Entidades:</span>
                              {f.entidades.map((ent: string, entIdx: number) => (
                                <span
                                  key={entIdx}
                                  className="px-2 py-0.5 bg-brand-50 text-brand-700 border border-brand-200/60 rounded-full text-[10px] font-medium"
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
