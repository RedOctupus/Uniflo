import argparse
import asyncio
from pathlib import Path

from dotenv import load_dotenv

from modules.orchestration.agents import Manus
from shared.utils.logger import logger


for _env in (
    Path(__file__).resolve().parents[3] / ".env",
    Path(__file__).resolve().parents[3] / "backend" / ".env",
):
    if _env.is_file():
        load_dotenv(_env)


async def main() -> None:
    parser = argparse.ArgumentParser(description="Run Manus agent with a prompt")
    parser.add_argument("--prompt", type=str, required=False, help="Input prompt for the agent")
    args = parser.parse_args()

    agent = await Manus.create()
    try:
        prompt = args.prompt if args.prompt else input("Enter your prompt: ")
        if not prompt.strip():
            logger.warning("Empty prompt provided.")
            return
        logger.warning("Processing your request...")
        await agent.run(prompt)
        logger.info("Request processing completed.")
    finally:
        await agent.cleanup()


if __name__ == "__main__":
    asyncio.run(main())
