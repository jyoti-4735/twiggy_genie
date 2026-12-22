import hashlib
import hmac
import secrets

_N, _R, _P = 2**14, 8, 1


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=_N, r=_R, p=_P)
    return f"{salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    salt, digest = stored.split("$")
    actual = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=_N, r=_R, p=_P)
    return hmac.compare_digest(actual.hex(), digest)


def new_token() -> str:
    return "twg_" + secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    """Only hashes are stored, so a database leak does not leak usable tokens."""
    return hashlib.sha256(token.encode()).hexdigest()
