"use client";

import { useState, useEffect, useCallback } from "react";
import {
  Presentation,
  Download,
  Sparkles,
  AlertCircle,
  CheckCircle2,
  Clock,
  Layers,
  FileCheck,
  ChevronRight,
  Loader2,
  FileText,
  GitBranch,
  ShieldCheck,
  Trash2,
  Cloud,
  HardDrive,
  History,
  X,
  AlertTriangle,
  RefreshCw,
  Eye,
} from "lucide-react";
import {
  fetchDeckTemplates,
  generateDeck,
  fetchProjectDecks,
  updateDeckStatus,
  fetchDeckHistory,
  downloadDeckFile,
  deleteDeck,
  migrateLegacyDeck,
} from "@/lib/api";

interface DeckTemplate {
  type: string;
  name: string;
  description: string;
  available: boolean;
  template_filename: string;
  expected_sections: string[];
}

interface SlidePreview {
  slide_number: number;
  slide_type: string;
  action_title: string;
  key_message?: string;
  evidence: string[];
  missing_data_warnings: string[];
  takeaway?: string;
}

interface DeckResponse {
  deck_id: string;
  project_id: string;
  presentation_type: string;
  status: string;
  total_slides: number;
  download_url: string;
  is_official_template: boolean;
  template_filename?: string;
  warnings: string[];
  slides_preview: SlidePreview[];
  version_number?: number;
  week_number?: number;
  previous_deck_id?: string;
  review_status?: string;
  change_summary?: string;
  caminho_storage?: string;
  tamanho_bytes?: number;
  hash_sha256?: string;
  criado_por?: string;
  criado_em?: string;
}

interface VersionHistoryItem {
  deck_id: string;
  version_number: number;
  week_number?: number;
  review_status: string;
  created_at: string;
  created_by?: string;
  reviewed_by?: string;
  change_summary?: string;
  download_url: string;
}

interface Props {
  projectId: string;
}

