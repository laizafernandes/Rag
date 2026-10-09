"use client";

import { useState, useEffect, useRef, useMemo } from "react";
import {
  Share2,
  ZoomIn,
  ZoomOut,
  RotateCcw,
  Info,
  BookOpen,
  Filter,
  Loader2,
  ExternalLink,
} from "lucide-react";
import { fetchGraphVisualization } from "@/lib/api";

interface GraphNode {
  id: string;
  label: string;
  type: string;
  docs?: string[];
  x?: number;
  y?: number;
  vx?: number;
  vy?: number;
}

interface GraphEdge {
  source: string;
  target: string;
  label: string;
}

const TYPE_COLORS: Record<string, { bg: string; border: string; text: string; fill: string }> = {
  Pessoa: { bg: "bg-blue-100", border: "border-blue-500", text: "text-blue-800", fill: "#3B82F6" },
  Área: { bg: "bg-purple-100", border: "border-purple-500", text: "text-purple-800", fill: "#8B5CF6" },
  Processo: { bg: "bg-amber-100", border: "border-amber-500", text: "text-amber-800", fill: "#F59E0B" },
  Documento: { bg: "bg-slate-100", border: "border-slate-500", text: "text-slate-800", fill: "#64748B" },
  Norma: { bg: "bg-red-100", border: "border-red-500", text: "text-red-800", fill: "#EF4444" },
  Equipamento: { bg: "bg-emerald-100", border: "border-emerald-500", text: "text-emerald-800", fill: "#10B981" },
  Indicador: { bg: "bg-cyan-100", border: "border-cyan-500", text: "text-cyan-800", fill: "#06B6D4" },
};

const DEFAULT_COLOR = { bg: "bg-slate-100", border: "border-slate-400", text: "text-slate-700", fill: "#6B7280" };

