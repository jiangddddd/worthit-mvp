import base64
import hashlib
import hmac
import secrets
import time

ALPHABET = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"


def public_id(prefix_time: bool = True) -> str:
    """26-character, ULID-compatible identifier; not an authentication credential."""
    timestamp = int(time.time() * 1000) if prefix_time else secrets.randbits(48)
    randomness = secrets.randbits(80)
    value = (timestamp << 80) | randomness
    chars = []
    for _ in range(26):
        chars.append(ALPHABET[value & 31])
        value >>= 5
    return "".join(reversed(chars))


def new_token() -> str:
    return secrets.token_urlsafe(48)


def hash_token(token: str) -> bytes:
    return hashlib.sha256(token.encode("utf-8")).digest()


def hash_phone(phone: str, secret: str) -> bytes:
    """Stable, keyed lookup hash; do not store the plaintext phone number."""
    return hmac.new(secret.encode("utf-8"), phone.encode("ascii"), hashlib.sha256).digest()


def hash_bytes(value: bytes) -> bytes:
    return hashlib.sha256(value).digest()


def stable_json_hash(value: str) -> bytes:
    return hashlib.sha256(value.encode("utf-8")).digest()


def data_url(mime_type: str, content: bytes) -> str:
    return f"data:{mime_type};base64,{base64.b64encode(content).decode('ascii')}"
