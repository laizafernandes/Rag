"use client";

import { Clock, CheckCircle2, AlertTriangle, Loader2, File, RefreshCw } from "lucide-react";

export interface DocumentItem {
  id: string;
  nome: string;
  tipo: string;
  tamanho: number;
  status: "na_fila" | "processando" | "pronto" | "erro";
  erro?: string;
  criado_em: string;
}

interface DocumentListProps {
  documents: DocumentItem[];
  loading: boolean;
  onRefresh: () => void;
}

export default function DocumentList({ documents, loading, onRefresh }: DocumentListProps) {
  const formatSize = (bytes: number) => {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  };

  const renderStatusBadge = (status: string, erro?: string) => {
    switch (status) {
      case "pronto":
        return (
          <span className="inline-flex items-center space-x-1 px-2.5 py-1 rounded-full text-xs font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200">
            <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" />
            <span>Pronto</span>
          </span>
        );
      case "processando":
        return (
          <span className="inline-flex items-center space-x-1 px-2.5 py-1 rounded-full text-xs font-semibold bg-amber-50 text-amber-700 border border-amber-200 animate-pulse">
            <Loader2 className="w-3.5 h-3.5 text-amber-600 animate-spin" />
            <span>Processando</span>
          </span>
        );
      case "na_fila":
        return (
          <span className="inline-flex items-center space-x-1 px-2.5 py-1 rounded-full text-xs font-semibold bg-sky-50 text-sky-700 border border-sky-200">
            <Clock className="w-3.5 h-3.5 text-sky-600" />
            <span>Na fila</span>
          </span>
        );
      case "erro":
        return (
          <span
            title={erro || "Erro na ingestão"}
            className="inline-flex items-center space-x-1 px-2.5 py-1 rounded-full text-xs font-semibold bg-rose-50 text-rose-700 border border-rose-200 cursor-help"
          >
            <AlertTriangle className="w-3.5 h-3.5 text-rose-600" />
            <span>Erro</span>
          </span>
        );
      default:
        return null;
    }
  };

  return (
    <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
      <div className="px-6 py-4 border-b border-slate-200 flex items-center justify-between">
        <div>
          <h3 className="text-base font-semibold text-slate-900">Documentos Indexados</h3>
          <p className="text-xs text-slate-500 mt-0.5">Status da esteira de ingestão e grafo</p>
        </div>
        <button
          onClick={onRefresh}
          disabled={loading}
          className="inline-flex items-center space-x-1 text-xs text-slate-600 hover:text-slate-900 bg-slate-100 hover:bg-slate-200 px-3 py-1.5 rounded-lg transition"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} />
          <span>Atualizar</span>
        </button>
      </div>

      {documents.length === 0 ? (
        <div className="p-8 text-center text-slate-500 text-sm">
          Nenhum documento adicionado a este projeto até o momento.
        </div>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm text-slate-600">
            <thead className="bg-slate-50 text-xs font-medium text-slate-500 border-b border-slate-200 uppercase tracking-wider">
              <tr>
                <th className="px-6 py-3">Nome</th>
                <th className="px-6 py-3">Tipo</th>
                <th className="px-6 py-3">Tamanho</th>
                <th className="px-6 py-3">Status</th>
                <th className="px-6 py-3">Adicionado em</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {documents.map((doc) => (
                <tr key={doc.id} className="hover:bg-slate-50/70 transition">
                  <td className="px-6 py-4 font-medium text-slate-800 flex items-center space-x-2">
                    <File className="w-4 h-4 text-slate-400 flex-shrink-0" />
                    <span className="truncate max-w-xs">{doc.nome}</span>
                  </td>
                  <td className="px-6 py-4 uppercase text-xs font-semibold text-slate-500">
                    {doc.tipo}
                  </td>
                  <td className="px-6 py-4 text-xs text-slate-500">{formatSize(doc.tamanho)}</td>
                  <td className="px-6 py-4">
                    {renderStatusBadge(doc.status, doc.erro)}
                  </td>
                  <td className="px-6 py-4 text-xs text-slate-400">
                    {new Date(doc.criado_em).toLocaleDateString("pt-BR", {
                      hour: "2-digit",
                      minute: "2-digit",
                    })}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
