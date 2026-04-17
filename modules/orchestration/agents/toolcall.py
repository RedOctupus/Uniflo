import asyncio
import json
from typing import Any, Dict, List, Optional, Union

from pydantic import Field

from modules.orchestration.agents.react import ReActAgent
from modules.orchestration.prompts.toolcall import NEXT_STEP_PROMPT, SYSTEM_PROMPT
from modules.orchestration.runtime.tools.create_chat_completion import (
    CreateChatCompletion,
)
from modules.orchestration.runtime.tools.terminate import Terminate
from modules.orchestration.runtime.tools.tool_collection import ToolCollection
from shared.schemas.runtime_messages import (
    TOOL_CHOICE_TYPE,
    AgentState,
    Message,
    ToolCall,
    ToolChoice,
)
from shared.utils.exceptions import TokenLimitExceeded
from shared.utils.logger import logger

TOOL_CALL_REQUIRED = "Tool calls required but none provided"


class ToolCallAgent(ReActAgent):
    name: str = "toolcall"
    description: str = "an agent that can execute tool calls."
    system_prompt: str = SYSTEM_PROMPT
    next_step_prompt: str = NEXT_STEP_PROMPT
    available_tools: ToolCollection = ToolCollection(
        CreateChatCompletion(), Terminate()
    )
    tool_choices: TOOL_CHOICE_TYPE = ToolChoice.AUTO  # type: ignore
    special_tool_names: List[str] = Field(default_factory=lambda: [Terminate().name])
    tool_calls: List[ToolCall] = Field(default_factory=list)
    _current_base64_image: Optional[str] = None
    max_steps: int = 30
    max_observe: Optional[Union[int, bool]] = None
    current_thought: str = ""
    final_answer: str = ""
    last_tool_result: Optional[Any] = None
    _last_tool_call: Optional[Dict[str, Any]] = None

    async def think(self) -> bool:
        if self.next_step_prompt:
            self.messages += [Message.user_message(self.next_step_prompt)]
        try:
            response = await self.llm.ask_tool(
                messages=self.messages,
                system_msgs=(
                    [Message.system_message(self.system_prompt)]
                    if self.system_prompt
                    else None
                ),
                tools=self.available_tools.to_params(),
                tool_choice=self.tool_choices,
            )
        except ValueError:
            raise
        except Exception as e:
            if hasattr(e, "__cause__") and isinstance(e.__cause__, TokenLimitExceeded):
                token_limit_error = e.__cause__
                logger.error(
                    f"🚨 Token limit error (from RetryError): {token_limit_error}"
                )
                self.memory.add_message(
                    Message.assistant_message(
                        f"Maximum token limit reached, cannot continue execution: {str(token_limit_error)}"
                    )
                )
                self.state = AgentState.FINISHED
                self.final_answer = (
                    f"任务终止：达到最大 Token 限制 ({str(token_limit_error)})"
                )
                return False
            raise

        self.tool_calls = tool_calls = (
            response.tool_calls if response and response.tool_calls else []
        )
        content = response.content if response and response.content else ""
        self.current_thought = content.strip()
        logger.info(f"✨ {self.name}'s thoughts: {content}")
        logger.info(
            f"🛠️ {self.name} selected {len(tool_calls) if tool_calls else 0} tools to use"
        )
        if tool_calls:
            logger.info(
                f"🧰 Tools being prepared: {[call.function.name for call in tool_calls]}"
            )
            logger.info(f"🔧 Tool arguments: {tool_calls[0].function.arguments}")

        try:
            if response is None:
                raise RuntimeError("No response received from the LLM")
            if self.tool_choices == ToolChoice.NONE:
                if tool_calls:
                    logger.warning(
                        f"🤔 Hmm, {self.name} tried to use tools when they weren't available!"
                    )
                if content:
                    self.memory.add_message(Message.assistant_message(content))
                    return True
                return False

            assistant_msg = (
                Message.from_tool_calls(content=content, tool_calls=self.tool_calls)
                if self.tool_calls
                else Message.assistant_message(content)
            )
            self.memory.add_message(assistant_msg)

            if self.tool_choices == ToolChoice.REQUIRED and not self.tool_calls:
                return True
            if self.tool_choices == ToolChoice.AUTO and not self.tool_calls:
                return bool(content)
            return bool(self.tool_calls)
        except Exception as e:
            logger.error(f"🚨 Oops! The {self.name}'s thinking process hit a snag: {e}")
            self.memory.add_message(
                Message.assistant_message(
                    f"Error encountered while processing: {str(e)}"
                )
            )
            return False

    async def act(self) -> str:
        if not self.tool_calls:
            if self.tool_choices == ToolChoice.REQUIRED:
                raise ValueError(TOOL_CALL_REQUIRED)

            # If the agent outputs text without tool calls, it likely forgot to use 'terminate'.
            # We still finish gracefully and preserve the generated thought as user-visible answer.
            logger.warning(
                f"⚠️ {self.name} did not output any tool calls. Forcing finish."
            )
            self.state = AgentState.FINISHED
            fallback_text = (self.current_thought or "").strip()
            if not fallback_text and self.messages:
                fallback_text = (self.messages[-1].content or "").strip()
            self.final_answer = (
                fallback_text
                if fallback_text
                else "任务已结束，但未生成可展示答案。（Agent 未调用 terminate）"
            )
            return fallback_text or "No content or commands to execute"
        results = []
        for command in self.tool_calls:
            self._current_base64_image = None
            result = await self.execute_tool(command)
            if self.max_observe:
                result = result[: self.max_observe]
            logger.info(
                f"🎯 Tool '{command.function.name}' completed its mission! Result: {result}"
            )
            tool_msg = Message.tool_message(
                content=result,
                tool_call_id=command.id,
                name=command.function.name,
                base64_image=self._current_base64_image,
            )
            self.memory.add_message(tool_msg)
            results.append(result)
        return "\n\n".join(results)

    async def execute_tool(self, command: ToolCall) -> str:
        if not command or not command.function or not command.function.name:
            return "Error: Invalid command format"
        name = command.function.name
        if name not in self.available_tools.tool_map:
            return f"Error: Unknown tool '{name}'"
        try:
            args = json.loads(command.function.arguments or "{}")
            logger.info(f"🔧 Activating tool: '{name}'...")

            # Enforce minimal runtime guardrails for NS2-D
            guardrail_error = self._check_tool_guardrails(name, args)
            if guardrail_error:
                logger.warning(f"🛡️ Guardrail blocked tool '{name}': {guardrail_error}")
                # Create a standardized ToolResult for the guardrail block
                from modules.orchestration.runtime.tools.base import ToolResult

                blocked_result = ToolResult(
                    error=f"Tool execution blocked by runtime guardrails: {guardrail_error}",
                    success=False,
                    error_summary=guardrail_error,
                    debug_output=f"Guardrail intercepted tool '{name}' with args {args}",
                    user_visible_result=f"Blocked: {guardrail_error}",
                )
                self.last_tool_result = blocked_result
                # We return the string representation directly as the observation for LLM
                return str(blocked_result)

            result = await self.available_tools.execute(name=name, tool_input=args)
            self.last_tool_result = result
            self._last_tool_call = {"name": name, "args": args}
            await self._handle_special_tool(name=name, result=result, tool_input=args)
            if hasattr(result, "base64_image") and result.base64_image:
                self._current_base64_image = result.base64_image
            observation = (
                f"Observed output of cmd `{name}` executed:\n{str(result)}"
                if result
                else f"Cmd `{name}` completed with no output"
            )
            return observation
        except json.JSONDecodeError:
            logger.error(
                f"📝 Oops! The arguments for '{name}' don't make sense - invalid JSON, arguments:{command.function.arguments}"
            )
            return f"Error: Error parsing arguments for {name}: Invalid JSON format"
        except Exception as e:
            error_msg = f"⚠️ Tool '{name}' encountered a problem: {str(e)}"
            logger.exception(error_msg)
            return f"Error: {error_msg}"

    async def _handle_special_tool(self, name: str, result: Any, **kwargs):
        if not self._is_special_tool(name):
            return
            
        # Check if the special tool actually succeeded
        if hasattr(result, "success") and not result.success:
            logger.warning(f"⚠️ Special tool '{name}' failed validation, not finishing execution.")
            return
            
        if self._should_finish_execution(name=name, result=result, **kwargs):
            logger.info(f"🏁 Special tool '{name}' has completed the task!")
            self.state = AgentState.FINISHED
            if name == "terminate":
                tool_input = kwargs.get("tool_input", {})
                self.final_answer = tool_input.get("final_answer", "")

    @staticmethod
    def _should_finish_execution(**kwargs) -> bool:
        return True

    def _is_special_tool(self, name: str) -> bool:
        return name.lower() in [n.lower() for n in self.special_tool_names]

    def _check_tool_guardrails(self, tool_name: str, tool_input: dict) -> Optional[str]:
        """
        Minimal runtime guardrails (NS2-D).
        Prevents blind fallback to python_execute for obvious weather, search, and travel queries.
        Also blocks executing the same tool with the exact same args immediately after it failed.
        """
        # 1. Prevent blind python_execute for high-frequency domain intents
        if tool_name == "python_execute":
            # We don't have full intent parsing here, but we can look at the original prompt or thought.
            # A simple heuristic: check the python code for domain-specific scraper keywords that should use specific tools
            code = str(tool_input.get("code", "")).lower()
            if any(k in code for k in ["weather", "forecast", "open-meteo"]):
                return "Do not use python_execute for weather. Use skill_engine_execute with a weather skill or search instead."
            if any(k in code for k in ["xiaohongshu", "xhs", "小红书"]):
                return "Do not use python_execute for Xiaohongshu. Use xhs_mediacrawler_tool or skill_engine_execute instead."
            if any(
                k in code
                for k in [
                    "trip",
                    "itinerary",
                    "hotel",
                    "flight",
                    "travel plan",
                    "ctrip",
                    "携程",
                    "行程规划",
                    "旅游规划",
                ]
            ):
                return "Do not use python_execute for travel planning. Use skill_engine_execute with a travel/hotel skill or search instead."
            if "google search" in code or "requests.get('https://google.com" in code:
                return "Do not use python_execute for simple web search. Use WebSearch or skillsmp_search instead."

        # 2. Prevent identical tool retry if the last one explicitly failed
        if (
            self.last_tool_result
            and hasattr(self.last_tool_result, "success")
            and not self.last_tool_result.success
        ):
            if self._last_tool_call and self._last_tool_call["name"] == tool_name:
                if self._last_tool_call["args"] == tool_input:
                    if tool_name in [
                        "python_execute",
                        "command_execute",
                        "skill_engine_execute",
                        "skillsmp_search",
                    ]:
                        return f"Tool '{tool_name}' previously failed with exact same arguments. You MUST modify the arguments, or switch to a different tool/fallback strategy."

        return None

    async def cleanup(self):
        logger.info(f"🧹 Cleaning up resources for agent '{self.name}'...")
        for tool_name, tool_instance in self.available_tools.tool_map.items():
            if hasattr(tool_instance, "cleanup") and asyncio.iscoroutinefunction(
                tool_instance.cleanup
            ):
                try:
                    logger.debug(f"🧼 Cleaning up tool: {tool_name}")
                    await tool_instance.cleanup()
                except Exception as e:
                    logger.error(
                        f"🚨 Error cleaning up tool '{tool_name}': {e}", exc_info=True
                    )
        logger.info(f"✨ Cleanup complete for agent '{self.name}'.")

    async def run(self, request: Optional[str] = None) -> str:
        try:
            return await super().run(request)
        finally:
            await self.cleanup()


__all__ = ["TOOL_CALL_REQUIRED", "ToolCallAgent"]
