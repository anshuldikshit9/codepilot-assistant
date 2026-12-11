import yaml
from pathlib import Path
import os
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env")


class UniqueKeyLoader(yaml.SafeLoader):
   pass


def _unique_mapping(loader, node, deep=False):
   result = {}
   for key_node, value_node in node.value:
      key = loader.construct_object(key_node, deep=deep)
      if key in result:
         raise ValueError(f"Duplicate configuration key: {key}")
      result[key] = loader.construct_object(value_node, deep=deep)
   return result


UniqueKeyLoader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _unique_mapping)


def load_config() -> dict:
   """Load settings from config.yaml at the project root."""
   result = yaml.load((Path(__file__).parent / "config.yaml").read_text(), Loader=UniqueKeyLoader)
   for env_name, section, key in [("LLM_PROVIDER", "llm", "provider"), ("LLM_MODEL", "llm", "model")]:
      if os.getenv(env_name):
         result[section][key] = os.environ[env_name]
   result.setdefault("tools", {})["allow_shell"] = os.getenv("ALLOW_SHELL", "false").lower() == "true"
   result["tools"]["enable_mcp"] = os.getenv("ENABLE_MCP", "false").lower() == "true"
   return result


config = load_config()
