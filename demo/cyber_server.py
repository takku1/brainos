"""BrainOS SOC launcher: the observatory in cybersecurity mode.

Demo-only entry point. Runs the same live Forest/telemetry server
with the cyber threat environment as the default population, so the
demo reads as a developmental security operations center: sensors
(cells) learn attack campaigns, share intel (edges), spend a governed
response budget, and surface faults via telemetry diagnostics.
src/ is untouched — it remains the pure framework underneath.

Usage (from repo root):
    py demo/cyber_server.py [--port 8078]
    # then open http://localhost:8078, choose the CYBER view
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import observatory_server as O  # noqa: E402


def main():
    argv = sys.argv[1:]
    if "--env" not in argv:
        argv += ["--env", "cyber"]
    if "--port" not in argv:
        argv += ["--port", "8078"]
    sys.argv = [sys.argv[0]] + argv
    O.main()


if __name__ == "__main__":
    main()
