

import os
import sys

from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config.settings import Settings
from src.evaluation.evaluator import EvaluationRunner


def main():
    seed = int(sys.argv[1]) if len(sys.argv) > 1 else 42
    n_transactions = int(sys.argv[2]) if len(sys.argv) > 2 else 500

    Settings.RANDOM_SEED = seed
    Settings.SYNTHETIC_TRANSACTION_COUNT = n_transactions

    print(f"Running FINOVA evaluation with seed={seed}, n_transactions={n_transactions}")
    print("=" * 70)

    runner = EvaluationRunner(seed=seed, n_transactions=n_transactions)
    report, pipeline_summary = runner.run()

    report_text = runner.generate_report_text(report, pipeline_summary)
    print(report_text)

    output_path = os.path.join("logs", f"evaluation_report_{report.report_id}.txt")
    os.makedirs("logs", exist_ok=True)
    with open(output_path, "w") as f:
        f.write(report_text)

    print(f"\nReport saved to: {output_path}")


if __name__ == "__main__":
    main()
