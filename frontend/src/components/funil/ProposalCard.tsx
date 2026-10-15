"use client";

import React, { useState, useRef, useEffect } from "react";
import Link from "next/link";
import {
  MoreHorizontal,
  ArrowRight,
  Sparkles,
  CheckCircle,
  Clock,
  ExternalLink,
  Edit2,
  Archive,
  ChevronRight,
} from "lucide-react";

export interface Oportunidade {
  id: string;
  cliente: string;
  titulo: string;
  setor: string;
  tipo: string;
  natureza?: string;
  descricao?: string;
  valor_estimado: number;
  etapa: "oportunidade" | "elaboracao" | "enviada" | "negociacao" | "ganha" | "perdida";
  projeto_id?: string;
  responsavel?: string;
  responsavel_nome?: string;
  dias_etapa?: number;
  etapa_desde?: string;
}

interface ProposalCardProps {
  op: Oportunidade;
  onSelect: (op: Oportunidade) => void;
  onMoveEtapa: (opId: string, novaEtapa: string) => void;
  onCriarProjeto?: (op: Oportunidade) => void;
  onEdit?: (op: Oportunidade) => void;
  onArchive?: (opId: string) => void;
  isDragging?: boolean;
}

const ETAPAS_DISPONIVEIS = [
  { key: "oportunidade", label: "Oportunidade" },
  { key: "elaboracao", label: "Elaboração" },
  { key: "enviada", label: "Enviada" },
  { key: "negociacao", label: "Negociação" },
  { key: "ganha", label: "Ganha / Projeto" },
];

