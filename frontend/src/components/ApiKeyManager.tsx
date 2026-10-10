"use client";

import { useState, useEffect } from "react";
import { Key, Plus, Trash2, Copy, Check, ShieldAlert, Cpu, Terminal } from "lucide-react";
import { fetchApiKeys, createApiKey, revokeApiKey } from "@/lib/api";

interface ApiKeyItem {
  id: string;
  nome: string;
  prefixo: string;
  criada_em: string;
  revogada_em?: string;
}

export default function ApiKeyManager({ projectId }: { projectId: string }) {
  const [keys, setKeys] = useState<ApiKeyItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [creating, setCreating] = useState(false);
  const [newKeyName, setNewKeyName] = useState("");
  const [showModal, setShowModal] = useState(false);
  const [createdSecret, setCreatedSecret] = useState<string | null>(null);
  const [copiedSecret, setCopiedSecret] = useState(false);
  const [copiedConfig, setCopiedConfig] = useState(false);

  const loadKeys = async () => {
    setLoading(true);
    try {
      const data = await fetchApiKeys(projectId);
      setKeys(data.chaves || []);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadKeys();
  }, [projectId]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setCreating(true);
    try {
      const res = await createApiKey(projectId, newKeyName || "Chave Claude Desktop");
      setCreatedSecret(res.chave_secreta);
      setNewKeyName("");
      await loadKeys();
    } catch (err: any) {
      alert(`Erro ao criar chave: ${err.message}`);
    } finally {
      setCreating(false);
    }
  };

  const handleRevoke = async (keyId: string) => {
    if (!window.confirm("Deseja realmente revogar esta chave de API? O Claude Desktop e assistentes conectados com ela perderão o acesso imediatamente.")) {
      return;
    }
    try {
      await revokeApiKey(projectId, keyId);
      await loadKeys();
    } catch (err: any) {
      alert(`Erro ao revogar chave: ${err.message}`);
    }
  };

  const copyToClipboard = (text: string, setCopied: (v: boolean) => void) => {
    navigator.clipboard.writeText(text);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const claudeDesktopConfig = JSON.stringify(
    {
      mcpServers: {
        "consultoria-rag": {
          url: "http://localhost:8000/mcp",
          headers: {
            Authorization: `Bearer ${createdSecret || "SUA_CHAVE_API_AQUI"}`,
          },
        },
      },
    },
    null,
    2
  );

  return (
    <div className="space-y-6">
      {/* Cabeçalho e Ação de Criação */}
      <div className="bg-surface rounded-xl border border-border p-6 shadow-sm flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h3 className="text-base font-semibold text-text-primary flex items-center space-x-2">
            <Key className="w-5 h-5 text-brand-navy-700" />
            <span>Chaves de Acesso MCP (Claude Desktop)</span>
          </h3>
          <p className="text-xs text-text-secondary mt-1">
            Gere tokens autenticados para permitir que o Claude Desktop acesse este projeto via protocolo MCP.
          </p>
        </div>
        <button
          onClick={() => setShowModal(true)}
          className="inline-flex items-center space-x-2 bg-brand-navy hover:bg-brand-navy-700 text-white px-4 py-2 rounded-lg text-sm font-medium transition shadow-sm self-start md:self-auto"
        >
          <Plus className="w-4 h-4" />
          <span>Criar Chave de API</span>
        </button>
      </div>

      {/* Modal / Alerta de Chave Criada */}
      {createdSecret && (
        <div className="bg-tag-bg border border-border rounded-xl p-5 shadow-sm space-y-3">
          <div className="flex items-center space-x-2 text-text-primary font-semibold text-sm">
            <ShieldAlert className="w-5 h-5 text-brand-navy-700" />
            <span>Chave de API Gerada com Sucesso!</span>
          </div>
          <p className="text-xs text-text-secondary">
            Copie esta chave agora. Por motivos de segurança e criptografia, ela <strong>não será exibida novamente</strong>.
          </p>

          <div className="flex items-center gap-2 bg-surface p-2.5 rounded-lg border border-border">
            <input
              type="text"
              readOnly
              value={createdSecret}
              className="flex-1 font-mono text-xs text-text-primary bg-transparent outline-none select-all"
            />
            <button
              onClick={() => copyToClipboard(createdSecret, setCopiedSecret)}
              className="inline-flex items-center space-x-1 px-3 py-1 bg-brand-navy-700 text-white rounded text-xs font-medium hover:bg-brand-navy transition"
            >
              {copiedSecret ? <Check className="w-3.5 h-3.5" /> : <Copy className="w-3.5 h-3.5" />}
              <span>{copiedSecret ? "Copiado!" : "Copiar Chave"}</span>
            </button>
          </div>
        </div>
      )}

      {/* Lista de Chaves */}
      <div className="bg-surface rounded-xl border border-border shadow-sm overflow-hidden">
        <div className="px-6 py-4 border-b border-border">
          <h4 className="text-sm font-semibold text-text-primary">Chaves Ativas e Histórico</h4>
        </div>

        {loading ? (
          <div className="p-8 text-center text-sm text-text-secondary">Carregando chaves...</div>
        ) : keys.length === 0 ? (
          <div className="p-8 text-center text-sm text-text-secondary">
            Nenhuma chave de API gerada para este projeto.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm text-text-secondary">
              <thead className="bg-tag-bg text-xs font-medium text-text-secondary uppercase border-b border-border">
                <tr>
                  <th className="px-6 py-3">Nome / Identificador</th>
                  <th className="px-6 py-3">Prefixo</th>
                  <th className="px-6 py-3">Status</th>
                  <th className="px-6 py-3">Criada em</th>
                  <th className="px-6 py-3 text-right">Ação</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {keys.map((k) => {
                  const isRevoked = Boolean(k.revogada_em);
                  return (
                    <tr key={k.id} className="hover:bg-tag-bg/50 transition">
                      <td className="px-6 py-4 font-medium text-text-primary">{k.nome}</td>
                      <td className="px-6 py-4 font-mono text-xs text-text-secondary tabular-nums">{k.prefixo}</td>
                      <td className="px-6 py-4">
                        {isRevoked ? (
                          <span className="px-2 py-0.5 rounded-full text-xs font-semibold bg-tag-bg text-text-muted border border-border">
                            Revogada
                          </span>
                        ) : (
                          <span className="px-2 py-0.5 rounded-full text-xs font-semibold bg-tag-bg text-success border border-border">
                            Ativa
                          </span>
                        )}
                      </td>
                      <td className="px-6 py-4 text-xs text-text-secondary tabular-nums">
                        {new Date(k.criada_em).toLocaleDateString("pt-BR")}
                      </td>
                      <td className="px-6 py-4 text-right">
                        {!isRevoked && (
                          <button
                            onClick={() => handleRevoke(k.id)}
                            className="text-xs text-text-muted hover:text-brand-red font-medium inline-flex items-center space-x-1"
                          >
                            <Trash2 className="w-3.5 h-3.5" />
                            <span>Revogar</span>
                          </button>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Snippet de Integração com Claude Desktop */}
      <div className="bg-brand-navy text-white rounded-xl p-6 shadow-sm space-y-3 border border-border">
        <div className="flex items-center justify-between">
          <div className="flex items-center space-x-2 text-sm font-semibold">
            <Terminal className="w-4 h-4 text-white/80" />
            <span>Configuração no Claude Desktop (`claude_desktop_config.json`)</span>
          </div>
          <button
            onClick={() => copyToClipboard(claudeDesktopConfig, setCopiedConfig)}
            className="inline-flex items-center space-x-1 px-3 py-1 bg-white/10 hover:bg-white/20 text-white rounded text-xs transition"
          >
            {copiedConfig ? <Check className="w-3.5 h-3.5 text-success" /> : <Copy className="w-3.5 h-3.5" />}
            <span>{copiedConfig ? "Copiado!" : "Copiar JSON"}</span>
          </button>
        </div>
        <p className="text-xs text-white/70">
          Adicione este trecho no seu arquivo de configuração do Claude Desktop (Mac: `~/Library/Application Support/Claude/claude_desktop_config.json`).
        </p>
        <pre className="bg-brand-navy/80 p-4 rounded-lg text-xs font-mono text-white/90 overflow-x-auto border border-white/20">
          {claudeDesktopConfig}
        </pre>
      </div>

      {/* Modal Criar Chave */}
      {showModal && (
        <div className="fixed inset-0 bg-brand-navy/60 backdrop-blur-sm z-50 flex items-center justify-center p-4">
          <div className="bg-surface rounded-2xl max-w-md w-full p-6 shadow-xl border border-border">
            <h3 className="text-lg font-bold text-text-primary mb-1">Nova Chave de API (MCP)</h3>
            <p className="text-xs text-text-secondary mb-4">
              Defina um nome descritivo para identificar qual assistente utilizará este token.
            </p>

            <form onSubmit={handleCreate} className="space-y-4">
              <div>
                <label className="block text-xs font-semibold uppercase text-text-primary mb-1">
                  Nome da Chave
                </label>
                <input
                  type="text"
                  required
                  value={newKeyName}
                  onChange={(e) => setNewKeyName(e.target.value)}
                  placeholder="Ex: Claude Desktop MacBook Air"
                  className="w-full px-3 py-2 text-sm border border-border rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-navy-700 bg-surface text-text-primary"
                />
              </div>

              <div className="flex items-center justify-end space-x-3 pt-4 border-t border-border">
                <button
                  type="button"
                  onClick={() => setShowModal(false)}
                  className="px-4 py-2 text-sm text-text-secondary hover:text-text-primary font-medium rounded-lg"
                >
                  Cancelar
                </button>
                <button
                  type="submit"
                  disabled={creating}
                  className="px-4 py-2 text-sm bg-brand-navy hover:bg-brand-navy-700 text-white font-medium rounded-lg shadow-sm"
                >
                  {creating ? "Gerando..." : "Gerar Chave"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
