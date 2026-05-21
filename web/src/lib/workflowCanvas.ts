import type { WorkflowPlan, WorkflowStep } from "@/lib/api";

export type WorkflowCanvasNode = {
  id: string;
  kind: WorkflowStep["kind"];
  title: string;
  input: string;
  expectedOutput: string;
  outputKey: string;
  teachingNote: string;
  x: number;
  y: number;
  width: number;
  height: number;
};

export type WorkflowCanvasEdge = {
  id: string;
  from: string;
  to: string;
};

export type WorkflowCanvasData = {
  nodes: WorkflowCanvasNode[];
  edges: WorkflowCanvasEdge[];
};

const NODE_WIDTH = 220;
const NODE_HEIGHT = 132;
const COLUMN_GAP = 280;
const ROW_GAP = 190;
const START_X = 64;
const START_Y = 64;

function edgeId(from: string, to: string): string {
  return `edge_${from}_to_${to}`;
}

function stepToNode(step: WorkflowStep, index: number, layout?: Partial<WorkflowCanvasNode>): WorkflowCanvasNode {
  const row = Math.floor(index / 3);
  const col = index % 3;
  return {
    id: step.id,
    kind: step.kind,
    title: step.name,
    input: typeof step.input === "string" ? step.input : JSON.stringify(step.input ?? "", null, 2),
    expectedOutput: step.expected_output,
    outputKey: step.output_key || step.id,
    teachingNote: step.teaching_note || "",
    x: typeof layout?.x === "number" ? layout.x : START_X + col * COLUMN_GAP,
    y: typeof layout?.y === "number" ? layout.y : START_Y + row * ROW_GAP,
    width: typeof layout?.width === "number" ? layout.width : NODE_WIDTH,
    height: typeof layout?.height === "number" ? layout.height : NODE_HEIGHT,
  };
}

function normalizeCanvas(plan: WorkflowPlan): {
  nodesById: Map<string, Partial<WorkflowCanvasNode>>;
  edges: WorkflowCanvasEdge[];
} {
  const rawCanvas = plan.canvas;
  const nodesById = new Map<string, Partial<WorkflowCanvasNode>>();
  const edges: WorkflowCanvasEdge[] = [];

  if (rawCanvas && Array.isArray(rawCanvas.nodes)) {
    rawCanvas.nodes.forEach((node) => {
      if (node && typeof node.id === "string") nodesById.set(node.id, node);
    });
  }

  if (rawCanvas && Array.isArray(rawCanvas.edges)) {
    rawCanvas.edges.forEach((edge) => {
      if (edge && typeof edge.from === "string" && typeof edge.to === "string") {
        edges.push({ id: edge.id || edgeId(edge.from, edge.to), from: edge.from, to: edge.to });
      }
    });
  }

  return { nodesById, edges };
}

export function planToCanvas(plan: WorkflowPlan): WorkflowCanvasData {
  const { nodesById, edges } = normalizeCanvas(plan);
  const validStepIds = new Set(plan.steps.map((step) => step.id));
  const nodes = plan.steps.map((step, index) => stepToNode(step, index, nodesById.get(step.id)));
  const nextEdges = edges.filter((edge) => validStepIds.has(edge.from) && validStepIds.has(edge.to));
  const edgeKeys = new Set(nextEdges.map((edge) => `${edge.from}->${edge.to}`));

  plan.steps.forEach((step) => {
    (step.depends_on || []).forEach((dep) => {
      const key = `${dep}->${step.id}`;
      if (validStepIds.has(dep) && !edgeKeys.has(key)) {
        nextEdges.push({ id: edgeId(dep, step.id), from: dep, to: step.id });
        edgeKeys.add(key);
      }
    });
  });

  return { nodes, edges: nextEdges };
}

export function detectWorkflowCycle(nodes: WorkflowCanvasNode[], edges: WorkflowCanvasEdge[]): boolean {
  const nodeIds = new Set(nodes.map((node) => node.id));
  const visiting = new Set<string>();
  const visited = new Set<string>();
  const outgoing = new Map<string, string[]>();

  nodes.forEach((node) => outgoing.set(node.id, []));
  edges.forEach((edge) => {
    if (nodeIds.has(edge.from) && nodeIds.has(edge.to)) {
      outgoing.get(edge.from)?.push(edge.to);
    }
  });

  const visit = (id: string): boolean => {
    if (visiting.has(id)) return true;
    if (visited.has(id)) return false;
    visiting.add(id);
    for (const next of outgoing.get(id) || []) {
      if (visit(next)) return true;
    }
    visiting.delete(id);
    visited.add(id);
    return false;
  };

  return nodes.some((node) => visit(node.id));
}

