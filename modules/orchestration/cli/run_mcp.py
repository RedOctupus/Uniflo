#!/usr/bin/env python
import argparse
import asyncio
import sys
from pathlib import Path

from dotenv import load_dotenv

from modules.orchestration.agents import MCPAgent
from shared.config.backend_config import config
from shared.utils.logger import logger


for _env in (
    Path(__file__).resolve().parents[3] / ".env",
    Path(__file__).resolve().parents[3] / "backend" / ".env",
):
    if _env.is_file():
        load_dotenv(_env)


class MCPRunner:
    def __init__(self):
        self.server_reference = config.mcp_config.server_reference
        self.agent = MCPAgent()

    async def initialize(self, connection_type: str, server_url: str | None = None) -> None:
        logger.info(f"Initializing MCPAgent with {connection_type} connection...")
        if connection_type == "stdio":
            await self.agent.initialize(
                connection_type="stdio",
                command=sys.executable,
                args=["-m", self.server_reference],
            )
        else:
            await self.agent.initialize(connection_type="sse", server_url=server_url)

    async def run(self, args: argparse.Namespace) -> None:
        await self.initialize(args.connection, args.server_url)
        try:
            if args.prompt:
                await self.agent.run(args.prompt)
            elif args.interactive:
                while True:
                    user_input = input("\nEnter your request: ")
                    if user_input.lower() in ["exit", "quit", "q"]:
                        break
                    response = await self.agent.run(user_input)
                    print(f"\nAgent: {response}")
            else:
                prompt = input("Enter your prompt: ")
                if prompt.strip():
                    await self.agent.run(prompt)
        finally:
            await self.agent.cleanup()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run the MCP Agent")
    parser.add_argument("--connection", "-c", choices=["stdio", "sse"], default="stdio")
    parser.add_argument("--server-url", default="http://127.0.0.1:8000/sse")
    parser.add_argument("--interactive", "-i", action="store_true")
    parser.add_argument("--prompt", "-p")
    return parser.parse_args()


if __name__ == "__main__":
    asyncio.run(MCPRunner().run(parse_args()))
