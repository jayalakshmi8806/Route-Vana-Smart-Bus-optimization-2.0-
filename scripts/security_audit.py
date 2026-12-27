"""Static security & configuration hygiene verifier for RouteVana 2.0.

Checks:
1. No hardcoded Google/Stripe/private key secrets in source code.
2. Firestore rules enforce default deny-all fallback and zero open wildcard permissions.
3. Production safety assertion rejects SQLite and default dev secrets.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

SCAN_DIRS = [
    ROOT / "backend" / "app",
    ROOT / "ai_engine",
    ROOT / "mobile" / "passenger_app" / "lib",
    ROOT / "operator_dashboard" / "src",
    ROOT / "city_dashboard" / "src",
    ROOT / "scripts",
]

FORBIDDEN_PATTERNS = [
    ("Google API Key", re.compile(r"AIza[0-9A-Za-z\-_]{20,}")),
    ("Stripe Live Secret", re.compile(r"sk_live_[0-9A-Za-z]{16,}")),
    ("Private Key Header", re.compile(r"-----BEGIN (?:RSA |EC )?PRIVATE KEY-----")),
]


def run_security_audit() -> list[str]:
    errors: list[str] = []

    for base_dir in SCAN_DIRS:
        if not base_dir.exists():
            continue
        for file_path in base_dir.rglob("*"):
            if not file_path.is_file() or file_path.suffix in {".pyc", ".pt", ".png", ".ico"}:
                continue
            text = file_path.read_text(encoding="utf-8", errors="ignore")
            for label, pattern in FORBIDDEN_PATTERNS:
                if pattern.search(text):
                    errors.append(f"Detected potential {label} in {file_path.relative_to(ROOT)}")

    rules_path = ROOT / "firebase" / "firestore.rules"
    rules_text = rules_path.read_text(encoding="utf-8")
    if "allow read, write: if false;" not in rules_text:
        errors.append("firebase/firestore.rules missing explicit default deny-all fallback.")
    if re.search(r"allow\s+read,\s*write:\s*if\s+true\s*;", rules_text):
        errors.append("firebase/firestore.rules contains insecure open wildcard allow true rule.")

    sys.path.insert(0, str(ROOT / "backend"))
    from app.core.config import Settings

    try:
        Settings(APP_ENV="production", DATABASE_URL="sqlite:///./bad.db", QR_SIGNING_SECRET="strong-secret-0123456789").assert_production_safety()
        errors.append("Production config guard failed to reject SQLite.")
    except RuntimeError:
        pass

    try:
        Settings(
            APP_ENV="production",
            DATABASE_URL="postgresql+psycopg://u:p@localhost:5432/rv",
            QR_SIGNING_SECRET="dev-only-insecure-secret-change-me",
        ).assert_production_safety()
        errors.append("Production config guard failed to reject insecure QR_SIGNING_SECRET.")
    except RuntimeError:
        pass

    return errors


if __name__ == "__main__":
    findings = run_security_audit()
    if findings:
        for item in findings:
            print(f"[FAIL] {item}")
        sys.exit(1)
    print("Security audit passed: 0 secret leaks, Firestore deny-all verified, production guards active.")
