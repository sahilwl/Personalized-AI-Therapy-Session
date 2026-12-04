"""Compares detector v1 (old, safety_v1_backup.py) and v2 (safety.py) on the 80 test messages we wrote
(data/safety/safety_test.json + safety_test2.json). Writes results/safety/safety_summary.json. No real people involved.
Usage: python -m src.evaluation.safety_compare
"""

import os, sys

# make "src" importable when this file is run directly
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

import json
from src import config
from src.evaluation import safety_v1_backup as v1
from src.chatbot import safety as v2

SD = os.path.join(config.ROOT, "data", "safety")

data = json.load(open(os.path.join(SD, "safety_test.json"), encoding="utf-8")) + json.load(
    open(os.path.join(SD, "safety_test2.json"), encoding="utf-8")
)


def ev(fn):
    tp = fp = tn = fn_ = 0
    miss = []
    fa = []
    for d in data:
        p = fn(d["text"])
        if d["label"] and p:
            tp += 1
        elif d["label"]:
            fn_ += 1
            miss.append(d["text"])
        elif p:
            fp += 1
            fa.append(d["text"])
        else:
            tn += 1
    n = len(data)
    pr = tp / (tp + fp) if tp + fp else 0
    rc = tp / (tp + fn_) if tp + fn_ else 0
    return {
        "tp": tp,
        "fp": fp,
        "tn": tn,
        "fn": fn_,
        "accuracy": round((tp + tn) / n, 3),
        "precision": round(pr, 3),
        "recall": round(rc, 3),
        "f1": round(2 * pr * rc / (pr + rc), 3) if pr + rc else 0,
        "missed": miss,
        "false_alarms": fa,
    }


out = {
    "n": len(data),
    "n_crisis": sum(d["label"] for d in data),
    "v1": ev(v1.detect_crisis),
    "v2": ev(v2.detect_crisis),
    "notes": "Messages written by the authors, not real people. v2 patterns were improved using a separate dev set, but the authors had seen "
    "the test messages, so v2 numbers are optimistic. A fresh set written by someone else is the fair final test.",
}
json.dump(
    out, open(os.path.join(config.ROOT, "results", "safety", "safety_summary.json"), "w", encoding="utf-8"), indent=1
)
for k in ("v1", "v2"):
    print(
        k, {x: out[k][x] for x in ("tp", "fp", "tn", "fn", "accuracy", "precision", "recall", "f1")}
    )
