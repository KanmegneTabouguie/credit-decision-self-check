"""Log in to the INPI RNE API and save a fresh token into the project .env (FINANCIALS_*).

The RNE API has no static key: you POST your account credentials to its SSO endpoint and get a
short-lived JWT. Run this whenever the token has expired.

Run it yourself (the password is read with getpass - hidden, never stored, never printed):
    uv run python scripts/inpi_login.py
    # or non-interactive: INPI_USER=you@mail INPI_PASS=... uv run python scripts/inpi_login.py

It only prints the token length, never the token. Nothing secret reaches stdout or the shell history.
"""

from __future__ import annotations

import getpass
import json
import os
import ssl
import urllib.request
from pathlib import Path

SSO_URL = "https://registre-national-entreprises.inpi.fr/api/sso/login"
ACCOUNTS_URL = "https://registre-national-entreprises.inpi.fr/api/companies/{siren}"
ENV_PATH = Path(__file__).resolve().parents[1] / ".env"
CRED_PATH = Path(__file__).resolve().parent / "credential.md"


def _value(line: str) -> str:
    idx = min((line.find(c) for c in ":=" if c in line), default=-1)
    return line[idx + 1 :].strip().strip("\"'") if idx >= 0 else ""


def load_credentials() -> tuple[str, str]:
    """Credentials come from (in order): env vars, scripts/credential.md, interactive prompt.

    credential.md is gitignored; it accepts `INPI email: ...` / `INPI password: ...` (or KEY=value)."""
    user, password = os.getenv("INPI_USER", ""), os.getenv("INPI_PASS", "")
    if (not user or not password) and CRED_PATH.exists():
        for line in CRED_PATH.read_text(encoding="utf-8").splitlines():
            low = line.lower()
            if "pass" in low:
                password = password or _value(line)
            elif "email" in low or "user" in low:
                user = user or _value(line)
    user = user or input("INPI email: ").strip()
    password = password or getpass.getpass("INPI password: ")
    return user, password


def _ssl_context() -> ssl.SSLContext:
    try:
        import certifi

        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        return ssl.create_default_context()


_UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/125.0 Safari/537.36"
)


def login(username: str, password: str) -> str:
    body = json.dumps({"username": username, "password": password}).encode("utf-8")
    request = urllib.request.Request(
        SSO_URL,
        data=body,
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": _UA,
            "Origin": "https://registre-national-entreprises.inpi.fr",
            "Referer": "https://registre-national-entreprises.inpi.fr/",
        },
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=20, context=_ssl_context()) as response:  # noqa: S310
        payload = json.loads(response.read().decode("utf-8"))
    token = payload.get("token", "")
    if not isinstance(token, str) or not token:
        raise RuntimeError(f"no token in response (keys: {list(payload)})")
    return token


def write_env(token: str) -> None:
    lines = []
    if ENV_PATH.exists():
        lines = [
            ln
            for ln in ENV_PATH.read_text(encoding="utf-8").splitlines()
            if not ln.startswith(("FINANCIALS_URL=", "FINANCIALS_TOKEN="))
        ]
    lines.append(f'FINANCIALS_URL="{ACCOUNTS_URL}"')
    lines.append(f'FINANCIALS_TOKEN="{token}"')
    ENV_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    username, password = load_credentials()
    try:
        token = login(username, password)
    except Exception as exc:
        print(f"login failed: {exc}")
        raise SystemExit(1) from exc
    write_env(token)
    print(f"OK - token saved to {ENV_PATH.name} ({len(token)} chars)")


if __name__ == "__main__":
    main()
