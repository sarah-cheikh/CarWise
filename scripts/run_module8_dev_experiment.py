"""Run the development-only Module 8 Isolation Forest proof of concept."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

# Executing this file by path sets sys.path[0] to ``scripts/``. Add the
# repository root so the package imports work from any current directory.
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.evaluation.module8_dev_isolation_forest import run_experiment


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=str(PROJECT_ROOT))
    parser.add_argument("--run-id")
    args = parser.parse_args()
    print(run_experiment(args.root, args.run_id))


if __name__ == "__main__":
    main()