export default function ProposalCard({
  op,
  onSelect,
  onMoveEtapa,
  onCriarProjeto,
  onEdit,
  onArchive,
  isDragging = false,
}: ProposalCardProps) {
  const [menuOpen, setMenuOpen] = useState(false);
  const [moverSubmenuOpen, setMoverSubmenuOpen] = useState(false);
  const menuRef = useRef<HTMLDivElement>(null);

  // Fechar menu ao clicar fora
  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (menuRef.current && !menuRef.current.contains(event.target as Node)) {
        setMenuOpen(false);
        setMoverSubmenuOpen(false);
      }
    };
    if (menuOpen) {
      document.addEventListener("mousedown", handleClickOutside);
    }
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, [menuOpen]);

  // Cálculo de dias na etapa
  const diasNaEtapa = op.dias_etapa !== undefined
    ? op.dias_etapa
    : op.etapa_desde
    ? Math.max(1, Math.floor((Date.now() - new Date(op.etapa_desde).getTime()) / (1000 * 60 * 60 * 24)))
    : 8;

  // Responsável e avatar
  const responsavelNome = op.responsavel_nome || "Marina Costa";
  const responsavelIniciais = responsavelNome
    .split(" ")
    .map((n) => n[0])
    .slice(0, 2)
    .join("")
    .toUpperCase();

  const handleDragStart = (e: React.DragEvent) => {
    e.dataTransfer.setData("text/plain", op.id);
    e.dataTransfer.effectAllowed = "move";
  };

  return (
    <div
      draggable
      onDragStart={handleDragStart}
      onClick={() => onSelect(op)}
      className={`group relative bg-surface p-3.5 rounded-xl border border-border shadow-sm flex flex-col transition-all duration-150 cursor-grab active:cursor-grabbing hover:shadow-md hover:border-brand-navy-700/40 hover:-translate-y-0.5 select-none ${
        isDragging ? "opacity-40 scale-[0.98] border-dashed border-brand-red" : ""
      }`}
    >
      {/* 1. Linha de Metadados: Natureza (pill) + Setor (ellipsis) + Menu "⋯" */}
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-1.5 min-w-0 flex-1">
          <span className="text-[10px] font-black uppercase tracking-wider px-2 py-0.5 rounded-full bg-tag-bg text-brand-navy-700 whitespace-nowrap flex-shrink-0">
            {op.tipo || "Geral"}
          </span>
          <span
            className="text-[11px] text-text-muted truncate font-medium"
            title={op.setor}
          >
            {op.setor}
          </span>
        </div>

        {/* Menu de Ações Acessível "⋯" */}
        <div className="relative flex-shrink-0" ref={menuRef}>
          <button
            type="button"
            onClick={(e) => {
              e.stopPropagation();
              setMenuOpen(!menuOpen);
              setMoverSubmenuOpen(false);
            }}
            className="p-1 rounded-md text-text-muted hover:text-text-primary hover:bg-tag-bg transition opacity-70 group-hover:opacity-100 focus:opacity-100 focus:outline-none focus-visible:ring-1 focus-visible:ring-brand-navy-700"
            aria-label="Opções da proposta"
            aria-expanded={menuOpen}
          >
            <MoreHorizontal className="w-4 h-4" />
          </button>

          {/* Dropdown Menu */}
          {menuOpen && (
            <div
              className="absolute right-0 top-full mt-1 w-48 bg-surface rounded-xl shadow-xl border border-border py-1.5 z-30 text-xs font-medium text-text-primary animate-in fade-in zoom-in-95 duration-100"
              onClick={(e) => e.stopPropagation()}
            >
              <div className="px-3 py-1 text-[10px] font-bold uppercase tracking-wider text-text-muted border-b border-border/50 mb-1">
                Ações da Proposta
              </div>

              {/* Mover para... */}
              <div className="relative">
                <button
                  type="button"
                  onClick={() => setMoverSubmenuOpen(!moverSubmenuOpen)}
                  className="w-full px-3 py-1.5 text-left flex items-center justify-between hover:bg-tag-bg transition"
                >
                  <span className="flex items-center gap-2">
                    <ArrowRight className="w-3.5 h-3.5 text-text-muted" />
                    <span>Mover para…</span>
                  </span>
                  <ChevronRight className="w-3.5 h-3.5 text-text-muted" />
                </button>

                {moverSubmenuOpen && (
                  <div className="bg-[#FAF9F7] border-y border-border/60 py-1 pl-4 space-y-0.5">
                    {ETAPAS_DISPONIVEIS.map((e) => (
                      <button
                        key={e.key}
                        type="button"
                        disabled={e.key === op.etapa}
                        onClick={() => {
                          onMoveEtapa(op.id, e.key);
                          setMenuOpen(false);
                        }}
                        className={`w-full text-left px-2 py-1 text-[11px] rounded transition flex items-center justify-between ${
                          e.key === op.etapa
                            ? "text-text-muted opacity-50 cursor-not-allowed font-semibold"
                            : "hover:bg-surface text-text-primary hover:text-brand-red font-medium"
                        }`}
                      >
                        <span>{e.label}</span>
                        {e.key === op.etapa && <span className="text-[9px]">atual</span>}
                      </button>
                    ))}
                  </div>
                )}
              </div>

              {/* Editar */}
              <button
                type="button"
                onClick={() => {
                  setMenuOpen(false);
                  if (onEdit) onEdit(op);
                  else onSelect(op);
                }}
                className="w-full px-3 py-1.5 text-left flex items-center gap-2 hover:bg-tag-bg transition"
              >
                <Edit2 className="w-3.5 h-3.5 text-text-muted" />
                <span>Editar proposta</span>
              </button>

              {/* Abrir proposta */}
              <button
                type="button"
                onClick={() => {
                  setMenuOpen(false);
                  onSelect(op);
                }}
                className="w-full px-3 py-1.5 text-left flex items-center gap-2 hover:bg-tag-bg transition"
              >
                <ExternalLink className="w-3.5 h-3.5 text-text-muted" />
                <span>Abrir detalhes</span>
              </button>

              {/* Arquivar */}
              <div className="border-t border-border/50 my-1 pt-1">
                <button
                  type="button"
                  onClick={() => {
                    setMenuOpen(false);
                    if (onArchive) onArchive(op.id);
                    else onMoveEtapa(op.id, "perdida");
                  }}
                  className="w-full px-3 py-1.5 text-left flex items-center gap-2 text-brand-red hover:bg-red-50 transition"
                >
                  <Archive className="w-3.5 h-3.5" />
                  <span>Arquivar</span>
                </button>
              </div>
            </div>
          )}
        </div>
      </div>

      {/* 2. Nome do Cliente em Destaque */}
      <h4 className="text-xs font-bold text-text-primary uppercase tracking-wide truncate mt-2">
        {op.cliente}
      </h4>

      {/* 3. Nome do Projeto (máx. 2 linhas) */}
      <p className="text-xs text-brand-navy-700 font-medium line-clamp-2 leading-snug mt-0.5 min-h-[2rem]">
        {op.titulo}
      </p>

      {/* 4. Rodapé: Valor em negrito à esquerda e Avatar + Dias na etapa à direita */}
      <div className="pt-2.5 mt-2.5 border-t border-border/70 flex items-center justify-between gap-2">
        {/* Valor monetário sem rótulo 'VALOR ESTIMADO:' */}
        <span className="text-xs font-bold text-text-primary tabular-nums tracking-tight">
          {(op.valor_estimado || 0).toLocaleString("pt-BR", {
            style: "currency",
            currency: "BRL",
          })}
        </span>

        {/* Responsável + Dias na etapa */}
        <div className="flex items-center gap-1.5 flex-shrink-0">
          <div
            className="w-5 h-5 rounded-full bg-brand-navy-700 text-white flex items-center justify-center text-[9px] font-bold shadow-xs"
            title={`Responsável: ${responsavelNome}`}
          >
            {responsavelIniciais}
          </div>
          <div
            className="flex items-center gap-0.5 text-[10px] font-semibold text-text-muted tabular-nums"
            title={`${diasNaEtapa} dias nesta etapa`}
          >
            <Clock className="w-2.5 h-2.5 text-text-muted/80" />
            <span>{diasNaEtapa}d</span>
          </div>
        </div>
      </div>

      {/* Ação secundária específica da etapa Negociação (Requirement 5b) */}
      {op.etapa === "negociacao" && onCriarProjeto && (
        <button
          type="button"
          onClick={(e) => {
            e.stopPropagation();
            onCriarProjeto(op);
          }}
          className="mt-2.5 w-full h-7 text-[10px] font-bold uppercase tracking-wider rounded-lg border border-brand-navy text-brand-navy hover:bg-brand-navy hover:text-white transition flex items-center justify-center gap-1.5 focus:outline-none focus-visible:ring-1 focus-visible:ring-brand-navy"
        >
          <Sparkles className="w-3 h-3 text-brand-red" />
          <span>Criar Projeto</span>
        </button>
      )}

      {/* Indicador quando convertido em Ganha */}
      {op.etapa === "ganha" && op.projeto_id && (
        <div
          onClick={(e) => e.stopPropagation()}
          className="mt-2.5 pt-2 border-t border-emerald-200/70 flex items-center justify-between"
        >
          <span className="text-[10px] font-bold text-success flex items-center gap-1">
            <CheckCircle className="w-3.5 h-3.5" />
            <span>Convertido</span>
          </span>
          <Link
            href={`/projects/${op.projeto_id}`}
            className="text-[10px] font-bold text-brand-navy-700 hover:text-brand-red transition flex items-center gap-0.5"
          >
            <span>Workspace</span>
            <ChevronRight className="w-3 h-3" />
          </Link>
        </div>
      )}
    </div>
  );
}
