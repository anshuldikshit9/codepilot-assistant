"""Publish this reviewed project and deploy an explicitly free Render service.

Credentials stay in process memory. This helper never writes keys into git config,
source files, command arguments, deployment receipts, or application logs.
"""
import argparse
import base64
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys

from dotenv import dotenv_values
import httpx

ROOT = Path(__file__).resolve().parents[1]
OWNER = "anshuldikshit9"
REPO = "codepilot-assistant"
NAME = "codepilot-anshul"
RECEIPT = ROOT / "data" / "deployment.json"


def request(client, method, url, **kwargs):
    response = client.request(method, url, **kwargs)
    if response.status_code >= 400:
        # Error bodies can contain submitted service configuration; don't echo them.
        raise RuntimeError(f"{method} {url.split('?')[0]} returned HTTP {response.status_code}")
    return response.json() if response.content else {}


def git(*args, env=None):
    result = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, env=env)
    if result.returncode:
        # No secrets are part of the command; still avoid echoing remote responses.
        raise RuntimeError(f"git {args[0]} failed (exit {result.returncode})")
    return result.stdout.strip()


def source_files(include_workflow):
    selected = []
    top_level = {"README.md", "RESUME.md", "PROJECT_STATUS.md", "pyproject.toml", "requirements-web.txt", "requirements-dev.txt", "render.yaml", "Dockerfile", ".dockerignore", ".gitignore", ".env.example"}
    for path in ROOT.rglob("*"):
        if not path.is_file() or path.is_symlink():
            continue
        relative = path.relative_to(ROOT)
        if any(part in {".git", ".venv", "__pycache__", ".pytest_cache", ".educosys", "data"} or part.endswith(".egg-info") for part in relative.parts):
            continue
        if len(relative.parts) == 1:
            allowed = path.name in top_level
        else:
            allowed = relative.parts[0] in {"educosys_claude", "demo_repository", "tests", "scripts"}
            allowed |= include_workflow and relative.parts[0] == ".github"
        if allowed and path.suffix not in {".pyc", ".db", ".sqlite3", ".zip"}:
            selected.append(relative.as_posix())
    if not selected or ".env" in selected:
        raise RuntimeError("Unsafe or empty source manifest")
    return sorted(selected)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--publish", action="store_true")
    parser.add_argument("--deploy", action="store_true")
    parser.add_argument("--status", action="store_true")
    parser.add_argument("--redeploy", action="store_true")
    args = parser.parse_args()
    values = dotenv_values(ROOT / ".env")
    receipt = json.loads(RECEIPT.read_text()) if RECEIPT.exists() else {}
    if args.publish:
        token = values.get("GITHUB_TOKEN")
        if not token:
            raise RuntimeError("Add GITHUB_TOKEN to .env")
        with httpx.Client(base_url="https://api.github.com", headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"}, timeout=35) as client:
            identity_response = client.get("/user")
            identity_response.raise_for_status()
            identity = identity_response.json()
            if identity["login"].lower() != OWNER:
                raise RuntimeError("GitHub account differs from the requested account")
            scopes = identity_response.headers.get("x-oauth-scopes", "")
            include_workflow = "workflow" in scopes.split(", ") if scopes else False
            manifest = source_files(include_workflow)
            # Scan source against configured secrets before staging anything.
            secret_values = [value for key, value in values.items() if value and (key.endswith("KEY") or key.endswith("TOKEN")) and len(value) >= 12]
            for name in manifest:
                text = (ROOT / name).read_text(encoding="utf-8")
                if any(secret in text for secret in secret_values):
                    raise RuntimeError(f"Configured secret found in source: {name}")
            existing = client.get(f"/repos/{OWNER}/{REPO}")
            if existing.status_code == 404:
                request(client, "POST", "/user/repos", json={"name": REPO, "description": "Course-based coding assistant extended with a source-grounded web demo, tests, and safe public deployment", "private": False, "auto_init": False})
                receipt["repo_url"] = f"https://github.com/{OWNER}/{REPO}"
                RECEIPT.parent.mkdir(parents=True, exist_ok=True)
                RECEIPT.write_text(json.dumps(receipt, indent=2))
            elif existing.status_code != 200:
                raise RuntimeError(f"GitHub repository lookup returned HTTP {existing.status_code}")
            elif not receipt.get("repo_url"):
                raise RuntimeError("Repository already exists without a local receipt; refusing to overwrite it")
            if not (ROOT / ".git").exists():
                git("init", "-b", "main")
                git("remote", "add", "origin", f"https://github.com/{OWNER}/{REPO}.git")
            git("add", "--", *manifest)
            if git("status", "--porcelain", "--untracked-files=no"):
                git("-c", "user.name=Anshul Dikshit", "-c", f"user.email={identity['id']}+{OWNER}@users.noreply.github.com", "commit", "-m", "Add reviewed browser file editing and formatted Markdown output")
            process_env = dict(os.environ)
            auth = base64.b64encode(f"x-access-token:{token}".encode()).decode()
            process_env.update(GIT_CONFIG_COUNT="1", GIT_CONFIG_KEY_0="http.https://github.com/.extraheader", GIT_CONFIG_VALUE_0=f"AUTHORIZATION: basic {auth}", GIT_TERMINAL_PROMPT="0")
            git("push", "-u", "origin", "main", env=process_env)
            receipt.update(repo_url=f"https://github.com/{OWNER}/{REPO}", commit=git("rev-parse", "HEAD"), workflow_published=include_workflow)
            RECEIPT.parent.mkdir(parents=True, exist_ok=True)
            RECEIPT.write_text(json.dumps(receipt, indent=2))
            print("Published source:", receipt["repo_url"])
            print("Published files:", len(manifest))
    if args.deploy or args.status or args.redeploy:
        token = values.get("RENDER_API_KEY")
        if not token:
            raise RuntimeError("Add RENDER_API_KEY to .env")
        with httpx.Client(base_url="https://api.render.com/v1", headers={"Authorization": f"Bearer {token}", "Accept": "application/json"}, timeout=40) as client:
            if args.deploy and not receipt.get("service_id"):
                if not receipt.get("repo_url"):
                    raise RuntimeError("Publish source before deployment")
                owners = request(client, "GET", "/owners?limit=100")
                if len(owners) != 1:
                    raise RuntimeError("Select the intended Render workspace; more than one is available")
                owner_id = owners[0]["owner"]["id"]
                existing = request(client, "GET", f"/services?name={NAME}&limit=100")
                if existing:
                    raise RuntimeError("A similarly named Render service exists; inspect it before creating another")
                env = {"PYTHON_VERSION": "3.13.5", "LLM_MODEL": values.get("LLM_MODEL") or "openai/gpt-oss-20b",
                       "GROQ_API_KEY": values.get("GROQ_API_KEY") or "", "APP_SESSION_SECRET": secrets.token_hex(32),
                       "DEMO_DAILY_CALL_LIMIT": "40", "DEMO_SESSION_CALL_LIMIT": "8"}
                if values.get("DEMO_ACCESS_CODE"):
                    env["DEMO_ACCESS_CODE"] = values["DEMO_ACCESS_CODE"]
                payload = {"type": "web_service", "name": NAME, "ownerId": owner_id,
                           "repo": receipt["repo_url"], "branch": "main", "autoDeployTrigger": "off",
                           "envVars": [{"key": key, "value": value} for key, value in env.items()],
                           "serviceDetails": {"runtime": "python", "plan": "free", "region": "singapore", "numInstances": 1,
                                              "healthCheckPath": "/health", "envSpecificDetails": {
                                                  "buildCommand": "pip install -r requirements-web.txt",
                                                  "startCommand": "uvicorn educosys_claude.web.app:app --host 0.0.0.0 --port $PORT"}}}
                created = request(client, "POST", "/services", json=payload)
                service = created.get("service", created)
                receipt.update(service_id=service["id"], deploy_id=created.get("deployId"), plan="free",
                               live_url=service.get("serviceDetails", {}).get("url"))
                RECEIPT.write_text(json.dumps(receipt, indent=2))
                print("Created free service:", receipt["service_id"])
            if receipt.get("service_id"):
                if args.redeploy:
                    deployed = request(client, "POST", f"/services/{receipt['service_id']}/deploys", json={"clearCache": "do_not_clear", "commitId": receipt["commit"]})
                    receipt["deploy_id"] = deployed.get("id")
                service = request(client, "GET", f"/services/{receipt['service_id']}")
                details = service.get("serviceDetails", {})
                receipt["live_url"] = details.get("url") or receipt.get("live_url")
                RECEIPT.write_text(json.dumps(receipt, indent=2))
                deployments = request(client, "GET", f"/services/{receipt['service_id']}/deploys?limit=1")
                latest = deployments[0].get("deploy", {}) if deployments else {}
                print(json.dumps({"live_url": receipt["live_url"], "plan": details.get("plan"), "deploy_status": latest.get("status"), "deploy_id": latest.get("id")}, indent=2))


if __name__ == "__main__":
    try:
        main()
    except httpx.TransportError as error:
        # Report diagnostic categories only: never echo credentials or proxy URLs.
        try:
            host = error.request.url.host
        except RuntimeError:
            host = "deployment API"
        causes = []
        cause = error
        while cause is not None and len(causes) < 6:
            label = type(cause).__name__
            code = getattr(cause, "winerror", None) or getattr(cause, "errno", None)
            causes.append(f"{label} ({code})" if code is not None else label)
            cause = cause.__cause__
        print(f"Deployment connection failed for {host}: {' -> '.join(causes)}")
        print("Check that api.github.com and api.render.com are reachable from your normal Windows terminal.")
        print("If you use a VPN or proxy, check its connection and access rules. Do not change API keys for a network error.")
        sys.exit(1)
    except Exception as error:
        print("Deployment stopped:", str(error) if isinstance(error, RuntimeError) else type(error).__name__)
        sys.exit(1)