export default function GraphVisualizer({ projectId }: { projectId: string }) {
  const [nodes, setNodes] = useState<GraphNode[]>([]);
  const [edges, setEdges] = useState<GraphEdge[]>([]);
  const [loading, setLoading] = useState(true);
  const [selectedNode, setSelectedNode] = useState<GraphNode | null>(null);
  const [filterType, setFilterType] = useState<string>("Todos");
  const [zoom, setZoom] = useState(1);
  const [pan, setPan] = useState({ x: 0, y: 0 });
  const [isDragging, setIsDragging] = useState(false);
  const [dragStart, setDragStart] = useState({ x: 0, y: 0 });

  const containerRef = useRef<HTMLDivElement>(null);

  const loadGraph = async () => {
    setLoading(true);
    try {
      const data = await fetchGraphVisualization(projectId);
      const rawNodes: GraphNode[] = data.nodes || [];
      const rawEdges: GraphEdge[] = data.edges || [];

      // Layout geométrico circular/elíptico com espaçamento por tipo
      const count = rawNodes.length;
      const radiusX = Math.max(320, count * 35);
      const radiusY = Math.max(220, count * 25);
      const centerX = 500;
      const centerY = 350;

      const layoutNodes = rawNodes.map((n, i) => {
        const angle = (2 * Math.PI * i) / (count || 1);
        // Pequena variação radial para grafos maiores não ficarem num único anel rígido
        const rFactor = i % 2 === 0 ? 1 : 0.65;
        return {
          ...n,
          x: centerX + radiusX * rFactor * Math.cos(angle),
          y: centerY + radiusY * rFactor * Math.sin(angle),
        };
      });

      setNodes(layoutNodes);
      setEdges(rawEdges);
    } catch (err) {
      console.error("Erro ao carregar grafo:", err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadGraph();
  }, [projectId]);

  // Filtragem de nós e arestas correspondentes
  const filteredNodes = useMemo(() => {
    if (filterType === "Todos") return nodes;
    return nodes.filter((n) => n.type.toLowerCase() === filterType.toLowerCase());
  }, [nodes, filterType]);

  const activeNodeIds = useMemo(() => new Set(filteredNodes.map((n) => n.id)), [filteredNodes]);

  const filteredEdges = useMemo(() => {
    return edges.filter((e) => activeNodeIds.has(e.source) && activeNodeIds.has(e.target));
  }, [edges, activeNodeIds]);

  const nodeMap = useMemo(() => {
    const map = new Map<string, GraphNode>();
    nodes.forEach((n) => map.set(n.id, n));
    return map;
  }, [nodes]);

  // Identificar vizinhos conectados ao nó selecionado
  const connectedNodeIds = useMemo(() => {
    if (!selectedNode) return new Set<string>();
    const set = new Set<string>([selectedNode.id]);
    edges.forEach((e) => {
      if (e.source === selectedNode.id) set.add(e.target);
      if (e.target === selectedNode.id) set.add(e.source);
    });
    return set;
  }, [selectedNode, edges]);

  const connectedEdges = useMemo(() => {
    if (!selectedNode) return [];
    return edges.filter((e) => e.source === selectedNode.id || e.target === selectedNode.id);
  }, [selectedNode, edges]);

  // Handlers de Pan (arrastar tela)
  const handleMouseDown = (e: React.MouseEvent) => {
    if (e.button !== 0) return;
    setIsDragging(true);
    setDragStart({ x: e.clientX - pan.x, y: e.clientY - pan.y });
  };

  const handleMouseMove = (e: React.MouseEvent) => {
    if (!isDragging) return;
    setPan({ x: e.clientX - dragStart.x, y: e.clientY - dragStart.y });
  };

  const handleMouseUp = () => {
    setIsDragging(false);
  };

  const handleReset = () => {
    setZoom(1);
    setPan({ x: 0, y: 0 });
    setSelectedNode(null);
  };

  return (
    <div className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden flex flex-col">
      {/* Barra Superior com Controles */}
      <div className="p-4 border-b border-slate-100 flex flex-wrap items-center justify-between gap-4 bg-slate-50/50">
        <div className="flex items-center space-x-2">
          <div className="w-8 h-8 rounded-lg bg-brand-50 border border-brand-100 flex items-center justify-center">
            <Share2 className="w-4 h-4 text-brand-600" />
          </div>
          <div>
            <h3 className="text-sm font-semibold text-slate-900">Grafo de Conhecimento e Ontologia</h3>
            <p className="text-xs text-slate-500">
              {nodes.length} entidades • {edges.length} relações extraídas
            </p>
          </div>
        </div>

        {/* Filtro por tipo de entidade */}
        <div className="flex items-center space-x-2">
          <Filter className="w-3.5 h-3.5 text-slate-400" />
          <select
            value={filterType}
            onChange={(e) => setFilterType(e.target.value)}
            className="text-xs border border-slate-200 rounded-lg px-2.5 py-1.5 bg-white text-slate-700 font-medium focus:ring-1 focus:ring-brand-500"
          >
            <option value="Todos">Todos os Tipos ({nodes.length})</option>
            {Object.keys(TYPE_COLORS).map((t) => {
              const count = nodes.filter((n) => n.type.toLowerCase() === t.toLowerCase()).length;
              return (
                <option key={t} value={t}>
                  {t} ({count})
                </option>
              );
            })}
          </select>

          {/* Botões de Zoom */}
          <div className="flex items-center border border-slate-200 rounded-lg bg-white overflow-hidden ml-2">
            <button
              onClick={() => setZoom((z) => Math.min(z + 0.2, 2.5))}
              className="p-1.5 hover:bg-slate-50 text-slate-600 transition"
              title="Aumentar Zoom"
            >
              <ZoomIn className="w-4 h-4" />
            </button>
            <button
              onClick={() => setZoom((z) => Math.max(z - 0.2, 0.4))}
              className="p-1.5 hover:bg-slate-50 text-slate-600 border-l border-slate-200 transition"
              title="Diminuir Zoom"
            >
              <ZoomOut className="w-4 h-4" />
            </button>
            <button
              onClick={handleReset}
              className="p-1.5 hover:bg-slate-50 text-slate-600 border-l border-slate-200 transition"
              title="Centralizar Grafo"
            >
              <RotateCcw className="w-4 h-4" />
            </button>
          </div>
        </div>
      </div>

      {/* Legenda de Tipos */}
      <div className="px-4 py-2 border-b border-slate-100 bg-white flex flex-wrap items-center gap-2 text-[11px]">
        <span className="text-slate-400 font-medium mr-1">Ontologia:</span>
        {Object.entries(TYPE_COLORS).map(([type, color]) => (
          <span
            key={type}
            className={`inline-flex items-center space-x-1 px-2 py-0.5 rounded-full border ${color.bg} ${color.border} ${color.text} font-medium`}
          >
            <span className="w-1.5 h-1.5 rounded-full" style={{ backgroundColor: color.fill }} />
            <span>{type}</span>
          </span>
        ))}
      </div>

      {/* Canvas SVG Interativo */}
      <div
        ref={containerRef}
        onMouseDown={handleMouseDown}
        onMouseMove={handleMouseMove}
        onMouseUp={handleMouseUp}
        className="relative w-full h-[540px] bg-slate-900/95 overflow-hidden select-none cursor-grab active:cursor-grabbing"
      >
        {loading ? (
          <div className="absolute inset-0 flex flex-col items-center justify-center text-slate-400 space-y-2">
            <Loader2 className="w-8 h-8 animate-spin text-brand-500" />
            <span className="text-xs font-medium">Carregando nós e relações do Neo4j...</span>
          </div>
        ) : nodes.length === 0 ? (
          <div className="absolute inset-0 flex flex-col items-center justify-center text-slate-400 p-6 text-center">
            <Share2 className="w-10 h-10 text-slate-600 mb-2 stroke-1" />
            <p className="text-sm font-medium text-slate-300">Nenhuma entidade indexada no grafo</p>
            <p className="text-xs text-slate-500 max-w-sm mt-1">
              Faça upload de documentos no projeto para que o Docling e o LightRAG extraiam as entidades e relações ontológicas.
            </p>
          </div>
        ) : (
          <svg
            className="w-full h-full"
            style={{
              transform: `translate(${pan.x}px, ${pan.y}px) scale(${zoom})`,
              transformOrigin: "center center",
              transition: isDragging ? "none" : "transform 0.1s ease-out",
            }}
          >
            <defs>
              <marker
                id="arrow"
                viewBox="0 0 10 10"
                refX="22"
                refY="5"
                markerWidth="6"
                markerHeight="6"
                orient="auto-start-reverse"
              >
                <path d="M 0 0 L 10 5 L 0 10 z" fill="#64748B" />
              </marker>
              <marker
                id="arrow-active"
                viewBox="0 0 10 10"
                refX="22"
                refY="5"
                markerWidth="6"
                markerHeight="6"
                orient="auto-start-reverse"
              >
                <path d="M 0 0 L 10 5 L 0 10 z" fill="#38BDF8" />
              </marker>
            </defs>

            {/* Arestas / Relações */}
            <g className="edges">
              {filteredEdges.map((edge, idx) => {
                const sourceNode = nodeMap.get(edge.source);
                const targetNode = nodeMap.get(edge.target);
                if (!sourceNode?.x || !sourceNode?.y || !targetNode?.x || !targetNode?.y) return null;

                const isConnected =
                  selectedNode && (edge.source === selectedNode.id || edge.target === selectedNode.id);

                const midX = (sourceNode.x + targetNode.x) / 2;
                const midY = (sourceNode.y + targetNode.y) / 2;

                return (
                  <g key={`${edge.source}-${edge.target}-${idx}`} className="transition-opacity duration-200">
                    <line
                      x1={sourceNode.x}
                      y1={sourceNode.y}
                      x2={targetNode.x}
                      y2={targetNode.y}
                      stroke={isConnected ? "#38BDF8" : "#334155"}
                      strokeWidth={isConnected ? 2.5 : 1.2}
                      strokeDasharray={isConnected ? "none" : "3,3"}
                      markerEnd={isConnected ? "url(#arrow-active)" : "url(#arrow)"}
                      opacity={selectedNode ? (isConnected ? 1 : 0.15) : 0.75}
                    />
                    {/* Rótulo da Relação */}
                    <text
                      x={midX}
                      y={midY - 4}
                      fill={isConnected ? "#BAE6FD" : "#94A3B8"}
                      fontSize={isConnected ? "10" : "8"}
                      fontWeight={isConnected ? "600" : "normal"}
                      textAnchor="middle"
                      className="pointer-events-none select-none"
                      opacity={selectedNode ? (isConnected ? 1 : 0.2) : 0.7}
                    >
                      {edge.label}
                    </text>
                  </g>
                );
              })}
            </g>

            {/* Nós / Entidades */}
            <g className="nodes">
              {filteredNodes.map((node) => {
                if (!node.x || !node.y) return null;

                const colors = TYPE_COLORS[node.type] || DEFAULT_COLOR;
                const isSelected = selectedNode?.id === node.id;
                const isNeighbor = connectedNodeIds.has(node.id);
                const isDimmed = selectedNode && !isSelected && !isNeighbor;

                return (
                  <g
                    key={node.id}
                    transform={`translate(${node.x}, ${node.y})`}
                    onClick={(e) => {
                      e.stopPropagation();
                      setSelectedNode(isSelected ? null : node);
                    }}
                    className="cursor-pointer transition-transform duration-200"
                    opacity={isDimmed ? 0.2 : 1}
                  >
                    {/* Círculo do Nó com Efeito Halo quando Selecionado */}
                    {isSelected && (
                      <circle
                        r="26"
                        fill="none"
                        stroke="#38BDF8"
                        strokeWidth="2.5"
                        strokeDasharray="4,4"
                        className="animate-spin"
                        style={{ transformOrigin: "0 0" }}
                      />
                    )}
                    <circle
                      r={isSelected ? "18" : "14"}
                      fill={colors.fill}
                      stroke={isSelected ? "#FFFFFF" : "#1E293B"}
                      strokeWidth={isSelected ? 3 : 2}
                      className="hover:scale-110 transition-transform"
                    />

                    {/* Rótulo do Nó */}
                    <text
                      y={isSelected ? 28 : 24}
                      fill={isSelected ? "#F8FAFC" : "#CBD5E1"}
                      fontSize={isSelected ? "11" : "10"}
                      fontWeight={isSelected ? "700" : "500"}
                      textAnchor="middle"
                      className="pointer-events-none select-none"
                    >
                      {node.label.length > 22 ? `${node.label.substring(0, 20)}...` : node.label}
                    </text>
                  </g>
                );
              })}
            </g>
          </svg>
        )}

        {/* Painel Flutuante de Detalhes da Entidade Selecionada */}
        {selectedNode && (
          <div className="absolute top-4 right-4 w-80 bg-white/95 backdrop-blur rounded-xl border border-slate-200 shadow-xl p-4 text-xs space-y-3 pointer-events-auto">
            <div className="flex items-start justify-between">
              <div>
                <span
                  className={`inline-block px-2 py-0.5 rounded text-[10px] font-semibold mb-1 ${
                    (TYPE_COLORS[selectedNode.type] || DEFAULT_COLOR).bg
                  } ${(TYPE_COLORS[selectedNode.type] || DEFAULT_COLOR).text}`}
                >
                  {selectedNode.type}
                </span>
                <h4 className="text-sm font-bold text-slate-900">{selectedNode.label}</h4>
              </div>
              <button
                onClick={() => setSelectedNode(null)}
                className="text-slate-400 hover:text-slate-600 font-bold text-sm px-1"
              >
                ✕
              </button>
            </div>

            {/* Relações Diretas */}
            <div className="space-y-1.5 pt-2 border-t border-slate-100">
              <span className="font-semibold text-slate-700 flex items-center space-x-1 text-[11px]">
                <Share2 className="w-3 h-3 text-brand-600" />
                <span>Relações no Grafo ({connectedEdges.length}):</span>
              </span>
              <div className="max-h-32 overflow-y-auto space-y-1 pr-1">
                {connectedEdges.map((e, idx) => {
                  const isSource = e.source === selectedNode.id;
                  const otherLabel = isSource
                    ? nodeMap.get(e.target)?.label || e.target
                    : nodeMap.get(e.source)?.label || e.source;
                  return (
                    <div
                      key={idx}
                      className="p-1.5 rounded bg-slate-50 border border-slate-100 text-[10px] flex items-center justify-between text-slate-600"
                    >
                      <span className="font-semibold text-brand-700">{e.label}</span>
                      <span className="text-slate-500 truncate max-w-[140px] text-right">
                        {isSource ? `→ ${otherLabel}` : `← ${otherLabel}`}
                      </span>
                    </div>
                  );
                })}
              </div>
            </div>

            {/* Documentos de Origem */}
            {selectedNode.docs && selectedNode.docs.length > 0 && (
              <div className="space-y-1 pt-2 border-t border-slate-100">
                <span className="font-semibold text-slate-700 flex items-center space-x-1 text-[11px]">
                  <BookOpen className="w-3 h-3 text-slate-500" />
                  <span>Documentos de Origem:</span>
                </span>
                <div className="flex flex-wrap gap-1">
                  {selectedNode.docs.map((doc, idx) => (
                    <span
                      key={idx}
                      className="px-2 py-0.5 bg-slate-100 text-slate-700 rounded text-[10px] font-mono border border-slate-200"
                    >
                      {doc}
                    </span>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
