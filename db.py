"""Accounts + private per-user storage (SQLite). Student-project grade: hashed passwords, per-user data isolation, delete/export.
Every data function REQUIRES the user id and filters by it, so one account can never read or change another's records."""
import os, re, json, hmac, hashlib, secrets, time, sqlite3, datetime as dt
import pyotp
from contextlib import contextmanager

DB = os.environ.get("MEDISCREEN_DB", "data/mediscreen.db")
ITER = 240_000; MAX_FAILS = 5; LOCK_SECONDS = 60
EMAIL = re.compile(r"^[A-Za-z0-9._%+\-]{1,64}@[A-Za-z0-9](?:[A-Za-z0-9\-]{0,61}[A-Za-z0-9])?(?:\.[A-Za-z0-9](?:[A-Za-z0-9\-]{0,61}[A-Za-z0-9])?)*\.[A-Za-z]{2,24}$")
COMMON = set("password password1 password123 passw0rd qwerty qwerty123 qwertyuiop 123456 1234567 12345678 123456789 1234567890 111111 000000 abc123 letmein welcome welcome1 admin admin123 iloveyou monkey dragon football baseball master login princess sunshine shadow superman trustno1 whatever india123 india@123 bangalore123 mediscreen health123 changeme zaq12wsx 1q2w3e4r 1qaz2wsx qazwsx".split())

def canon_email(email):
    """One real mailbox = one account: trim, lower-case, and fold Gmail dots / +tags / googlemail."""
    e = (email or "").strip().lower()
    if "@" not in e: return e
    local, dom = e.rsplit("@", 1)
    if dom in ("gmail.com", "googlemail.com"): local = local.split("+")[0].replace(".", ""); dom = "gmail.com"
    return f"{local}@{dom}"

def password_problems(pw, email="", name=""):
    """Every unmet rule, so the person can fix them in one go."""
    pw = pw or ""; bad = []; low = pw.lower()
    if len(pw) < 10: bad.append("at least 10 characters")
    if not re.search(r"[a-z]", pw): bad.append("a lowercase letter")
    if not re.search(r"[A-Z]", pw): bad.append("an uppercase letter")
    if not re.search(r"\d", pw): bad.append("a number")
    if not re.search(r"[^A-Za-z0-9]", pw): bad.append("a symbol such as ! @ # ?")
    if low in COMMON or re.fullmatch(r"(.)\1+", pw) or low in ("abcdefghij", "0123456789"): bad.append("not a common or repeated password")
    local = (email or "").split("@")[0].lower()
    if len(local) >= 4 and local in low: bad.append("not contain your email name")
    if len((name or "").strip()) >= 4 and (name or "").strip().lower().replace(" ", "") in low.replace(" ", ""): bad.append("not contain your name")
    return bad

@contextmanager
def conn():
    os.makedirs(os.path.dirname(DB) or ".", exist_ok=True); con = sqlite3.connect(DB); con.row_factory = sqlite3.Row
    try: yield con; con.commit()
    finally: con.close()

NEW_COLS = [("email_key", "TEXT"), ("role", "TEXT DEFAULT 'patient'"), ("doctor_reg", "TEXT"), ("doctor_ok", "INTEGER DEFAULT 0"), ("totp_secret", "TEXT"), ("totp_on", "INTEGER DEFAULT 0"), ("backup", "TEXT DEFAULT '[]'"), ("tfails", "INTEGER DEFAULT 0"), ("tlocked", "REAL DEFAULT 0"), ("tlast", "INTEGER DEFAULT 0")]
def _migrate(c):
    have = {r["name"] for r in c.execute("PRAGMA table_info(users)").fetchall()}
    for name, typ in NEW_COLS:
        if name not in have: c.execute(f"ALTER TABLE users ADD COLUMN {name} {typ}")

