"""Entry point: ``python -m coa_sim`` starts the menu interface.

Non-interactive: ``python -m coa_sim --experiment`` runs the full
experiment suite, saves results/experiment_results.json and plots,
and prints headline metrics.
"""

from __future__ import annotations

import sys


def main() -> None:
    if "--experiment" in sys.argv or "-e" in sys.argv:
        from .experiments import run_full_experiment, save_suite, RESULTS_DIR
        suite = run_full_experiment()
        paths = save_suite(suite, RESULTS_DIR)
        for k, v in paths.items():
            print(f"{k}: {v}")
        return
    from .cli import main as cli_main
    cli_main()


if __name__ == "__main__":
    main()
