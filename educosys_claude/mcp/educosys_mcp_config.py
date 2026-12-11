import os
import re
import json
from pathlib import Path
from dotenv import load_dotenv


load_dotenv()


_CONFIG_PATH = Path(__file__).parent.parent / "educosys_mcp_servers.json"


def load_educosys_mcp_configs() -> dict:
 """Return mcp_servers dict from educosys_mcp_servers.json with env vars resolved.


 CWD is injected at load time so ${CWD} in the config always resolves to the
 directory where educosys claude was launched — not the package install location.
 """
 cwd = os.getenv("WORKSPACE_ROOT") or str(Path.cwd())
 raw = json.loads(_CONFIG_PATH.read_text())
 def resolve(value):
     if isinstance(value, str):
         return re.sub(r"\$\{(\w+)\}", lambda m: cwd if m.group(1) == "CWD" else os.getenv(m.group(1), ""), value)
     if isinstance(value, dict):
         return {key: resolve(item) for key, item in value.items()}
     if isinstance(value, list):
         return [resolve(item) for item in value]
     return value
 return resolve(raw).get("mcp_servers", {})
