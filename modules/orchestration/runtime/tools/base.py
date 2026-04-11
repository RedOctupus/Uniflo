import json
from abc import ABC, abstractmethod
from typing import Any, Dict, Optional, Union

from pydantic import BaseModel, Field

from shared.utils.logger import logger


class ToolResult(BaseModel):
    output: Any = Field(default=None)
    error: Optional[str] = Field(default=None)
    base64_image: Optional[str] = Field(default=None)
    system: Optional[str] = Field(default=None)

    success: bool = Field(default=True)
    user_visible_result: Optional[str] = Field(default=None)
    debug_output: Optional[str] = Field(default=None)
    error_summary: Optional[str] = Field(default=None)
    metadata: Dict[str, Any] = Field(default_factory=dict)

    # Phase B Harness Contract fields
    status: Optional[str] = Field(default=None)
    error_code: Optional[str] = Field(default=None)
    requires_input: bool = Field(default=False)
    retryable: bool = Field(default=False)
    degraded: bool = Field(default=False)

    model_config = {"arbitrary_types_allowed": True}

    def __bool__(self):
        return any(getattr(self, field) for field in self.__fields__)

    def __add__(self, other: "ToolResult"):
        def combine_fields(
            field: Optional[str], other_field: Optional[str], concatenate: bool = True
        ):
            if field and other_field:
                if concatenate:
                    return field + other_field
                raise ValueError("Cannot combine tool results")
            return field or other_field

        def combine_status(s1: Optional[str], s2: Optional[str]) -> Optional[str]:
            if not s1 and not s2:
                return None
            if not s1:
                return s2
            if not s2:
                return s1

            # Priority: failed > degraded > waiting_input > running > pending > completed
            # Harness style priority definition
            priority = {
                "failed": 60,
                "degraded": 50,
                "waiting_input": 40,
                "retrying": 35,
                "running": 30,
                "pending": 20,
                "completed": 10,
            }
            p1 = priority.get(s1, 0)
            p2 = priority.get(s2, 0)
            return s1 if p1 >= p2 else s2

        def combine_error_code(e1: Optional[str], e2: Optional[str]) -> Optional[str]:
            if not e1 and not e2:
                return None
            # Prioritize the latter error code, or the one that exists
            return e2 or e1

        metadata_combined = {**self.metadata, **other.metadata}

        # Save conflict fields to metadata instead of failing
        if self.base64_image and other.base64_image:
            metadata_combined["base64_image_conflict"] = [
                self.base64_image,
                other.base64_image,
            ]

        base64_image = other.base64_image or self.base64_image

        return ToolResult(
            output=combine_fields(self.output, other.output),
            error=combine_fields(self.error, other.error),
            base64_image=base64_image,
            system=combine_fields(self.system, other.system),
            success=self.success and other.success,
            user_visible_result=combine_fields(
                self.user_visible_result, other.user_visible_result
            ),
            debug_output=combine_fields(self.debug_output, other.debug_output),
            error_summary=combine_fields(self.error_summary, other.error_summary),
            metadata=metadata_combined,
            status=combine_status(self.status, other.status),
            error_code=combine_error_code(self.error_code, other.error_code),
            requires_input=self.requires_input or other.requires_input,
            retryable=self.retryable or other.retryable,
            degraded=self.degraded or other.degraded,
        )

    def __str__(self):
        if self.error:
            if self.error_summary:
                return f"Error: {self.error_summary}"
            return f"Error: {self.error}"

        if not self.success:
            if self.error_summary:
                return f"Execution Failed: {self.error_summary}"
            return f"Execution Failed: {self.output}"

        if self.user_visible_result:
            return str(self.user_visible_result)

        return str(self.output)

    def replace(self, **kwargs):
        return type(self)(**{**self.dict(), **kwargs})


class BaseTool(ABC, BaseModel):
    name: str
    description: str
    parameters: Optional[dict] = None

    model_config = {"arbitrary_types_allowed": True}

    async def __call__(self, **kwargs) -> Any:
        return await self.execute(**kwargs)

    @abstractmethod
    async def execute(self, **kwargs) -> Any:
        pass

    def to_param(self) -> Dict:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }

    def success_response(self, data: Union[Dict[str, Any], str]) -> ToolResult:
        text = (
            data
            if isinstance(data, str)
            else json.dumps(data, indent=2, ensure_ascii=False)
        )
        logger.debug(f"Created success response for {self.__class__.__name__}")
        return ToolResult(
            output=text, success=True, user_visible_result=text, status="completed"
        )

    def fail_response(self, msg: str, summary: Optional[str] = None) -> ToolResult:
        logger.debug(f"Tool {self.__class__.__name__} returned failed result: {msg}")
        return ToolResult(
            error=msg,
            success=False,
            error_summary=summary,
            debug_output=msg,
            status="failed",
        )


class CLIResult(ToolResult):
    pass


class ToolFailure(ToolResult):
    pass
