import asyncio
import base64
import logging
import os
import time
from typing import Dict, Literal, Optional

import aiohttp
from pydantic import Field

from modules.orchestration.runtime.daytona.tool_base import Sandbox, SandboxToolsBase
from modules.orchestration.runtime.tools.base import ToolResult


KEYBOARD_KEYS = [
    "a","b","c","d","e","f","g","h","i","j","k","l","m","n","o","p","q","r","s","t",
    "u","v","w","x","y","z","0","1","2","3","4","5","6","7","8","9","enter","esc",
    "backspace","tab","space","delete","ctrl","alt","shift","win","up","down","left",
    "right","f1","f2","f3","f4","f5","f6","f7","f8","f9","f10","f11","f12","ctrl+c",
    "ctrl+v","ctrl+x","ctrl+z","ctrl+a","ctrl+s","alt+tab","alt+f4","ctrl+alt+delete",
]
MOUSE_BUTTONS = ["left", "right", "middle"]
_COMPUTER_USE_DESCRIPTION = """\
A comprehensive computer automation tool that allows interaction with the desktop environment.
* This tool provides commands for controlling mouse, keyboard, and taking screenshots
* It maintains state including current mouse position
* Use this when you need to automate desktop applications, fill forms, or perform GUI interactions
"""


class ComputerUseTool(SandboxToolsBase):
    name: str = "computer_use"
    description: str = _COMPUTER_USE_DESCRIPTION
    parameters: dict = {
        "type": "object",
        "properties": {
            "action": {
                "type": "string",
                "enum": [
                    "move_to","click","scroll","typing","press","wait","mouse_down",
                    "mouse_up","drag_to","hotkey","screenshot",
                ],
                "description": "The computer action to perform",
            },
            "x": {"type": "number", "description": "X coordinate for mouse actions"},
            "y": {"type": "number", "description": "Y coordinate for mouse actions"},
            "button": {
                "type": "string",
                "enum": MOUSE_BUTTONS,
                "description": "Mouse button for click/drag actions",
                "default": "left",
            },
            "num_clicks": {
                "type": "integer",
                "description": "Number of clicks",
                "enum": [1, 2, 3],
                "default": 1,
            },
            "amount": {
                "type": "integer",
                "description": "Scroll amount (positive for up, negative for down)",
                "minimum": -10,
                "maximum": 10,
            },
            "text": {"type": "string", "description": "Text to type"},
            "key": {"type": "string", "enum": KEYBOARD_KEYS, "description": "Key to press"},
            "keys": {"type": "string", "enum": KEYBOARD_KEYS, "description": "Key combination to press"},
            "duration": {"type": "number", "description": "Duration in seconds to wait", "default": 0.5},
        },
        "required": ["action"],
    }
    session: Optional[aiohttp.ClientSession] = Field(default=None, exclude=True)
    mouse_x: int = Field(default=0, exclude=True)
    mouse_y: int = Field(default=0, exclude=True)
    api_base_url: Optional[str] = Field(default=None, exclude=True)

    def __init__(self, sandbox: Optional[Sandbox] = None, **data):
        super().__init__(**data)
        if sandbox is not None:
            self._sandbox = sandbox
            self.api_base_url = sandbox.get_preview_link(8000).url
            logging.info(f"Initialized ComputerUseTool with API URL: {self.api_base_url}")

    @classmethod
    def create_with_sandbox(cls, sandbox: Sandbox) -> "ComputerUseTool":
        return cls(sandbox=sandbox)

    async def _get_session(self) -> aiohttp.ClientSession:
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession()
        return self.session

    async def _api_request(
        self, method: str, endpoint: str, data: Optional[Dict] = None
    ) -> Dict:
        try:
            session = await self._get_session()
            url = f"{self.api_base_url}/api{endpoint}"
            if method.upper() == "GET":
                async with session.get(url) as response:
                    return await response.json()
            async with session.post(url, json=data) as response:
                return await response.json()
        except Exception as exc:
            logging.error(f"API request failed: {exc}")
            return {"success": False, "error": str(exc)}

    async def execute(
        self,
        action: Literal[
            "move_to","click","scroll","typing","press","wait","mouse_down",
            "mouse_up","drag_to","hotkey","screenshot",
        ],
        x: Optional[float] = None,
        y: Optional[float] = None,
        button: str = "left",
        num_clicks: int = 1,
        amount: Optional[int] = None,
        text: Optional[str] = None,
        key: Optional[str] = None,
        keys: Optional[str] = None,
        duration: float = 0.5,
        **kwargs,
    ) -> ToolResult:
        try:
            if action == "move_to":
                if x is None or y is None:
                    return ToolResult(error="x and y coordinates are required")
                x_int = int(round(float(x)))
                y_int = int(round(float(y)))
                result = await self._api_request("POST", "/automation/mouse/move", {"x": x_int, "y": y_int})
                if result.get("success", False):
                    self.mouse_x = x_int
                    self.mouse_y = y_int
                    return ToolResult(output=f"Moved to ({x_int}, {y_int})")
                return ToolResult(error=f"Failed to move: {result.get('error', 'Unknown error')}")
            if action == "click":
                x_int = int(round(float(x if x is not None else self.mouse_x)))
                y_int = int(round(float(y if y is not None else self.mouse_y)))
                result = await self._api_request(
                    "POST",
                    "/automation/mouse/click",
                    {"x": x_int, "y": y_int, "clicks": int(num_clicks), "button": button.lower()},
                )
                if result.get("success", False):
                    self.mouse_x = x_int
                    self.mouse_y = y_int
                    return ToolResult(output=f"{int(num_clicks)} {button} click(s) performed at ({x_int}, {y_int})")
                return ToolResult(error=f"Failed to click: {result.get('error', 'Unknown error')}")
            if action == "scroll":
                if amount is None:
                    return ToolResult(error="Scroll amount is required")
                amount = max(-10, min(10, int(float(amount))))
                result = await self._api_request(
                    "POST", "/automation/mouse/scroll", {"clicks": amount, "x": self.mouse_x, "y": self.mouse_y}
                )
                if result.get("success", False):
                    direction = "up" if amount > 0 else "down"
                    return ToolResult(output=f"Scrolled {direction} {abs(amount)} step(s) at position ({self.mouse_x}, {self.mouse_y})")
                return ToolResult(error=f"Failed to scroll: {result.get('error', 'Unknown error')}")
            if action == "typing":
                if text is None:
                    return ToolResult(error="Text is required for typing")
                result = await self._api_request("POST", "/automation/keyboard/write", {"message": str(text), "interval": 0.01})
                if result.get("success", False):
                    return ToolResult(output=f"Typed: {text}")
                return ToolResult(error=f"Failed to type: {result.get('error', 'Unknown error')}")
            if action == "press":
                if key is None:
                    return ToolResult(error="Key is required for press action")
                result = await self._api_request("POST", "/automation/keyboard/press", {"keys": str(key).lower(), "presses": 1})
                if result.get("success", False):
                    return ToolResult(output=f"Pressed key: {str(key).lower()}")
                return ToolResult(error=f"Failed to press key: {result.get('error', 'Unknown error')}")
            if action == "wait":
                duration = max(0, min(10, float(duration)))
                await asyncio.sleep(duration)
                return ToolResult(output=f"Waited {duration} seconds")
            if action == "mouse_down":
                x_int = int(round(float(x if x is not None else self.mouse_x)))
                y_int = int(round(float(y if y is not None else self.mouse_y)))
                result = await self._api_request("POST", "/automation/mouse/down", {"x": x_int, "y": y_int, "button": button.lower()})
                if result.get("success", False):
                    self.mouse_x = x_int
                    self.mouse_y = y_int
                    return ToolResult(output=f"{button} button pressed at ({x_int}, {y_int})")
                return ToolResult(error=f"Failed to press button: {result.get('error', 'Unknown error')}")
            if action == "mouse_up":
                x_int = int(round(float(x if x is not None else self.mouse_x)))
                y_int = int(round(float(y if y is not None else self.mouse_y)))
                result = await self._api_request("POST", "/automation/mouse/up", {"x": x_int, "y": y_int, "button": button.lower()})
                if result.get("success", False):
                    self.mouse_x = x_int
                    self.mouse_y = y_int
                    return ToolResult(output=f"{button} button released at ({x_int}, {y_int})")
                return ToolResult(error=f"Failed to release button: {result.get('error', 'Unknown error')}")
            if action == "drag_to":
                if x is None or y is None:
                    return ToolResult(error="x and y coordinates are required")
                target_x = int(round(float(x)))
                target_y = int(round(float(y)))
                result = await self._api_request("POST", "/automation/mouse/drag", {"x": target_x, "y": target_y, "duration": 0.3, "button": "left"})
                if result.get("success", False):
                    start_x, start_y = self.mouse_x, self.mouse_y
                    self.mouse_x = target_x
                    self.mouse_y = target_y
                    return ToolResult(output=f"Dragged from ({start_x}, {start_y}) to ({target_x}, {target_y})")
                return ToolResult(error=f"Failed to drag: {result.get('error', 'Unknown error')}")
            if action == "hotkey":
                if keys is None:
                    return ToolResult(error="Keys are required for hotkey action")
                normalized = str(keys).lower().strip()
                result = await self._api_request("POST", "/automation/keyboard/hotkey", {"keys": normalized.split('+'), "interval": 0.01})
                if result.get("success", False):
                    return ToolResult(output=f"Pressed key combination: {normalized}")
                return ToolResult(error=f"Failed to press keys: {result.get('error', 'Unknown error')}")
            if action == "screenshot":
                result = await self._api_request("POST", "/automation/screenshot")
                if "image" not in result:
                    return ToolResult(error="Failed to capture screenshot")
                base64_str = result["image"]
                timestamp = time.strftime("%Y%m%d_%H%M%S")
                screenshots_dir = "screenshots"
                if not os.path.exists(screenshots_dir):
                    os.makedirs(screenshots_dir)
                timestamped_filename = os.path.join(screenshots_dir, f"screenshot_{timestamp}.png")
                img_data = base64.b64decode(base64_str)
                with open(timestamped_filename, "wb") as file_obj:
                    file_obj.write(img_data)
                with open("latest_screenshot.png", "wb") as file_obj:
                    file_obj.write(img_data)
                return ToolResult(output=f"Screenshot saved as {timestamped_filename}", base64_image=base64_str)
            return ToolResult(error=f"Unknown action: {action}")
        except Exception as exc:
            return ToolResult(error=f"Computer action failed: {str(exc)}")

    async def cleanup(self):
        if self.session and not self.session.closed:
            await self.session.close()
            self.session = None

    def __del__(self):
        if hasattr(self, "session") and self.session is not None:
            try:
                asyncio.run(self.cleanup())
            except RuntimeError:
                loop = asyncio.new_event_loop()
                loop.run_until_complete(self.cleanup())
                loop.close()


__all__ = ["ComputerUseTool"]
