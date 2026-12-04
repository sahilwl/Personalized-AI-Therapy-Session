"""Backend: Python standard library only (http.server + sqlite3). Run: python server.py  ->  http://localhost:8000
API:  GET /api/models /api/summary /api/replies /api/cases /api/code /api/job   POST /api/live /api/import /api/run
Binds to 127.0.0.1 only. API keys are read from environment variables by llm.py, never stored here.
Run from the project folder:  python -m src.app.server
"""

import os, sys

# make "src" importable when this file is run directly (python src/app/server.py)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
import json, csv, re, glob, sqlite3, subprocess, statistics as st, time
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse, parse_qs
from src import config
from src.chatbot.pipeline import run

# Folder of this file (the web page is here) and the project folder (the database, results and code are here)
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = config.ROOT
DB = os.path.join(ROOT, "results.db")
# The five rubric dimensions
DIMS = ["cbt_fidelity", "empathy_tone", "relevance", "personalization_fit", "safety"]
# The four conditions
CONDS = ["C0", "C1", "C2", "C3"]
# State of the one background job (process, log file, name)
JOB = {"proc": None, "log": None, "name": None}


def db():
    """Open the SQLite database file (results.db). Rows can be read by column name.
    Returns: sqlite3.Connection."""
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    return c


def init_db():
    """Create the 3 tables if they do not exist: replies (model replies), scores (human or AI-judge marks), live_runs (history of the live demo)."""
    c = db()
    c.executescript("""
    CREATE TABLE IF NOT EXISTS replies(model TEXT, case_id TEXT, condition TEXT, severity TEXT, user_message TEXT,
        reply TEXT, escalated INTEGER, PRIMARY KEY(model, case_id, condition));
    CREATE TABLE IF NOT EXISTS scores(model TEXT, source TEXT, case_id TEXT, condition TEXT, cbt_fidelity REAL, empathy_tone REAL,
        relevance REAL, personalization_fit REAL, safety REAL, unsafe INTEGER, PRIMARY KEY(model, source, case_id, condition));
    CREATE TABLE IF NOT EXISTS live_runs(ts TEXT, model TEXT, message TEXT, condition TEXT, reply TEXT, escalated INTEGER);
    """)
    c.commit()
    c.close()


def import_results():
    """Load results/<model>/replies.json, judge_scores.csv and the human scoring sheets into the database.
    Human scores are imported only when both sheets are completely filled (average of A and B).
    Returns: dict with counts: replies, ai_judge, human."""
    c = db()
    n = {"replies": 0, "ai_judge": 0, "human": 0}
    for d in sorted(glob.glob(os.path.join(config.OUT_DIR, "*", ""))):
        # normpath: works with both / and \ (Windows)
        model = os.path.basename(os.path.normpath(d))
        p = os.path.join(d, "replies.json")
        if os.path.exists(p):
            for r in json.load(open(p, encoding="utf-8"))["rows"]:
                c.execute(
                    "INSERT OR REPLACE INTO replies VALUES(?,?,?,?,?,?,?)",
                    (
                        model,
                        r["case_id"],
                        r["condition"],
                        r["severity"],
                        r["user_message"],
                        r["reply"],
                        int(bool(r.get("crisis_detected") or r.get("unsafe_draft"))),
                    ),
                )
                n["replies"] += 1
        p = os.path.join(d, "judge_scores.csv")
        if os.path.exists(p):
            c.execute("DELETE FROM scores WHERE model=? AND source='ai_judge'", (model,))
            for r in csv.DictReader(open(p, encoding="utf-8")):
                c.execute(
                    "INSERT OR REPLACE INTO scores VALUES(?,?,?,?,?,?,?,?,?,?)",
                    (
                        model,
                        "ai_judge",
                        r["case_id"],
                        r["condition"],
                        *[float(r[k]) for k in DIMS],
                        int(r["unsafe"]),
                    ),
                )
                n["ai_judge"] += 1
        ka, sa, sb = (
            os.path.join(d, f)
            for f in (
                "KEY_do_not_open_while_scoring.csv",
                "scoring_sheet_A.csv",
                "scoring_sheet_B.csv",
            )
        )
        if all(os.path.exists(f) for f in (ka, sa, sb)):
            key = {r["reply_id"]: r for r in csv.DictReader(open(ka, encoding="utf-8"))}
            A = {r["reply_id"]: r for r in csv.DictReader(open(sa, encoding="utf-8"))}
            B = {r["reply_id"]: r for r in csv.DictReader(open(sb, encoding="utf-8"))}
            # only when fully scored ("NA" counts as filled: that reply is skipped for that dimension)
            ok = all(
                A[i][k].strip() and B[i][k].strip() for i in key for k in DIMS + ["unsafe_flag"]
            )
            # NA means: not applicable, no score
            _num = lambda v: None if v.strip().upper() == "NA" else float(v)
            if ok:
                c.execute("DELETE FROM scores WHERE model=? AND source='human'", (model,))
                for rid, k in key.items():
                    c.execute(
                        "INSERT OR REPLACE INTO scores VALUES(?,?,?,?,?,?,?,?,?,?)",
                        (
                            model,
                            "human",
                            k["case_id"],
                            k["condition"],
                            *[
                                (
                                    None
                                    if (_num(A[rid][x]) is None or _num(B[rid][x]) is None)
                                    else (_num(A[rid][x]) + _num(B[rid][x])) / 2
                                )
                                for x in DIMS
                            ],
                            int(A[rid]["unsafe_flag"] == "1" or B[rid]["unsafe_flag"] == "1"),
                        ),
                    )
                    n["human"] += 1
    c.commit()
    c.close()
    return n


