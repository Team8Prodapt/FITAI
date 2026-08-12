"""FitMind AI - Password hashing helpers.

Stdlib-only (PBKDF2-HMAC-SHA256 via hashlib), no external dependency.
The stored password_hash format is "<salt_hex>$<hash_hex>" so schema.sql
doesn't need a separate salt column.
"""

import hashlib
import hmac
import os
import re
from typing import Any

_ITERATIONS = 260_000


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, _ITERATIONS)
    return f"{salt.hex()}${digest.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        salt_hex, digest_hex = stored_hash.split("$", 1)
    except ValueError:
        return False
    salt = bytes.fromhex(salt_hex)
    expected = bytes.fromhex(digest_hex)
    actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, _ITERATIONS)
    return hmac.compare_digest(actual, expected)

# --- 2. PII REDACTION (PRIVACY MIDDLEWARE) ---
def _redact_text(text: str) -> str:
    """
    Core regex logic to scrub specific PII patterns from a single string.
    """
    if not text or not isinstance(text, str):
        return text

    # Redact Emails
    email_pattern = r'[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+'
    text = re.sub(email_pattern, '[EMAIL REDACTED]', text)
    
    # Redact Phone Numbers (handles standard and international formats like +91)
    phone_pattern = r'(\+?\d{1,3}[\s-]?)?\(?\d{3,5}\)?[\s.-]?\d{3,5}[\s.-]?\d{4,5}'
    text = re.sub(phone_pattern, '[PHONE REDACTED]', text)
    
    # Redact standard 16-digit credit cards or Govt IDs
    id_pattern = r'\b(?:\d[ -]*?){12,16}\b'
    text = re.sub(id_pattern, '[ID/CARD REDACTED]', text)
    
    return text

def redact_pii_from_dict(data: dict | list | str | Any) -> dict | list | str | Any:
    """
    Recursively processes dictionaries, lists, or strings to strip PII.
    This ensures that nested structures (like your raw_profile) are fully sanitized
    before being passed to the Gemini AI module.
    """
    if isinstance(data, dict):
        return {key: redact_pii_from_dict(value) for key, value in data.items()}
    elif isinstance(data, list):
        return [redact_pii_from_dict(item) for item in data]
    elif isinstance(data, str):
        return _redact_text(data)
    
    # Return integers, floats, booleans, or None as-is
    return data
