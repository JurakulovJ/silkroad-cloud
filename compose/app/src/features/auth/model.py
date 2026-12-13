from urllib.parse import quote

from entities import audit, session, user
from shared.config import COOKIE_SECURE, LOCK_AFTER, LOCK_MINUTES, SESSION_SECONDS, USERNAME_RE
from shared.security import DUMMY_HASH, check_password, hash_password, password_problem


def _cookie(token, max_age):
    return (f"sid={token}; Path=/; Max-Age={max_age}; HttpOnly; SameSite=Strict"
            + ("; Secure" if COOKIE_SECURE else ""))


def _start_session(conn, user_id):
    return _cookie(session.create(conn, user_id), SESSION_SECONDS)


def current_user(req, conn):
    token = req.cookie("sid")
    return session.find_user(conn, token) if token else None


def login(req, conn):
    f = req.form() or {}
    name, pw, ip = f.get("username", "").strip().lower(), f.get("password", ""), req.client_ip()
    row = user.find_for_login(conn, name)
    if not row:
        check_password(pw, DUMMY_HASH)
        audit.record(conn, name[:40], ip, "login_fail", "unknown user")
        return req.redirect("/login?err=Wrong+username+or+password.")
    uid, stored, disabled, locked, minutes = row
    if locked:
        audit.record(conn, name, ip, "login_blocked", "account locked")
        return req.redirect(f"/login?err=Account+locked+after+{LOCK_AFTER}+failed+logins.+Try+again+in+{int(minutes)}+min.")
    if not check_password(pw, stored):
        fails = user.record_failed_login(conn, uid)
        if fails >= LOCK_AFTER:
            user.lock(conn, uid)
            audit.record(conn, name, ip, "lockout", f"{LOCK_AFTER} failed logins, locked {LOCK_MINUTES} min")
        else:
            audit.record(conn, name, ip, "login_fail", f"failed attempt {fails}")
        return req.redirect("/login?err=Wrong+username+or+password.")
    if disabled:
        audit.record(conn, name, ip, "login_blocked", "account disabled")
        return req.redirect("/login?err=This+account+is+disabled.+Contact+an+administrator.")
    user.clear_lock(conn, uid)
    audit.record(conn, name, ip, "login_ok")
    cookie = _start_session(conn, uid)
    conn.commit()                                # the browser's next request must find the session
    req.redirect("/", [("Set-Cookie", cookie)])


def signup(req, conn):
    f = req.form() or {}
    name, pw, pw2 = f.get("username", "").strip().lower(), f.get("password", ""), f.get("password2", "")
    want = f.get("role", "student")
    if not USERNAME_RE.match(name):
        return req.redirect("/signup?err=Username:+3-32+characters,+lowercase+letters,+digits,+dot,+dash,+underscore.")
    if pw != pw2:
        return req.redirect("/signup?err=The+two+passwords+do+not+match.")
    problem = password_problem(pw, name)
    if problem:
        return req.redirect("/signup?err=" + quote(problem))
    if want not in ("student", "staff"):
        want = "student"
    uid = user.register(conn, name, hash_password(pw), "staff" if want == "staff" else None)
    if uid is None:
        return req.redirect("/signup?err=That+username+is+taken.")
    audit.record(conn, name, req.client_ip(), "signup", "requested staff" if want == "staff" else "student")
    note = ("Account+created.+You+are+a+student+until+an+administrator+approves+your+staff+request."
            if want == "staff" else "Account+created.+Welcome!")
    cookie = _start_session(conn, uid)
    conn.commit()
    req.redirect(f"/?ok={note}", [("Set-Cookie", cookie)])


def logout(req, conn, current):
    session.end(conn, current["token_hash"])
    audit.record(conn, current["username"], req.client_ip(), "logout")
    req.redirect("/login?ok=Logged+out.", [("Set-Cookie", _cookie("", 0))])
