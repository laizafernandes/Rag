import Link from "next/link";
import { ArrowRight, Layers, FileCheck, Share2, Network, ShieldCheck } from "lucide-react";

export default function HomePage() {
  return (
    <div className="space-y-12 py-6">
      {/* Hero Section */}
      <div className="text-center max-w-3xl mx-auto space-y-4">
        <div className="inline-flex items-center space-x-2 px-3 py-1 bg-brand-50 border border-brand-200 rounded-full text-xs font-semibold text-brand-700">
          <span>Sprint 1 Concluída</span>
          <span className="w-1.5 h-1.5 rounded-full bg-brand-600 animate-pulse" />
          <span>Fundação & Motores Ativos</span>
        </div>
        <h1 className="text-4xl sm:text-5xl font-extrabold text-slate-900 tracking-tight">
          Plataforma de RAG com Ontologia para Consultoria
        </h1>
        <p className="text-base sm:text-lg text-slate-600 max-w-2xl mx-auto leading-relaxed">
          Indexação de documentos corporativos em grafos de conhecimento estruturados (HKUDS LightRAG modo mix) com extração precisa via Docling e isolamento total por projeto.
        </p>
        <div className="flex items-center justify-center gap-4 pt-2">
          <Link
            href="/projects"
            className="px-6 py-3 bg-brand-600 hover:bg-brand-700 text-white font-medium rounded-xl text-sm transition shadow-sm flex items-center space-x-2"
          >
            <span>Acessar Projetos</span>
            <ArrowRight className="w-4 h-4" />
          </Link>
          <Link
            href="/login"
            className="px-6 py-3 bg-white hover:bg-slate-100 text-slate-700 border border-slate-300 font-medium rounded-xl text-sm transition shadow-sm"
          >
            <span>Autenticação Supabase</span>
          </Link>
        </div>
      </div>

      {/* Grid de Recursos do MVP */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6 pt-6">
        <div className="bg-white p-6 rounded-2xl border border-slate-200 shadow-sm space-y-3">
          <div className="p-3 bg-brand-50 text-brand-600 rounded-xl w-fit">
            <Network className="w-6 h-6" />
          </div>
          <h3 className="font-semibold text-slate-900 text-base">LightRAG (Modo Mix)</h3>
          <p className="text-xs text-slate-500 leading-relaxed">
            Combina travessia de grafos de conhecimento e busca vetorial densa com respostas fundamentadas em nós e trechos.
          </p>
        </div>

        <div className="bg-white p-6 rounded-2xl border border-slate-200 shadow-sm space-y-3">
          <div className="p-3 bg-amber-50 text-amber-600 rounded-xl w-fit">
            <FileCheck className="w-6 h-6" />
          </div>
          <h3 className="font-semibold text-slate-900 text-base">Docling Ingestion</h3>
          <p className="text-xs text-slate-500 leading-relaxed">
            Extração de tabelas, estruturas e texto de PDFs (incluindo OCR em escaneados), DOCX, PPTX e Markdown.
          </p>
        </div>

        <div className="bg-white p-6 rounded-2xl border border-slate-200 shadow-sm space-y-3">
          <div className="p-3 bg-emerald-50 text-emerald-600 rounded-xl w-fit">
            <ShieldCheck className="w-6 h-6" />
          </div>
          <h3 className="font-semibold text-slate-900 text-base">Isolamento & RLS</h3>
          <p className="text-xs text-slate-500 leading-relaxed">
            Supabase RLS no PostgreSQL e namespaces dedicados por projeto no LightRAG e Neo4j AuraDB.
          </p>
        </div>

        <div className="bg-white p-6 rounded-2xl border border-slate-200 shadow-sm space-y-3">
          <div className="p-3 bg-violet-50 text-violet-600 rounded-xl w-fit">
            <Share2 className="w-6 h-6" />
          </div>
          <h3 className="font-semibold text-slate-900 text-base">FastMCP Server</h3>
          <p className="text-xs text-slate-500 leading-relaxed">
            Integração nativa com assistentes de IA (Claude Desktop) via Model Context Protocol com streamable HTTP.
          </p>
        </div>
      </div>
    </div>
  );
}
