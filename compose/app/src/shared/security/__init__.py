"""shared/security: password hashing, password policy, tokens and CSRF comparison."""
import hashlib
import hmac
import re
import secrets

from shared.config import PBKDF2_ROUNDS


def hash_password(pw):
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", pw.encode(), salt, PBKDF2_ROUNDS)
    return f"pbkdf2_sha256${PBKDF2_ROUNDS}${salt.hex()}${digest.hex()}"


def check_password(pw, stored):
    try:
        _, rounds, salt, digest = stored.split("$")
        calc = hashlib.pbkdf2_hmac("sha256", pw.encode(), bytes.fromhex(salt), int(rounds))
        return hmac.compare_digest(calc.hex(), digest)
    except ValueError:
        return False


DUMMY_HASH = hash_password(secrets.token_hex(8))    # equal timing for unknown usernames


def password_problem(pw, username):
    """Password policy (Part 5): 12-128 characters, 3 of 4 character classes, not the username."""
    if not 12 <= len(pw) <= 128:
        return "Password must be 12 to 128 characters long."
    classes = sum(bool(re.search(p, pw)) for p in (r"[a-z]", r"[A-Z]", r"[0-9]", r"[^A-Za-z0-9]"))
    if classes < 3:
        return "Password needs at least 3 of: lowercase, uppercase, digit, symbol."
    if username and username.lower() in pw.lower():
        return "Password must not contain the username."
    return None


def new_token(nbytes=32):
    return secrets.token_urlsafe(nbytes)


def token_hash(token):
    """Sessions are stored by hash, so a leaked database does not leak live session tokens."""
    return hashlib.sha256(token.encode()).hexdigest()


def csrf_ok(expected, supplied):
    return bool(supplied) and hmac.compare_digest(expected, supplied)
