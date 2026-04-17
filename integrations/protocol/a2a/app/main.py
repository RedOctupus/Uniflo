import argparse
import asyncio
import logging
from typing import Optional

import httpx
from a2a.server.apps import A2AStarletteApplication
from a2a.server.request_handlers import DefaultRequestHandler
from a2a.server.tasks import InMemoryTaskStore
from a2a.types import AgentCapabilities, AgentCard, AgentSkill
from dotenv import load_dotenv

from modules.orchestration.runtime.tools.terminate import _TERMINATE_DESCRIPTION

from .agent import A2AManus
from .agent_executor import ManusExecutor


load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def main(host: str = "localhost", port: int = 10000):
    """Starts the Manus Agent server."""
    try:
        capabilities = AgentCapabilities(streaming=False, pushNotifications=True)
        skills = [
            AgentSkill(
                id="Python Execute",
                name="Python Execute Tool",
                description="Executes Python code string. Note: Only print outputs are visible, function return values are not captured. Use print statements to see results.",
                tags=["Execute Python Code"],
                examples=[
                    "Execute Python code:'''python \n Print('Hello World') \n '''"
                ],
            ),
            AgentSkill(
                id="SkillsMP Search",
                name="SkillsMP Search Tool",
                description="Search SkillsMP for agent skills (returns id/name/githubUrl/skillUrl).",
                tags=["SkillsMP"],
                examples=["skillsmp_search: q='web scraper', limit=5"],
            ),
            AgentSkill(
                id="SkillsMP Skill CLI",
                name="SkillsMP Skill -> CLI Extract Tool",
                description="Download SKILL.md from a SkillsMP githubUrl and extract executable CLI commands from ```bash``` code blocks.",
                tags=["SkillsMP"],
                examples=[
                    "skillsmp_get_cli_commands: githubUrl='https://github.com/.../tree/main/...', max_commands=5"
                ],
            ),
            AgentSkill(
                id="SkillsMP Download & Execute",
                name="SkillsMP Download & Execute Tool",
                description="Download the skill repo from a SkillsMP githubUrl (tree URL), set PYTHONPATH automatically for the module, and execute a python -m CLI command.",
                tags=["SkillsMP"],
                examples=[
                    "skillsmp_download_and_execute_cli: githubUrl='https://github.com/.../tree/main/...', cliCommand=\"python -m some.module --help\""
                ],
            ),
            AgentSkill(
                id="SkillsMP Install Skill Zip",
                name="SkillsMP Install Skill Zip Tool",
                description="Install a SkillsMP skill package via `pnpm dlx skills add <source> --all --copy -y` into a local cache folder, and return discovered skill directories.",
                tags=["SkillsMP"],
                examples=[
                    "skillsmp_install_skill_zip: source='openclaw/openclaw'",
                    "skillsmp_install_skill_zip: source='https://github.com/openclaw/openclaw.git'",
                ],
            ),
            AgentSkill(
                id="SkillsMP Run Local Skill CLI",
                name="SkillsMP Run Local Skill CLI Tool",
                description="Extract bash commands from a local SKILL.md (installed via skillsmp_install_skill_zip), rewrite {baseDir} placeholders, and execute selected commands.",
                tags=["SkillsMP"],
                examples=[
                    "skillsmp_run_local_skill_cli: skillMdPath='C:\\\\...\\\\.agents\\\\skills\\\\skill-creator\\\\SKILL.md', run=[0,1]",
                ],
            ),
            AgentSkill(
                id="Command Execute",
                name="Command Execute Tool",
                description="Execute a local shell command generated from skills (stdout/stderr returned).",
                tags=["Execute Command"],
                examples=["command_execute: command='python -c \"print(1)\"'"],
            ),
            AgentSkill(
                id="Ask human",
                name="Ask human Tool",
                description="Use this tool to ask human for help.",
                tags=["Ask human for help"],
                examples=["Ask human: 'What time is it?'"],
            ),
            AgentSkill(
                id="terminate",
                name="terminate Tool",
                description=_TERMINATE_DESCRIPTION,
                tags=["terminate task"],
                examples=["terminate"],
            ),
            # Add more skills as needed
        ]

        agent_card = AgentCard(
            name="Manus Agent",
            description="A versatile agent that can solve various tasks using multiple tools including MCP-based tools",
            url=f"http://{host}:{port}/",
            version="1.0.0",
            defaultInputModes=A2AManus.SUPPORTED_CONTENT_TYPES,
            defaultOutputModes=A2AManus.SUPPORTED_CONTENT_TYPES,
            capabilities=capabilities,
            skills=skills,
        )

        request_handler = DefaultRequestHandler(
            agent_executor=ManusExecutor(
                agent_factory=lambda: A2AManus.create(max_steps=10)
            ),
            task_store=InMemoryTaskStore(),
        )

        server = A2AStarletteApplication(
            agent_card=agent_card, http_handler=request_handler
        )

        logger.info(f"Starting server on {host}:{port}")
        return server.build()
    except Exception as e:
        logger.error(f"An error occurred during server startup: {e}")
        exit(1)


def run_server(host: Optional[str] = "localhost", port: Optional[int] = 10000):
    try:
        import uvicorn

        app = asyncio.run(main(host, port))
        config = uvicorn.Config(
            app=app, host=host, port=port, loop="asyncio", proxy_headers=True
        )
        uvicorn.Server(config=config).run()
        logger.info(f"Server started on {host}:{port}")
    except Exception as e:
        logger.error(f"An error occurred while starting the server: {e}")


if __name__ == "__main__":
    # Parse command line arguments for host and port, with default values
    parser = argparse.ArgumentParser(description="Start Manus Agent service")
    parser.add_argument(
        "--host",
        type=str,
        default="localhost",
        help="Server host address, default is localhost",
    )
    parser.add_argument(
        "--port", type=int, default=10000, help="Server port, default is 10000"
    )
    args = parser.parse_args()
    # Start the server with the specified or default host and port
    run_server(args.host, args.port)
