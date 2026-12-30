import hashlib


def hash_invitation(code: str) -> str:
    return hashlib.sha256(code.strip().encode("utf-8")).hexdigest()
