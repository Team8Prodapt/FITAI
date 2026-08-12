import os
import datetime
import re
import jwt
from typing import Any

# --- CONFIGURATION ---
# In production, ensure this is set in your .env file and never hardcoded.
JWT_SECRET = os.getenv("JWT_SECRET", "fitmind_hackathon_super_secret_key")
JWT_ALGORITHM = "HS256"
TOKEN_EXPIRATION_HOURS = 2

# --- 1. JWT AUTHENTICATION ---
def generate_jwt(username: str) -> str:
    """
    Generates a signed JWT access token for the given username.
    """
    now = datetime.datetime.now(datetime.timezone.utc)
    payload = {
        "sub": username,
        "iat": now,
        "exp": now + datetime.timedelta(hours=TOKEN_EXPIRATION_HOURS)
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)

def verify_jwt(token: str) -> str | None:
    """
    Decodes and validates a JWT token.
    Returns the username (sub) if valid, or None if expired/invalid.
    """
    if not token:
        return None
        
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        return payload.get("sub")
    except (jwt.ExpiredSignatureError, jwt.InvalidTokenError):
        return None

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
    # Redact Phone Numbers (handles 7-15 digit numbers, international codes, and varied spacing)
    phone_pattern = r'(?:(?:\+?\d{1,3}[\s.-]?)?\(?\d{3,5}\)?[\s.-]?\d{3,5}(?:[\s.-]?\d{3,5})?)'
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