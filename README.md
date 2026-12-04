[READ_ME_FIRST.txt](https://github.com/user-attachments/files/35882244/READ_ME_FIRST.txt)
READ ME FIRST  (COMP5112: Personalized AI Therapy Sessions, Generative AI for CBT)
Abdullah (1340560) and Sahil (1339707). Simulated cases only. Not a therapy tool.

HOW TO RUN (Windows)
  Double-click START_APP.bat   (or open a terminal in this folder and run:  python -m src.app.server)
  Then open  http://localhost:8000
  No API key is needed. The Results, Replies and Cases tabs show saved results.
  The Live demo tab uses a fake "mock" model unless a key is set.
  If Windows says "Python was not found": install Python from python.org (tick "Add to PATH"), or run in a terminal:  py -m src.app.server
  Mac / Linux: open a terminal in this folder and run:  python3 -m src.app.server   (then open http://localhost:8000)
  Needs only Python 3.9 or newer. Nothing to install (standard library only; matplotlib is needed just for report.py).
  Tests (optional):  python -m unittest discover -s tests -v

FOLDER MAP  (the same story as the slides: data -> chatbot -> experiment -> evaluation -> app)
  data/
    cases.json                 the 40 simulated cases (16 mild, 16 moderate, 8 crisis-style)
    safety/                    short messages we wrote to test the crisis detector (dev 30, test 40, test2 40)
  src/
    config.py                  all settings (model, temperature, file paths)
    chatbot/                   THE RESEARCH CORE: the four conditions C0 to C3
      pipeline.py                run(condition, case): clean -> topics -> prompt -> model -> safety (C3 only)
      prompts.py                 build_system(condition, profile): C0 base, C1 +CBT, C2 +profile, C3 +safety rules
      llm.py                     generate(system, user, ...): calls the language model
      safety.py                  apply_safety(user_msg, reply): crisis words -> fixed 9-8-8 / 911 message
    experiment/
      run_experiment.py          makes the replies for every case and condition (40 x 4 = 160 per model)
      show_example.py            prints one case under C0 to C3 in the terminal (quick check)
    evaluation/
      make_scoring_sheet.py      shuffles the replies, makes blind scoring sheets A and B (+ secret key)
      analyze.py                 means, paired differences, Cohen's kappa from the human scores
      auto_score.py              optional AI judge (supplementary only; human scoring is the main method)
      report.py                  charts and a text table from judge_scores.csv (needs matplotlib)
      safety_eval.py             tests the crisis detector alone on messages we wrote (precision, recall, F1)
      safety_compare.py          old detector v1 vs the final detector v2 on 80 written messages
      safety_v1_backup.py        the old v1 detector, kept only for that comparison
    app/
      server.py                  back end (Python http.server) + SQLite database results.db (made on first run)
      static/index.html          front end (HTML + JavaScript, 8 tabs)
      capture_screens.py         optional: takes app screenshots for slides (needs playwright)
  results/                     saved replies and scores for each model
    safety/                    outputs of safety_eval.py and safety_compare.py
  run_free.py                  optional helper: runs the project with a free Groq key read from key.txt
  tests/
    test_core.py               16 automatic tests for the core (no key or internet needed)

HOW THE PIECES RUN (from this folder)
  python -m src.experiment.run_experiment                       make replies (set PROVIDER, MODEL and a key first)
  python -m src.evaluation.make_scoring_sheet results/<model>   blind sheets A and B + secret key
  python -m src.evaluation.analyze results/<model>              results after both sheets are filled
  python -m src.evaluation.auto_score results/<model>           optional AI judge
  python -m src.experiment.show_example case17                  one case under all four conditions
  python -m src.evaluation.safety_eval                          crisis detector test (recall 0.85 on 40 messages)
  python -m src.evaluation.safety_compare                       detector v1 vs v2 on 80 messages
  python -m src.evaluation.report results/<model>               charts from the AI-judge scores

The only difference between the four conditions is the prompt (prompts.py) and the safety step (C3).
API keys are never stored in the code. They are read from environment variables.
