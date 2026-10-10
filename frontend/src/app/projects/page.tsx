"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import {
  Plus,
  FolderKanban,
  ArrowRight,
  Loader2,
  Calendar,
  Shield,
  Search,
  Layers,
  Sparkles,
} from "lucide-react";
import { fetchProjects, createProject } from "@/lib/api";

interface Project {
  id: string;
  nome: string;
  descricao?: string;
  criado_em: string;
  setor?: string;
  tipo?: string;
  natureza?: string;
  cliente?: string;
}

const SETORES = [
  "Agronegócio",
  "Bens de Consumo",
  "Educação",
  "Saúde",
  "Tecnologia & SaaS",
  "Serviços Financeiros",
  "Logística & Infra",
  "Varejo & Franquias",
  "Energia",
  "Outro",
];

const TIPOS = [
  "Crescimento",
  "Competitividade",
  "Produtividade",
  "Desenvolvimento",
];

export default function ProjectsPage() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [loading, setLoading] = useState(true);
  const [showCreateModal, setShowCreateModal] = useState(false);
  const [search, setSearch] = useState("");
  const [selectedSetor, setSelectedSetor] = useState<string>("todos");

  // Form states
  const [nome, setNome] = useState("");
  const [cliente, setCliente] = useState("");
  const [setor, setSetor] = useState(SETORES[0]);
  const [tipo, setTipo] = useState(TIPOS[0]);
  const [natureza, setNatureza] = useState("");
  const [descricao, setDescricao] = useState("");
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadProjects = async () => {
    setLoading(true);
    try {
      const data = await fetchProjects();
      setProjects(data.projetos || []);
    } catch (err: any) {
      setError(err.message || "Erro ao carregar projetos");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadProjects();
  }, []);

  const handleCreateProject = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!nome.trim()) return;

    setCreating(true);
    setError(null);
    try {
      const payloadDescricao = [
        cliente ? `Cliente: ${cliente}` : "",
        setor ? `Setor: ${setor}` : "",
        tipo ? `Tipo: ${tipo}` : "",
        natureza ? `Natureza: ${natureza}` : "",
        descricao,
      ]
        .filter(Boolean)
        .join(" | ");

      await createProject(nome, payloadDescricao);
      setNome("");
      setCliente("");
      setNatureza("");
      setDescricao("");
      setShowCreateModal(false);
      await loadProjects();
    } catch (err: any) {
      setError(err.message || "Erro ao criar projeto");
    } finally {
      setCreating(false);
    }
  };

  const filteredProjects = projects.filter((p) => {
    const matchesSearch =
      p.nome.toLowerCase().includes(search.toLowerCase()) ||
      (p.descricao && p.descricao.toLowerCase().includes(search.toLowerCase()));
    const matchesSetor =
      selectedSetor === "todos" ||
      (p.descricao && p.descricao.toLowerCase().includes(selectedSetor.toLowerCase()));
    return matchesSearch && matchesSetor;
  });

  return (
    <div className="space-y-6">
      {/* Top Banner Katalisis */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-border pb-5">
        <div>
          <div className="flex items-center space-x-2 text-xs font-semibold text-brand-navy-700 uppercase tracking-wider mb-1">
            <Shield className="w-3.5 h-3.5 text-brand-navy-700" />
            <span>Zona Restrita de Trabalho • Confidencialidade Máxima</span>
          </div>
          <h1 className="text-2xl font-bold text-text-primary tracking-tight font-heading">
            Workspaces de Consultoria Estratégica
          </h1>
          <p className="text-sm text-text-secondary mt-1 max-w-2xl">
            Cada projeto possui isolamento estrito de grafos e vetores. Não-membros não têm acesso
            ao acervo não-publicado nem aos dados brutos sob NDA.
          </p>
        </div>
        <button
          onClick={() => setShowCreateModal(true)}
          className="inline-flex items-center space-x-2 bg-brand-red hover:bg-brand-red-hover text-white px-4 py-2.5 rounded-xl text-sm font-medium transition shadow-sm self-start sm:self-auto"
        >
          <Plus className="w-4 h-4" />
          <span>Novo Projeto</span>
        </button>
      </div>

      {/* Barra de Filtros */}
      <div className="flex flex-col sm:flex-row gap-3">
        <div className="relative flex-1">
          <Search className="w-4 h-4 text-text-muted absolute left-3.5 top-3" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Filtrar projetos por título, setor ou escopo..."
            className="w-full pl-10 pr-4 py-2 text-sm border border-border rounded-xl focus:outline-none focus:ring-2 focus:ring-brand-navy-700 bg-surface text-text-primary"
          />
        </div>
        <select
          value={selectedSetor}
          onChange={(e) => setSelectedSetor(e.target.value)}
          className="px-3 py-2 text-sm border border-border rounded-xl focus:outline-none focus:ring-2 focus:ring-brand-navy-700 bg-surface text-text-primary"
        >
          <option value="todos">Todos os Setores</option>
          {SETORES.map((s) => (
            <option key={s} value={s}>
              {s}
            </option>
          ))}
        </select>
      </div>

      {error && (
        <div className="p-4 bg-tag-bg border border-border rounded-xl text-sm text-text-primary">
          {error}
        </div>
      )}

      {loading ? (
        <div className="flex flex-col items-center justify-center p-20 space-y-3">
          <Loader2 className="w-8 h-8 text-brand-navy-700 animate-spin" />
          <span className="text-sm text-text-secondary">Carregando workspaces de projetos...</span>
        </div>
      ) : filteredProjects.length === 0 ? (
        <div className="bg-surface rounded-2xl border border-border p-12 text-center max-w-lg mx-auto shadow-sm">
          <div className="w-12 h-12 bg-tag-bg text-brand-navy-700 rounded-xl flex items-center justify-center mx-auto mb-4 border border-border">
            <FolderKanban className="w-6 h-6" />
          </div>
          <h3 className="text-base font-semibold text-text-primary font-heading">
            Nenhum projeto encontrado
          </h3>
          <p className="text-sm text-text-secondary mt-1 mb-6">
            Inicie um novo projeto para ingerir apresentações (.pptx), planilhas (.xlsx) e construir a
            ontologia estratégica da firma.
          </p>
          <button
            onClick={() => setShowCreateModal(true)}
            className="inline-flex items-center space-x-2 bg-brand-navy hover:bg-brand-navy-700 text-white px-4 py-2 rounded-xl text-sm font-medium transition shadow-sm"
          >
            <Plus className="w-4 h-4" />
            <span>Criar Novo Projeto</span>
          </button>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {filteredProjects.map((proj) => (
            <Link
              key={proj.id}
              href={`/projects/${proj.id}`}
              className="bg-surface rounded-2xl border border-border p-6 shadow-sm hover:shadow-md hover:border-brand-navy-700 transition flex flex-col justify-between group"
            >
              <div>
                <div className="flex items-center justify-between mb-3">
                  <div className="p-2 bg-tag-bg text-brand-navy-700 rounded-lg">
                    <FolderKanban className="w-5 h-5" />
                  </div>
                  <span className="text-[10px] uppercase font-semibold tracking-wider px-2 py-0.5 rounded-full bg-tag-bg text-brand-navy-700">
                    Workspace Ativo
                  </span>
                </div>

                <h3 className="font-semibold text-text-primary text-lg group-hover:text-brand-navy-700 transition line-clamp-1 font-heading">
                  {proj.nome}
                </h3>
                <p className="text-xs text-text-secondary line-clamp-2 mt-2 mb-4 leading-relaxed">
                  {proj.descricao || "Base de documentos e ontologia isolada da equipe."}
                </p>
              </div>

              <div className="pt-4 border-t border-border flex items-center justify-between text-xs text-text-secondary">
                <span className="flex items-center space-x-1.5">
                  <Calendar className="w-3.5 h-3.5" />
                  <span>{new Date(proj.criado_em).toLocaleDateString("pt-BR")}</span>
                </span>
                <span className="text-brand-navy-700 font-medium inline-flex items-center space-x-1 group-hover:translate-x-1 transition-transform">
                  <span>Acessar Workspace</span>
                  <ArrowRight className="w-3.5 h-3.5" />
                </span>
              </div>
            </Link>
          ))}
        </div>
      )}

      {/* Modal Criar Projeto Katalisis */}
      {showCreateModal && (
        <div className="fixed inset-0 bg-brand-navy/60 backdrop-blur-sm z-50 flex items-center justify-center p-4">
          <div className="bg-surface rounded-2xl max-w-lg w-full p-6 shadow-2xl border border-border">
            <div className="flex items-center justify-between pb-3 border-b border-border mb-4">
              <div>
                <h3 className="text-lg font-bold text-text-primary font-heading">
                  Novo Workspace Estratégico
                </h3>
                <p className="text-xs text-text-secondary">
                  Defina o escopo do projeto da consultoria para construir o grafo e vetores no LightRAG.
                </p>
              </div>
            </div>

            <form onSubmit={handleCreateProject} className="space-y-4">
              <div>
                <label className="block text-xs font-semibold uppercase text-text-primary mb-1">
                  Codinome / Nome do Projeto *
                </label>
                <input
                  type="text"
                  required
                  value={nome}
                  onChange={(e) => setNome(e.target.value)}
                  placeholder="Ex: Projeto Alpha — Diagnóstico de Rotas B2B"
                  className="w-full px-3 py-2 text-sm border border-border rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-navy-700 bg-surface text-text-primary"
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold uppercase text-text-primary mb-1">
                    Cliente (Confidencial)
                  </label>
                  <input
                    type="text"
                    value={cliente}
                    onChange={(e) => setCliente(e.target.value)}
                    placeholder="Ex: Varejo Brasil S/A"
                    className="w-full px-3 py-2 text-sm border border-border rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-navy-700 bg-surface text-text-primary"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold uppercase text-text-primary mb-1">
                    Setor
                  </label>
                  <select
                    value={setor}
                    onChange={(e) => setSetor(e.target.value)}
                    className="w-full px-3 py-2 text-sm border border-border rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-navy-700 bg-surface text-text-primary"
                  >
                    {SETORES.map((s) => (
                      <option key={s} value={s}>
                        {s}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold uppercase text-text-primary mb-1">
                    Tipo do Projeto
                  </label>
                  <select
                    value={tipo}
                    onChange={(e) => setTipo(e.target.value)}
                    className="w-full px-3 py-2 text-sm border border-border rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-navy-700 bg-surface text-text-primary"
                  >
                    {SETORES.map((s) => (
                      <option key={s} value={s}>
                        {s}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-semibold uppercase text-text-primary mb-1">
                    Natureza
                  </label>
                  <input
                    type="text"
                    value={natureza}
                    onChange={(e) => setNatureza(e.target.value)}
                    placeholder="Ex: Diagnóstico, Precificação"
                    className="w-full px-3 py-2 text-sm border border-border rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-navy-700 bg-surface text-text-primary"
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold uppercase text-text-primary mb-1">
                  Hipótese Inicial / Escopo
                </label>
                <textarea
                  rows={2}
                  value={descricao}
                  onChange={(e) => setDescricao(e.target.value)}
                  placeholder="Hipótese a ser testada por pesquisa primária outside-in e dados reais..."
                  className="w-full px-3 py-2 text-sm border border-border rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-navy-700 bg-surface text-text-primary"
                />
              </div>

              <div className="flex items-center justify-end space-x-3 pt-4 border-t border-border">
                <button
                  type="button"
                  onClick={() => setShowCreateModal(false)}
                  className="px-4 py-2 text-sm text-text-secondary hover:text-text-primary font-medium rounded-lg"
                >
                  Cancelar
                </button>
                <button
                  type="submit"
                  disabled={creating}
                  className="px-4 py-2 text-sm bg-brand-navy hover:bg-brand-navy-700 text-white font-medium rounded-lg disabled:opacity-50 flex items-center space-x-2 shadow-sm"
                >
                  {creating && <Loader2 className="w-4 h-4 animate-spin" />}
                  <span>{creating ? "Criando Workspace..." : "Criar Workspace"}</span>
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
