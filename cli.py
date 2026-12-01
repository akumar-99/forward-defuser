"""Run Forward Defuser from the terminal: uv run cli.py samples/anthem.txt (or pipe text in)."""

import sys

from defuser import defuse

ICON = {"TRUE": "[TRUE]", "FALSE": "[FALSE]", "MISLEADING": "[MISLEADING]", "UNVERIFIED": "[UNVERIFIED]"}


def main() -> None:
    forward = open(sys.argv[1]).read() if len(sys.argv) > 1 else sys.stdin.read()
    print("Defusing forward...\n")
    report = defuse(forward, callback_handler=None)
    print(f"\nOVERALL: {report.overall}\n")
    for i, c in enumerate(report.claims, 1):
        print(f"{i}. {ICON.get(c.verdict.upper(), c.verdict)} {c.claim}")
        print(f"   {c.explanation}")
        for s in c.sources:
            print(f"   source: {s}")
    print("\nREPLY FOR THE FAMILY GROUP:\n")
    print(report.family_reply)


if __name__ == "__main__":
    main()
