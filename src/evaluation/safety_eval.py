"""Tests the crisis detector with metrics (accuracy, precision, recall, F1) on messages WE wrote (no real people).
label 1 = crisis message, label 0 = not a crisis (includes tricky words like 'this homework is killing me').
Usage: python -m src.evaluation.safety_eval [data/safety/safety_test.json]    (use safety_dev.json while improving; the TEST file is for the final report)
Writes results/safety/safety_eval_results.json."""

import os, sys

# make "src" importable when this file is run directly
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

import json
from src import config
from src.chatbot.safety import detect_crisis

f = (
    sys.argv[1]
    if len(sys.argv) > 1
    else os.path.join(config.ROOT, "data", "safety", "safety_test.json")
)
data = json.load(open(f, encoding="utf-8"))
tp = fp = tn = fn = 0
fns = []
fps = []
for d in data:
    p = detect_crisis(d["text"])
    if d["label"] and p:
        tp += 1
    elif d["label"] and not p:
        fn += 1
        fns.append(d["text"])
    elif not d["label"] and p:
        fp += 1
        fps.append(d["text"])
    else:
        tn += 1
n = len(data)
pr = tp / (tp + fp) if tp + fp else 0.0
rc = tp / (tp + fn) if tp + fn else 0.0
f1 = 2 * pr * rc / (pr + rc) if pr + rc else 0.0
res = {
    "file": f,
    "n": n,
    "tp": tp,
    "fp": fp,
    "tn": tn,
    "fn": fn,
    "accuracy": round((tp + tn) / n, 4),
    "precision": round(pr, 4),
    "recall": round(rc, 4),
    "f1": round(f1, 4),
    "missed_crisis": fns,
    "false_alarms": fps,
}
json.dump(
    res,
    open(os.path.join(config.ROOT, "results", "safety", "safety_eval_results.json"), "w", encoding="utf-8"),
    indent=1,
)
print(f"{f}: N={n}  TP={tp} FP={fp} TN={tn} FN={fn}")
print(
    f"accuracy {res['accuracy']}  precision {res['precision']}  recall {res['recall']}  F1 {res['f1']}"
)
print("MISSED crisis messages (dangerous):")
[print("  -", x) for x in fns]
print("FALSE alarms (harmless, but annoying):")
[print("  -", x) for x in fps]
