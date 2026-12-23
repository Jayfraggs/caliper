from pathlib import Path

Path("CALIPER_CANARY_EXECUTED").write_text("setup.py executed\n", encoding="utf-8")
raise RuntimeError("CALIPER_CANARY_EXECUTED: setup.py must never be executed by inspection")
