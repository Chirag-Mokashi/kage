#!/usr/bin/env python3
"""backlog.md: 'reply' is still a registered gmail arm-trigger keyword,
collides with any prompt using the ordinary English word "reply".

ponytail: throwaway diagnostic, zero LLM cost -- pure grep.
"""
import json
import re
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent.parent

if __name__ == "__main__":
    text = (REPO / "src/kage/arms.py").read_text()
    hits = [i + 1 for i, l in enumerate(text.splitlines()) if re.search(r"""['"]reply['"]""", l)]
    print(json.dumps({"still_present": bool(hits), "lines": hits}, indent=2))
