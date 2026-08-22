from __future__ import annotations

import sys

WORKER_FLAG = "--pmd3-worker"


def is_worker_invocation(argv: list[str] | None = None) -> bool:
    arguments = sys.argv if argv is None else argv
    return len(arguments) > 1 and arguments[1] == WORKER_FLAG


def run_worker() -> int:
    from pymobiledevice3.__main__ import main as pmd3_main

    sys.argv = [sys.argv[0], *sys.argv[2:]]
    try:
        pmd3_main()
    except SystemExit as exc:
        code = exc.code
        return int(code) if isinstance(code, int) else (1 if code else 0)
    return 0


def cli_command(args: list[str]) -> list[str]:
    if getattr(sys, "frozen", False):
        return [sys.executable, WORKER_FLAG, *args]
    return [sys.executable, "-m", "pymobiledevice3", *args]
