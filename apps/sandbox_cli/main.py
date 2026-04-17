import asyncio
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from modules.orchestration.agents.sandbox_agent import SandboxManus
from shared.utils.logger import logger


async def main():
    import argparse

    parser = argparse.ArgumentParser(description="Run Sandbox Manus agent with a prompt")
    parser.add_argument("--prompt", type=str, required=False, help="Input prompt for the agent")
    args = parser.parse_args()

    agent = await SandboxManus.create()
    try:
        prompt = args.prompt if args.prompt else input("Enter your prompt: ")
        if not prompt.strip():
            logger.warning("Empty prompt provided.")
            return
        logger.warning("Processing your request...")
        await agent.run(prompt)
        logger.info("Request processing completed.")
    except KeyboardInterrupt:
        logger.warning("Operation interrupted.")
    finally:
        await agent.cleanup()


if __name__ == "__main__":
    asyncio.run(main())
