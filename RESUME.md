# Suggested project entry

**CodePilot — Claude-Inspired Coding Assistant (Course-Based Project)**  
Python, FastAPI, JavaScript, Groq API, SQLite, BM25; local course extensions: LangChain/LangGraph and Chroma

- Extended an Educosys coding-assistant capstone into a browser coding workspace with browser folder/file selection, AI-generated multi-file proposals, colored diffs, and per-file accept/reject controls with browser-mediated local saving.
- Implemented full-file edit context, stale-file conflict detection, atomic single-file replacement, path validation, Python syntax checks, and bounded individual-file uploads with source export; kept code separate from execution tools.
- Added regression tests for edit lifecycle, session isolation, access controls, API failures, task dependencies, and Windows behavior, alongside a reproducible BM25 retrieval smoke evaluation.

Use the first three bullets for the browser demo once its live setup has been verified. Discuss the original course architecture and your extensions separately in an interview. The public demo uses lexical BM25 retrieval, not vector search. The local course CLI includes vector-search and agent-execution modules; name those in a resume bullet only after you have run and demonstrated them.

Avoid claims such as production-ready, fully autonomous, secure sandbox, zero hallucinations, or 100% retrieval accuracy. A small sample evaluation does not establish those properties.
