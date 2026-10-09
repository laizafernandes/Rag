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
      <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h3 className="text-base font-semibold text-slate-900 flex items-center space-x-2">
            <Key className="w-5 h-5 text-brand-600" />
            <span>Chaves de Acesso MCP (Claude Desktop)</span>
          </h3>
          <p className="text-xs text-slate-500 mt-1">
            Gere tokens autenticados para permitir que o Claude Desktop acesse este projeto via protocolo MCP.
          </p>
        </div>
        <button
          onClick={() => setShowModal(true)}
          className="inline-flex items-center space-x-2 bg-brand-600 hover:bg-brand-700 text-white px-4 py-2 rounded-lg text-sm font-medium transition shadow-sm self-start md:self-auto"
        >
          <Plus className="w-4 h-4" />
          <span>Criar Chave de API</span>
        </button>
      </div>

      {/* Modal / Alerta de Chave Criada */}
      {createdSecret && (
        <div className="bg-amber-50 border border-amber-300 rounded-xl p-5 shadow-sm space-y-3">
          <div className="flex items-center space-x-2 text-amber-800 font-semibold text-sm">
            <ShieldAlert className="w-5 h-5 text-amber-600" />
            <span>Chave de API Gerada com Sucesso!</span>
          </div>
          <p className="text-xs text-amber-700">
            Copie esta chave agora. Por motivos de segurança e criptografia, ela <strong>não será exibida novamente</strong>.
          </p>

          <div className="flex items-center gap-2 bg-white p-2.5 rounded-lg border border-amber-200">
            <input
              type="text"
              readOnly
              value={createdSecret}
              className="flex-1 font-mono text-xs text-slate-800 bg-transparent outline-none select-all"
            />
            <button
              onClick={() => copyToClipboard(createdSecret, setCopiedSecret)}
              className="inline-flex items-center space-x-1 px-3 py-1 bg-amber-600 text-white rounded text-xs font-medium hover:bg-amber-700 transition"
            >
              {copiedSecret ? <Check className="w-3.5 h-3.5" /> : <Copy className="w-3.5 h-3.5" />}
              <span>{copiedSecret ? "Copiado!" : "Copiar Chave"}</span>
            </button>
          </div>
        </div>
      )}

      {/* Lista de Chaves */}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
        <div className="px-6 py-4 border-b border-slate-200">
          <h4 className="text-sm font-semibold text-slate-800">Chaves Ativas e Histórico</h4>
        </div>

        {loading ? (
          <div className="p-8 text-center text-sm text-slate-500">Carregando chaves...</div>
        ) : keys.length === 0 ? (
          <div className="p-8 text-center text-sm text-slate-500">
            Nenhuma chave de API gerada para este projeto.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm text-slate-600">
              <thead className="bg-slate-50 text-xs font-medium text-slate-500 uppercase border-b border-slate-200">
                <tr>
                  <th className="px-6 py-3">Nome / Identificador</th>
                  <th className="px-6 py-3">Prefixo</th>
                  <th className="px-6 py-3">Status</th>
                  <th className="px-6 py-3">Criada em</th>
                  <th className="px-6 py-3 text-right">Ação</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {keys.map((k) => {
                  const isRevoked = Boolean(k.revogada_em);
                  return (
                    <tr key={k.id} className="hover:bg-slate-50/70 transition">
                      <td className="px-6 py-4 font-medium text-slate-800">{k.nome}</td>
                      <td className="px-6 py-4 font-mono text-xs text-slate-500">{k.prefixo}</td>
                      <td className="px-6 py-4">
                        {isRevoked ? (
                          <span className="px-2 py-0.5 rounded-full text-xs font-semibold bg-rose-50 text-rose-700 border border-rose-200">
                            Revogada
                          </span>
                        ) : (
                          <span className="px-2 py-0.5 rounded-full text-xs font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200">
                            Ativa
                          </span>
                        )}
                      </td>
                      <td className="px-6 py-4 text-xs text-slate-400">
                        {new Date(k.criada_em).toLocaleDateString("pt-BR")}
                      </td>
                      <td className="px-6 py-4 text-right">
                        {!isRevoked && (
                          <button
                            onClick={() => handleRevoke(k.id)}
                            className="text-xs text-rose-600 hover:text-rose-800 font-medium inline-flex items-center space-x-1"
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
      <div className="bg-slate-900 text-slate-100 rounded-xl p-6 shadow-sm space-y-3">
        <div className="flex items-center justify-between">
          <div className="flex items-center space-x-2 text-sm font-semibold">
            <Terminal className="w-4 h-4 text-brand-400" />
            <span>Configuração no Claude Desktop (`claude_desktop_config.json`)</span>
          </div>
          <button
            onClick={() => copyToClipboard(claudeDesktopConfig, setCopiedConfig)}
            className="inline-flex items-center space-x-1 px-3 py-1 bg-slate-800 hover:bg-slate-700 text-slate-200 rounded text-xs transition"
          >
            {copiedConfig ? <Check className="w-3.5 h-3.5 text-emerald-400" /> : <Copy className="w-3.5 h-3.5" />}
            <span>{copiedConfig ? "Copiado!" : "Copiar JSON"}</span>
          </button>
        </div>
        <p className="text-xs text-slate-400">
          Adicione este trecho no seu arquivo de configuração do Claude Desktop (Mac: `~/Library/Application Support/Claude/claude_desktop_config.json`).
        </p>
        <pre className="bg-slate-950 p-4 rounded-lg text-xs font-mono text-emerald-400 overflow-x-auto border border-slate-800">
          {claudeDesktopConfig}
        </pre>
      </div>

      {/* Modal Criar Chave */}
      {showModal && (
        <div className="fixed inset-0 bg-slate-900/40 backdrop-blur-sm z-50 flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-md w-full p-6 shadow-xl border border-slate-200">
            <h3 className="text-lg font-bold text-slate-900 mb-1">Nova Chave de API (MCP)</h3>
            <p className="text-xs text-slate-500 mb-4">
              Defina um nome descritivo para identificar qual assistente utilizará este token.
            </p>

            <form onSubmit={handleCreate} className="space-y-4">
              <div>
                <label className="block text-xs font-semibold uppercase text-slate-600 mb-1">
                  Nome da Chave
                </label>
                <input
                  type="text"
                  required
                  value={newKeyName}
                  onChange={(e) => setNewKeyName(e.target.value)}
                  placeholder="Ex: Claude Desktop MacBook Air"
                  className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-500"
                />
              </div>

              <div className="flex items-center justify-end space-x-3 pt-4 border-t border-slate-100">
                <button
                  type="button"
                  onClick={() => setShowModal(false)}
                  className="px-4 py-2 text-sm text-slate-600 hover:text-slate-900 font-medium rounded-lg"
                >
                  Cancelar
                </button>
                <button
                  type="submit"
                  disabled={creating}
                  onClick={() => setShowModal(false)}
                  className="px-4 py-2 text-sm bg-brand-600 hover:bg-brand-700 text-white font-medium rounded-lg shadow-sm"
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
