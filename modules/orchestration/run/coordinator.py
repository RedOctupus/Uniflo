import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from modules.audit_trace.store.run_store import RunStore
from modules.orchestration.run.subtasks import BaseSubAgent
from shared.schemas.run import Run, SharedContext
from shared.schemas.subagent import (
    AgentRun,
    AgentRunStatus,
    LocalMemory,
    SubAgentResult,
    SubAgentTask,
    SubAgentTaskStatus,
)


class DummySubAgent(BaseSubAgent):
    def execute(
        self, task: SubAgentTask, shared_context: SharedContext
    ) -> SubAgentResult:
        # 1. Read from SharedContext
        # goal = shared_context.goal

        # 2. Use LocalMemory for its own reasoning
        self.local_memory.messages.append(
            {
                "role": "system",
                "content": f"You are {task.assigned_role}. Objective: {task.objective}",
            }
        )
        self.local_memory.intermediate_facts["started"] = True

        # 3. Simulate work
        output_summary = (
            f"Completed {task.objective} successfully as {task.assigned_role}."
        )
        structured_output = {"success": True, "details": "simulated execution"}

        # 4. Return SubAgentResult
        return SubAgentResult(
            task_id=task.task_id,
            agent_run_id="",  # Set by caller
            summary=output_summary,
            structured_output=structured_output,
        )


def utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(microsecond=0)


class Coordinator:
    """
    Phase 2 Minimal Coordinator Skeleton.

    This is NOT a complete multi-agent system.
    - It does NOT use a real complex LLM planner.
    - It does NOT support concurrent execution.
    - It does NOT handle checkpoints or schedulers.
    - It ONLY demonstrates the structural boundaries: parsing Run goals into SubAgentTasks,
      assigning roles, running sequentially, and returning SubAgentResult to update SharedContext.
    """

    def __init__(self, run_store: RunStore):
        self.store = run_store

    def plan_tasks(self, run: Run) -> List[SubAgentTask]:
        """
        Generate 1-N SubAgentTasks based on the Run's goal.
        For Phase 2, this is a minimal rule-based decomposition.
        """
        tasks = []
        goal = run.goal or "No goal provided"

        # Minimal rule-based splitting
        if "analyze" in goal.lower() and "report" in goal.lower():
            tasks.append(
                self._create_task(
                    run.run_id,
                    "Data Analysis",
                    "Analyze the provided data",
                    "data_analyst",
                )
            )
            tasks.append(
                self._create_task(
                    run.run_id,
                    "Report Generation",
                    "Generate a report based on analysis",
                    "reporter",
                )
            )
        else:
            tasks.append(
                self._create_task(run.run_id, "General Task", goal, "general_agent")
            )

        return tasks

    def _create_task(
        self, run_id: str, objective: str, details: str, role: str
    ) -> SubAgentTask:
        task_id = f"task_{uuid.uuid4().hex}"
        task = SubAgentTask(
            task_id=task_id,
            run_id=run_id,
            assigned_role=role,
            objective=objective,
            input_contract={"details": details},
            status=SubAgentTaskStatus.pending,
        )
        # Store subtask creation event
        self.store.append_run_event(
            event_id=f"evt_{uuid.uuid4().hex}",
            run_id=run_id,
            event_type="subtask_created",
            payload={
                "task_id": task.task_id,
                "assigned_role": task.assigned_role,
                "objective": task.objective,
            },
        )
        return task

    def execute_tasks(self, run: Run, tasks: List[SubAgentTask]) -> None:
        """
        Execute tasks sequentially.
        """
        for task in tasks:
            task.status = SubAgentTaskStatus.running

            # Create AgentRun
            agent_run = AgentRun(
                agent_run_id=f"arun_{uuid.uuid4().hex}",
                run_id=run.run_id,
                subtask_id=task.task_id,
                agent_role=task.assigned_role,
                input_summary=task.objective,
                status=AgentRunStatus.running,
                started_at=utc_now(),
            )
            self.store.create_agent_run(agent_run)

            self.store.append_run_event(
                event_id=f"evt_{uuid.uuid4().hex}",
                run_id=run.run_id,
                event_type="agent_run_started",
                payload={
                    "agent_run_id": agent_run.agent_run_id,
                    "task_id": task.task_id,
                    "agent_role": agent_run.agent_role,
                },
            )

            # --- Minimal Sub-Agent Execution Bridge ---
            # Instantiate the specific agent based on agent_role
            agent = DummySubAgent(role=task.assigned_role)

            # Execute with strict boundaries: pass only task and SharedContext
            # Agent will use its own LocalMemory and return SubAgentResult
            result = agent.execute(task, run.shared_context)
            result.agent_run_id = agent_run.agent_run_id

            # Update AgentRun
            agent_run.status = AgentRunStatus.completed
            agent_run.finished_at = utc_now()
            agent_run.output_summary = result.summary
            self.store.update_agent_run(agent_run)

            self.store.append_run_event(
                event_id=f"evt_{uuid.uuid4().hex}",
                run_id=run.run_id,
                event_type="agent_run_completed",
                payload={
                    "agent_run_id": agent_run.agent_run_id,
                    "task_id": task.task_id,
                    "output_summary": result.summary,
                },
            )

            task.status = SubAgentTaskStatus.completed

            # Write back to SharedContext
            self._update_shared_context(run.shared_context, result)

            # Save Run to persist SharedContext updates
            self.store.update_run(run)

    def _update_shared_context(
        self, shared_context: SharedContext, result: SubAgentResult
    ) -> None:
        """
        Write the result summary back to SharedContext.
        """
        # Append summary to confirmed_facts or a similar place in SharedContext
        fact_key = f"result_{result.task_id}"
        shared_context.confirmed_facts[fact_key] = result.summary
        if result.artifact_refs:
            shared_context.artifact_refs.extend(result.artifact_refs)
