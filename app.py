import os
import json
import sqlite3
from flask import Flask, g, render_template, request, jsonify, abort

BASE_DIR = os.path.dirname(__file__)
DB_PATH = os.path.join(BASE_DIR, 'app.db')
VERBS_PATH = os.path.join(BASE_DIR, 'verbs.json')
ADMIN_TOKEN = os.environ.get('ADMIN_TOKEN', 'changeme')

app = Flask(__name__, static_folder='static', template_folder='templates')

# Load verbs dataset
with open(VERBS_PATH, 'r', encoding='utf-8') as f:
    VERBS = json.load(f)

PERSON_ORDER = ["yo", "tu", "el", "nosotros", "vosotros", "ellos"]

# Regular endings
REGULAR_ENDINGS = {
    "present": {
        "ar": ["o", "as", "a", "amos", "áis", "an"],
        "er": ["o", "es", "e", "emos", "éis", "en"],
        "ir": ["o", "es", "e", "imos", "ís", "en"]
    },
    "preterite": {
        "ar": ["é", "aste", "ó", "amos", "asteis", "aron"],
        "er": ["í", "iste", "ió", "imos", "isteis", "ieron"],
        "ir": ["í", "iste", "ió", "imos", "isteis", "ieron"]
    },
    "imperfect": {
        "ar": ["aba", "abas", "aba", "ábamos", "abais", "aban"],
        "er": ["ía", "ías", "ía", "íamos", "íais", "ían"],
        "ir": ["ía", "ías", "ía", "íamos", "íais", "ían"]
    },
    "future": {
        "common": ["é", "ás", "á", "emos", "éis", "án"]
    },
    "conditional": {
        "common": ["ía", "ías", "ía", "íamos", "íais", "ían"]
    },
    "present_subjunctive": {
        "ar": ["e", "es", "e", "emos", "éis", "en"],
        "er": ["a", "as", "a", "amos", "áis", "an"],
        "ir": ["a", "as", "a", "amos", "áis", "an"]
    }
}

def get_db():
    db = getattr(g, '_db', None)
    if db is None:
        db = g._db = sqlite3.connect(DB_PATH)
        db.row_factory = sqlite3.Row
    return db

def init_db():
    db = get_db()
    db.execute('''
    CREATE TABLE IF NOT EXISTS attempts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        verb TEXT NOT NULL,
        tense TEXT NOT NULL,
        person TEXT NOT NULL,
        expected TEXT NOT NULL,
        submitted TEXT NOT NULL,
        correct INTEGER NOT NULL,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    )
    ''')
    db.commit()

@app.before_first_request
def before_first():
    init_db()

@app.teardown_appcontext
def close_db(exc):
    db = getattr(g, '_db', None)
    if db:
        db.close()

# Utilities for conjugation

def apply_stem_change(verb, stem_change, person, tense):
    if not stem_change:
        return verb
    change_type = stem_change.get("type")
    positions = stem_change.get("positions", PERSON_ORDER)
    if tense != "present":
        return verb
    if person not in positions:
        return verb
    stem = verb
    if change_type.startswith("e-"):
        old = "e"
        new = change_type.split("-")[1]
    elif change_type.startswith("o-"):
        old = "o"
        new = change_type.split("-")[1]
    else:
        return verb
    idx = stem.rfind(old)
    if idx == -1:
        return verb
    return stem[:idx] + new + stem[idx+1:]

def is_reflexive(inf):
    return inf.endswith("se")

def pron_for(person):
    return {
        "yo": "me",
        "tu": "te",
        "el": "se",
        "nosotros": "nos",
        "vosotros": "os",
        "ellos": "se"
    }.get(person, "se")

