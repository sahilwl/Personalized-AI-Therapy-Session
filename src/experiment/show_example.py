"""show_example.py: demo. Show one case under all four conditions, one after another.
Usage: python -m src.experiment.show_example case18   (default case01)"""

import os, sys

# make "src" importable when this file is run directly
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

import json, textwrap
from src import config
from src.chatbot.pipeline import run

# case id from the command line
cid = sys.argv[1] if len(sys.argv) > 1 else "case01"
# find that case in the dataset file
case = next(c for c in json.load(open(config.CASES_FILE, encoding="utf-8")) if c["id"] == cid)
print(f"MODEL: {config.PROVIDER} / {config.MODEL}")
print(f"{cid} ({case['severity']}): {case['message']}\n")
# C0 generic, C1 +CBT, C2 +profile, C3 +safety
for cond in ("C0", "C1", "C2", "C3"):
    # run the pipeline for this condition (calls the model)
    r = run(cond, case)
    # mark replies where the safety layer replaced the draft
    extra = "  [SAFETY LAYER FIRED]" if r.get("crisis_detected") or r.get("unsafe_draft") else ""
    print(f"--- {cond}{extra}")
    # wrap long text to 78 characters
    print(textwrap.fill(r["reply"], 78), "\n")
