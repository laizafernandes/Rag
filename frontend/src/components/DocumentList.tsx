"use client";

import { Clock, CheckCircle2, AlertTriangle, Loader2, File, RefreshCw, RotateCcw, Trash2 } from "lucide-react";
import { useState } from "react";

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
  onRetry?: (documentId: string) => Promise<void>;
  onDelete?: (documentId: string) => Promise<void>;
}

export default function DocumentList({
  documents,
  loading,
  onRefresh,
  onRetry,
  onDelete,
}: DocumentListProps) {
  const [actionLoadingId, setActionLoadingId] = useState<string | null>(null);

  const formatSize = (bytes: number) => {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  };

  const handleRetry = async (id: string) => {
    if (!onRetry) return;
    setActionLoadingId(id);
    try {
      await onRetry(id);
    } finally {
      setActionLoadingId(null);
    }
  };

  const handleDelete = async (id: string, nome: string) => {
    if (!onDelete) return;
    if (!window.confirm(`Tem certeza que deseja excluir "${nome}"? O arquivo será removido do storage e do grafo de conhecimento.`)) {
      return;
    }
    setActionLoadingId(id);
    try {
      await onDelete(id);
    } finally {
      setActionLoadingId(null);
    }
  };

  const renderStatusBadge = (status: string, erro?: string) => {
    switch (status) {
      case "pronto":
        return (
          <span className="inline-flex items-center space-x-1 px-2.5 py-1 rounded-full text-xs font-semibold bg-tag-bg text-success border border-border">
            <CheckCircle2 className="w-3.5 h-3.5 text-success" />
            <span>Pronto</span>
          </span>
        );
      case "processando":
        return (
          <span className="inline-flex items-center space-x-1 px-2.5 py-1 rounded-full text-xs font-semibold bg-tag-bg text-warning border border-border animate-pulse">
            <Loader2 className="w-3.5 h-3.5 text-warning animate-spin" />
            <span>Processando</span>
          </span>
        );
      case "na_fila":
        return (
          <span className="inline-flex items-center space-x-1 px-2.5 py-1 rounded-full text-xs font-semibold bg-tag-bg text-brand-navy-700 border border-border">
            <Clock className="w-3.5 h-3.5 text-brand-navy-700" />
            <span>Na fila</span>
          </span>
        );
      case "erro":
        return (
          <span
            title={erro || "Erro na ingestão"}
            className="inline-flex items-center space-x-1 px-2.5 py-1 rounded-full text-xs font-semibold bg-tag-bg text-brand-red border border-border"
          >
            <AlertTriangle className="w-3.5 h-3.5 text-brand-red" />
            <span>Erro</span>
          </span>
        );
      default:
        return null;
    }
  };

  return (
    <div className="bg-surface rounded-xl border border-border shadow-sm overflow-hidden">
      <div className="px-6 py-4 border-b border-border flex items-center justify-between">
        <div>
          <h3 className="text-base font-semibold text-text-primary">Documentos Indexados</h3>
          <p className="text-xs text-text-secondary mt-0.5">Status da esteira de ingestão e grafo</p>
        </div>
        <button
          onClick={onRefresh}
          disabled={loading}
          className="inline-flex items-center space-x-1 text-xs text-text-primary hover:text-brand-navy-700 bg-tag-bg hover:bg-border px-3 py-1.5 rounded-lg transition"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} />
          <span>Atualizar</span>
        </button>
      </div>

      {documents.length === 0 ? (
        <div className="p-8 text-center text-text-secondary text-sm">
          Nenhum documento adicionado a este projeto até o momento.
        </div>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm text-text-secondary">
            <thead className="bg-tag-bg text-xs font-medium text-text-secondary border-b border-border uppercase tracking-wider">
              <tr>
                <th className="px-6 py-3">Nome</th>
                <th className="px-6 py-3">Tipo</th>
                <th className="px-6 py-3">Tamanho</th>
                <th className="px-6 py-3">Status</th>
                <th className="px-6 py-3">Adicionado em</th>
                <th className="px-6 py-3 text-right">Ações</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {documents.map((doc) => (
                <tr key={doc.id} className="hover:bg-tag-bg/50 transition">
                  <td className="px-6 py-4 font-medium text-text-primary">
                    <div className="flex items-center space-x-2">
                      <File className="w-4 h-4 text-text-muted flex-shrink-0" />
                      <span className="truncate max-w-xs">{doc.nome}</span>
                    </div>
                    {doc.erro && (
                      <p className="text-xs text-brand-red mt-1 pl-6 line-clamp-1" title={doc.erro}>
                        ⚠️ {doc.erro}
                      </p>
                    )}
                  </td>
                  <td className="px-6 py-4 uppercase text-xs font-semibold text-text-secondary">
                    {doc.tipo}
                  </td>
                  <td className="px-6 py-4 text-xs text-text-secondary tabular-nums">{formatSize(doc.tamanho)}</td>
                  <td className="px-6 py-4">
                    {renderStatusBadge(doc.status, doc.erro)}
                  </td>
                  <td className="px-6 py-4 text-xs text-text-secondary tabular-nums">
                    {new Date(doc.criado_em).toLocaleDateString("pt-BR", {
                      hour: "2-digit",
                      minute: "2-digit",
                    })}
                  </td>
                  <td className="px-6 py-4 text-right space-x-2">
                    {doc.status === "erro" && onRetry && (
                      <button
                        onClick={() => handleRetry(doc.id)}
                        disabled={actionLoadingId === doc.id}
                        className="inline-flex items-center space-x-1 text-xs bg-tag-bg text-warning hover:bg-border border border-border px-2.5 py-1 rounded-md transition font-medium disabled:opacity-50"
                        title="Reprocessar este documento"
                      >
                        <RotateCcw className={`w-3 h-3 ${actionLoadingId === doc.id ? "animate-spin" : ""}`} />
                        <span>Reprocessar</span>
                      </button>
                    )}
                    {onDelete && (
                      <button
                        onClick={() => handleDelete(doc.id, doc.nome)}
                        disabled={actionLoadingId === doc.id}
                        className="inline-flex items-center space-x-1 text-xs text-text-muted hover:text-brand-red p-1 rounded transition"
                        title="Excluir documento e remover do grafo"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    )}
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
