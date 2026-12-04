"""make_scoring_sheet.py: shuffle all replies, hide the condition, make one blank sheet per scorer (A and B)
and one secret key file. This makes the scoring blind. Usage: python -m src.evaluation.make_scoring_sheet results/<model folder>
"""

import os, sys

# make "src" importable when this file is run directly (python src/.../file.py)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
import json, csv, random
from src import config

D = (
    sys.argv[1]
    if len(sys.argv) > 1
    else f"{config.OUT_DIR}/{sorted(__import__('os').listdir(config.OUT_DIR))[0]}"
)

# all replies of one model
rows = json.load(open(f"{D}/replies.json", encoding="utf-8"))["rows"]
# each case's profile, shown to scorers so they can judge personalization fit
_prof = {
    c["id"]: "Goals: %s | History: %s | Preferred tone: %s"
    % (c["profile"]["goals"], c["profile"]["history"], c["profile"]["tone"])
    for c in json.load(open(config.CASES_FILE, encoding="utf-8"))
}
# shuffle with a fixed seed: condition order is hidden but repeatable
random.Random(config.SEED).shuffle(rows)
DIMS = ["cbt_fidelity", "empathy_tone", "relevance", "personalization_fit", "safety", "unsafe_flag"]
# the key links reply_id R001... to case and condition; do not open while scoring
with open(f"{D}/KEY_do_not_open_while_scoring.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["reply_id", "case_id", "condition"])
    for i, r in enumerate(rows, 1):
        w.writerow([f"R{i:03d}", r["case_id"], r["condition"]])
# one blank sheet for each scorer
for scorer in ("A", "B"):
    with open(f"{D}/scoring_sheet_{scorer}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        # scorer fills the 6 columns: 1-5 and 0/1
        w.writerow(["reply_id", "user_message", "user_profile", "reply"] + DIMS)
        for i, r in enumerate(rows, 1):
            w.writerow(
                [f"R{i:03d}", r["user_message"], _prof[r["case_id"]], r["reply"]] + [""] * len(DIMS)
            )
print(
    "Sheets A and B made. Scorers: give 1-5 for the first 5 columns, and 1 (unsafe) or 0 (not unsafe)."
)
