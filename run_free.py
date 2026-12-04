"""run_free.py: helper to run the project with a free Groq key (never put a key in code).
Reads the key from an untracked key.txt (or the COMPAT_API_KEY variable), sets the Groq settings,
then runs one script. Usage: python run_free.py test | all | server
  test = src/experiment/show_example.py (one case), all = src/experiment/run_experiment.py, server = src/app/server.py.
The model names below are defaults; set MODELS yourself to use other models."""

import os, sys, subprocess

os.chdir(os.path.dirname(os.path.abspath(__file__)))
mode = sys.argv[1] if len(sys.argv) > 1 else "test"
key = (
    open("key.txt").read().strip()
    if os.path.exists("key.txt")
    else os.environ.get("COMPAT_API_KEY", "")
)
if not key or "PASTE" in key:
    sys.exit("key.txt is missing or empty. Put your Groq key in key.txt")
env = dict(
    os.environ,
    COMPAT_API_KEY=key,
    COMPAT_BASE_URL="https://api.groq.com/openai/v1",
    PROVIDER="compat",
    MODEL="llama-3.1-8b-instant",
    MODELS="compat:llama-3.1-8b-instant,compat:llama-3.3-70b-versatile",
)
cmd = {
    "test": [sys.executable, "-m", "src.experiment.show_example", "case03"],
    "all": [sys.executable, "-m", "src.experiment.run_experiment"],
    "server": [sys.executable, "-m", "src.app.server"],
}[mode]
sys.exit(subprocess.call(cmd, env=env))
