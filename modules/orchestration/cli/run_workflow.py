import asyncio
import time
from pathlib import Path

from dotenv import load_dotenv

from modules.orchestration.agents import DataAnalysis, Manus
from modules.orchestration.planning import FlowFactory, FlowType
from shared.config.backend_config import config
from shared.utils.logger import logger


for _env in (
    Path(__file__).resolve().parents[3] / ".env",
    Path(__file__).resolve().parents[3] / "backend" / ".env",
):
    if _env.is_file():
        load_dotenv(_env)


async def main() -> None:
    agents = {"manus": Manus()}
    if config.run_flow_config.use_data_analysis_agent:
        agents["data_analysis"] = DataAnalysis()
    prompt = input("Enter your prompt: ")
    if prompt.strip().isspace() or not prompt:
        logger.warning("Empty prompt provided.")
        return
    flow = FlowFactory.create_flow(flow_type=FlowType.PLANNING, agents=agents)
    logger.warning("Processing your request...")
    start_time = time.time()
    result = await asyncio.wait_for(flow.execute(prompt), timeout=3600)
    elapsed_time = time.time() - start_time
    logger.info(f"Request processed in {elapsed_time:.2f} seconds")
    logger.info(result)


if __name__ == "__main__":
    asyncio.run(main())
