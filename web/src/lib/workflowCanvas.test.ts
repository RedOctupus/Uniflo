import { describe, expect, it } from "vitest";
import {
  canvasToWorkflowPlan,
  createCanvasNode,
  deleteCanvasSelection,
  detectWorkflowCycle,
  planToCanvas,
  type WorkflowCanvasData,
} from "@/lib/workflowCanvas";
import type { WorkflowPlan } from "@/lib/api";

function basePlan(): WorkflowPlan {
  return {
    id: "wf_test",
    title: "测试工作流",
    goal: "验证画板转换",
    scenario: "education.agent_lab",
    status: "draft",
    steps: [
      {
        id: "a",
        kind: "agent",
        name: "A",
        input: "input A",
        expected_output: "output A",
        output_key: "a_out",
      },
      {
        id: "b",
        kind: "tool",
        name: "B",
        input: "input B",
        expected_output: "output B",
        depends_on: ["a"],
        output_key: "b_out",
      },
      {
        id: "c",
        kind: "reflection",
        name: "C",
        input: "input C",
        expected_output: "output C",
        depends_on: ["b"],
        output_key: "c_out",
        teaching_note: "观察反思节点。",
      },
    ],
  };
}

describe("workflow canvas helpers", () => {
  it("builds canvas nodes and missing edges from an old plan", () => {
    const canvas = planToCanvas(basePlan());
    expect(canvas.nodes.map((node) => node.id)).toEqual(["a", "b", "c"]);
    expect(canvas.edges.map((edge) => [edge.from, edge.to])).toEqual([
      ["a", "b"],
      ["b", "c"],
    ]);
  });

  it("converts a canvas into topologically sorted WorkflowPlan steps", () => {
    const nodeA = createCanvasNode("agent", 20, 20);
    const nodeB = createCanvasNode("tool", 300, 20);
    const nodeC = createCanvasNode("reflection", 580, 20);
    nodeA.id = "a";
    nodeB.id = "b";
    nodeC.id = "c";
    nodeA.title = "A";
    nodeB.title = "B";
    nodeC.title = "C";
    const canvas: WorkflowCanvasData = {
      nodes: [nodeC, nodeA, nodeB],
      edges: [
        { id: "a-b", from: "a", to: "b" },
        { id: "b-c", from: "b", to: "c" },
      ],
    };

    const plan = canvasToWorkflowPlan(basePlan(), canvas);
    expect(plan.steps.map((step) => step.id)).toEqual(["a", "b", "c"]);
    expect(plan.steps[1].depends_on).toEqual(["a"]);
    expect(plan.steps[2].depends_on).toEqual(["b"]);
    expect(plan.status).toBe("draft");
  });

  it("detects cycles before saving", () => {
    const canvas = planToCanvas(basePlan());
    const cyclic = { ...canvas, edges: [...canvas.edges, { id: "c-a", from: "c", to: "a" }] };
    expect(detectWorkflowCycle(cyclic.nodes, cyclic.edges)).toBe(true);
    expect(() => canvasToWorkflowPlan(basePlan(), cyclic)).toThrow(/循环依赖/);
  });

  it("removes connected edges when deleting a node", () => {
    const canvas = planToCanvas(basePlan());
    const next = deleteCanvasSelection(canvas, { type: "node", id: "b" });
    expect(next.nodes.map((node) => node.id)).toEqual(["a", "c"]);
    expect(next.edges).toEqual([]);
  });
});
