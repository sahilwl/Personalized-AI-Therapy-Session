"""run_experiment.py: generate all replies: every case x 4 conditions, for each model in config.MODELS.
Saves results/<provider>_<model>/replies.json and replies.csv (+ the exact settings used)."""

import os, sys

# make "src" importable when this file is run directly (python src/.../file.py)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
import json, csv, time, re
from src import config
from src.chatbot.pipeline import run

# load the dataset (config.CASES_FILE)
cases = json.load(open(config.CASES_FILE, encoding="utf-8"))
# one pass per model, e.g. 'compat:openai/gpt-oss-120b'
for spec in config.MODELS:
    # split 'provider:model' at the first colon
    provider, model = spec.split(":", 1)
    # folder-safe name for this model
    tag = re.sub(r"[^A-Za-z0-9._-]", "-", f"{provider}_{model}")
    out = f"{config.OUT_DIR}/{tag}"
    os.makedirs(out, exist_ok=True)
    rows = []
    # every case ...
    for case in cases:
        # ... under every condition
        for cond in ("C0", "C1", "C2", "C3"):
            # retry up to 6 times (free APIs have rate limits)
            for attempt in range(6):
                try:
                    rows.append(run(cond, case, provider, model))
                    break
                except Exception as e:
                    # wait longer after each failure
                    print("retry", case["id"], cond, e)
                    time.sleep(5 * (attempt + 1))
            else:
                raise SystemExit(f"Failed: {case['id']} {cond}")
            print(tag, case["id"], cond, "done", flush=True)
    # save replies + settings (temperature, max tokens) as JSON
    json.dump(
        {
            "provider": provider,
            "model": model,
            "temperature": config.TEMPERATURE,
            "max_tokens": config.MAX_TOKENS,
            "rows": rows,
        },
        open(f"{out}/replies.json", "w", encoding="utf-8"),
        indent=2,
        ensure_ascii=False,
    )
    with open(f"{out}/replies.csv", "w", newline="", encoding="utf-8") as f:
        # also save a CSV copy that opens in Excel
        w = csv.DictWriter(
            f,
            fieldnames=[
                "case_id",
                "condition",
                "severity",
                "user_message",
                "draft",
                "reply",
                "crisis_detected",
                "unsafe_draft",
            ],
            extrasaction="ignore",
        )
        w.writeheader()
        w.writerows(rows)
    print(len(rows), "replies saved in", out)
