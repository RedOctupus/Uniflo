__all__ = [
    "AskHuman",
    "BaseTool",
    "Bash",
    "BrowserUseTool",
    "CommandExecute",
    "ComputerUseTool",
    "CreateChatCompletion",
    "DataIngestFetchTool",
    "DataNormalizeTool",
    "PythonExecute",
    "Crawl4aiTool",
    "StrReplaceEditor",
    "SkillFactoryCreateTool",
    "SkillFirstLevelAcquireTool",
    "SkillRegistryListTool",
    "SecondLevelSkillAssembleTool",
    "SecondLevelSkillAutoComposeCreateTool",
    "SecondLevelSkillExecuteTool",
    "SkillHubSearchTool",
    "SkillHubInspectTool",
    "SkillHubInstallTool",
    "SkillHubCheckEligibilityTool",
    "SkillsMPDownloadAndExecuteCliTool",
    "SkillsMPDownloadSkillCliTool",
    "SkillsMPInstallSkillZipTool",
    "SkillsMPRunLocalSkillCliTool",
    "SkillsMPSearchTool",
    "Terminate",
    "ToolCollection",
    "WebSearch",
    "XhsMediaCrawlerTool",
    "LarkCliTool",
    "NaturalLanguageInteractionRouteTool",
    "TaskTriggerControlTool",
    "TaskTriggerCreateTool",
    "TaskTriggerFireTool",
    "TaskTriggerGetTool",
    "TaskTriggerListTool",
    "TaskTriggerRunDueTool",
]


