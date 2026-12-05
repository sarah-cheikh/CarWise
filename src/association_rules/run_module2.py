"""End-to-end runner for CarWise Module 2 (transaction preparation + FP-Growth mining)."""

from __future__ import annotations

from pathlib import Path

from src.association_rules.mine_rules import run_module2_mining
from src.association_rules.prepare_transactions import run_preparation


def run_module2(output_root: str | Path = ".") -> dict[str, object]:
    """Execute Module 2 transaction preparation and FP-Growth mining."""
    _, prep_audit = run_preparation(output_root=output_root)
    mining_summary = run_module2_mining(output_root=output_root)
    return {"preparation_audit": prep_audit, "mining_summary": mining_summary}


if __name__ == "__main__":
    run_module2(".")
