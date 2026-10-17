"use client";

import { useParams } from "next/navigation";
import Link from "next/link";
import { ArrowLeft } from "lucide-react";
import DeckGeneratorPanel from "@/components/DeckGeneratorPanel";

export default function ProjectDecksPage() {
  const params = useParams();
  const projectId = params?.id as string;

  if (!projectId) {
    return (
      <div className="p-8 text-center text-slate-500">
        Carregando projeto...
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <Link
        href={`/projects/${projectId}`}
        className="inline-flex items-center space-x-1 text-xs font-semibold text-text-secondary hover:text-text-primary mb-2 transition"
      >
        <ArrowLeft className="w-3.5 h-3.5" />
        <span>Voltar para Visão Geral do Projeto</span>
      </Link>

      <DeckGeneratorPanel projectId={projectId} />
    </div>
  );
}
