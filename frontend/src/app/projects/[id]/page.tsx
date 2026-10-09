"use client";

import { useEffect, useState, useCallback } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import { ArrowLeft, Send, Sparkles, Loader2, Bot } from "lucide-react";
import FileUploader from "@/components/FileUploader";
import DocumentList, { DocumentItem } from "@/components/DocumentList";
import { fetchProject, fetchDocuments, queryProject } from "@/lib/api";

export default function ProjectDetailsPage() {
  const params = useParams();
  const projectId = params?.id as string;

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

    // Polling a cada 5 segundos para atualizar o status dos documentos em processamento
    const interval = setInterval(() => {
      loadDocuments();
    }, 5000);

    return () => clearInterval(interval);
  }, [loadProjectData, loadDocuments]);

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

  return (
    <div className="space-y-8">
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
            <span className="text-xs bg-brand-50 text-brand-700 px-3 py-1 rounded-full font-medium border border-brand-100">
              Workspace: {projectId ? `proj_${projectId.substring(0, 8)}` : "..."}
            </span>
          </div>
        </div>
      </div>

      {error && (
        <div className="p-4 bg-red-50 border border-red-200 rounded-lg text-sm text-red-700">
          {error}
        </div>
      )}

      {/* Grid: Upload & Lista de Documentos */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
        <div className="lg:col-span-1">
          <FileUploader projectId={projectId} onUploadSuccess={loadDocuments} />
        </div>
        <div className="lg:col-span-2">
          <DocumentList
            documents={documents}
            loading={loadingDocs}
            onRefresh={loadDocuments}
          />
        </div>
      </div>

      {/* Seção de Consulta RAG (Modo Mix) */}
      <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm">
        <div className="flex items-center space-x-2 mb-2">
          <Sparkles className="w-5 h-5 text-brand-600" />
          <h3 className="text-base font-semibold text-slate-900">
            Consulta no Grafo & Vetores (LightRAG modo mix)
          </h3>
        </div>
        <p className="text-xs text-slate-500 mb-4">
          Faça perguntas em linguagem natural. O sistema busca no grafo de ontologia (Pessoa, Norma, Equipamento, etc.) e em trechos semânticos vetoriais.
        </p>

        <form onSubmit={handleQuery} className="flex gap-2 mb-6">
          <input
            type="text"
            value={queryInput}
            onChange={(e) => setQueryInput(e.target.value)}
            placeholder="Ex: Quais são os equipamentos regulados pela Norma NR-12 e seus responsáveis?"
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
          <div className="p-5 bg-slate-50 rounded-xl border border-slate-200 space-y-3">
            <div className="flex items-center space-x-2 text-xs font-semibold uppercase text-brand-700">
              <Bot className="w-4 h-4" />
              <span>Resposta Sintetizada</span>
            </div>
            <div className="text-sm text-slate-800 whitespace-pre-line leading-relaxed">
              {queryResult.resposta}
            </div>
            {queryResult.fontes && queryResult.fontes.length > 0 && (
              <div className="pt-3 border-t border-slate-200">
                <span className="text-xs font-medium text-slate-500">Fontes Utilizadas:</span>
                <div className="flex flex-wrap gap-2 mt-1">
                  {queryResult.fontes.map((f: any, idx: number) => (
                    <span
                      key={idx}
                      className="text-xs bg-white border border-slate-200 px-2 py-0.5 rounded text-slate-600"
                    >
                      📄 {f.documento}
                    </span>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
