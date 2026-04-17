from pydantic import Field

from modules.orchestration.chart_visualization.chart_prepare import (
    VisualizationPrepare,
)
from modules.orchestration.chart_visualization.data_visualization import (
    DataVisualization,
)
from modules.orchestration.chart_visualization.python_execute import (
    NormalPythonExecute,
)
from modules.orchestration.agents.toolcall import ToolCallAgent
from modules.orchestration.prompts.visualization import (
    NEXT_STEP_PROMPT,
    SYSTEM_PROMPT,
)
from modules.orchestration.runtime.tools.terminate import Terminate
from modules.orchestration.runtime.tools.tool_collection import ToolCollection
from shared.config.backend_config import config


class DataAnalysis(ToolCallAgent):
    name: str = "Data_Analysis"
    description: str = "An analytical agent that utilizes python and data visualization tools to solve diverse data analysis tasks"

    system_prompt: str = SYSTEM_PROMPT.format(directory=config.workspace_root)
    next_step_prompt: str = NEXT_STEP_PROMPT

    max_observe: int = 15000
    max_steps: int = 20

    available_tools: ToolCollection = Field(
        default_factory=lambda: ToolCollection(
            NormalPythonExecute(),
            VisualizationPrepare(),
            DataVisualization(),
            Terminate(),
        )
    )


__all__ = ["DataAnalysis"]