export function sortCanvasNodesForPlan(
  nodes: WorkflowCanvasNode[],
  edges: WorkflowCanvasEdge[],
): WorkflowCanvasNode[] {
  const byId = new Map(nodes.map((node) => [node.id, node]));
  const incomingCount = new Map(nodes.map((node) => [node.id, 0]));
  const outgoing = new Map(nodes.map((node) => [node.id, [] as string[]]));

  edges.forEach((edge) => {
    if (!byId.has(edge.from) || !byId.has(edge.to)) return;
    incomingCount.set(edge.to, (incomingCount.get(edge.to) || 0) + 1);
    outgoing.get(edge.from)?.push(edge.to);
  });

  const positionSort = (a: WorkflowCanvasNode, b: WorkflowCanvasNode) =>
    a.y === b.y ? a.x - b.x : a.y - b.y;
  const queue = nodes.filter((node) => (incomingCount.get(node.id) || 0) === 0).sort(positionSort);
  const sorted: WorkflowCanvasNode[] = [];

  while (queue.length > 0) {
    const node = queue.shift();
    if (!node) break;
    sorted.push(node);
    for (const nextId of outgoing.get(node.id) || []) {
      const nextCount = (incomingCount.get(nextId) || 0) - 1;
      incomingCount.set(nextId, nextCount);
      if (nextCount === 0) {
        const next = byId.get(nextId);
        if (next) {
          queue.push(next);
          queue.sort(positionSort);
        }
      }
    }
  }

  return sorted.length === nodes.length ? sorted : [];
}

export function canvasToWorkflowPlan(plan: WorkflowPlan, canvas: WorkflowCanvasData): WorkflowPlan {
  const sortedNodes = sortCanvasNodesForPlan(canvas.nodes, canvas.edges);
  if (!sortedNodes.length && canvas.nodes.length > 0) {
    throw new Error("存在循环依赖，请删除导致回路的连线后再保存");
  }

  const incoming = new Map<string, string[]>();
  canvas.nodes.forEach((node) => incoming.set(node.id, []));
  canvas.edges.forEach((edge) => {
    if (incoming.has(edge.to) && canvas.nodes.some((node) => node.id === edge.from)) {
      incoming.get(edge.to)?.push(edge.from);
    }
  });

  const steps: WorkflowStep[] = sortedNodes.map((node) => ({
    id: node.id,
    kind: node.kind,
    name: node.title.trim() || node.id,
    input: node.input.trim() || "待补充输入",
    expected_output: node.expectedOutput.trim() || "待补充预期输出",
    depends_on: incoming.get(node.id) || [],
    output_key: node.outputKey.trim() || node.id,
    teaching_note: node.teachingNote.trim() || null,
  }));

  return {
    ...plan,
    status: "draft",
    steps,
    canvas: {
      nodes: canvas.nodes.map((node) => ({
        id: node.id,
        x: Math.round(node.x),
        y: Math.round(node.y),
        width: node.width,
        height: node.height,
      })),
      edges: canvas.edges.map((edge) => ({ id: edge.id, from: edge.from, to: edge.to })),
    },
  };
}

export function createCanvasNode(kind: WorkflowStep["kind"], x: number, y: number): WorkflowCanvasNode {
  const id = `${kind}_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 6)}`;
  const label = kind[0].toUpperCase() + kind.slice(1);
  return {
    id,
    kind,
    title: `${label} 步骤`,
    input: "描述这一步需要读取或处理的输入。",
    expectedOutput: "描述这一步应该产出的结果。",
    outputKey: id,
    teachingNote: kind === "reflection" ? "观察这一步如何把执行结果转成可复述的知识点。" : "",
    x,
    y,
    width: NODE_WIDTH,
    height: NODE_HEIGHT,
  };
}

export function deleteCanvasSelection(
  canvas: WorkflowCanvasData,
  selection: { type: "node" | "edge"; id: string } | null,
): WorkflowCanvasData {
  if (!selection) return canvas;
  if (selection.type === "node") {
    return {
      nodes: canvas.nodes.filter((node) => node.id !== selection.id),
      edges: canvas.edges.filter((edge) => edge.from !== selection.id && edge.to !== selection.id),
    };
  }
  return {
    nodes: canvas.nodes,
    edges: canvas.edges.filter((edge) => edge.id !== selection.id),
  };
}