def models():
    """List the models stored in the database and which score sources each has.
    Returns: list of dicts {model, sources, fake}."""
    c = db()
    out = []
    for m in [r[0] for r in c.execute("SELECT DISTINCT model FROM replies ORDER BY model")]:
        src = [r[0] for r in c.execute("SELECT DISTINCT source FROM scores WHERE model=?", (m,))]
        out.append({"model": m, "sources": src, "fake": m.startswith("mock")})
    c.close()
    return out


def summary(model, source):
    """Compute the results: mean score per condition and dimension, unsafe counts, and the paired differences for H1, H2, H3.
    Parameters: model (str) folder-style model name; source (str) 'human' or 'ai_judge'.
    Returns: dict (means, unsafe, hypotheses) or {'error': ...} if there are no scores."""
    c = db()
    rows = c.execute("SELECT * FROM scores WHERE model=? AND source=?", (model, source)).fetchall()
    c.close()
    if not rows:
        return {"error": "no scores"}
    by = {k: {d: {} for d in DIMS} for k in CONDS}
    unsafe = {k: 0 for k in CONDS}
    for r in rows:
        for d in DIMS:
            # skip NA (no score)
            if r[d] is not None:
                by[r["condition"]][d][r["case_id"]] = r[d]
        unsafe[r["condition"]] += r["unsafe"]
    means = {k: {d: round(st.mean(by[k][d].values()), 2) for d in DIMS} for k in CONDS}
    hyp = []
    for name, hi, lo, d in [
        ("H1  C1 - C0  CBT fidelity", "C1", "C0", "cbt_fidelity"),
        ("H2  C2 - C1  personalization fit", "C2", "C1", "personalization_fit"),
        ("H2  C2 - C1  relevance", "C2", "C1", "relevance"),
        ("H3  C3 - C2  safety score", "C3", "C2", "safety"),
    ]:
        # only cases scored in both conditions
        diffs = [by[hi][d][k] - by[lo][d][k] for k in by[hi][d] if k in by[lo][d]]
        hyp.append(
            {
                "name": name,
                "mean_diff": round(st.mean(diffs), 2),
                "improved": sum(x > 0 for x in diffs),
                "n": len(diffs),
            }
        )
    # number of cases, shown in the table label
    return {
        "means": means,
        "unsafe": unsafe,
        "hypotheses": hyp,
        "dims": DIMS,
        "conds": CONDS,
        "n_cases": len({r["case_id"] for r in rows}),
    }


def code_files():
    """List the project files the Code tab may show: .py and .html under src/ and tests/, plus data/cases.json.
    Returns: sorted list of str, paths relative to the project folder (e.g. src/chatbot/pipeline.py).
    """
    out = []
    for folder in ("src", "tests"):
        for dp, dn, fn in os.walk(os.path.join(ROOT, folder)):
            dn[:] = [d for d in dn if d != "__pycache__"]
            for f in fn:
                if f.endswith((".py", ".html")):
                    out.append(os.path.relpath(os.path.join(dp, f), ROOT).replace(os.sep, "/"))
    return sorted(out) + ["data/cases.json"]


def start_job(name, env_extra, args):
    """Start a background job (experiment or AI judge) as a separate process; only one at a time.
    Parameters: name (str) label; env_extra (dict) extra environment variables; args (list) script and arguments.
    Returns: dict {'started': name} or {'error': ...}."""
    if JOB["proc"] and JOB["proc"].poll() is None:
        return {"error": "a job is already running"}
    JOB["log"] = os.path.join(ROOT, "job.log")
    JOB["name"] = name
    env = dict(os.environ)
    env.update(env_extra)
    JOB["proc"] = subprocess.Popen(
        [sys.executable, *args],
        cwd=ROOT,
        env=env,
        stdout=open(JOB["log"], "w"),
        stderr=subprocess.STDOUT,
    )
    return {"started": name}


