"""Real Google OAuth 2.0 Sign-In for Idea Bridge (zero fake auth, zero hardcoded keys).

Configure via environment variables or .streamlit/secrets.toml:
  GOOGLE_CLIENT_ID     = "your-client-id.apps.googleusercontent.com"
  GOOGLE_CLIENT_SECRET = "your-client-secret"
  GOOGLE_REDIRECT_URI  = "http://localhost:8501"   (or your deployed HTTPS URL)
"""
import hashlib
import hmac
import os
import secrets
import time
from urllib.parse import urlencode

import requests

GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_USERINFO_URL = "https://openidconnect.googleapis.com/v1/userinfo"
TIMEOUT = 15
STATE_TTL_SECONDS = 600


def make_oauth_state(cfg: dict, now: int = None) -> str:
    """Create an HMAC-SHA256 signed, expiring OAuth state token that survives full-page Streamlit redirects."""
    secret = (cfg.get("client_secret") or "").encode("utf-8")
    if not secret:
        raise ValueError("Google OAuth client_secret is required to sign OAuth state.")
    ts = str(int(time.time() if now is None else now))
    nonce = secrets.token_urlsafe(12)
    payload = f"{ts}.{nonce}"
    sig = hmac.new(secret, payload.encode("utf-8"), hashlib.sha256).hexdigest()[:24]
    return f"{payload}.{sig}"


def verify_oauth_state(cfg: dict, state: str, max_age_seconds: int = STATE_TTL_SECONDS, now: int = None) -> bool:
    """Verify HMAC signature and expiry on the returned OAuth state parameter."""
    secret = (cfg.get("client_secret") or "").encode("utf-8")
    if not secret or not state:
        return False
    parts = str(state).strip().split(".")
    if len(parts) != 3:
        return False
    ts_str, nonce, sig = parts
    if not ts_str.isdigit() or not nonce or not sig:
        return False
    now_ts = int(time.time() if now is None else now)
    age = now_ts - int(ts_str)
    if age < -30 or age > max_age_seconds:
        return False
    expected = hmac.new(secret, f"{ts_str}.{nonce}".encode("utf-8"), hashlib.sha256).hexdigest()[:24]
    return hmac.compare_digest(sig, expected)


def get_google_oauth_config(secrets_getter=None) -> dict:
    """Read Google OAuth credentials from Streamlit secrets (if provided) or env vars."""
    def _read(name: str, default: str = "") -> str:
        val = ""
        if secrets_getter is not None:
            try:
                val = str(secrets_getter(name) or "").strip()
            except Exception:
                val = ""
        if not val:
            val = os.environ.get(name, default).strip()
        return val

    return dict(
        client_id=_read("GOOGLE_CLIENT_ID"),
        client_secret=_read("GOOGLE_CLIENT_SECRET"),
        redirect_uri=_read("GOOGLE_REDIRECT_URI", "http://localhost:8501"),
    )


def google_oauth_configured(cfg: dict) -> bool:
    return bool(cfg.get("client_id") and cfg.get("client_secret"))


def build_google_auth_url(cfg: dict, state: str) -> str:
    """Build the official Google OAuth 2.0 consent URL."""
    if not google_oauth_configured(cfg):
        raise ValueError("Google OAuth is not configured (missing GOOGLE_CLIENT_ID / GOOGLE_CLIENT_SECRET).")
    params = dict(
        client_id=cfg["client_id"],
        redirect_uri=cfg["redirect_uri"],
        response_type="code",
        scope="openid email profile",
        access_type="online",
        prompt="select_account",
        state=state,
    )
    return f"{GOOGLE_AUTH_URL}?{urlencode(params)}"


def exchange_google_code(cfg: dict, code: str, session=None) -> dict:
    """Exchange Google authorization code for verified email + profile info."""
    if not google_oauth_configured(cfg):
        raise ValueError("Google OAuth is not configured.")
    sess = session or requests.Session()
    tok = sess.post(
        GOOGLE_TOKEN_URL,
        data=dict(
            code=code,
            client_id=cfg["client_id"],
            client_secret=cfg["client_secret"],
            redirect_uri=cfg["redirect_uri"],
            grant_type="authorization_code",
        ),
        timeout=TIMEOUT,
    )
    tok.raise_for_status()
    access_token = (tok.json() or {}).get("access_token", "")
    if not access_token:
        raise ValueError("Google did not return an access token.")

    info_resp = sess.get(
        GOOGLE_USERINFO_URL,
        headers={"Authorization": f"Bearer {access_token}"},
        timeout=TIMEOUT,
    )
    info_resp.raise_for_status()
    info = info_resp.json() or {}
    email = (info.get("email") or "").strip().lower()
    if not email or not info.get("email_verified", True):
        raise ValueError("Google account did not provide a verified email address.")
    return dict(
        email=email,
        display_name=(info.get("name") or email.split("@")[0]).strip(),
        google_sub=str(info.get("sub") or "").strip(),
        picture=(info.get("picture") or "").strip(),
    )
