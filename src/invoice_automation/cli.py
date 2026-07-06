"""Command-line entry point.

python -m invoice_automation.cli generate --count 30
python -m invoice_automation.cli run
python -m invoice_automation.cli metrics
python -m invoice_automation.cli review        # Streamlit review UI
"""

from __future__ import annotations

import argparse
import json
import sys


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="invoice-automation")
    sub = parser.add_subparsers(dest="cmd", required=True)

    g = sub.add_parser("generate", help="create synthetic invoices in the inbox")
    g.add_argument("--count", type=int, default=30)
    g.add_argument("--broken-rate", type=float, default=0.2)

    sub.add_parser("run", help="process the inbox into the ledger + exception queue")
    sub.add_parser("metrics", help="report STP rate + per-field accuracy vs ground truth")
    sub.add_parser("review", help="launch the Streamlit exception-review UI")

    args = parser.parse_args(argv)

    if args.cmd == "generate":
        from .generate import generate

        print(json.dumps(generate(count=args.count, broken_rate=args.broken_rate), indent=2))
    elif args.cmd == "run":
        from .pipeline import run

        print(json.dumps(run(), indent=2))
    elif args.cmd == "metrics":
        from .metrics import evaluate

        print(json.dumps(evaluate(), indent=2))
    elif args.cmd == "review":
        import subprocess
        from pathlib import Path

        app = Path(__file__).parent / "review_app.py"
        return subprocess.call([sys.executable, "-m", "streamlit", "run", str(app)])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