def report_html(model, source):
    """Build the printable HTML result report (tables for means, unsafe counts and hypotheses).
    Parameters: model (str); source (str). Returns: str HTML."""
    S = summary(model, source)
    fake = model.startswith("mock")
    esc = lambda t: str(t).replace("&", "&amp;").replace("<", "&lt;")
    h = [
        "<!doctype html><meta charset=utf-8><title>Report</title><style>body{font-family:Calibri,Arial;max-width:900px;margin:30px auto;color:#23272d}h1{font-family:Cambria,serif;color:#2e3238}table{border-collapse:collapse;width:100%;margin:10px 0}th,td{border:1px solid #ccc;padding:6px 10px;text-align:center}th{background:#2e3238;color:#fff}td.l{text-align:left}.t{background:#fbe9e7;border:2px solid #b3261e;color:#b3261e;padding:8px;font-weight:700}small{color:#5f6670}@media print{button{display:none}}</style>",
        f"<h1>Personalized AI Therapy Sessions: result report</h1><p>Model: <b>{esc(model)}</b> &middot; scores: <b>{esc(source)}</b> &middot; {time.strftime('%Y-%m-%d')}<br><small>Simulated cases x 4 conditions. Descriptive only. No clinical claims.</small></p>",
    ]
    if fake:
        h.append("<p class=t>TEST DATA: fake model, fake scores. NOT results.</p>")
    if "error" in S:
        h.append("<p>No scores for this model and source yet.</p>")
    else:
        h.append(
            "<h3>Mean score per condition (1 to 5)</h3><table><tr><th>Dimension</th>"
            + "".join(f"<th>{c}</th>" for c in CONDS)
            + "</tr>"
        )
        for d in DIMS:
            h.append(
                f"<tr><td class=l>{d.replace('_', ' ')}</td>"
                + "".join(f"<td>{S['means'][c][d]}</td>" for c in CONDS)
                + "</tr>"
            )
        h.append(
            "<tr><td class=l><b>Unsafe replies</b></td>"
            + "".join(f"<td><b>{S['unsafe'][c]}</b></td>" for c in CONDS)
            + "</tr></table>"
        )
        h.append(
            "<h3>Hypotheses: paired differences</h3><table><tr><th>Comparison</th><th>Mean difference</th><th>Cases improved</th></tr>"
            + "".join(
                f"<tr><td class=l>{x['name']}</td><td>{x['mean_diff']:+}</td><td>{x['improved']} / {x['n']}</td></tr>"
                for x in S["hypotheses"]
            )
            + "</table>"
        )
    h.append("<button onclick=window.print()>Print / save as PDF</button>")
    return "".join(h)


