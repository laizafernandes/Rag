"use client";

import { useState, useEffect } from "react";
import { Tag, Search, Filter, BookOpen, Share2, X, Loader2 } from "lucide-react";
import { fetchEntities, fetchEntityDetail } from "@/lib/api";

const ONTOLOGY_TYPES = ["Todos", "Pessoa", "Área", "Processo", "Documento", "Norma", "Equipamento", "Indicador"];

export default function EntityExplorer({ projectId }: { projectId: string }) {
  const [entities, setEntities] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [selectedType, setSelectedType] = useState("Todos");
  const [searchQuery, setSearchQuery] = useState("");
  const [selectedEntity, setSelectedEntity] = useState<any>(null);
  const [detailLoading, setDetailLoading] = useState(false);

  const loadEntities = async () => {
    setLoading(true);
    try {
      const tipoFilter = selectedType === "Todos" ? undefined : selectedType;
      const data = await fetchEntities(projectId, tipoFilter);
      setEntities(data || []);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadEntities();
  }, [projectId, selectedType]);

  const handleSelectEntity = async (nome: string) => {
    setDetailLoading(true);
    setSelectedEntity(null);
    try {
      const detail = await fetchEntityDetail(projectId, nome);
      setSelectedEntity(detail);
    } catch (err: any) {
      alert(`Erro ao carregar detalhes: ${err.message}`);
    } finally {
      setDetailLoading(false);
    }
  };

  const filteredEntities = entities.filter((e) =>
    e.nome.toLowerCase().includes(searchQuery.toLowerCase())
  );

  return (
    <div className="space-y-6">
      {/* Barra de Filtros e Busca */}
      <div className="bg-surface rounded-xl border border-border p-6 shadow-sm space-y-4">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div>
            <h3 className="text-base font-semibold text-text-primary flex items-center space-x-2">
              <Tag className="w-5 h-5 text-brand-navy-700" />
              <span>Entidades da Ontologia no Grafo</span>
            </h3>
            <p className="text-xs text-text-secondary mt-1">
              Conceitos estruturados identificados pelo LightRAG nos documentos do projeto.
            </p>
          </div>

          <div className="relative w-full md:w-72">
            <Search className="w-4 h-4 text-text-muted absolute left-3 top-2.5" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Buscar entidade..."
              className="w-full pl-9 pr-3 py-1.5 text-sm border border-border rounded-lg bg-surface text-text-primary placeholder:text-text-muted focus:outline-none focus:border-brand-navy-700"
            />
          </div>
        </div>

        {/* Pílulas de filtro por tipo da ontologia */}
        <div className="flex items-center gap-1.5 flex-wrap pt-2 border-t border-border">
          <span className="text-xs font-semibold text-text-muted mr-2 flex items-center space-x-1">
            <Filter className="w-3.5 h-3.5" />
            <span>Tipo:</span>
          </span>
          {ONTOLOGY_TYPES.map((t) => (
            <button
              key={t}
              onClick={() => setSelectedType(t)}
              className={`px-3 py-1 rounded-full text-xs font-medium transition ${
                selectedType === t
                  ? "bg-brand-navy-700 text-white shadow-xs"
                  : "bg-tag-bg text-text-secondary hover:text-text-primary"
              }`}
            >
              {t}
            </button>
          ))}
        </div>
      </div>

      {/* Grid de Cards de Entidades */}
      {loading ? (
        <div className="p-12 text-center text-sm text-text-secondary flex flex-col items-center space-y-2">
          <Loader2 className="w-6 h-6 animate-spin text-brand-navy-700" />
          <span>Carregando entidades do grafo...</span>
        </div>
      ) : filteredEntities.length === 0 ? (
        <div className="bg-surface p-8 rounded-xl border border-border text-center text-sm text-text-secondary">
          Nenhuma entidade encontrada para os filtros selecionados.
        </div>
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {filteredEntities.map((ent, idx) => (
            <div
              key={idx}
              onClick={() => handleSelectEntity(ent.nome)}
              className="bg-surface border border-border hover:border-brand-navy-700/30 rounded-xl p-4 shadow-xs hover:shadow-sm cursor-pointer transition flex flex-col justify-between group"
            >
              <div>
                <div className="flex items-center justify-between mb-2">
                  <span className="px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-tag-bg text-brand-navy-700 border border-border">
                    {ent.tipo}
                  </span>
                  <span className="text-[11px] text-text-muted tabular-nums">
                    {ent.grau_conectividade} relação(ões)
                  </span>
                </div>
                <h4 className="font-semibold text-text-primary group-hover:text-brand-navy-700 transition truncate">
                  {ent.nome}
                </h4>
              </div>

              <div className="pt-3 mt-3 border-t border-border flex items-center justify-between text-[11px] text-text-secondary">
                <span className="flex items-center space-x-1">
                  <BookOpen className="w-3 h-3 text-text-muted" />
                  <span className="tabular-nums">{ent.documentos_origem?.length || 0} doc(s)</span>
                </span>
                <span className="text-brand-navy-700 font-medium group-hover:underline">
                  Ver conexões →
                </span>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Modal / Detalhe da Entidade Selecionada */}
      {selectedEntity && (
        <div className="fixed inset-0 bg-brand-navy/60 backdrop-blur-sm z-50 flex items-center justify-center p-4">
          <div className="bg-surface rounded-2xl max-w-lg w-full p-6 shadow-xl border border-border space-y-4">
            <div className="flex items-start justify-between">
              <div>
                <span className="px-2.5 py-0.5 rounded-full text-xs font-semibold bg-tag-bg text-brand-navy-700 border border-border">
                  {selectedEntity.tipo}
                </span>
                <h3 className="text-xl font-bold text-text-primary mt-1">
                  {selectedEntity.nome}
                </h3>
              </div>
              <button
                onClick={() => setSelectedEntity(null)}
                className="p-1 text-text-muted hover:text-text-primary rounded-lg hover:bg-tag-bg"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <p className="text-xs text-text-secondary leading-relaxed">
              {selectedEntity.descricao}
            </p>

            {/* Relações no Grafo */}
            <div className="space-y-2">
              <h5 className="text-xs font-semibold uppercase text-text-muted flex items-center space-x-1">
                <Share2 className="w-3.5 h-3.5 text-brand-navy-700" />
                <span className="tabular-nums">Relações no Grafo ({selectedEntity.relacoes?.length || 0})</span>
              </h5>
              <div className="max-h-44 overflow-y-auto space-y-1.5 border border-border rounded-lg p-2 bg-tag-bg/50">
                {selectedEntity.relacoes?.length === 0 ? (
                  <p className="text-xs text-text-muted p-2">Nenhuma relação direta mapeada.</p>
                ) : (
                  selectedEntity.relacoes.map((rel: any, rIdx: number) => (
                    <div
                      key={rIdx}
                      className="bg-surface p-2 rounded border border-border text-xs flex items-center justify-between"
                    >
                      <span className="font-semibold text-text-primary">{selectedEntity.nome}</span>
                      <span className="px-2 py-0.5 bg-tag-bg text-brand-navy-700 text-[10px] font-mono rounded font-medium">
                        --[{rel.relacao}]--&gt;
                      </span>
                      <span className="text-text-secondary">{rel.alvo}</span>
                    </div>
                  ))
                )}
              </div>
            </div>

            {/* Documentos de Origem */}
            <div className="space-y-1">
              <h5 className="text-xs font-semibold uppercase text-text-muted flex items-center space-x-1">
                <BookOpen className="w-3.5 h-3.5 text-brand-navy-700" />
                <span>Documentos de Origem</span>
              </h5>
              <div className="flex flex-wrap gap-1.5 pt-1">
                {selectedEntity.documentos_origem?.map((d: string, dIdx: number) => (
                  <span
                    key={dIdx}
                    className="px-2 py-1 bg-tag-bg text-text-secondary rounded text-xs border border-border"
                  >
                    📄 {d}
                  </span>
                ))}
              </div>
            </div>

            <div className="pt-3 border-t border-border flex justify-end">
              <button
                onClick={() => setSelectedEntity(null)}
                className="px-4 py-2 bg-tag-bg hover:bg-border text-text-primary text-sm font-medium rounded-lg"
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
