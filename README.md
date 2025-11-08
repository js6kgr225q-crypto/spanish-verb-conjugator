# Accessible Spanish Verb Conjugator (Full Scaffold)

What this delivers
- A Flask web app that conjugates Spanish verbs (regular + expanded irregulars).
- Tenses: present, preterite, imperfect, future, conditional, present subjunctive.
- Features: reflexive verbs, basic stem-change handling (present only), expanded verbs.json.
- Exercises: generate conjugation exercises for students with immediate auto-checking, store attempts in SQLite.
- Teacher dashboard: view recent attempts and basic class statistics (protected by a simple admin token).
- Container & deployment: Dockerfile, Procfile for Heroku, notes for Render/Fly.
- CI & tests: GitHub Actions workflow that runs pytest.

Quick start (local)
1. Create and activate a virtual environment:
   python -m venv .venv
   source .venv/bin/activate   # macOS / Linux
   .\.venv\Scripts\Activate.ps1 # Windows PowerShell

2. Install dependencies:
   pip install -r requirements.txt

3. Initialize DB and run:
   export FLASK_APP=app.py
   export ADMIN_TOKEN=changeme        # set a teacher/admin token
   python app.py

4. Open http://127.0.0.1:5000

Files of interest
- app.py — main Flask app (API + pages + DB)
- verbs.json — expanded verbs (irregular tables, stems + stem-changes, examples)
- templates/ — frontend (index, teacher)
- static/ — JS/CSS
- Dockerfile, Procfile — deployment helpers
- .github/workflows/ci.yml — CI to run tests
- tests/test_conjugation.py — unit tests

Notes & next steps
- The conjugation engine implemented covers many common cases but is not exhaustive (Spanish is large).
- To scale further, import a larger licensed dataset (I can add that), add user accounts, add quizzes tracking per student, and refine stem-change rules.