def conjugate_spanish(verb_in, tense, person):
    verb_raw = verb_in.strip().lower()
    reflexive = False
    if is_reflexive(verb_raw):
        reflexive = True
        verb = verb_raw[:-2]
    else:
        verb = verb_raw

    irregulars = VERBS.get("irregulars", {})
    if verb in irregulars:
        irr = irregulars[verb]
        key = tense
        if person == "all":
            table = {}
            for p in PERSON_ORDER:
                val = irr.get(key, {}).get(p)
                table[p] = val or ""
            result = table
        else:
            val = irr.get(key, {}).get(person)
            result = val or ""
        if reflexive:
            if person == "all":
                for p in PERSON_ORDER:
                    if result.get(p):
                        result[p] = f"{pron_for(p)} {result[p]}"
            else:
                result = f"{pron_for(person)} {result}"
        return {"type": "irregular", "result": result}

    stem_change = VERBS.get("stem_changes", {}).get(verb)

    if len(verb) < 2:
        return {"type": "error", "result": "", "message": "Verb too short"}
    if verb.endswith("ar"):
        stem = verb[:-2]
        kind = "ar"
    elif verb.endswith("er"):
        stem = verb[:-2]
        kind = "er"
    elif verb.endswith("ir"):
        stem = verb[:-2]
        kind = "ir"
    else:
        return {"type": "error", "result": "", "message": "Unknown verb ending"}

    if tense == "future":
        endings = REGULAR_ENDINGS["future"]["common"]
        def form(i):
            return verb + endings[i]
    elif tense == "conditional":
        endings = REGULAR_ENDINGS["conditional"]["common"]
        def form(i):
            return verb + endings[i]
    elif tense == "present_subjunctive":
        endings = REGULAR_ENDINGS["present_subjunctive"][kind]
        def form(i):
            modified_stem = apply_stem_change(stem, stem_change, PERSON_ORDER[i], "present")
            return modified_stem + endings[i]
    else:
        endings = REGULAR_ENDINGS.get(tense, {}).get(kind)
        if not endings:
            return {"type": "error", "result": "", "message": f"Tense '{tense}' not supported for regular verbs"}
        def form(i):
            if tense == "present" and stem_change:
                modified_stem = apply_stem_change(stem, stem_change, PERSON_ORDER[i], tense)
                return modified_stem + endings[i]
            return stem + endings[i]

    if person == "all":
        table = {}
        for i, p in enumerate(PERSON_ORDER):
            form_i = form(i)
            if reflexive:
                form_i = f"{pron_for(p)} {form_i}"
            table[p] = form_i
        return {"type": "regular", "result": table}
    else:
        try:
            idx = PERSON_ORDER.index(person)
        except ValueError:
            return {"type": "error", "result": "", "message": f"Unknown person '{person}'"}
        single = form(idx)
        if reflexive:
            single = f"{pron_for(person)} {single}"
        return {"type": "regular", "result": single}

# Routes
@app.route('/')
def index():
    samples = VERBS.get("examples", [])[:40]
    return render_template('index.html', examples=samples)

@app.route('/conjugate', methods=['POST'])
def conjugate():
    data = request.get_json() or {}
    verb = data.get('verb', '')
    tense = data.get('tense', 'present')
    person = data.get('person', 'all')
    result = conjugate_spanish(verb, tense, person)
    return jsonify(result)

@app.route('/exercise/generate', methods=['POST'])
def exercise_generate():
    data = request.get_json() or {}
    tense = data.get('tense', 'present')
    import random
    verb = random.choice(VERBS.get("examples", []))
    person = random.choice(PERSON_ORDER)
    expected = conjugate_spanish(verb, tense, person)
    if expected.get('type') in ('regular', 'irregular'):
        expected_form = expected['result'] if isinstance(expected['result'], str) else expected['result'].get(person)
    else:
        expected_form = ''
    payload = {"verb": verb, "tense": tense, "person": person, "expected": expected_form}
    return jsonify(payload)

@app.route('/exercise/submit', methods=['POST'])
def exercise_submit():
    data = request.get_json() or {}
    verb = data.get('verb', '')
    tense = data.get('tense', '')
    person = data.get('person', '')
    submitted = (data.get('answer') or "").strip()
    expected_resp = conjugate_spanish(verb, tense, person)
    expected = expected_resp['result'] if isinstance(expected_resp['result'], str) else (expected_resp['result'].get(person) if expected_resp['result'] else '')
    correct = (submitted.lower() == (expected or "").lower())
    db = get_db()
    db.execute('INSERT INTO attempts (verb, tense, person, expected, submitted, correct) VALUES (?,?,?,?,?,?)',
               (verb, tense, person, expected or '', submitted or '', 1 if correct else 0))
    db.commit()
    return jsonify({"correct": bool(correct), "expected": expected})

@app.route('/teacher')
def teacher():
    token = request.args.get('token') or request.headers.get('X-ADMIN-TOKEN') or ''
    if token != ADMIN_TOKEN:
        abort(401)
    db = get_db()
    cur = db.execute('SELECT * FROM attempts ORDER BY created_at DESC LIMIT 200')
    rows = cur.fetchall()
    cur2 = db.execute('SELECT tense, COUNT(*) as total, SUM(correct) as correct FROM attempts GROUP BY tense')
    stats = cur2.fetchall()
    return render_template('teacher.html', attempts=rows, stats=stats)

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=int(os.environ.get('PORT', 5000)))