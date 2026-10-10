"use client";

import { useState, useEffect } from "react";
import {
  Search,
  BookOpen,
  Filter,
  FileText,
  Building,
  Calendar,
  CheckCircle,
  Sparkles,
  ExternalLink,
  Layers,
} from "lucide-react";
import { api } from "@/lib/api";

interface AcervoItem {
  id: string;
  titulo: string;
  cliente_anonimizado: string;
  setor: string;
  tipo: string;
  natureza?: string;
  ano: number;
  resultado?: string;
  metodos?: string[];
  documentos_count: number;
}

interface FonteCitada {
  documento: string;
  trecho: string;
  local: string;
  projeto: string;
  tipo: string;
}

export default function AcervoPage() {
  const [pergunta, setPergunta] = useState("");
  const [resposta, setResposta] = useState<string | null>(null);
  const [fontes, setFontes] = useState<FonteCitada[]>([]);
  const [loading, setLoading] = useState(false);

  const [setorFiltro, setSetorFiltro] = useState("");
  const [tipoFiltro, setTipoFiltro] = useState("");
  const [projetos, setProjetos] = useState<AcervoItem[]>([]);
  const [semelhantes, setSemelhantes] = useState<AcervoItem[]>([]);

  useEffect(() => {
    // Carregar acervo inicial e referências
    api
      .get("/api/v1/acervo/projetos")
      .then((data) => {
        if (Array.isArray(data)) setProjetos(data);
      })
      .catch(() => {});

    api
      .get("/api/v1/acervo/semelhantes")
      .then((data) => {
        if (Array.isArray(data)) setSemelhantes(data);
      })
      .catch(() => {});
  }, []);

  const handlePerguntar = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!pergunta.trim()) return;

    setLoading(true);
    setResposta(null);
    setFontes([]);

    try {
      const res = await api.post("/api/v1/acervo/perguntar", {
        pergunta,
        setor: setorFiltro || undefined,
        tipo: tipoFiltro || undefined,
      });

      setResposta(res.resposta);
      setFontes(res.fontes || []);
    } catch (err) {
      console.error("Erro na consulta ao acervo:", err);
      setResposta(
        "Erro ao conectar com o motor RAG do acervo. Por favor tente novamente com outros termos."
      );
    } finally {
      setLoading(false);
    }
  };

  const handleFiltrarProjetos = async () => {
    const params = new URLSearchParams();
    if (setorFiltro) params.set("setor", setorFiltro);
    if (tipoFiltro) params.set("tipo", tipoFiltro);

    try {
      const data = await api.get(`/api/v1/acervo/projetos?${params.toString()}`);
      if (Array.isArray(data)) setProjetos(data);
    } catch (err) {
      console.error(err);
    }
  };

  return (
    <div className="space-y-8 py-6">
      <div className="border-b border-[#E4E4EC] pb-6">
        <span className="text-[11px] font-black tracking-widest text-[#5F5E7C] uppercase">
          Repositório Compartilhado da Firma
        </span>
        <h1 className="text-3xl font-light text-[#002735] tracking-tight mt-1">
          Consultar Acervo Histórico
        </h1>
        <p className="text-sm text-[#5F5E7C] mt-1">
          Pesquisa de linguagem natural e filtros por ficha cadastral em mais de 1.000 projetos passados da Katalisis.
          Fontes citadas diretamente com páginas, slides e tabelas.
        </p>
      </div>

      {/* Caixa de Pergunta em Linguagem Natural */}
      <div className="bg-[#002735] rounded-3xl p-6 sm:p-8 text-white shadow-lg space-y-6">
        <div className="flex items-center gap-2">
          <Sparkles className="w-5 h-5 text-[#EA7F5E]" />
          <h2 className="text-lg font-normal text-white">
            O que você deseja investigar no acervo?
          </h2>
        </div>

        <form onSubmit={handlePerguntar} className="space-y-4">
          <div className="relative">
            <textarea
              value={pergunta}
              onChange={(e) => setPergunta(e.target.value)}
              placeholder="Ex.: Qual a metodologia utilizada pela Katalisis para dimensionar market share e elasticidade de preço no setor de combustíveis ou agro?"
              rows={3}
              className="w-full bg-white/10 border border-white/20 rounded-2xl p-4 text-white placeholder-slate-400 focus:outline-none focus:border-[#EA7F5E] text-sm resize-none"
            />
          </div>

          <div className="flex flex-wrap items-center justify-between gap-4">
            <div className="flex flex-wrap items-center gap-2 text-xs">
              <span className="text-slate-300 font-medium">Filtrar por:</span>
              <select
                value={setorFiltro}
                onChange={(e) => setSetorFiltro(e.target.value)}
                className="bg-white/10 border border-white/20 rounded-full px-3 py-1.5 text-white text-xs focus:outline-none"
              >
                <option value="" className="text-slate-900">Todos os Setores</option>
                <option value="Energia & Combustíveis" className="text-slate-900">Energia & Combustíveis</option>
                <option value="Agronegócio" className="text-slate-900">Agronegócio</option>
                <option value="Varejo" className="text-slate-900">Varejo & Bens de Consumo</option>
                <option value="Saúde" className="text-slate-900">Saúde & Farma</option>
                <option value="Serviços Financeiros" className="text-slate-900">Serviços Financeiros</option>
              </select>

              <select
                value={tipoFiltro}
                onChange={(e) => setTipoFiltro(e.target.value)}
                className="bg-white/10 border border-white/20 rounded-full px-3 py-1.5 text-white text-xs focus:outline-none"
              >
                <option value="" className="text-slate-900">Todos os Tipos</option>
                <option value="Crescimento" className="text-slate-900">Crescimento</option>
                <option value="Competitividade" className="text-slate-900">Competitividade</option>
                <option value="Produtividade" className="text-slate-900">Produtividade</option>
                <option value="Desenvolvimento" className="text-slate-900">Desenvolvimento</option>
              </select>
            </div>

            <button
              type="submit"
              disabled={loading || !pergunta.trim()}
              className="px-6 py-2.5 rounded-full bg-[#C42D3F] hover:bg-[#A5252F] text-xs font-black uppercase tracking-wider text-white transition flex items-center gap-2 shadow"
            >
              <Search className="w-4 h-4" />
              <span>{loading ? "Consultando..." : "Consultar Acervo"}</span>
            </button>
          </div>
        </form>

        {/* Resposta Estruturada */}
        {resposta && (
          <div className="pt-6 border-t border-white/10 space-y-4 bg-white/5 p-6 rounded-2xl">
            <span className="text-[10px] font-black uppercase tracking-widest text-[#EA7F5E]">
              Síntese Estratégica Fundamentada
            </span>
            <div className="text-sm leading-relaxed text-slate-100 whitespace-pre-line">
              {resposta}
            </div>

            {/* Fontes Citadas com Localização */}
            {fontes.length > 0 && (
              <div className="pt-4 space-y-2">
                <span className="text-[10px] font-black uppercase tracking-widest text-[#8FB3BF]">
                  Fontes Auditadas ({fontes.length})
                </span>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                  {fontes.map((f, i) => (
                    <div
                      key={i}
                      className="bg-white/10 p-3 rounded-xl border border-white/10 space-y-1 text-xs"
                    >
                      <div className="flex items-center justify-between">
                        <span className="font-semibold text-white">{f.documento}</span>
                        <span className="px-2 py-0.5 rounded bg-[#C42D3F] text-white text-[10px] font-bold">
                          {f.local}
                        </span>
                      </div>
                      <p className="text-slate-300 italic text-[11px]">"{f.trecho}"</p>
                      <span className="text-[10px] text-slate-400 block pt-1">
                        Projeto de Referência: {f.projeto}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}
      </div>

      {/* Projetos Semelhantes Recomendados */}
      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <div>
            <h3 className="text-lg font-semibold text-[#002735]">
              Referências Semelhantes do Acervo
            </h3>
            <p className="text-xs text-[#5F5E7C]">
              Fichas aprovadas pelo líder com clientes anonimizados e metodologias documentadas.
            </p>
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          {(semelhantes.length > 0 ? semelhantes : projetos).slice(0, 3).map((item) => (
            <div
              key={item.id}
              className="bg-white p-5 rounded-2xl border border-[#E4E4EC] shadow-sm space-y-3 hover:border-[#005268] transition"
            >
              <div className="flex items-center justify-between">
                <span className="text-[10px] font-black uppercase tracking-wider text-[#C42D3F]">
                  {item.tipo}
                </span>
                <span className="text-xs text-[#5F5E7C] font-semibold">{item.ano}</span>
              </div>

              <div>
                <h4 className="text-sm font-bold text-[#002735] leading-snug">
                  {item.titulo}
                </h4>
                <p className="text-xs text-[#005268] font-medium mt-0.5">
                  {item.cliente_anonimizado}
                </p>
              </div>

              {item.resultado && (
                <p className="text-xs text-[#5F5E7C] line-clamp-2">
                  <span className="font-semibold text-[#002735]">Resultado:</span> {item.resultado}
                </p>
              )}

              {item.metodos && item.metodos.length > 0 && (
                <div className="flex flex-wrap gap-1 pt-1">
                  {item.metodos.slice(0, 3).map((m, idx) => (
                    <span
                      key={idx}
                      className="text-[10px] bg-[#F6F6F9] text-[#005268] px-2 py-0.5 rounded-full font-medium border border-slate-200"
                    >
                      {m}
                    </span>
                  ))}
                </div>
              )}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
