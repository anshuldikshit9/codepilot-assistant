# Suggested project entry

**CodePilot — Claude-Inspired Coding Assistant (Course-Based Project)**  
Python, FastAPI, JavaScript, Groq API, SQLite, BM25; local course extensions: LangChain/LangGraph and Chroma

- Extended an Educosys coding-assistant capstone with a responsive web interface for code explanation, review, implementation planning, and patch proposals grounded in retrieved source.
- Implemented source retrieval with file/line references, bounded ZIP ingestion, per-session project isolation, and SQLite conversation history; kept uploaded code separate from execution tools.
- Added regression tests for task dependencies, project-scoped task IDs, Windows configuration handling, request limits, and API failures, with a reproducible retrieval smoke evaluation.

Use the first three bullets for the browser demo once its live setup has been verified. Discuss the original course architecture and your extensions separately in an interview. The public demo uses lexical BM25 retrieval, not vector search. The local course CLI includes vector-search and agent-execution modules; name those in a resume bullet only after you have run and demonstrated them.

Avoid claims such as production-ready, fully autonomous, secure sandbox, zero hallucinations, or 100% retrieval accuracy. A small sample evaluation does not establish those properties.