def init():
    with conn() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, provider TEXT NOT NULL, email TEXT NOT NULL, name TEXT, pw_hash TEXT, salt TEXT,
            created TEXT, fails INTEGER DEFAULT 0, locked_until REAL DEFAULT 0, profile TEXT DEFAULT '{}', UNIQUE(provider, email));
        CREATE TABLE IF NOT EXISTS records(id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, kind TEXT NOT NULL, title TEXT, summary TEXT, data TEXT, blob BLOB, created TEXT);
        CREATE INDEX IF NOT EXISTS ix_records_user ON records(user_id, created);
        CREATE TABLE IF NOT EXISTS vitals(id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, kind TEXT NOT NULL, v1 REAL, v2 REAL, context TEXT, taken TEXT, note TEXT);
        CREATE INDEX IF NOT EXISTS ix_vitals_user ON vitals(user_id, kind, taken);
        CREATE TABLE IF NOT EXISTS shares(id INTEGER PRIMARY KEY, patient_id INTEGER NOT NULL, record_id INTEGER, kind TEXT, title TEXT, summary TEXT, data TEXT, patient_note TEXT,
            patient_profile TEXT, created TEXT, status TEXT DEFAULT 'New', doctor_id INTEGER, doctor_note TEXT, sealed INTEGER DEFAULT 0, updated TEXT);
        CREATE INDEX IF NOT EXISTS ix_shares_status ON shares(status, created);
        CREATE INDEX IF NOT EXISTS ix_shares_patient ON shares(patient_id);""")
        _migrate(c)
        for r in c.execute("SELECT id,email FROM users WHERE email_key IS NULL OR email_key=''").fetchall(): c.execute("UPDATE users SET email_key=? WHERE id=?", (canon_email(r["email"]), r["id"]))
        try: c.execute("CREATE UNIQUE INDEX IF NOT EXISTS ux_users_email_key ON users(email_key)")
        except sqlite3.IntegrityError: pass          # older databases that already hold duplicates keep working; create_user still checks in code

def _now(): return dt.datetime.now().strftime("%Y-%m-%d %H:%M")
def _hash(pw, salt): return hashlib.pbkdf2_hmac("sha256", pw.encode("utf8"), bytes.fromhex(salt), ITER).hex()
def _user(row): return None if row is None else dict(id=row["id"], name=row["name"] or row["email"].split("@")[0], email=row["email"], provider=row["provider"], profile=json.loads(row["profile"] or "{}"), twofa=bool(row["totp_on"]), role=(row["role"] or "patient"), doctor_ok=bool(row["doctor_ok"]), reg=row["doctor_reg"] or "")

# ---------------- accounts ----------------
def create_user(email, name, password, role="patient", reg=""):
    email = (email or "").strip().lower(); name = re.sub(r"\s+", " ", (name or "").strip()); key = canon_email(email)
    if not EMAIL.match(email): return None, "Please enter a valid email address, like name@example.com."
    if not re.fullmatch(r"[A-Za-z\u00C0-\u024F\u0900-\u0DFF][A-Za-z\u00C0-\u024F\u0900-\u0DFF .'\-]{1,59}", name): return None, "Please enter your real name (letters only, 2 to 60 characters)."
    bad = password_problems(password, email, name)
    if bad: return None, "Your password needs: " + ", ".join(bad) + "."
    role = "doctor" if role == "doctor" else "patient"; reg = re.sub(r"\s+", "", reg or "").upper()
    if role == "doctor" and not re.fullmatch(r"[A-Z0-9/\-]{4,24}", reg): return None, "Doctors need a medical council registration number (4 to 24 letters, digits, / or -)."
    ok = 1 if (role == "doctor" and os.environ.get("MEDISCREEN_AUTO_APPROVE_DOCTORS", "1") == "1") else 0     # demo default: auto-approve. Production: set to 0 and approve after checking the council register.
    salt = secrets.token_hex(16)
    with conn() as c:
        ex = c.execute("SELECT provider FROM users WHERE email_key=? OR email=?", (key, email)).fetchone()
        if ex:
            return None, ("This email already has a MediScreen account created with Google. Choose Continue with Google." if ex["provider"] == "google" else "An account with this email already exists. Please sign in, or use a different email.")
        try:
            cur = c.execute("INSERT INTO users(provider,email,email_key,name,pw_hash,salt,created,role,doctor_reg,doctor_ok) VALUES('local',?,?,?,?,?,?,?,?,?)", (email, key, name, _hash(password, salt), salt, _now(), role, reg or None, ok))
        except sqlite3.IntegrityError:
            return None, "An account with this email already exists. Please sign in, or use a different email."
        row = c.execute("SELECT * FROM users WHERE id=?", (cur.lastrowid,)).fetchone()
    return _user(row), ""

def verify_login(email, password):
    email = (email or "").strip().lower(); bad = "Email or password is incorrect."
    with conn() as c:
        row = c.execute("SELECT * FROM users WHERE provider='local' AND (email_key=? OR email=?)", (canon_email(email), email)).fetchone()
        if row is None: _hash("x", secrets.token_hex(16)); return None, bad              # same timing whether or not the email exists
        if row["locked_until"] and row["locked_until"] > time.time(): return None, "Too many attempts. Please wait a minute and try again."
        if hmac.compare_digest(_hash(password or "", row["salt"]), row["pw_hash"]):
            c.execute("UPDATE users SET fails=0, locked_until=0 WHERE id=?", (row["id"],)); return _user(row), ""
        fails = (row["fails"] or 0) + 1
        if fails >= MAX_FAILS: c.execute("UPDATE users SET fails=0, locked_until=? WHERE id=?", (time.time() + LOCK_SECONDS, row["id"]))
        else: c.execute("UPDATE users SET fails=? WHERE id=?", (fails, row["id"]))
    return None, bad

def google_user(email, name):
    """Sign-in through Google (identity verified by Google). One mailbox = one account: if an email-and-password account already uses this mailbox, Google signs in to that same account."""
    email = (email or "").strip().lower(); key = canon_email(email)
    if not EMAIL.match(email): return None
    with conn() as c:
        row = c.execute("SELECT * FROM users WHERE email_key=? OR (provider='google' AND email=?) ORDER BY id LIMIT 1", (key, email)).fetchone()
        if row is None:
            cur = c.execute("INSERT INTO users(provider,email,email_key,name,created) VALUES('google',?,?,?,?)", (email, key, name or "", _now()))
            row = c.execute("SELECT * FROM users WHERE id=?", (cur.lastrowid,)).fetchone()
    return _user(row)

def get_user(uid):
    with conn() as c: return _user(c.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone())

def update_profile(uid, name, profile):
    with conn() as c: c.execute("UPDATE users SET name=?, profile=? WHERE id=?", (name.strip() or None, json.dumps(profile), uid))

# ---------------- private records ----------------
def add_record(uid, kind, title, summary, data, blob=None):
    with conn() as c:
        cur = c.execute("INSERT INTO records(user_id,kind,title,summary,data,blob,created) VALUES(?,?,?,?,?,?,?)", (uid, kind, title, summary, json.dumps(data), blob, _now()))
        return cur.lastrowid

def list_records(uid, kinds=None, limit=50, search=""):
    q, args = "SELECT id,kind,title,summary,created FROM records WHERE user_id=?", [uid]
    if kinds: q += " AND kind IN (%s)" % ",".join("?" * len(kinds)); args += list(kinds)
    if search.strip(): q += " AND (title LIKE ? OR summary LIKE ?)"; args += ["%" + search.strip() + "%"] * 2
    q += " ORDER BY id DESC LIMIT ?"; args.append(limit)
    with conn() as c: return [dict(r) for r in c.execute(q, args).fetchall()]

def get_record(uid, rid):
    with conn() as c:
        r = c.execute("SELECT * FROM records WHERE id=? AND user_id=?", (rid, uid)).fetchone()
    if r is None: return None
    d = dict(r); d["data"] = json.loads(d["data"] or "{}"); return d

def delete_record(uid, rid):
    with conn() as c: return c.execute("DELETE FROM records WHERE id=? AND user_id=?", (rid, uid)).rowcount

def delete_history(uid):
    with conn() as c: c.execute("DELETE FROM records WHERE user_id=?", (uid,)); c.execute("DELETE FROM vitals WHERE user_id=?", (uid,))

# ---------------- vitals ----------------
def add_vital(uid, kind, v1, v2=None, context="", taken=None, note=""):
    with conn() as c: c.execute("INSERT INTO vitals(user_id,kind,v1,v2,context,taken,note) VALUES(?,?,?,?,?,?,?)", (uid, kind, v1, v2, context, taken or _now(), note))

def list_vitals(uid, kind=None, limit=200):
    q, args = "SELECT id,kind,v1,v2,context,taken,note FROM vitals WHERE user_id=?", [uid]
    if kind: q += " AND kind=?"; args.append(kind)
    q += " ORDER BY taken DESC, id DESC LIMIT ?"; args.append(limit)
    with conn() as c: return [dict(r) for r in c.execute(q, args).fetchall()]

def delete_vital(uid, vid):
    with conn() as c: return c.execute("DELETE FROM vitals WHERE id=? AND user_id=?", (vid, uid)).rowcount

# ---------------- privacy: export + delete ----------------
def export_all(uid):
    u = get_user(uid)
    with conn() as c:
        recs = [dict(r) for r in c.execute("SELECT id,kind,title,summary,data,created FROM records WHERE user_id=? ORDER BY id", (uid,)).fetchall()]
    for r in recs: r["data"] = json.loads(r["data"] or "{}")
    return {"account": {"name": u["name"], "email": u["email"], "profile": u["profile"]}, "records": recs, "readings": list_vitals(uid, limit=100000), "shared_with_doctors": my_shares(uid), "exported": _now()}

def delete_account(uid):
    delete_history(uid)
    with conn() as c: c.execute("DELETE FROM shares WHERE patient_id=?", (uid,)); c.execute("DELETE FROM users WHERE id=?", (uid,))


# ---------------- two-step verification (authenticator app, TOTP) ----------------
def _hcode(code): return hashlib.sha256(code.strip().lower().replace("-", "").encode()).hexdigest()

def twofa_begin(uid):
    """Create a fresh secret (not active until confirmed). Returns (secret, otpauth uri)."""
    secret = pyotp.random_base32(); u = get_user(uid)
    with conn() as c: c.execute("UPDATE users SET totp_secret=?, totp_on=0 WHERE id=?", (secret, uid))
    return secret, pyotp.TOTP(secret).provisioning_uri(name=u["email"], issuer_name="MediScreen")

def _check_totp(secret, code, last):
    """Accept the current, previous or next 30-second code, but never one that was already used. Returns the matched step or None."""
    code = re.sub(r"\D", "", code or ""); now = int(time.time() // 30); t = pyotp.TOTP(secret)
    for off in (0, -1, 1):
        step = now + off
        if step > last and hmac.compare_digest(t.at(step * 30), code): return step
    return None

def twofa_confirm(uid, code):
    """Activate 2FA after the user proves the app works. Returns (backup_codes or None, message)."""
    with conn() as c:
        row = c.execute("SELECT totp_secret FROM users WHERE id=?", (uid,)).fetchone()
        if not row or not row["totp_secret"]: return None, "Start the setup again."
        step = _check_totp(row["totp_secret"], code, 0)
        if step is None: return None, "That code is not right. Check the time on your phone and try the newest code."
        codes = [secrets.token_hex(4) for _ in range(8)]
        c.execute("UPDATE users SET totp_on=1, backup=?, tlast=?, tfails=0, tlocked=0 WHERE id=?", (json.dumps([_hcode(x) for x in codes]), step, uid))
    return [x[:4] + "-" + x[4:] for x in codes], ""

def twofa_verify(uid, code):
    """Second step of sign-in: authenticator code or a one-time backup code. Locks for a minute after 5 wrong tries. -> (ok, message)"""
    with conn() as c:
        row = c.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
        if not row or not row["totp_on"]: return True, ""
        if row["tlocked"] and row["tlocked"] > time.time(): return False, "Too many wrong codes. Please wait a minute and try again."
        step = _check_totp(row["totp_secret"], code, row["tlast"] or 0)
        if step is not None: c.execute("UPDATE users SET tfails=0, tlocked=0, tlast=? WHERE id=?", (step, uid)); return True, ""
        hashes = json.loads(row["backup"] or "[]"); h = _hcode(code or "")
        if h in hashes: hashes.remove(h); c.execute("UPDATE users SET backup=?, tfails=0, tlocked=0 WHERE id=?", (json.dumps(hashes), uid)); return True, ""
        fails = (row["tfails"] or 0) + 1
        if fails >= MAX_FAILS: c.execute("UPDATE users SET tfails=0, tlocked=? WHERE id=?", (time.time() + LOCK_SECONDS, uid))
        else: c.execute("UPDATE users SET tfails=? WHERE id=?", (fails, uid))
    return False, "That code is not right. Try the newest code from your authenticator app, or a backup code."

def twofa_disable(uid, code):
    ok, msg = twofa_verify(uid, code)
    if not ok: return False, msg
    with conn() as c: c.execute("UPDATE users SET totp_on=0, totp_secret=NULL, backup='[]' WHERE id=?", (uid,))
    return True, ""

def backup_left(uid):
    with conn() as c: row = c.execute("SELECT backup FROM users WHERE id=?", (uid,)).fetchone()
    return len(json.loads(row["backup"] or "[]")) if row else 0


# ---------------- sharing with a doctor (patient consent, doctor review) ----------------
STATUSES = ["New", "Under review", "Routine follow-up", "Needs visit soon", "Urgent", "Closed"]

def share_record(uid, rid, note="", context=None):
    """Patient chooses to share one saved entry. A snapshot is copied so the doctor sees exactly what was shared."""
    r = get_record(uid, rid); u = get_user(uid)
    if not r or not u: return None
    with conn() as c:
        if c.execute("SELECT 1 FROM shares WHERE patient_id=? AND record_id=? AND status!='Closed' AND sealed=0", (uid, rid)).fetchone(): return -1
        prof = {k: v for k, v in (u["profile"] or {}).items() if k in ("age", "sex", "conditions")}
        if context: prof["ctx"] = context            # labs, medicines and recent readings the patient agreed to share, so the doctor sees the same cross-check
        cur = c.execute("INSERT INTO shares(patient_id,record_id,kind,title,summary,data,patient_note,patient_profile,created,updated) VALUES(?,?,?,?,?,?,?,?,?,?)",
                        (uid, rid, r["kind"], r["title"], r["summary"], json.dumps(r["data"]), (note or "").strip()[:600], json.dumps(prof), _now(), _now()))
        return cur.lastrowid

def my_shares(uid):
    with conn() as c:
        rows = [dict(r) for r in c.execute("SELECT s.id,s.record_id,s.title,s.kind,s.created,s.status,s.doctor_note,s.sealed,s.updated,u.name AS doctor FROM shares s LEFT JOIN users u ON u.id=s.doctor_id WHERE s.patient_id=? ORDER BY s.id DESC", (uid,)).fetchall()]
    return rows

def revoke_share(uid, sid):
    with conn() as c: return c.execute("DELETE FROM shares WHERE id=? AND patient_id=? AND sealed=0", (sid, uid)).rowcount

def doctor_queue(status=None, mine_only=False, doctor_id=None, limit=100):
    q = "SELECT s.id,s.title,s.kind,s.created,s.status,s.sealed,s.patient_profile,s.data,s.summary,u.name AS patient FROM shares s JOIN users u ON u.id=s.patient_id WHERE 1=1"; a = []
    if status: q += " AND s.status=?"; a.append(status)
    if mine_only: q += " AND s.doctor_id=?"; a.append(doctor_id)
    q += " ORDER BY CASE s.status WHEN 'Urgent' THEN 0 WHEN 'New' THEN 1 WHEN 'Needs visit soon' THEN 2 ELSE 3 END, s.id DESC LIMIT ?"; a.append(limit)
    with conn() as c: rows = [dict(r) for r in c.execute(q, a).fetchall()]
    for r in rows: r["patient_profile"] = json.loads(r["patient_profile"] or "{}"); r["data"] = json.loads(r["data"] or "{}")
    return rows

def get_share(sid):
    with conn() as c:
        r = c.execute("SELECT s.*,u.name AS patient FROM shares s JOIN users u ON u.id=s.patient_id WHERE s.id=?", (sid,)).fetchone()
    if not r: return None
    d = dict(r); d["data"] = json.loads(d["data"] or "{}"); d["patient_profile"] = json.loads(d["patient_profile"] or "{}"); return d

def review_share(sid, doctor_id, status, note, seal=False):
    """Only an approved doctor may call this (the app checks). A sealed review can no longer be changed."""
    if status not in STATUSES: return False, "Unknown status."
    with conn() as c:
        s = c.execute("SELECT sealed FROM shares WHERE id=?", (sid,)).fetchone()
        if not s: return False, "Case not found."
        if s["sealed"]: return False, "This case is sealed and cannot be changed."
        c.execute("UPDATE shares SET status=?, doctor_note=?, doctor_id=?, sealed=?, updated=? WHERE id=?", (status, (note or "").strip()[:2000], doctor_id, 1 if seal else 0, _now(), sid))
    return True, ""
