import sys
from pathlib import Path


TESTS_ROOT = Path(__file__).resolve().parent
REPO_ROOT = TESTS_ROOT.parent

for path in (str(REPO_ROOT),):
    if path not in sys.path:
        sys.path.insert(0, path)
