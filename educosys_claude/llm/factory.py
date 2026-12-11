from educosys_claude.config import config
import os
from educosys_claude.observability.logger import get_logger

logger = get_logger(__name__)

def get_llm(model=None, **kwargs):
  """Return the right LangChain LLM based on config."""
  provider = config["llm"]["provider"]
  model = model or config["llm"]["model"]
  logger.info(f"Using LLM provider: {provider}, model: {model}")


  if provider == "anthropic":
      from langchain_anthropic import ChatAnthropic
      return ChatAnthropic(model=model, **kwargs)
 
  from langchain_openai import ChatOpenAI
  if provider == "groq":
      key = os.getenv("GROQ_API_KEY")
      if not key:
          raise ValueError("Add GROQ_API_KEY to capstone_project/.env")
      return ChatOpenAI(model=model, api_key=key, base_url="https://api.groq.com/openai/v1", **kwargs)
  if provider != "openai":
      raise ValueError(f"Unsupported LLM provider: {provider}")
  return ChatOpenAI(model=model, **kwargs)


def get_embedder():
  """Return the right LangChain embedder based on config."""
  provider = config["embeddings"]["provider"]
  model = config["embeddings"]["model"]
  logger.info(f"Using embeddings provider: {provider}, model: {model}")
  if provider == "fastembed":
      from educosys_claude.llm.local_embeddings import LocalEmbeddings
      return LocalEmbeddings(model_name=model)
  if provider == "huggingface":
      from langchain_huggingface import HuggingFaceEmbeddings
      return HuggingFaceEmbeddings(model_name=model)
  from langchain_openai import OpenAIEmbeddings
  return OpenAIEmbeddings(model=model)
