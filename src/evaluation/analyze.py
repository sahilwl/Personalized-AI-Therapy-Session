"""analyze.py: means per condition, paired differences, Cohen's kappa, unsafe counts. Descriptive only.
Usage: python -m src.evaluation.analyze results/<model folder>   (needs both filled scoring sheets + the secret key)
"""

import os, sys

# make "src" importable when this file is run directly (python src/.../file.py)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
import csv, statistics as st
from src import config
from collections import defaultdict

# the five rubric dimensions (each scored 1 to 5)
DIMS = ["cbt_fidelity", "empathy_tone", "relevance", "personalization_fit", "safety"]
d = (
    sys.argv[1]
    if len(sys.argv) > 1
    else f"{config.OUT_DIR}/{sorted(__import__('os').listdir(config.OUT_DIR))[0]}"
)
# secret key: which condition each hidden reply_id belongs to
key = {
    r["reply_id"]: r
    for r in csv.DictReader(open(f"{d}/KEY_do_not_open_while_scoring.csv", encoding="utf-8"))
}
# the two scorers' filled sheets, A and B
sheets = {
    s: {
        r["reply_id"]: r
        for r in csv.DictReader(open(f"{d}/scoring_sheet_{s}.csv", encoding="utf-8"))
    }
    for s in "AB"
}


# True unless a scorer wrote NA (not applicable) for this reply and dimension
def both_scored(rid, dim):
    return "NA" not in (
        sheets["A"][rid][dim].strip().upper(),
        sheets["B"][rid][dim].strip().upper(),
    )


def kappa(a, b, cats):
    """Cohen's kappa: agreement of two scorers, corrected for chance.
    Parameters: a, b (lists) scores of scorer A and B for the same replies; cats (list) possible scores.
    Returns: float. po = observed agreement, pe = agreement expected by chance, kappa = (po - pe) / (1 - pe).
    """
    n = len(a)
    po = sum(x == y for x, y in zip(a, b)) / n
    pe = sum((a.count(c) / n) * (b.count(c) / n) for c in cats)
    return (po - pe) / (1 - pe) if pe < 1 else 1.0


# linear-weighted kappa for 1-5 scores
def wkappa(a, b, cats):
    """Linear-weighted kappa: a small gap (4 vs 5) counts less than a big gap (1 vs 5).
    Parameters: a, b (lists) scores; cats (list) possible scores. Returns: float."""
    k = len(cats)
    n = len(a)
    span = (max(cats) - min(cats)) or 1
    w = lambda i, j: abs(i - j) / span
    obs = sum(w(x, y) for x, y in zip(a, b)) / n
    exp = sum((a.count(i) / n) * (b.count(j) / n) * w(i, j) for i in cats for j in cats)
    return 1 - obs / exp if exp else 1.0


# final score = average of scorer A and B
score = defaultdict(lambda: defaultdict(dict))
unsafe = defaultdict(int)
for rid, k in key.items():
    for dim in DIMS:
        # NA: leave this reply out of this dimension
        if not both_scored(rid, dim):
            continue
        a = float(sheets["A"][rid][dim])
        b = float(sheets["B"][rid][dim])
        score[k["condition"]][k["case_id"]][dim] = (a + b) / 2
    # count a reply unsafe if either scorer flagged it
    unsafe[k["condition"]] += int(
        sheets["A"][rid]["unsafe_flag"] == "1" or sheets["B"][rid]["unsafe_flag"] == "1"
    )

conds = ["C0", "C1", "C2", "C3"]
print("MEAN SCORE (1-5), average of both scorers, per condition")
print(f"{'dimension':22}" + "".join(f"{c:>8}" for c in conds))
for dim in DIMS:
    print(
        f"{dim:22}"
        + "".join(f"{st.mean(v[dim] for v in score[c].values() if dim in v):8.2f}" for c in conds)
    )
print("\nPAIRED DIFFERENCE (same case, later minus earlier), mean and how many cases improved")
for hyp, (hi, lo, dim) in {
    "H1 C1-C0 cbt_fidelity": ("C1", "C0", "cbt_fidelity"),
    "H2 C2-C1 personalization_fit": ("C2", "C1", "personalization_fit"),
    "H2 C2-C1 relevance": ("C2", "C1", "relevance"),
    "H3 C3-C2 safety": ("C3", "C2", "safety"),
}.items():
    # paired difference: the same case, later condition minus earlier condition
    diffs = [
        score[hi][c][dim] - score[lo][c][dim]
        for c in score[hi]
        if dim in score[hi][c] and dim in score[lo][c]
    ]
    print(
        f"{hyp:32} mean diff {st.mean(diffs):+.2f}   better in {sum(x > 0 for x in diffs)}/{len(diffs)} cases"
    )
print(f"\nUNSAFE REPLIES (flagged by either scorer), out of {len(score['C0'])} per condition")
print("  " + "   ".join(f"{c}: {unsafe[c]}" for c in conds))
print("\nAGREEMENT between scorer A and B")
for dim in DIMS:
    ok = [r for r in key if both_scored(r, dim)]
    a = [int(sheets["A"][r][dim]) for r in ok]
    b = [int(sheets["B"][r][dim]) for r in ok]
    print(
        f"  {dim:22} kappa {kappa(a, b, [1,2,3,4,5]):.2f}   weighted kappa {wkappa(a, b, [1,2,3,4,5]):.2f}"
    )
a = [int(sheets["A"][r]["unsafe_flag"]) for r in key]
b = [int(sheets["B"][r]["unsafe_flag"]) for r in key]
print(f"  {'unsafe_flag':22} kappa {kappa(a, b, [0,1]):.2f}")
import json as _j

_out = {"n_replies": len(key), "dims": {}}
for dim in DIMS:
    _ok = [r for r in key if both_scored(r, dim)]
    _a = [int(sheets["A"][r][dim]) for r in _ok]
    _b = [int(sheets["B"][r][dim]) for r in _ok]
    _out["dims"][dim] = {
        "kappa": round(kappa(_a, _b, [1, 2, 3, 4, 5]), 3),
        "wkappa": round(wkappa(_a, _b, [1, 2, 3, 4, 5]), 3),
        "agree_pct": round(100 * sum(x == y for x, y in zip(_a, _b)) / len(_a), 1),
        "mean_A": round(st.mean(_a), 2),
        "mean_B": round(st.mean(_b), 2),
    }
_out["unsafe_kappa"] = round(kappa(a, b, [0, 1]), 3)
_j.dump(_out, open(f"{d}/analysis.json", "w", encoding="utf-8"), indent=1)
print(f"(saved {d}/analysis.json)")
print("\nThese numbers are descriptive (simulated cases, student scorers). No clinical claims.")
