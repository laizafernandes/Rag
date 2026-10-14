"use client";

import { useState, useEffect } from "react";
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
  ArrowUpRight,
} from "lucide-react";
import {
  fetchDeckTemplates,
  generateDeck,
  fetchProjectDecks,
  getDeckDownloadUrl,
  updateDeckStatus,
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
  warnings: string[];
  slides_preview: SlidePreview[];
  version_number?: number;
  week_number?: number;
  previous_deck_id?: string;
  review_status?: string;
  change_summary?: string;
}

interface Props {
  projectId: string;
}

export default function DeckGeneratorPanel({ projectId }: Props) {
  const [templates, setTemplates] = useState<DeckTemplate[]>([]);
  const [selectedType, setSelectedType] = useState<string>("proposta_comercial");
  const [evolveFromPrevious, setEvolveFromPrevious] = useState<boolean>(true);
  const [loading, setLoading] = useState<boolean>(false);
  const [statusUpdating, setStatusUpdating] = useState<boolean>(false);
  const [loadingTemplates, setLoadingTemplates] = useState<boolean>(true);
  const [currentDeck, setCurrentDeck] = useState<DeckResponse | null>(null);
  const [history, setHistory] = useState<DeckResponse[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    async function loadData() {
      setLoadingTemplates(true);
      try {
        const [tpls, decks] = await Promise.all([
          fetchDeckTemplates(),
          fetchProjectDecks(projectId).catch(() => []),
        ]);
        setTemplates(tpls);
        setHistory(decks);
        if (decks.length > 0) {
          setCurrentDeck(decks[0]);
        }
      } catch (err: any) {
        setError(err.message || "Erro ao carregar templates de apresentações");
      } finally {
        setLoadingTemplates(false);
      }
    }
    loadData();
  }, [projectId]);

  // Localizar deck da semana anterior para evolução incremental
  const latestWeeklyDeck = history.find(
    (d) => d.presentation_type === "followup_semanal"
  );

  const handleGenerate = async () => {
    setLoading(true);
    setError(null);
    try {
      const baseDeckId =
        selectedType === "followup_semanal" && evolveFromPrevious && latestWeeklyDeck
          ? latestWeeklyDeck.deck_id
          : undefined;

      const res = await generateDeck(projectId, selectedType, {
        ...(baseDeckId ? { focusAreas: [baseDeckId] } : {}),
      });

      setCurrentDeck(res);
      setHistory((prev) => [res, ...prev.filter((d) => d.deck_id !== res.deck_id)]);
    } catch (err: any) {
      setError(err.message || "Falha ao gerar apresentação executiva.");
    } finally {
      setLoading(false);
    }
  };

  const handleStatusChange = async (newStatus: string) => {
    if (!currentDeck) return;
    setStatusUpdating(true);
    try {
      const updated = await updateDeckStatus(
        projectId,
        currentDeck.deck_id,
        newStatus,
        `Status atualizado para ${newStatus} na governança da firma.`
      );
      setCurrentDeck(updated);
      setHistory((prev) =>
        prev.map((d) => (d.deck_id === updated.deck_id ? updated : d))
      );
    } catch (err: any) {
      alert(`Erro ao atualizar status: ${err.message}`);
    } finally {
      setStatusUpdating(false);
    }
  };

  const selectedTemplate = templates.find((t) => t.type === selectedType);

  return (
    <div className="space-y-6">
      {/* Header explicativo */}
      <div className="bg-white border border-[#E5E9F0] rounded-xl p-6 shadow-sm">
        <div className="flex items-start justify-between">
          <div className="space-y-1">
            <div className="flex items-center space-x-2">
              <Presentation className="h-6 w-6 text-[#0F2A4A]" />
              <h2 className="text-xl font-bold text-[#0F2A4A]">
                Gerador de Decks Executivos (Katalisis)
              </h2>
            </div>
            <p className="text-sm text-[#4A5568]">
              Gera apresentações PowerPoint (.pptx) editáveis no padrão da firma, combinando evidências do RAG,
              classificação de decisões pelo JEV (TypeSafe AI), versionamento semanal incremental e Action Titles.
            </p>
          </div>
        </div>
      </div>

      {error && (
        <div className="p-4 bg-red-50 border border-red-200 rounded-lg flex items-center space-x-3 text-red-800 text-sm">
          <AlertCircle className="h-5 w-5 text-red-600 flex-shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {/* Grid de Seleção dos 4 Modelos Prioritários */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        {templates.map((tpl) => {
          const isSelected = selectedType === tpl.type;
          return (
            <div
              key={tpl.type}
              onClick={() => setSelectedType(tpl.type)}
              className={`cursor-pointer rounded-xl border p-4 transition-all duration-200 flex flex-col justify-between ${
                isSelected
                  ? "border-[#00C48C] bg-[#F0FDF8] ring-2 ring-[#00C48C]/30 shadow-sm"
                  : "border-[#E5E9F0] bg-white hover:border-[#CBD5E1]"
              }`}
            >
              <div className="space-y-2">
                <div className="flex items-center justify-between">
                  <span
                    className={`text-xs font-semibold px-2.5 py-0.5 rounded-full ${
                      isSelected
                        ? "bg-[#00C48C] text-white"
                        : "bg-[#F1F5F9] text-[#475569]"
                    }`}
                  >
                    Modelo Oficial
                  </span>
                  {tpl.available ? (
                    <span className="text-[11px] text-emerald-700 bg-emerald-50 px-2 py-0.5 rounded-full font-medium flex items-center gap-1">
                      <FileCheck className="h-3 w-3" /> Template Ativo
                    </span>
                  ) : (
                    <span
                      className="text-[11px] text-amber-700 bg-amber-50 px-2 py-0.5 rounded-full font-medium flex items-center gap-1"
                      title="Template oficial aguardado; gerador em modo estrutural"
                    >
                      <Clock className="h-3 w-3" /> Layout Padrão
                    </span>
                  )}
                </div>
                <h3 className="font-bold text-[#0F2A4A] text-base">{tpl.name}</h3>
                <p className="text-xs text-[#64748B] line-clamp-3 leading-relaxed">
                  {tpl.description}
                </p>
              </div>

              <div className="mt-4 pt-3 border-t border-slate-100 text-[11px] text-slate-500">
                {tpl.expected_sections.length} seções estruturadas
              </div>
            </div>
          );
        })}
      </div>

      {/* Painel de Ação de Geração & Configuração de Versionamento */}
      {selectedTemplate && (
        <div className="bg-white border border-[#E5E9F0] rounded-xl p-6 shadow-sm space-y-4">
          <div className="flex flex-col md:flex-row items-start md:items-center justify-between gap-4">
            <div className="space-y-1">
              <h4 className="font-semibold text-[#0F2A4A]">
                Gerar: {selectedTemplate.name}
              </h4>
              <p className="text-xs text-[#64748B]">
                O motor consultará o acervo deste projeto, validará hipóteses no JEV e estruturará os slides com Action Titles.
              </p>
              {!selectedTemplate.available && (
                <p className="text-xs text-amber-700 flex items-center gap-1 mt-1">
                  <AlertCircle className="h-3.5 w-3.5" />
                  Template oficial <code className="bg-amber-100 px-1 rounded">{selectedTemplate.template_filename}</code> pendente. Será aplicado layout estrutural Katalisis 16:9.
                </p>
              )}
            </div>

            <button
              onClick={handleGenerate}
              disabled={loading}
              className="flex items-center space-x-2 bg-[#0F2A4A] hover:bg-[#1A365D] text-white px-5 py-2.5 rounded-lg font-medium text-sm transition-colors shadow-sm disabled:opacity-50 disabled:cursor-not-allowed whitespace-nowrap"
            >
              {loading ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin text-[#00C48C]" />
                  <span>Orquestrando RAG + JEV...</span>
                </>
              ) : (
                <>
                  <Sparkles className="h-4 w-4 text-[#00C48C]" />
                  <span>Gerar Apresentação (.pptx)</span>
                </>
              )}
            </button>
          </div>

          {/* Opção de Evolução Semanal Incremental */}
          {selectedType === "followup_semanal" && latestWeeklyDeck && (
            <div className="pt-3 border-t border-slate-100 flex items-center space-x-3 text-xs bg-slate-50 p-3 rounded-lg">
              <GitBranch className="h-4 w-4 text-[#00C48C] flex-shrink-0" />
              <div className="flex-1">
                <span className="font-medium text-[#0F2A4A]">
                  Evolução Semanal Incremental:
                </span>{" "}
                <span className="text-slate-600">
                  Utilizar versão anterior ({latestWeeklyDeck.week_number ? `Semana ${latestWeeklyDeck.week_number}` : "Semana 1"}, v{latestWeeklyDeck.version_number || 1}) como base contextual para atualizar entregas e métricas.
                </span>
              </div>
              <label className="flex items-center space-x-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={evolveFromPrevious}
                  onChange={(e) => setEvolveFromPrevious(e.target.checked)}
                  className="rounded text-[#00C48C] focus:ring-[#00C48C]"
                />
                <span className="font-semibold text-slate-700">Ativar</span>
              </label>
            </div>
          )}
        </div>
      )}

      {/* Exibição do Deck Concluído com Status de Revisão & Linhagem */}
      {currentDeck && (
        <div className="bg-white border border-[#E5E9F0] rounded-xl p-6 shadow-sm space-y-5">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-4 border-b border-[#E5E9F0]">
            <div className="space-y-1">
              <div className="flex items-center space-x-2.5">
                <CheckCircle2 className="h-5 w-5 text-[#00C48C]" />
                <h3 className="font-bold text-[#0F2A4A] text-lg">
                  {currentDeck.presentation_type.replace("_", " ").toUpperCase()}{" "}
                  {currentDeck.week_number && `— Semana ${currentDeck.week_number}`}
                  <span className="ml-2 text-xs font-mono font-bold bg-[#E2E8F0] text-[#0F2A4A] px-2 py-0.5 rounded">
                    v{currentDeck.version_number || 1}
                  </span>
                </h3>

                {/* Badge de Status de Revisão */}
                <span
                  className={`text-xs px-2.5 py-0.5 rounded-full font-semibold uppercase ${
                    currentDeck.review_status === "aprovado"
                      ? "bg-emerald-100 text-emerald-800"
                      : currentDeck.review_status === "em_revisao"
                      ? "bg-blue-100 text-blue-800"
                      : "bg-slate-100 text-slate-700"
                  }`}
                >
                  {currentDeck.review_status || "rascunho"}
                </span>
              </div>
              <p className="text-xs text-[#64748B]">
                {currentDeck.total_slides} slides gerados  •  Arquivo editável validado.
              </p>
            </div>

            <div className="flex items-center space-x-2">
              {/* Botões de Ação de Revisão Humana */}
              {currentDeck.review_status !== "aprovado" && (
                <button
                  onClick={() => handleStatusChange("aprovado")}
                  disabled={statusUpdating}
                  className="inline-flex items-center space-x-1.5 border border-[#00C48C] text-[#0F2A4A] hover:bg-[#F0FDF8] px-3.5 py-2 rounded-lg font-semibold text-xs transition"
                >
                  <ShieldCheck className="h-4 w-4 text-[#00C48C]" />
                  <span>Aprovar Deck</span>
                </button>
              )}

              <a
                href={getDeckDownloadUrl(projectId, currentDeck.deck_id)}
                download
                className="inline-flex items-center space-x-2 bg-[#00C48C] hover:bg-[#00B07D] text-[#0F2A4A] px-5 py-2.5 rounded-lg font-bold text-sm transition-colors shadow-sm"
              >
                <Download className="h-4 w-4" />
                <span>Baixar PowerPoint (.pptx)</span>
              </a>
            </div>
          </div>

          {/* Resumo da Mudança / Linhagem de Versão */}
          {currentDeck.change_summary && (
            <div className="p-3.5 bg-blue-50 border border-blue-200 rounded-lg text-xs text-blue-900 flex items-start space-x-2.5">
              <GitBranch className="h-4 w-4 text-blue-600 flex-shrink-0 mt-0.5" />
              <div>
                <span className="font-bold">Evolução Semanal Registrada:</span>
                <p className="text-blue-800 mt-0.5">{currentDeck.change_summary}</p>
              </div>
            </div>
          )}

          {/* Avisos & Metadados */}
          {currentDeck.warnings && currentDeck.warnings.length > 0 && (
            <div className="p-3 bg-amber-50 border border-amber-200 rounded-lg text-xs text-amber-800 space-y-1">
              <span className="font-semibold">Notas de Geração & Lacunas:</span>
              <ul className="list-disc list-inside space-y-0.5 text-amber-700">
                {currentDeck.warnings.map((w, idx) => (
                  <li key={idx}>{w}</li>
                ))}
              </ul>
            </div>
          )}

          {/* Lista de Slides Gerados com Action Titles */}
          <div className="space-y-3">
            <h4 className="text-xs font-bold uppercase tracking-wider text-[#64748B]">
              Estrutura dos Slides (Storyline Executiva)
            </h4>
            <div className="space-y-2.5">
              {currentDeck.slides_preview.map((slide) => (
                <div
                  key={slide.slide_number}
                  className="p-3.5 bg-[#F8FAFC] border border-[#E2E8F0] rounded-lg text-xs space-y-1.5"
                >
                  <div className="flex items-center justify-between">
                    <span className="font-mono font-semibold text-[#00C48C]">
                      SLIDE {slide.slide_number} — {slide.slide_type}
                    </span>
                    {slide.missing_data_warnings && slide.missing_data_warnings.length > 0 && (
                      <span className="text-amber-700 bg-amber-50 px-2 py-0.5 rounded text-[11px] font-medium">
                        Possui lacuna sinalizada
                      </span>
                    )}
                  </div>
                  <div className="font-semibold text-sm text-[#0F2A4A]">
                    {slide.action_title}
                  </div>
                  {slide.key_message && (
                    <div className="text-slate-600 italic">
                      {slide.key_message}
                    </div>
                  )}
                  {slide.evidence && slide.evidence.length > 0 && (
                    <ul className="list-disc list-inside text-slate-700 space-y-0.5 pt-1">
                      {slide.evidence.map((ev, i) => (
                        <li key={i}>{ev}</li>
                      ))}
                    </ul>
                  )}
                  {slide.takeaway && (
                    <div className="pt-1.5 text-[11px] text-[#0F2A4A] font-medium border-t border-slate-200 mt-1">
                      💡 Conclusão: {slide.takeaway}
                    </div>
                  )}
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* Histórico e Linhagem de Versões */}
      {history.length > 1 && (
        <div className="bg-white border border-[#E5E9F0] rounded-xl p-6 shadow-sm space-y-3">
          <h4 className="text-xs font-bold uppercase tracking-wider text-[#64748B]">
            Histórico de Linhagem de Versões deste Projeto
          </h4>
          <div className="divide-y divide-slate-100">
            {history.map((d) => (
              <div
                key={d.deck_id}
                className="py-2.5 flex items-center justify-between text-xs"
              >
                <div className="flex items-center space-x-2">
                  <span className="font-semibold text-[#0F2A4A]">
                    {d.presentation_type.replace("_", " ").toUpperCase()}{" "}
                    {d.week_number && `(Semana ${d.week_number})`}
                  </span>
                  <span className="bg-slate-100 text-slate-700 px-1.5 py-0.5 rounded font-mono text-[11px]">
                    v{d.version_number || 1}
                  </span>
                  <span
                    className={`text-[10px] px-2 py-0.5 rounded font-semibold uppercase ${
                      d.review_status === "aprovado"
                        ? "bg-emerald-50 text-emerald-700"
                        : "bg-slate-50 text-slate-600"
                    }`}
                  >
                    {d.review_status || "rascunho"}
                  </span>
                  <span className="text-slate-400">
                    ({d.total_slides} slides)
                  </span>
                </div>
                <div className="flex items-center space-x-3">
                  <button
                    onClick={() => setCurrentDeck(d)}
                    className="text-slate-600 hover:text-[#0F2A4A] font-medium"
                  >
                    Ver Detalhes
                  </button>
                  <a
                    href={getDeckDownloadUrl(projectId, d.deck_id)}
                    download
                    className="text-[#00C48C] hover:underline font-semibold flex items-center gap-1"
                  >
                    <Download className="h-3.5 w-3.5" /> Baixar
                  </a>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
