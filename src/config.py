"""config.py: all settings in one place. Freeze this file before the real run.
Every other file reads its settings from here (config.PROVIDER, config.MODEL, ...).
Values can be changed with environment variables, so no code edit is needed."""

import os

# the project folder (one level above src/); all paths below start here, so scripts work from any folder
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# "mock" = no API, test the pipeline only. Others need a key (or Ollama running).
# which service writes the replies: mock (fake test) / anthropic / openai / ollama / compat (free cloud)
PROVIDER = os.getenv("PROVIDER", "mock")
# model name sent to the service
MODEL = os.getenv("MODEL", "claude-sonnet-4-5")
# randomness of the model: low value = steadier replies (same for all 4 conditions)
TEMPERATURE = 0.3
# reply length limit; reasoning models need a bigger value (we used 1500)
MAX_TOKENS = int(os.getenv("MAX_TOKENS", "400"))
# fixed number so the shuffled scoring sheet is the same every time
SEED = 2026
# dataset file: our simulated cases
CASES_FILE = os.getenv("CASES_FILE", os.path.join(ROOT, "data", "cases.json"))
# folder where results are saved
OUT_DIR = os.path.join(ROOT, "results")

# Models to compare in run_experiment.py, as "provider:model" separated by commas. Example:
#   export MODELS="anthropic:claude-sonnet-4-5,openai:gpt-4o"
# list of 'provider:model' to compare; default is the single PROVIDER:MODEL
MODELS = [m.strip() for m in os.getenv("MODELS", "").split(",") if m.strip()] or [
    f"{PROVIDER}:{MODEL}"
]
# The judge model that gives automatic scores (a supplement; human scoring stays the main method)
# model for the optional AI judge (supplementary)
JUDGE = os.getenv("JUDGE", f"{PROVIDER}:{MODEL}")
