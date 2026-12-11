from langchain.agents import create_agent

from educosys_claude.llm.factory import get_llm
from educosys_claude.agent.tools import search_codebase
from educosys_claude.observability.logger import get_logger
from educosys_claude.tools.terminal_tools import run_command, run_in_directory
from educosys_claude.mcp.educosys_mcp_client import get_educosys_mcp_tools
from educosys_claude.skills.skill_tools import load_skill, build_skills_prompt
from educosys_claude.config import config
from educosys_claude.memory.short_term import get_summarization_middleware

logger = get_logger(__name__)

SYSTEM_PROMPT = """You are a senior software engineer with deep knowledge of the codebase.
Always use the search_codebase tool before answering any question.
Reference specific file names, function names and line numbers in your answers.
If you cannot find the answer in the codebase, say so explicitly."""

async def build_agent(checkpointer):
   """Create and return a LangChain agent with persistent memory."""
   llm = get_llm()
   mcp_tools = []
   if config.get("tools", {}).get("enable_mcp", False):
       try:
           mcp_tools = await get_educosys_mcp_tools()
       except Exception as error:
           logger.warning("Optional MCP tools unavailable: %s", type(error).__name__)

   skills_prompt = build_skills_prompt()
   full_prompt = SYSTEM_PROMPT
   if skills_prompt:
       full_prompt = SYSTEM_PROMPT + "\n\n" + skills_prompt

   tools = [
       search_codebase,
       load_skill,
       *mcp_tools,
   ]
   if config.get("tools", {}).get("allow_shell", False):
       tools.extend([run_command, run_in_directory])

   return create_agent(
       llm,
       tools=tools,
       system_prompt=full_prompt,
       checkpointer=checkpointer,
       middleware=[get_summarization_middleware()],
   )
