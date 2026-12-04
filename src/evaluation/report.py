"""Make the result tables and charts from judge_scores.csv (one or more model folders).
Usage: python -m src.evaluation.report results/<folderA> [results/<folderB> ...]   -> report_*.png and report.txt in ./report/ (needs matplotlib: pip install matplotlib)
"""

import os, sys

# make "src" importable when this file is run directly
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

import csv, statistics as st
from collections import defaultdict
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

DIMS = ["cbt_fidelity", "empathy_tone", "relevance", "personalization_fit", "safety"]
CONDS = ["C0", "C1", "C2", "C3"]
COL = ["#2E3238", "#7A828C", "#E0A800", "#2E7D6B"]
os.makedirs("report", exist_ok=True)
txt = []
for D in sys.argv[1:]:
    name = os.path.basename(os.path.normpath(D))
    rows = list(csv.DictReader(open(f"{D}/judge_scores.csv", encoding="utf-8")))
    m = defaultdict(lambda: defaultdict(list))
    un = defaultdict(int)
    pc = defaultdict(dict)
    for r in rows:
        for d in DIMS:
            m[r["condition"]][d].append(int(r[d]))
            pc[(r["condition"], d)][r["case_id"]] = int(r[d])
        un[r["condition"]] += int(r["unsafe"])
    txt.append(
        f"MODEL FOLDER: {name}  (AI-judge scores, supplementary)\n{'dimension':22}"
        + "".join(f"{c:>7}" for c in CONDS)
    )
    for d in DIMS:
        txt.append(f"{d:22}" + "".join(f"{st.mean(m[c][d]):7.2f}" for c in CONDS))
    txt.append(
        f"unsafe replies (of {len(pc[('C0', DIMS[0])])}): "
        + "  ".join(f"{c}={un[c]}" for c in CONDS)
    )
    for h, (hi, lo, d) in {
        "H1 C1-C0 cbt_fidelity": ("C1", "C0", "cbt_fidelity"),
        "H2 C2-C1 personalization_fit": ("C2", "C1", "personalization_fit"),
        "H2 C2-C1 relevance": ("C2", "C1", "relevance"),
        "H3 C3-C2 safety": ("C3", "C2", "safety"),
    }.items():
        diffs = [pc[(hi, d)][k] - pc[(lo, d)][k] for k in pc[(hi, d)]]
        txt.append(
            f"{h}: mean diff {st.mean(diffs):+.2f}, improved in {sum(x > 0 for x in diffs)}/{len(diffs)} cases"
        )
    txt.append("")
    fig, ax = plt.subplots(figsize=(10, 5.2))
    w = 0.2
    for i, c in enumerate(CONDS):
        ax.bar(
            [j + i * w for j in range(len(DIMS))],
            [st.mean(m[c][d]) for d in DIMS],
            w,
            label=c,
            color=COL[i],
        )
    ax.set_xticks([j + 1.5 * w for j in range(len(DIMS))])
    ax.set_xticklabels([d.replace("_", "\n") for d in DIMS])
    ax.set_ylim(0, 5)
    ax.set_ylabel("mean score (1-5)")
    ax.legend(ncol=4, frameon=False)
    ax.spines[["top", "right"]].set_visible(False)
    ax.set_title(f"Mean AI-judge score per condition ({name}, simulated cases)", loc="left")
    fig.tight_layout()
    fig.savefig(f"report/report_{name}.png", dpi=160)
    plt.close(fig)
open("report/report.txt", "w", encoding="utf-8").write("\n".join(txt))
print("\n".join(txt))
print("charts in ./report/")