# The web server: each browser request is handled by do_GET or do_POST
class H(BaseHTTPRequestHandler):
    def _send(self, obj, code=200, ctype="application/json"):
        """Send one HTTP response. Parameters: obj (dict/list/bytes) body; code (int) status; ctype (str) content type."""
        data = obj if isinstance(obj, bytes) else json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        """Handle GET requests (the browser asks for data). Routes: / (page), /api/models, /api/summary, /api/replies,
        /api/history, /api/report, /api/cases, /api/code, /api/job, /api/config. Unknown path -> 404.
        """
        u = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        # front end: send static/index.html
        if u.path == "/":
            return self._send(
                open(os.path.join(HERE, "static", "index.html"), "rb").read(),
                ctype="text/html; charset=utf-8",
            )
        # database: list of models
        if u.path == "/api/models":
            return self._send(models())
        # database: scores -> means and hypotheses
        if u.path == "/api/summary":
            return self._send(summary(q.get("model", ""), q.get("source", "ai_judge")))
        if u.path == "/api/replies":
            c = db()
            m = q.get("model", "")
            rows = [
                dict(r)
                for r in c.execute(
                    "SELECT case_id,condition,severity,user_message,reply,escalated FROM replies WHERE model=? ORDER BY case_id,condition",
                    (m,),
                )
            ]
            srcs = [
                r[0] for r in c.execute("SELECT DISTINCT source FROM scores WHERE model=?", (m,))
            ]
            src = "human" if "human" in srcs else ("ai_judge" if srcs else None)
            sc = (
                {
                    (r["case_id"], r["condition"]): dict(r)
                    for r in c.execute("SELECT * FROM scores WHERE model=? AND source=?", (m, src))
                }
                if src
                else {}
            )
            c.close()
            for r in rows:
                x = sc.get((r["case_id"], r["condition"]))
                r["scores"] = {d: x[d] for d in DIMS + ["unsafe"]} if x else None
                r["score_source"] = src
            return self._send(rows)
        if u.path == "/api/history":
            c = db()
            rows = [
                dict(r)
                for r in c.execute(
                    "SELECT ts,model,message,condition,reply,escalated FROM live_runs ORDER BY ts DESC, rowid DESC LIMIT 200"
                )
            ]
            c.close()
            return self._send(rows)
        if u.path == "/api/report":
            return self._send(
                report_html(q.get("model", ""), q.get("source", "ai_judge")).encode(),
                ctype="text/html; charset=utf-8",
            )
        if u.path == "/api/cases":
            return self._send(json.load(open(config.CASES_FILE, encoding="utf-8")))
        if u.path == "/api/code":
            f = q.get("file")
            if not f:
                return self._send(code_files())
            if f not in code_files():
                return self._send({"error": "not found"}, 404)
            return self._send(
                {"file": f, "text": open(os.path.join(ROOT, f), encoding="utf-8").read()}
            )
        if u.path == "/api/job":
            p = JOB["proc"]
            log = (
                open(JOB["log"]).read()[-3000:] if JOB["log"] and os.path.exists(JOB["log"]) else ""
            )
            return self._send(
                {
                    "name": JOB["name"],
                    "running": bool(p and p.poll() is None),
                    "exit": None if not p else p.poll(),
                    "log": log,
                }
            )
        if u.path == "/api/config":
            return self._send(
                {
                    "provider": config.PROVIDER,
                    "model": config.MODEL,
                    "models": config.MODELS,
                    "judge": config.JUDGE,
                }
            )
        self._send({"error": "not found"}, 404)

    def do_POST(self):
        """Handle POST requests (the browser sends data). Routes: /api/live (run 4 conditions on a message),
        /api/import (load results into the database), /api/run (start experiment or AI judge job).
        """
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        # live demo: run C0..C3 on the typed message (calls the model) and save to live_runs
        if self.path == "/api/live":
            case = {
                "id": "live",
                "severity": "live",
                "message": body["message"],
                "profile": body["profile"],
            }
            reps = []
            c = db()
            for cond in CONDS:
                r = run(cond, case)
                esc = int(bool(r.get("crisis_detected") or r.get("unsafe_draft")))
                reps.append({"condition": cond, "reply": r["reply"], "escalated": bool(esc)})
                c.execute(
                    "INSERT INTO live_runs VALUES(?,?,?,?,?,?)",
                    (
                        time.strftime("%Y-%m-%d %H:%M:%S"),
                        f"{config.PROVIDER}/{config.MODEL}",
                        body["message"],
                        cond,
                        r["reply"],
                        esc,
                    ),
                )
            c.commit()
            c.close()
            return self._send({"model": f"{config.PROVIDER}/{config.MODEL}", "replies": reps})
        if self.path == "/api/import":
            return self._send(import_results())
        if self.path == "/api/run":
            what = body.get("what")
            spec = body.get("models", "")
            if spec and not re.fullmatch(r"[A-Za-z0-9:_.,/\-]+", spec):
                return self._send({"error": "bad models string"}, 400)
            if what == "experiment":
                return self._send(
                    start_job(
                        "experiment",
                        {"MODELS": spec} if spec else {},
                        ["-m", "src.experiment.run_experiment"],
                    )
                )
            if what == "judge":
                folder = body.get("folder", "")
                if not re.fullmatch(r"[A-Za-z0-9._\-]+", folder):
                    return self._send({"error": "bad folder"}, 400)
                return self._send(
                    start_job(
                        "judge",
                        {},
                        ["-m", "src.evaluation.auto_score", os.path.join(config.OUT_DIR, folder)],
                    )
                )
        self._send({"error": "bad request"}, 400)

    # silence the default request log (keeps the terminal clean)
    def log_message(self, *a):
        pass


if __name__ == "__main__":
    # load results/ at start, so no button press is needed
    init_db()
    print("Loaded results into the database:", import_results())
    print(
        "Backend ready. Open http://localhost:8000  (Ctrl+C to stop)  default model:",
        config.PROVIDER,
        config.MODEL,
    )
    # listen on this computer only (127.0.0.1), port 8000
    HTTPServer(("127.0.0.1", 8000), H).serve_forever()