export default function DeckGeneratorPanel({ projectId }: Props) {
  // Dados principais
  const [templates, setTemplates] = useState<DeckTemplate[]>([]);
  const [decks, setDecks] = useState<DeckResponse[]>([]);
  const [currentDeck, setCurrentDeck] = useState<DeckResponse | null>(null);

  // Estados de formulário para geração
  const [selectedType, setSelectedType] = useState<string>("proposta_comercial");
  const [evolveFromPrevious, setEvolveFromPrevious] = useState<boolean>(true);
  const [baseDeckId, setBaseDeckId] = useState<string>("");
  const [weekNumber, setWeekNumber] = useState<number>(1);
  const [targetAudience, setTargetAudience] = useState<string>("Diretoria Executiva / Conselho");
  const [customInstructions, setCustomInstructions] = useState<string>("");

  // Estados de carregamento e feedback
  const [loadingInitial, setLoadingInitial] = useState<boolean>(true);
  const [generating, setGenerating] = useState<boolean>(false);
  const [downloadingId, setDownloadingId] = useState<string | null>(null);
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [migratingId, setMigratingId] = useState<string | null>(null);
  const [statusUpdating, setStatusUpdating] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);

  // Modais
  const [deckToDelete, setDeckToDelete] = useState<DeckResponse | null>(null);
  const [historyDeck, setHistoryDeck] = useState<DeckResponse | null>(null);
  const [historyItems, setHistoryItems] = useState<VersionHistoryItem[]>([]);
  const [loadingHistory, setLoadingHistory] = useState<boolean>(false);

  // Carregar dados iniciais
  const loadData = useCallback(async () => {
    setLoadingInitial(true);
    setError(null);
    try {
      const [tpls, loadedDecks] = await Promise.all([
        fetchDeckTemplates(),
        fetchProjectDecks(projectId).catch((err: any) => {
          if (err.message && (err.message.includes("403") || err.message.includes("não autorizado"))) {
            throw new Error("Acesso não autorizado: você não possui permissão para visualizar apresentações neste projeto.");
          }
          return [];
        }),
      ]);
      setTemplates(tpls);
      setDecks(loadedDecks);
      if (loadedDecks.length > 0 && !currentDeck) {
        setCurrentDeck(loadedDecks[0]);
      }
    } catch (err: any) {
      setError(err.message || "Erro ao carregar dados de apresentações executivas.");
    } finally {
      setLoadingInitial(false);
    }
  }, [projectId, currentDeck]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  // Candidatos para evolução incremental (mesmo tipo ou qualquer deck anterior)
  const previousVersionCandidates = decks.filter((d) => d.presentation_type === selectedType);
  const latestCandidate = previousVersionCandidates.length > 0 ? previousVersionCandidates[0] : null;

  useEffect(() => {
    if (latestCandidate && evolveFromPrevious) {
      setBaseDeckId(latestCandidate.deck_id);
      setWeekNumber((latestCandidate.week_number || 1) + 1);
    } else {
      setBaseDeckId("");
    }
  }, [selectedType, evolveFromPrevious, latestCandidate]);

  // Handler de Geração
  const handleGenerate = async (e: React.FormEvent) => {
    e.preventDefault();
    setGenerating(true);
    setError(null);
    setSuccessMessage(null);

    try {
      const options: any = {
        targetAudience,
        customInstructions: customInstructions.trim() || undefined,
      };

      if (evolveFromPrevious && baseDeckId) {
        options.baseDeckId = baseDeckId;
      }
      if (selectedType === "followup_semanal" && weekNumber) {
        options.weekNumber = Number(weekNumber);
      }

      const newDeck = await generateDeck(projectId, selectedType, options);
      setCurrentDeck(newDeck);
      setDecks((prev) => [newDeck, ...prev.filter((d) => d.deck_id !== newDeck.deck_id)]);
      setSuccessMessage(
        `Apresentação executiva v${newDeck.version_number || 1} gerada e persistida no Supabase Storage com sucesso!`
      );
      // Limpar campos opcionais
      setCustomInstructions("");
    } catch (err: any) {
      setError(err.message || "Falha na geração da apresentação.");
    } finally {
      setGenerating(false);
    }
  };

  // Handler de Download Autenticado Seguro
  const handleDownload = async (deck: DeckResponse) => {
    setDownloadingId(deck.deck_id);
    setError(null);
    try {
      const filename = `Katalisis_${deck.presentation_type}_v${deck.version_number || 1}.pptx`;
      await downloadDeckFile(projectId, deck.deck_id, filename);
    } catch (err: any) {
      setError(err.message || "Falha ao baixar arquivo PowerPoint (.pptx).");
    } finally {
      setDownloadingId(null);
    }
  };

  // Handler de Exclusão Segura
  const confirmDelete = async () => {
    if (!deckToDelete) return;
    setDeletingId(deckToDelete.deck_id);
    setError(null);
    try {
      await deleteDeck(projectId, deckToDelete.deck_id);
      setDecks((prev) => prev.filter((d) => d.deck_id !== deckToDelete.deck_id));
      if (currentDeck?.deck_id === deckToDelete.deck_id) {
        const remaining = decks.filter((d) => d.deck_id !== deckToDelete.deck_id);
        setCurrentDeck(remaining.length > 0 ? remaining[0] : null);
      }
      setSuccessMessage("Apresentação e arquivo no Storage excluídos com sucesso.");
      setDeckToDelete(null);
    } catch (err: any) {
      setError(err.message || "Falha ao excluir apresentação.");
    } finally {
      setDeletingId(null);
    }
  };

  // Handler de Migração de Deck Legado
  const handleMigrate = async (deckId: string) => {
    setMigratingId(deckId);
    setError(null);
    try {
      const migrated = await migrateLegacyDeck(projectId, deckId);
      setDecks((prev) => prev.map((d) => (d.deck_id === migrated.deck_id ? migrated : d)));
      if (currentDeck?.deck_id === migrated.deck_id) {
        setCurrentDeck(migrated);
      }
      setSuccessMessage("Apresentação legada migrada com sucesso para o Supabase Storage privado!");
    } catch (err: any) {
      setError(err.message || "Falha na migração da apresentação legada.");
    } finally {
      setMigratingId(null);
    }
  };

  // Handler de Atualização de Governança e Revisão
  const handleStatusChange = async (newStatus: string) => {
    if (!currentDeck) return;
    setStatusUpdating(true);
    setError(null);
    try {
      const updated = await updateDeckStatus(
        projectId,
        currentDeck.deck_id,
        newStatus,
        `Status atualizado para ${newStatus} na governança da firma.`
      );
      setCurrentDeck(updated);
      setDecks((prev) => prev.map((d) => (d.deck_id === updated.deck_id ? updated : d)));
      setSuccessMessage(`Status de revisão humana alterado para '${newStatus}'.`);
    } catch (err: any) {
      setError(err.message || "Erro ao atualizar status de revisão.");
    } finally {
      setStatusUpdating(false);
    }
  };

  // Handler de Consulta de Histórico de Linhagem
  const handleOpenHistory = async (deck: DeckResponse) => {
    setHistoryDeck(deck);
    setLoadingHistory(true);
    setHistoryItems([]);
    try {
      const items = await fetchDeckHistory(projectId, deck.deck_id);
      setHistoryItems(items);
    } catch (err: any) {
      setError(err.message || "Erro ao carregar histórico de versões.");
    } finally {
      setLoadingHistory(false);
    }
  };

  const selectedTemplate = templates.find((t) => t.type === selectedType);

  // Formatação de bytes para KB/MB
  const formatBytes = (bytes?: number) => {
    if (!bytes) return "";
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
  };

  // Formatação de data
  const formatDate = (isoString?: string) => {
    if (!isoString) return "";
    try {
      const d = new Date(isoString);
      return d.toLocaleDateString("pt-BR", {
        day: "2-digit",
        month: "2-digit",
        year: "numeric",
        hour: "2-digit",
        minute: "2-digit",
      });
    } catch {
      return isoString;
    }
  };

  return (
    <div className="space-y-6">
      {/* Banner de Título & Contexto */}
      <div className="bg-white border border-[#E5E9F0] rounded-xl p-6 shadow-sm">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div className="space-y-1">
            <div className="flex items-center space-x-2.5">
              <div className="p-2 bg-[#0F2A4A] text-white rounded-lg">
                <Presentation className="h-5 w-5 text-[#00C48C]" />
              </div>
              <h2 className="text-xl font-bold text-[#0F2A4A]">
                Apresentações Executivas & Decks PPTX
              </h2>
            </div>
            <p className="text-xs text-[#4A5568] max-w-3xl leading-relaxed">
              Gera e gerencia apresentações PowerPoint (.pptx) editáveis no padrão Katalisis.
              Persistência durável em nuvem privada (Supabase Storage), rastreamento criptográfico SHA-256,
              governança humana e linhagem de versões semanais.
            </p>
          </div>

          <div className="flex items-center space-x-2">
            <button
              onClick={loadData}
              disabled={loadingInitial}
              aria-label="Atualizar lista de apresentações"
              className="inline-flex items-center space-x-1.5 px-3 py-2 border border-[#E5E9F0] hover:bg-slate-50 text-slate-700 rounded-lg text-xs font-semibold transition focus:outline-none focus:ring-2 focus:ring-[#00C48C]"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${loadingInitial ? "animate-spin text-[#00C48C]" : ""}`} />
              <span>Atualizar</span>
            </button>
          </div>
        </div>
      </div>

      {/* Alertas de Erro e Sucesso */}
      {error && (
        <div
          role="alert"
          className="p-4 bg-red-50 border border-red-200 rounded-xl flex items-start space-x-3 text-red-800 text-sm shadow-xs"
        >
          <AlertCircle className="h-5 w-5 text-red-600 flex-shrink-0 mt-0.5" />
          <div className="flex-1">
            <p className="font-semibold">Atenção</p>
            <p className="text-xs text-red-700 mt-0.5">{error}</p>
          </div>
          <button
            onClick={() => setError(null)}
            className="text-red-500 hover:text-red-700 text-xs p-1 rounded"
            aria-label="Fechar alerta de erro"
          >
            <X className="h-4 w-4" />
          </button>
        </div>
      )}

      {successMessage && (
        <div
          role="status"
          className="p-4 bg-emerald-50 border border-emerald-200 rounded-xl flex items-start space-x-3 text-emerald-800 text-sm shadow-xs"
        >
          <CheckCircle2 className="h-5 w-5 text-emerald-600 flex-shrink-0 mt-0.5" />
          <div className="flex-1">
            <p className="font-semibold">Sucesso</p>
            <p className="text-xs text-emerald-700 mt-0.5">{successMessage}</p>
          </div>
          <button
            onClick={() => setSuccessMessage(null)}
            className="text-emerald-500 hover:text-emerald-700 text-xs p-1 rounded"
            aria-label="Fechar alerta de sucesso"
          >
            <X className="h-4 w-4" />
          </button>
        </div>
      )}

      {/* Grid de Seleção dos 4 Modelos Prioritários Katalisis */}
      <div className="space-y-3">
        <div className="flex items-center justify-between">
          <h3 className="text-xs font-bold uppercase tracking-wider text-[#64748B]">
            Modelos Prioritários da Firma
          </h3>
          <span className="text-[11px] text-slate-500">
            Selecione um modelo para configurar a geração
          </span>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
          {templates.map((tpl) => {
            const isSelected = selectedType === tpl.type;
            return (
              <button
                type="button"
                key={tpl.type}
                onClick={() => setSelectedType(tpl.type)}
                className={`text-left rounded-xl border p-4 transition-all duration-200 flex flex-col justify-between focus:outline-none focus:ring-2 focus:ring-[#00C48C] ${
                  isSelected
                    ? "border-[#00C48C] bg-[#F0FDF8] ring-1 ring-[#00C48C]/40 shadow-xs"
                    : "border-[#E5E9F0] bg-white hover:border-[#CBD5E1]"
                }`}
              >
                <div className="space-y-2 w-full">
                  <div className="flex items-center justify-between">
                    <span
                      className={`text-[11px] font-semibold px-2 py-0.5 rounded-full ${
                        isSelected ? "bg-[#00C48C] text-[#0F2A4A]" : "bg-[#F1F5F9] text-[#475569]"
                      }`}
                    >
                      Padrão Katalisis
                    </span>
                    {tpl.available ? (
                      <span className="text-[10px] text-emerald-700 bg-emerald-100/60 px-2 py-0.5 rounded-full font-medium flex items-center gap-1">
                        <FileCheck className="h-3 w-3" /> Template Ativo
                      </span>
                    ) : (
                      <span
                        className="text-[10px] text-amber-700 bg-amber-50 px-2 py-0.5 rounded-full font-medium flex items-center gap-1"
                        title="Template oficial aguardado; gerador em modo estrutural"
                      >
                        <Clock className="h-3 w-3" /> Layout Padrão
                      </span>
                    )}
                  </div>
                  <h4 className="font-bold text-[#0F2A4A] text-sm">{tpl.name}</h4>
                  <p className="text-xs text-[#64748B] line-clamp-3 leading-relaxed">
                    {tpl.description}
                  </p>
                </div>

                <div className="mt-4 pt-3 border-t border-slate-100 text-[11px] text-slate-500 w-full flex items-center justify-between">
                  <span>{tpl.expected_sections.length} seções</span>
                  {isSelected && <span className="font-bold text-[#00C48C]">Selecionado</span>}
                </div>
              </button>
            );
          })}
        </div>
      </div>

      {/* Formulário de Configuração & Disparo de Geração */}
      {selectedTemplate && (
        <form
          onSubmit={handleGenerate}
          className="bg-white border border-[#E5E9F0] rounded-xl p-6 shadow-sm space-y-4"
        >
          <div className="flex flex-col md:flex-row items-start md:items-center justify-between gap-4 pb-4 border-b border-slate-100">
            <div>
              <h4 className="font-bold text-[#0F2A4A] text-base">
                Gerar Apresentação: {selectedTemplate.name}
              </h4>
              <p className="text-xs text-[#64748B] mt-0.5">
                Consulte o acervo de documentos, classifique evidências e compile o PPTX editável.
              </p>
            </div>

            <button
              type="submit"
              disabled={generating}
              className="flex items-center space-x-2 bg-[#0F2A4A] hover:bg-[#1A365D] text-white px-5 py-2.5 rounded-lg font-medium text-sm transition shadow-sm disabled:opacity-50 disabled:cursor-not-allowed whitespace-nowrap focus:outline-none focus:ring-2 focus:ring-[#00C48C]"
            >
              {generating ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin text-[#00C48C]" />
                  <span>Gerando Deck & Gravando no Storage...</span>
                </>
              ) : (
                <>
                  <Sparkles className="h-4 w-4 text-[#00C48C]" />
                  <span>Gerar Apresentação (.pptx)</span>
                </>
              )}
            </button>
          </div>

          {/* Opções Contextuais */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
            {/* Público-Alvo */}
            <div className="space-y-1">
              <label className="font-semibold text-slate-700">Público-Alvo Executivo:</label>
              <select
                value={targetAudience}
                onChange={(e) => setTargetAudience(e.target.value)}
                className="w-full border border-slate-200 rounded-lg p-2 bg-slate-50 text-slate-800 text-xs focus:ring-2 focus:ring-[#00C48C] focus:outline-none"
              >
                <option value="Diretoria Executiva / Conselho">Diretoria Executiva / Conselho (Foco em Resultados & Decisões)</option>
                <option value="Comitê de Operações">Comitê de Operações (Foco em Processos & Entregas)</option>
                <option value="Equipe do Projeto">Equipe do Projeto (Foco em Rituais & Roadmap)</option>
              </select>
            </div>

            {/* Número da Semana (para follow-up semanal) */}
            {selectedType === "followup_semanal" && (
              <div className="space-y-1">
                <label className="font-semibold text-slate-700">Semana de Referência:</label>
                <input
                  type="number"
                  min="1"
                  max="52"
                  value={weekNumber}
                  onChange={(e) => setWeekNumber(Number(e.target.value))}
                  className="w-full border border-slate-200 rounded-lg p-2 bg-slate-50 text-slate-800 text-xs focus:ring-2 focus:ring-[#00C48C] focus:outline-none"
                />
              </div>
            )}
          </div>

          {/* Evolução Incremental a partir de Deck Anterior */}
          {previousVersionCandidates.length > 0 && (
            <div className="p-3.5 bg-slate-50 border border-slate-200 rounded-lg text-xs space-y-2">
              <div className="flex items-center justify-between">
                <div className="flex items-center space-x-2 font-semibold text-[#0F2A4A]">
                  <GitBranch className="h-4 w-4 text-[#00C48C]" />
                  <span>Evolução Incremental de Linhagem Semanal</span>
                </div>
                <label className="flex items-center space-x-2 cursor-pointer font-medium text-slate-700">
                  <input
                    type="checkbox"
                    checked={evolveFromPrevious}
                    onChange={(e) => setEvolveFromPrevious(e.target.checked)}
                    className="rounded text-[#00C48C] focus:ring-[#00C48C]"
                  />
                  <span>Evoluir de versão anterior</span>
                </label>
              </div>

              {evolveFromPrevious && (
                <div className="pt-2 flex flex-col sm:flex-row sm:items-center gap-2">
                  <span className="text-slate-600">Deck base de referência:</span>
                  <select
                    value={baseDeckId}
                    onChange={(e) => setBaseDeckId(e.target.value)}
                    className="border border-slate-200 rounded p-1.5 bg-white text-slate-800 text-xs flex-1 focus:ring-1 focus:ring-[#00C48C] focus:outline-none"
                  >
                    {previousVersionCandidates.map((cand) => (
                      <option key={cand.deck_id} value={cand.deck_id}>
                        v{cand.version_number || 1} {cand.week_number ? `(Semana ${cand.week_number})` : ""} — {formatDate(cand.criado_em)} ({cand.total_slides} slides)
                      </option>
                    ))}
                  </select>
                </div>
              )}
            </div>
          )}

          {/* Instruções Adicionais Opcionais */}
          <div className="space-y-1">
            <label className="text-xs font-semibold text-slate-700">
              Diretrizes Específicas do Consultor Líder (Opcional):
            </label>
            <input
              type="text"
              placeholder="Ex: Dar ênfase especial à redução de custos operacionais e riscos tributários da Semana 2."
              value={customInstructions}
              onChange={(e) => setCustomInstructions(e.target.value)}
              className="w-full border border-slate-200 rounded-lg p-2.5 text-xs text-slate-800 placeholder-slate-400 focus:ring-2 focus:ring-[#00C48C] focus:outline-none"
            />
          </div>
        </form>
      )}

      {/* Lista de Apresentações Salvas no Projeto */}
      <div className="bg-white border border-[#E5E9F0] rounded-xl p-6 shadow-sm space-y-4">
        <div className="flex items-center justify-between pb-3 border-b border-slate-100">
          <div>
            <h3 className="font-bold text-[#0F2A4A] text-base">
              Apresentações Persistidas no Projeto ({decks.length})
            </h3>
            <p className="text-xs text-[#64748B]">
              Histórico durável, integridade verificada e links de download autenticado.
            </p>
          </div>
        </div>

        {decks.length === 0 ? (
          <div className="py-12 text-center text-slate-500 space-y-2">
            <Presentation className="h-10 w-10 text-slate-300 mx-auto" />
            <p className="text-sm font-semibold text-slate-700">Nenhum deck gerado ainda neste projeto.</p>
            <p className="text-xs text-slate-400 max-w-sm mx-auto">
              Selecione um dos 4 modelos oficiais acima e clique em "Gerar Apresentação" para criar o primeiro deck executivo.
            </p>
          </div>
        ) : (
          <div className="divide-y divide-slate-100">
            {decks.map((deck, idx) => {
              const isLatest = idx === 0;
              const hasCloudStorage = Boolean(deck.caminho_storage);

              return (
                <div
                  key={deck.deck_id}
                  className="py-4 flex flex-col md:flex-row md:items-center justify-between gap-4 transition hover:bg-slate-50/50 p-2 rounded-lg"
                >
                  <div className="space-y-1.5 flex-1">
                    <div className="flex items-center flex-wrap gap-2">
                      <span className="font-bold text-sm text-[#0F2A4A]">
                        {deck.presentation_type.replace("_", " ").toUpperCase()}{" "}
                        {deck.week_number && `— Semana ${deck.week_number}`}
                      </span>

                      {/* Badge Versão */}
                      <span className="bg-slate-100 text-[#0F2A4A] font-mono text-xs px-2 py-0.5 rounded font-bold">
                        v{deck.version_number || 1}
                      </span>

                      {isLatest && (
                        <span className="bg-[#00C48C]/15 text-emerald-800 text-[10px] px-2 py-0.5 rounded-full font-bold uppercase">
                          Mais Recente
                        </span>
                      )}

                      {/* Badge de Status de Revisão */}
                      <span
                        className={`text-[10px] px-2 py-0.5 rounded-full font-semibold uppercase ${
                          deck.review_status === "aprovado"
                            ? "bg-emerald-100 text-emerald-800"
                            : deck.review_status === "em_revisao"
                            ? "bg-blue-100 text-blue-800"
                            : "bg-slate-100 text-slate-700"
                        }`}
                      >
                        {deck.review_status || "rascunho"}
                      </span>

                      {/* Badge Storage vs Local */}
                      {hasCloudStorage ? (
                        <span
                          className="bg-emerald-50 text-emerald-700 border border-emerald-200 text-[10px] px-2 py-0.5 rounded-full font-medium flex items-center gap-1"
                          title={`Persistido no Supabase Storage: ${deck.caminho_storage}`}
                        >
                          <Cloud className="h-3 w-3" /> Nuvem ({formatBytes(deck.tamanho_bytes)})
                        </span>
                      ) : (
                        <span
                          className="bg-amber-50 text-amber-800 border border-amber-200 text-[10px] px-2 py-0.5 rounded-full font-medium flex items-center gap-1"
                          title="Arquivo gravado apenas no disco efêmero local"
                        >
                          <HardDrive className="h-3 w-3" /> Disco Local (Legado)
                        </span>
                      )}
                    </div>

                    <div className="flex items-center space-x-3 text-xs text-slate-500">
                      <span>{deck.total_slides} slides</span>
                      {deck.criado_em && <span>• Criado em {formatDate(deck.criado_em)}</span>}
                      {deck.hash_sha256 && (
                        <span className="font-mono text-[10px] text-slate-400" title={`SHA-256: ${deck.hash_sha256}`}>
                          • SHA: {deck.hash_sha256.slice(0, 10)}...
                        </span>
                      )}
                    </div>

                    {deck.change_summary && (
                      <p className="text-xs text-blue-800 bg-blue-50/60 p-1.5 rounded border border-blue-100">
                        <span className="font-semibold">Linhagem:</span> {deck.change_summary}
                      </p>
                    )}
                  </div>

                  {/* Ações do Deck */}
                  <div className="flex items-center space-x-2 flex-wrap gap-y-2">
                    {/* Botão de Detalhes / Prévia */}
                    <button
                      type="button"
                      onClick={() => setCurrentDeck(deck)}
                      className="inline-flex items-center space-x-1 px-3 py-1.5 border border-slate-200 hover:bg-slate-100 text-slate-700 rounded-lg text-xs font-medium transition focus:outline-none focus:ring-2 focus:ring-[#00C48C]"
                    >
                      <Eye className="h-3.5 w-3.5" />
                      <span>Ver Slides</span>
                    </button>

                    {/* Botão de Histórico */}
                    <button
                      type="button"
                      onClick={() => handleOpenHistory(deck)}
                      className="inline-flex items-center space-x-1 px-3 py-1.5 border border-slate-200 hover:bg-slate-100 text-slate-700 rounded-lg text-xs font-medium transition focus:outline-none focus:ring-2 focus:ring-[#00C48C]"
                    >
                      <History className="h-3.5 w-3.5 text-blue-600" />
                      <span>Histórico</span>
                    </button>

                    {/* Botão de Migração se for Legado */}
                    {!hasCloudStorage && (
                      <button
                        type="button"
                        onClick={() => handleMigrate(deck.deck_id)}
                        disabled={migratingId === deck.deck_id}
                        className="inline-flex items-center space-x-1 px-3 py-1.5 border border-amber-300 bg-amber-50 hover:bg-amber-100 text-amber-800 rounded-lg text-xs font-semibold transition focus:outline-none focus:ring-2 focus:ring-amber-500"
                      >
                        {migratingId === deck.deck_id ? (
                          <Loader2 className="h-3.5 w-3.5 animate-spin" />
                        ) : (
                          <Cloud className="h-3.5 w-3.5" />
                        )}
                        <span>Migrar Nuvem</span>
                      </button>
                    )}

                    {/* Botão de Download Autenticado Seguro */}
                    <button
                      type="button"
                      onClick={() => handleDownload(deck)}
                      disabled={downloadingId === deck.deck_id}
                      className="inline-flex items-center space-x-1.5 bg-[#00C48C] hover:bg-[#00B07D] text-[#0F2A4A] px-3.5 py-1.5 rounded-lg text-xs font-bold transition shadow-xs disabled:opacity-50 focus:outline-none focus:ring-2 focus:ring-[#0F2A4A]"
                    >
                      {downloadingId === deck.deck_id ? (
                        <>
                          <Loader2 className="h-3.5 w-3.5 animate-spin" />
                          <span>Baixando...</span>
                        </>
                      ) : (
                        <>
                          <Download className="h-3.5 w-3.5" />
                          <span>Baixar PPTX</span>
                        </>
                      )}
                    </button>

                    {/* Botão de Exclusão com Confirmação */}
                    <button
                      type="button"
                      onClick={() => setDeckToDelete(deck)}
                      className="p-1.5 text-slate-400 hover:text-red-600 rounded-lg transition hover:bg-red-50 focus:outline-none focus:ring-2 focus:ring-red-500"
                      title="Excluir apresentação"
                      aria-label="Excluir apresentação"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>

      {/* Prévia Detalhada dos Slides do Deck Selecionado */}
      {currentDeck && (
        <div className="bg-white border border-[#E5E9F0] rounded-xl p-6 shadow-sm space-y-4">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-3 border-b border-[#E5E9F0]">
            <div>
              <h4 className="font-bold text-[#0F2A4A] text-base">
                Prévia: {currentDeck.presentation_type.replace("_", " ").toUpperCase()}{" "}
                (v{currentDeck.version_number || 1})
              </h4>
              <p className="text-xs text-[#64748B]">
                {currentDeck.total_slides} slides estruturados com Action Titles e evidências auditadas.
              </p>
            </div>

            <div className="flex items-center space-x-2">
              {currentDeck.review_status !== "aprovado" && (
                <button
                  type="button"
                  onClick={() => handleStatusChange("aprovado")}
                  disabled={statusUpdating}
                  className="inline-flex items-center space-x-1.5 border border-[#00C48C] text-[#0F2A4A] hover:bg-[#F0FDF8] px-3.5 py-1.5 rounded-lg font-semibold text-xs transition"
                >
                  <ShieldCheck className="h-4 w-4 text-[#00C48C]" />
                  <span>Aprovar Deck</span>
                </button>
              )}

              <button
                type="button"
                onClick={() => handleDownload(currentDeck)}
                disabled={downloadingId === currentDeck.deck_id}
                className="inline-flex items-center space-x-1.5 bg-[#00C48C] hover:bg-[#00B07D] text-[#0F2A4A] px-4 py-2 rounded-lg font-bold text-xs transition shadow-xs"
              >
                {downloadingId === currentDeck.deck_id ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  <Download className="h-4 w-4" />
                )}
                <span>Baixar PowerPoint (.pptx)</span>
              </button>
            </div>
          </div>

          {/* Cards dos Slides com Action Titles */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3 pt-2">
            {currentDeck.slides_preview.map((slide) => (
              <div
                key={slide.slide_number}
                className="p-4 bg-[#F8FAFC] border border-[#E2E8F0] rounded-xl text-xs space-y-2 flex flex-col justify-between"
              >
                <div className="space-y-1.5">
                  <div className="flex items-center justify-between">
                    <span className="font-mono font-semibold text-[#00C48C]">
                      SLIDE {slide.slide_number} • {slide.slide_type}
                    </span>
                    {slide.missing_data_warnings && slide.missing_data_warnings.length > 0 && (
                      <span className="text-amber-700 bg-amber-50 px-2 py-0.5 rounded text-[10px] font-medium">
                        Possui lacuna
                      </span>
                    )}
                  </div>
                  <h5 className="font-bold text-sm text-[#0F2A4A] leading-snug">
                    {slide.action_title}
                  </h5>
                  {slide.key_message && (
                    <p className="text-slate-600 italic">{slide.key_message}</p>
                  )}
                  {slide.evidence && slide.evidence.length > 0 && (
                    <ul className="list-disc list-inside text-slate-700 space-y-0.5 pt-1 text-[11px]">
                      {slide.evidence.map((ev, i) => (
                        <li key={i}>{ev}</li>
                      ))}
                    </ul>
                  )}
                </div>

                {slide.takeaway && (
                  <div className="pt-2 text-[11px] text-[#0F2A4A] font-semibold border-t border-slate-200 mt-2">
                    💡 Conclusão: {slide.takeaway}
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      {/* MODAL: Confirmação de Exclusão Segura */}
      {deckToDelete && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
          <div className="bg-white rounded-xl max-w-md w-full p-6 space-y-4 shadow-xl border border-slate-200">
            <div className="flex items-start space-x-3 text-red-600">
              <div className="p-2 bg-red-50 rounded-lg">
                <AlertTriangle className="h-6 w-6" />
              </div>
              <div>
                <h4 className="text-base font-bold text-[#0F2A4A]">Excluir Apresentação?</h4>
                <p className="text-xs text-slate-500 mt-0.5">
                  Esta ação é irreversível e removerá o arquivo do Supabase Storage.
                </p>
              </div>
            </div>

            <div className="p-3 bg-slate-50 rounded-lg text-xs space-y-1 text-slate-700">
              <p>
                <span className="font-semibold">Tipo:</span>{" "}
                {deckToDelete.presentation_type.replace("_", " ").toUpperCase()} (v{deckToDelete.version_number || 1})
              </p>
              <p>
                <span className="font-semibold">ID do Deck:</span>{" "}
                <code className="font-mono text-[11px]">{deckToDelete.deck_id}</code>
              </p>
              {deckToDelete.caminho_storage && (
                <p>
                  <span className="font-semibold">Caminho Storage:</span>{" "}
                  <code className="font-mono text-[11px]">{deckToDelete.caminho_storage}</code>
                </p>
              )}
            </div>

            <div className="flex items-center justify-end space-x-3 pt-2">
              <button
                type="button"
                onClick={() => setDeckToDelete(null)}
                disabled={Boolean(deletingId)}
                className="px-4 py-2 border border-slate-300 rounded-lg text-xs font-semibold text-slate-700 hover:bg-slate-50 transition"
              >
                Cancelar
              </button>
              <button
                type="button"
                onClick={confirmDelete}
                disabled={Boolean(deletingId)}
                className="px-4 py-2 bg-red-600 hover:bg-red-700 text-white rounded-lg text-xs font-semibold transition flex items-center space-x-1.5 shadow-sm"
              >
                {deletingId ? (
                  <>
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                    <span>Excluindo...</span>
                  </>
                ) : (
                  <>
                    <Trash2 className="h-3.5 w-3.5" />
                    <span>Confirmar Exclusão</span>
                  </>
                )}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* MODAL: Histórico e Árvore de Linhagem de Versões */}
      {historyDeck && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
          <div className="bg-white rounded-xl max-w-2xl w-full p-6 space-y-4 shadow-xl border border-slate-200 max-h-[85vh] flex flex-col">
            <div className="flex items-center justify-between pb-3 border-b border-slate-100">
              <div className="flex items-center space-x-2 text-[#0F2A4A]">
                <History className="h-5 w-5 text-[#00C48C]" />
                <h4 className="text-base font-bold">
                  Histórico de Linhagem de Versões ({historyDeck.presentation_type.replace("_", " ").toUpperCase()})
                </h4>
              </div>
              <button
                type="button"
                onClick={() => setHistoryDeck(null)}
                className="p-1 text-slate-400 hover:text-slate-600 rounded"
                aria-label="Fechar modal de histórico"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <div className="flex-1 overflow-y-auto space-y-3 pr-1">
              {loadingHistory ? (
                <div className="py-12 text-center text-slate-500 space-y-2">
                  <Loader2 className="h-8 w-8 animate-spin text-[#00C48C] mx-auto" />
                  <p className="text-xs">Rastreando árvore de versões no banco...</p>
                </div>
              ) : historyItems.length === 0 ? (
                <div className="py-8 text-center text-slate-400 text-xs">
                  Nenhum registro de linhagem anterior encontrado para esta apresentação.
                </div>
              ) : (
                <div className="space-y-4">
                  {historyItems.map((item, i) => (
                    <div
                      key={item.deck_id}
                      className="p-4 bg-slate-50 border border-slate-200 rounded-xl text-xs space-y-2"
                    >
                      <div className="flex items-center justify-between">
                        <div className="flex items-center space-x-2">
                          <span className="font-mono font-bold text-sm text-[#0F2A4A]">
                            Versão {item.version_number}
                          </span>
                          {item.week_number && (
                            <span className="text-slate-600 font-medium">
                              (Semana {item.week_number})
                            </span>
                          )}
                          <span
                            className={`text-[10px] px-2 py-0.5 rounded-full font-semibold uppercase ${
                              item.review_status === "aprovado"
                                ? "bg-emerald-100 text-emerald-800"
                                : "bg-slate-200 text-slate-700"
                            }`}
                          >
                            {item.review_status}
                          </span>
                        </div>

                        <button
                          type="button"
                          onClick={() => handleDownload({ ...historyDeck, deck_id: item.deck_id, version_number: item.version_number })}
                          disabled={downloadingId === item.deck_id}
                          className="inline-flex items-center space-x-1 text-[#00C48C] hover:underline font-bold text-xs"
                        >
                          <Download className="h-3.5 w-3.5" />
                          <span>Baixar v{item.version_number}</span>
                        </button>
                      </div>

                      <p className="text-slate-500 text-[11px]">
                        Criado em {formatDate(item.created_at)}
                      </p>

                      {item.change_summary && (
                        <div className="p-2 bg-white rounded border border-slate-200 text-slate-700">
                          <span className="font-semibold text-blue-900">Delta em relação à versão anterior:</span>{" "}
                          {item.change_summary}
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="pt-3 border-t border-slate-100 flex justify-end">
              <button
                type="button"
                onClick={() => setHistoryDeck(null)}
                className="px-4 py-2 bg-slate-100 hover:bg-slate-200 text-slate-700 rounded-lg text-xs font-semibold transition"
              >
                Fechar
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
