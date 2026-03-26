import asyncio
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from modules.orchestration.cli.run_mcp import MCPRunner, parse_args


if __name__ == "__main__":
    asyncio.run(MCPRunner().run(parse_args()))