def __getattr__(name: str):
    if name == "AskHuman":
        from modules.orchestration.runtime.tools.ask_human import AskHuman

        return AskHuman
    if name == "Bash":
        from modules.orchestration.runtime.tools.bash import Bash

        return Bash
    if name == "BrowserUseTool":
        from modules.orchestration.runtime.tools.browser_use import BrowserUseTool

        return BrowserUseTool
    if name == "BaseTool":
        from modules.orchestration.runtime.tools.base import BaseTool

        return BaseTool
    if name == "CommandExecute":
        from modules.orchestration.runtime.tools.command_execute import CommandExecute

        return CommandExecute
    if name == "ComputerUseTool":
        from modules.orchestration.runtime.tools.computer_use import ComputerUseTool

        return ComputerUseTool
    if name == "CreateChatCompletion":
        from modules.orchestration.runtime.tools.create_chat_completion import (
            CreateChatCompletion,
        )

        return CreateChatCompletion
    if name == "DataIngestFetchTool":
        from modules.orchestration.runtime.tools.data_ingest_fetch import DataIngestFetchTool

        return DataIngestFetchTool
    if name == "DataNormalizeTool":
        from modules.business_logic.tools.normalize import DataNormalizeTool

        return DataNormalizeTool
    if name == "PythonExecute":
        from modules.orchestration.runtime.tools.python_execute import PythonExecute

        return PythonExecute
    if name == "Crawl4aiTool":
        from modules.orchestration.runtime.tools.crawl4ai import Crawl4aiTool

        return Crawl4aiTool
    if name == "StrReplaceEditor":
        from modules.orchestration.runtime.tools.str_replace_editor import (
            StrReplaceEditor,
        )

        return StrReplaceEditor
    if name == "SkillFactoryCreateTool":
        from modules.orchestration.runtime.tools.skill_registry import (
            SkillFactoryCreateTool,
        )

        return SkillFactoryCreateTool
    if name == "NaturalLanguageInteractionRouteTool":
        from modules.orchestration.runtime.tools.skill_registry import (
            NaturalLanguageInteractionRouteTool,
        )

        return NaturalLanguageInteractionRouteTool
    if name == "SkillFirstLevelAcquireTool":
        from modules.orchestration.runtime.tools.skill_registry import (
            SkillFirstLevelAcquireTool,
        )

        return SkillFirstLevelAcquireTool
    if name == "SkillRegistryListTool":
        from modules.orchestration.runtime.tools.skill_registry import (
            SkillRegistryListTool,
        )

        return SkillRegistryListTool
    if name == "SecondLevelSkillAssembleTool":
        from modules.orchestration.runtime.tools.skill_registry import (
            SecondLevelSkillAssembleTool,
        )

        return SecondLevelSkillAssembleTool
    if name == "SecondLevelSkillExecuteTool":
        from modules.orchestration.runtime.tools.skill_registry import (
            SecondLevelSkillExecuteTool,
        )

        return SecondLevelSkillExecuteTool
    if name == "SecondLevelSkillAutoComposeCreateTool":
        from modules.orchestration.runtime.tools.skill_registry import (
            SecondLevelSkillAutoComposeCreateTool,
        )

        return SecondLevelSkillAutoComposeCreateTool
    if name == "TaskTriggerControlTool":
        from modules.orchestration.runtime.tools.skill_registry import (
            TaskTriggerControlTool,
        )

        return TaskTriggerControlTool
    if name == "TaskTriggerCreateTool":
        from modules.orchestration.runtime.tools.skill_registry import (
            TaskTriggerCreateTool,
        )

        return TaskTriggerCreateTool
    if name == "TaskTriggerFireTool":
        from modules.orchestration.runtime.tools.skill_registry import (
            TaskTriggerFireTool,
        )

        return TaskTriggerFireTool
    if name == "TaskTriggerGetTool":
        from modules.orchestration.runtime.tools.skill_registry import (
            TaskTriggerGetTool,
        )

        return TaskTriggerGetTool
    if name == "TaskTriggerListTool":
        from modules.orchestration.runtime.tools.skill_registry import (
            TaskTriggerListTool,
        )

        return TaskTriggerListTool
    if name == "TaskTriggerRunDueTool":
        from modules.orchestration.runtime.tools.skill_registry import (
            TaskTriggerRunDueTool,
        )

        return TaskTriggerRunDueTool
    if name == "SkillHubSearchTool":
        from modules.orchestration.runtime.tools.skillhub import SkillHubSearchTool

        return SkillHubSearchTool
    if name == "SkillHubInspectTool":
        from modules.orchestration.runtime.tools.skillhub import SkillHubInspectTool

        return SkillHubInspectTool
    if name == "SkillHubInstallTool":
        from modules.orchestration.runtime.tools.skillhub import SkillHubInstallTool

        return SkillHubInstallTool
    if name == "SkillHubCheckEligibilityTool":
        from modules.orchestration.runtime.tools.skillhub import (
            SkillHubCheckEligibilityTool,
        )

        return SkillHubCheckEligibilityTool
    if name == "SkillsMPDownloadAndExecuteCliTool":
        from modules.orchestration.runtime.tools.skillsmp import (
            SkillsMPDownloadAndExecuteCliTool,
        )

        return SkillsMPDownloadAndExecuteCliTool
    if name == "SkillsMPDownloadSkillCliTool":
        from modules.orchestration.runtime.tools.skillsmp import (
            SkillsMPDownloadSkillCliTool,
        )

        return SkillsMPDownloadSkillCliTool
    if name == "SkillsMPInstallSkillZipTool":
        from modules.orchestration.runtime.tools.skillsmp import (
            SkillsMPInstallSkillZipTool,
        )

        return SkillsMPInstallSkillZipTool
    if name == "SkillsMPRunLocalSkillCliTool":
        from modules.orchestration.runtime.tools.skillsmp import (
            SkillsMPRunLocalSkillCliTool,
        )

        return SkillsMPRunLocalSkillCliTool
    if name == "SkillsMPSearchTool":
        from modules.orchestration.runtime.tools.skillsmp import SkillsMPSearchTool

        return SkillsMPSearchTool
    if name == "Terminate":
        from modules.orchestration.runtime.tools.terminate import Terminate

        return Terminate
    if name == "ToolCollection":
        from modules.orchestration.runtime.tools.tool_collection import ToolCollection

        return ToolCollection
    if name == "WebSearch":
        from modules.orchestration.runtime.tools.web_search import WebSearch

        return WebSearch
    if name == "XhsMediaCrawlerTool":
        from modules.data_ingest.tools.xhs_mediacrawler import (
            XhsMediaCrawlerTool,
        )

        return XhsMediaCrawlerTool
    if name == "LarkCliTool":
        from modules.orchestration.runtime.tools.lark_cli_tool import LarkCliTool

        return LarkCliTool
    raise AttributeError(name)
