#!/usr/bin/env python3
"""Deploy/configure the FamDrive Render web service using the Render API.

Secrets are NEVER read from this file or written to logs. Export RENDER_API_KEY
in your shell, and pass secret values via a local JSON file whose path is given
with --env-file (that file must stay outside version control).

Usage:
    export RENDER_API_KEY=...
    python3 scripts/render_deploy.py ensure-service
    python3 scripts/render_deploy.py set-env --env-file /path/to/local-secrets.json
    python3 scripts/render_deploy.py add-domain
    python3 scripts/render_deploy.py verify-domain
    python3 scripts/render_deploy.py status
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request

API = "https://api.render.com/v1"
SERVICE_NAME = "famdrive-api"
DOMAIN = "api.2030.co.zw"
OWNER_ID = "tea-d6lut375r7bs73c4a230"
REPO = "https://github.com/munefambz/famdrive"
BUILD_CMD = "pip install -r backend/requirements.txt"
START_CMD = "cd backend && uvicorn app.main:app --host 0.0.0.0 --port $PORT"


def api(method: str, path: str, payload: dict | None = None) -> dict | list:
    key = os.environ.get("RENDER_API_KEY")
    if not key:
        sys.exit("RENDER_API_KEY is not set in the environment.")
    body = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(
        API + path,
        data=body,
        method=method,
        headers={
            "Authorization": f"Bearer {key}",
            "Accept": "application/json",
            "Content-Type": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            raw = resp.read()
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode(errors="replace")[:500]
        # Do not echo request payloads — they may contain secrets.
        sys.exit(f"Render API {method} {path} failed: HTTP {exc.code}: {detail}")


def find_service() -> dict | None:
    items = api("GET", f"/services?limit=100&ownerId={OWNER_ID}")
    for item in items:
        svc = item.get("service", {})
        if svc.get("name") == SERVICE_NAME:
            return svc
    return None


def ensure_service() -> None:
    svc = find_service()
    if svc:
        print(f"Service exists: {svc['id']} ({svc.get('name')})")
        return
    payload = {
        "type": "web_service",
        "name": SERVICE_NAME,
        "ownerId": OWNER_ID,
        "repo": REPO,
        "branch": "main",
        "autoDeployTrigger": "commit",
        "serviceDetails": {
            "runtime": "python",
            "plan": "starter",
            "region": "oregon",
            "healthCheckPath": "/health/live",
            "envSpecificDetails": {
                "buildCommand": BUILD_CMD,
                "startCommand": START_CMD,
            },
        },
        "envVars": [
            {"key": "PYTHON_VERSION", "value": "3.12.9"},
            {"key": "APP_ENV", "value": "production"},
            {"key": "JWT_SECRET", "generateValue": True},
            {"key": "JWT_ACCESS_TOKEN_EXPIRE_MINUTES", "value": "30"},
            {"key": "JWT_REFRESH_TOKEN_EXPIRE_DAYS", "value": "30"},
            {"key": "ALLOWED_ORIGINS", "value": "https://2030.co.zw,https://www.2030.co.zw"},
            {"key": "MAX_UPLOAD_SIZE_MB", "value": "2048"},
            {"key": "STORAGE_BACKEND", "value": "sftp"},
            {"key": "EMAIL_VERIFICATION_REQUIRED", "value": "false"},
            {"key": "FIREBASE_PROJECT_ID", "value": "famdrive-2030"},
        ],
    }
    created = api("POST", "/services", payload)
    print(f"Created service: {created.get('service', {}).get('id')}")


def set_env(env_file: str) -> None:
    svc = find_service()
    if not svc:
        sys.exit("Service not found — run ensure-service first.")
    with open(env_file, encoding="utf-8") as fh:
        desired = json.load(fh)
    if not isinstance(desired, dict):
        sys.exit("Env file must be a JSON object of key -> value.")
    sid = svc["id"]
    existing = api("GET", f"/services/{sid}/env-vars")
    merged = {}
    for item in existing:
        env = item.get("envVar", {})
        if "key" in env:
            merged[env["key"]] = {k: v for k, v in env.items() if k in ("key", "value", "generateValue")}
    for key, value in desired.items():
        merged[key] = {"key": key, "value": str(value)}
    api("PUT", f"/services/{sid}/env-vars", list(merged.values()))
    print(f"Updated {len(desired)} environment variables (values hidden).")


def add_domain() -> None:
    svc = find_service()
    if not svc:
        sys.exit("Service not found — run ensure-service first.")
    try:
        api("POST", f"/services/{svc['id']}/custom-domains", {"name": DOMAIN})
        print(f"Requested custom domain {DOMAIN}")
    except SystemExit as exc:
        if "409" in str(exc) or "already" in str(exc).lower():
            print(f"Custom domain {DOMAIN} already present.")
        else:
            raise
    items = api("GET", f"/services/{svc['id']}/custom-domains")
    for item in items:
        cd = item.get("customDomain", {})
        if cd.get("domain") == DOMAIN:
            print("DNS target:", cd.get("redirectionTarget") or cd.get("target") or cd.get("cname"))
            print("DNS verified:", cd.get("dnsVerified"))
            return
    print("Custom domain was not found in the service list.")


def verify_domain() -> None:
    svc = find_service()
    if not svc:
        sys.exit("Service not found — run ensure-service first.")
    result = api("POST", f"/services/{svc['id']}/custom-domains/{DOMAIN}/verify")
    cd = result.get("customDomain", result)
    print("DNS verified:", cd.get("dnsVerified"))


def status() -> None:
    svc = find_service()
    if not svc:
        print("Service not created yet.")
        return
    print("Service ID:", svc["id"])
    print("Name:", svc.get("name"))
    print("URL:", svc.get("onRenderUrl") or svc.get("serviceUrl"))
    print("Suspended:", svc.get("suspended"))
    domains = api("GET", f"/services/{svc['id']}/custom-domains")
    for item in domains:
        cd = item.get("customDomain", {})
        print("Domain:", cd.get("domain"), "| verified:", cd.get("dnsVerified"))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["ensure-service", "set-env", "add-domain", "verify-domain", "status"])
    parser.add_argument("--env-file", help="Local JSON file with secret values (outside the repo)")
    args = parser.parse_args()
    if args.command == "ensure-service":
        ensure_service()
    elif args.command == "set-env":
        if not args.env_file:
            sys.exit("--env-file is required for set-env")
        set_env(args.env_file)
    elif args.command == "add-domain":
        add_domain()
    elif args.command == "verify-domain":
        verify_domain()
    else:
        status()


if __name__ == "__main__":
    main()
