import { graphlib, layout as runLayout } from "@dagrejs/dagre";
import type { GraphDefinition } from "../api/models";

export const NODE_WIDTH = 196;
export const NODE_HEIGHT = 76;

/** 左から右へ流れる配置を計算する（戻りのエッジは dagre が逆向きに扱う） */
export function layoutGraph(graph: GraphDefinition): Record<string, { x: number; y: number }> {
  const layout = new graphlib.Graph();
  layout.setGraph({ rankdir: "LR", nodesep: 28, ranksep: 64, marginx: 24, marginy: 24 });
  layout.setDefaultEdgeLabel(() => ({}));
  for (const node of graph.nodes) {
    const height = node.kind === "end" ? 48 : NODE_HEIGHT;
    layout.setNode(node.id, { width: NODE_WIDTH, height });
  }
  for (const edge of graph.edges) layout.setEdge(edge.source, edge.target);
  runLayout(layout);
  const positions: Record<string, { x: number; y: number }> = {};
  for (const node of graph.nodes) {
    const placed = layout.node(node.id);
    const height = node.kind === "end" ? 48 : NODE_HEIGHT;
    positions[node.id] = { x: placed.x - NODE_WIDTH / 2, y: placed.y - height / 2 };
  }
  return positions;
}
