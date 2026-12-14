import { edgeName, nodeName } from "../../i18n/vocab";
import { i18n } from "../../i18n";
import {
  Background,
  BackgroundVariant,
  Controls,
  type Edge,
  MarkerType,
  type Node,
  ReactFlow,
  useNodesInitialized,
  useReactFlow,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import { useEffect, useMemo } from "react";
import type { Checkpoint, GraphDefinition, Metrics, Span } from "../../api/models";
import { NODE_HEIGHT, NODE_WIDTH, layoutGraph } from "../../lib/graphLayout";
import { secondsBetween } from "../../lib/format";
import { ATTR } from "../../lib/spans";
import { type FlowNodeData, GraphNodeView, type NodeState } from "./GraphNode";

const nodeTypes = { graphNode: GraphNodeView };

interface GraphViewProps {
  graph: GraphDefinition;
  checkpoint: Checkpoint | null;
  metrics: Metrics | null;
  spans: Span[];
  now: number;
  onSelectNode?: (nodeId: string) => void;
  height?: number;
  /** このノードの近くに寄せて見せる（今いるノード）。null なら全体を収める */
  focusNodeId?: string | null;
}

/** 指定のノード（今いるノード、終わった実行なら最後に着いたノード）を真ん中に、読める大きさで見せる。
 *  ノードがなければ全体を収める。グラフは横に長いので、全体を収めると文字が読めなくなるため。
 *  ノードの場所はレイアウトで決まっているので、それを使う（描画を待たずに動かせる）。 */
function FocusOnNode({ position }: { position: { x: number; y: number } | null }) {
  const { setCenter, fitView } = useReactFlow();
  const initialized = useNodesInitialized();
  const x = position?.x;
  const y = position?.y;
  useEffect(() => {
    if (x !== undefined && y !== undefined) {
      void setCenter(x + NODE_WIDTH / 2, y + NODE_HEIGHT / 2, { zoom: 0.9, duration: 400 });
    } else if (initialized) {
      void fitView({ padding: 0.12, duration: 400 });
    }
  }, [x, y, initialized, setCenter, fitView]);
  return null;
}

export function GraphView({
  graph,
  checkpoint,
  metrics,
  spans,
  now,
  onSelectNode,
  height = 460,
  focusNodeId = null,
}: GraphViewProps) {
  const positions = useMemo(() => layoutGraph(graph), [graph]);

  // 最後に通ったエッジ（このグラフで）を光らせる
  const lastEdge = useMemo(() => {
    let latest: { name: string; time: string } | null = null;
    for (const span of spans) {
      if (span.attributes[ATTR.graph] !== graph.name) continue;
      for (const event of span.events) {
        if (event.name === "edge.taken" && (!latest || event.time > latest.time)) {
          latest = { name: String(event.attributes.edge), time: event.time };
        }
      }
    }
    return latest?.name ?? null;
  }, [spans, graph.name]);

  const lastOutcomes = useMemo(() => {
    const result: Record<string, { outcome: string; time: string }> = {};
    for (const span of spans) {
      if (span.attributes[ATTR.graph] !== graph.name) continue;
      const node = span.attributes[ATTR.node] as string | undefined;
      const outcome = span.attributes[ATTR.outcome] as string | undefined;
      if (!node || !outcome || !span.end_time) continue;
      if (!result[node] || span.end_time > result[node].time) result[node] = { outcome, time: span.end_time };
    }
    return result;
  }, [spans, graph.name]);

  const nodes: Node[] = useMemo(() => {
    const frames = checkpoint?.frames ?? [];
    const current = checkpoint?.current;
    return graph.nodes.map((def) => {
      const bucket = metrics?.by_node[`${graph.name}:${def.id}`];
      let state: NodeState = bucket && bucket.count > 0 ? "visited" : "idle";
      const onStack = frames.some((frame) => frame.graph === graph.name && frame.node === def.id);
      if (onStack) state = "active";
      const running = current && current.graph === graph.name && current.node === def.id;
      if (running) state = "running";
      if (def.kind === "end" && lastOutcomes[def.id]) state = "visited";
      const data: FlowNodeData = {
        def: { ...def, label: nodeName(graph.name, def.id, def.label) },
        state,
        visits: bucket?.count ?? 0,
        seconds: bucket?.seconds ?? 0,
        lastOutcome: lastOutcomes[def.id]?.outcome ?? null,
        runningFor: running && current ? secondsBetween(current.started_at, null, now) : null,
      };
      return { id: def.id, type: "graphNode", position: positions[def.id], data, draggable: false };
    });
  }, [graph, checkpoint, metrics, positions, lastOutcomes, now]);

  const edges: Edge[] = useMemo(() => {
    const counts = checkpoint?.edge_counts ?? metrics?.edges ?? {};
    return graph.edges.map((edge, index) => {
      const name = `${edge.source}→${edge.target}`;
      const count = counts[`${graph.name}:${name}`] ?? 0;
      const isLast = lastEdge === name;
      const color = isLast ? "var(--primary)" : count > 0 ? "var(--muted-foreground)" : "var(--input)";
      const condition = edge.when ? ` [${edge.when}]` : "";
      return {
        id: `${name}#${index}`,
        source: edge.source,
        target: edge.target,
        type: "smoothstep",
        animated: isLast,
        label: `${edgeName(graph.name, edge.source, edge.on, edge.label) || (edge.on === "*" ? i18n.t("graph.otherwise") : edge.on)}${condition}${count ? `  ×${count}` : ""}`,
        labelStyle: {
          fill: isLast ? "var(--primary)" : "var(--muted-foreground)",
          fontSize: 10,
          fontFamily: "JetBrains Mono Variable",
        },
        labelBgStyle: { fill: "var(--card)", fillOpacity: 0.9 },
        labelBgPadding: [4, 2] as [number, number],
        labelBgBorderRadius: 4,
        style: {
          stroke: color,
          strokeWidth: isLast ? 2.2 : count > 0 ? 1.6 : 1,
          strokeDasharray: count > 0 || isLast ? undefined : "4 4",
        },
        markerEnd: { type: MarkerType.ArrowClosed, color, width: 16, height: 16 },
      };
    });
  }, [graph, checkpoint, metrics, lastEdge]);

  return (
    <div style={{ height }} className="overflow-hidden rounded-xl">
      <ReactFlow
        nodes={nodes}
        edges={edges}
        nodeTypes={nodeTypes}
        minZoom={0.2}
        nodesConnectable={false}
        onNodeClick={(_, node) => onSelectNode?.(node.id)}
        proOptions={{ hideAttribution: true }}
        colorMode="dark"
      >
        <Background variant={BackgroundVariant.Dots} gap={22} size={1} color="rgba(70,50,20,0.14)" />
        <Controls showInteractive={false} />
        <FocusOnNode position={focusNodeId ? (positions[focusNodeId] ?? null) : null} />
      </ReactFlow>
    </div>
  );
}
