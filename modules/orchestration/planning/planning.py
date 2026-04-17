import json
import time
from enum import Enum
from typing import Dict, List, Optional, Union

from pydantic import Field

from modules.orchestration.agents.base import BaseAgent
from modules.orchestration.planning.base import BaseFlow
from modules.orchestration.runtime.llm import LLM
from modules.orchestration.runtime.tools.planning import PlanningTool
from shared.schemas.runtime_messages import AgentState, Message, ToolChoice
from shared.utils.logger import logger


class PlanStepStatus(str, Enum):
    NOT_STARTED = "not_started"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    BLOCKED = "blocked"

    @classmethod
    def get_all_statuses(cls) -> list[str]:
        return [status.value for status in cls]

    @classmethod
    def get_active_statuses(cls) -> list[str]:
        return [cls.NOT_STARTED.value, cls.IN_PROGRESS.value]

    @classmethod
    def get_status_marks(cls) -> Dict[str, str]:
        return {
            cls.COMPLETED.value: "[✓]",
            cls.IN_PROGRESS.value: "[→]",
            cls.BLOCKED.value: "[!]",
            cls.NOT_STARTED.value: "[ ]",
        }


class PlanningFlow(BaseFlow):
    """A flow that manages planning and execution of tasks using agents."""

    llm: LLM = Field(default_factory=lambda: LLM())
    planning_tool: PlanningTool = Field(default_factory=PlanningTool)
    executor_keys: List[str] = Field(default_factory=list)
    active_plan_id: str = Field(default_factory=lambda: f"plan_{int(time.time())}")
    current_step_index: Optional[int] = None

    def __init__(
        self, agents: Union[BaseAgent, List[BaseAgent], Dict[str, BaseAgent]], **data
    ):
        if "executors" in data:
            data["executor_keys"] = data.pop("executors")
        if "plan_id" in data:
            data["active_plan_id"] = data.pop("plan_id")
        if "planning_tool" not in data:
            data["planning_tool"] = PlanningTool()

        super().__init__(agents, **data)
        if not self.executor_keys:
            self.executor_keys = list(self.agents.keys())

    def get_executor(self, step_type: Optional[str] = None) -> BaseAgent:
        if step_type and step_type in self.agents:
            return self.agents[step_type]
        for key in self.executor_keys:
            if key in self.agents:
                return self.agents[key]
        return self.primary_agent

    async def execute(self, input_text: str) -> str:
        try:
            if not self.primary_agent:
                raise ValueError("No primary agent available")

            if input_text:
                await self._create_initial_plan(input_text)
                if self.active_plan_id not in self.planning_tool.plans:
                    logger.error(
                        f"Plan creation failed. Plan ID {self.active_plan_id} not found in planning tool."
                    )
                    return f"Failed to create plan for: {input_text}"

            result = ""
            while True:
                self.current_step_index, step_info = await self._get_current_step_info()
                if self.current_step_index is None:
                    result += await self._finalize_plan()
                    break

                step_type = step_info.get("type") if step_info else None
                executor = self.get_executor(step_type)
                step_result = await self._execute_step(executor, step_info)
                result += step_result + "\n"

                if hasattr(executor, "state") and executor.state == AgentState.FINISHED:
                    break

            return result
        except Exception as exc:
            logger.error(f"Error in PlanningFlow: {str(exc)}")
            return f"Execution failed: {str(exc)}"

    async def _create_initial_plan(self, request: str) -> None:
        logger.info(f"Creating initial plan with ID: {self.active_plan_id}")

        system_message_content = (
            "You are a planning assistant. Create a concise, actionable plan with clear steps. "
            "Focus on key milestones rather than detailed sub-steps. "
            "Optimize for clarity and efficiency."
        )
        agents_description = []
        for key in self.executor_keys:
            if key in self.agents:
                agents_description.append(
                    {
                        "name": key.upper(),
                        "description": self.agents[key].description,
                    }
                )
        if len(agents_description) > 1:
            system_message_content += (
                f"\nNow we have {agents_description} agents. "
                f"The infomation of them are below: {json.dumps(agents_description)}\n"
                "When creating steps in the planning tool, please specify the agent names using the format '[agent_name]'."
            )

        system_message = Message.system_message(system_message_content)
        user_message = Message.user_message(
            f"Create a reasonable plan with clear steps to accomplish the task: {request}"
        )

        response = await self.llm.ask_tool(
            messages=[user_message],
            system_msgs=[system_message],
            tools=[self.planning_tool.to_param()],
            tool_choice=ToolChoice.AUTO,
        )

        if response.tool_calls:
            for tool_call in response.tool_calls:
                if tool_call.function.name == "planning":
                    args = tool_call.function.arguments
                    if isinstance(args, str):
                        try:
                            args = json.loads(args)
                        except json.JSONDecodeError:
                            logger.error(f"Failed to parse tool arguments: {args}")
                            continue
                    args["plan_id"] = self.active_plan_id
                    result = await self.planning_tool.execute(**args)
                    logger.info(f"Plan creation result: {str(result)}")
                    return

        logger.warning("Creating default plan")
        await self.planning_tool.execute(
            **{
                "command": "create",
                "plan_id": self.active_plan_id,
                "title": f"Plan for: {request[:50]}{'...' if len(request) > 50 else ''}",
                "steps": ["Analyze request", "Execute task", "Verify results"],
            }
        )

    async def _get_current_step_info(self) -> tuple[Optional[int], Optional[dict]]:
        if not self.active_plan_id or self.active_plan_id not in self.planning_tool.plans:
            logger.error(f"Plan with ID {self.active_plan_id} not found")
            return None, None

        try:
            plan_data = self.planning_tool.plans[self.active_plan_id]
            steps = plan_data.get("steps", [])
            step_statuses = plan_data.get("step_statuses", [])

            for i, step in enumerate(steps):
                status = (
                    step_statuses[i]
                    if i < len(step_statuses)
                    else PlanStepStatus.NOT_STARTED.value
                )
                if status in PlanStepStatus.get_active_statuses():
                    step_info = {"text": step}
                    import re

                    type_match = re.search(r"\[([A-Z_]+)\]", step)
                    if type_match:
                        step_info["type"] = type_match.group(1).lower()

                    try:
                        await self.planning_tool.execute(
                            command="mark_step",
                            plan_id=self.active_plan_id,
                            step_index=i,
                            step_status=PlanStepStatus.IN_PROGRESS.value,
                        )
                    except Exception as exc:
                        logger.warning(f"Error marking step as in_progress: {exc}")
                        if i < len(step_statuses):
                            step_statuses[i] = PlanStepStatus.IN_PROGRESS.value
                        else:
                            while len(step_statuses) < i:
                                step_statuses.append(PlanStepStatus.NOT_STARTED.value)
                            step_statuses.append(PlanStepStatus.IN_PROGRESS.value)
                        plan_data["step_statuses"] = step_statuses

                    return i, step_info
            return None, None
        except Exception as exc:
            logger.warning(f"Error finding current step index: {exc}")
            return None, None

    async def _execute_step(self, executor: BaseAgent, step_info: dict) -> str:
        plan_status = await self._get_plan_text()
        step_text = step_info.get("text", f"Step {self.current_step_index}")
        step_prompt = f"""
        CURRENT PLAN STATUS:
        {plan_status}

        YOUR CURRENT TASK:
        You are now working on step {self.current_step_index}: "{step_text}"

        Please only execute this current step using the appropriate tools. When you're done, provide a summary of what you accomplished.
        """
        try:
            step_result = await executor.run(step_prompt)
            await self._mark_step_completed()
            return step_result
        except Exception as exc:
            logger.error(f"Error executing step {self.current_step_index}: {exc}")
            return f"Error executing step {self.current_step_index}: {str(exc)}"

    async def _mark_step_completed(self) -> None:
        if self.current_step_index is None:
            return
        try:
            await self.planning_tool.execute(
                command="mark_step",
                plan_id=self.active_plan_id,
                step_index=self.current_step_index,
                step_status=PlanStepStatus.COMPLETED.value,
            )
            logger.info(
                f"Marked step {self.current_step_index} as completed in plan {self.active_plan_id}"
            )
        except Exception as exc:
            logger.warning(f"Failed to update plan status: {exc}")
            if self.active_plan_id in self.planning_tool.plans:
                plan_data = self.planning_tool.plans[self.active_plan_id]
                step_statuses = plan_data.get("step_statuses", [])
                while len(step_statuses) <= self.current_step_index:
                    step_statuses.append(PlanStepStatus.NOT_STARTED.value)
                step_statuses[self.current_step_index] = PlanStepStatus.COMPLETED.value
                plan_data["step_statuses"] = step_statuses

    async def _get_plan_text(self) -> str:
        try:
            result = await self.planning_tool.execute(command="get", plan_id=self.active_plan_id)
            return result.output if hasattr(result, "output") else str(result)
        except Exception as exc:
            logger.error(f"Error getting plan: {exc}")
            return self._generate_plan_text_from_storage()

    def _generate_plan_text_from_storage(self) -> str:
        try:
            if self.active_plan_id not in self.planning_tool.plans:
                return f"Error: Plan with ID {self.active_plan_id} not found"

            plan_data = self.planning_tool.plans[self.active_plan_id]
            title = plan_data.get("title", "Untitled Plan")
            steps = plan_data.get("steps", [])
            step_statuses = plan_data.get("step_statuses", [])
            step_notes = plan_data.get("step_notes", [])

            while len(step_statuses) < len(steps):
                step_statuses.append(PlanStepStatus.NOT_STARTED.value)
            while len(step_notes) < len(steps):
                step_notes.append("")

            status_counts = {status: 0 for status in PlanStepStatus.get_all_statuses()}
            for status in step_statuses:
                if status in status_counts:
                    status_counts[status] += 1

            completed = status_counts[PlanStepStatus.COMPLETED.value]
            total = len(steps)
            progress = (completed / total) * 100 if total > 0 else 0

            plan_text = f"Plan: {title} (ID: {self.active_plan_id})\n"
            plan_text += "=" * len(plan_text) + "\n\n"
            plan_text += f"Progress: {completed}/{total} steps completed ({progress:.1f}%)\n"
            plan_text += (
                f"Status: {status_counts[PlanStepStatus.COMPLETED.value]} completed, "
                f"{status_counts[PlanStepStatus.IN_PROGRESS.value]} in progress, "
                f"{status_counts[PlanStepStatus.BLOCKED.value]} blocked, "
                f"{status_counts[PlanStepStatus.NOT_STARTED.value]} not started\n\n"
            )
            plan_text += "Steps:\n"

            status_marks = PlanStepStatus.get_status_marks()
            for i, (step, status, notes) in enumerate(zip(steps, step_statuses, step_notes)):
                status_mark = status_marks.get(status, status_marks[PlanStepStatus.NOT_STARTED.value])
                plan_text += f"{i}. {status_mark} {step}\n"
                if notes:
                    plan_text += f"   Notes: {notes}\n"
            return plan_text
        except Exception as exc:
            logger.error(f"Error generating plan text from storage: {exc}")
            return f"Error: Unable to retrieve plan with ID {self.active_plan_id}"

    async def _finalize_plan(self) -> str:
        plan_text = await self._get_plan_text()
        try:
            system_message = Message.system_message(
                "You are a planning assistant. Your task is to summarize the completed plan."
            )
            user_message = Message.user_message(
                f"The plan has been completed. Here is the final plan status:\n\n{plan_text}\n\nPlease provide a summary of what was accomplished and any final thoughts."
            )
            response = await self.llm.ask(messages=[user_message], system_msgs=[system_message])
            return f"Plan completed:\n\n{response}"
        except Exception as exc:
            logger.error(f"Error finalizing plan with LLM: {exc}")
            try:
                agent = self.primary_agent
                summary_prompt = f"""
                The plan has been completed. Here is the final plan status:

                {plan_text}

                Please provide a summary of what was accomplished and any final thoughts.
                """
                summary = await agent.run(summary_prompt)
                return f"Plan completed:\n\n{summary}"
            except Exception as exc2:
                logger.error(f"Error finalizing plan with agent: {exc2}")
                return "Plan completed. Error generating summary."
