# ai-services

AI provider abstraction + local deterministic fallback + RAG.

**Implementation lives in `backend/app/ai/`.** This folder documents configuration.

- `backend/app/ai/provider.py` — `AI_PROVIDER` abstraction: `local` (default, no API, no fabrication), `openai`, `anthropic`, `local_llm` (OpenAI-compatible local server e.g. Ollama). Grounded answers only; never diagnoses/prescribes; honest degradation to local mode.
- `backend/app/ai/rag.py` — Retrieval-Augmented Generation over authorised patient memory; semantic + keyword hybrid; citations; "not documented" ≠ "does not exist".
- `backend/app/ai/embeddings.py` — `EMBEDDING_PROVIDER=local` (offline hashing) or `openai`.
- `backend/app/document_processing/extractor.py` — deterministic local medical entity extraction fallback used when no LLM is configured.

## Configuration (env, no hardcoded secrets)

```
AI_PROVIDER=local            # local | openai | anthropic | local_llm
OPENAI_API_KEY=
OPENAI_BASE_URL=https://api.openai.com/v1
OPENAI_MODEL=gpt-4o-mini
ANTHROPIC_API_KEY=
ANTHROPIC_MODEL=claude-3-5-haiku-latest
LOCAL_LLM_BASE_URL=          # e.g. http://localhost:11434/v1
LOCAL_LLM_MODEL=llama3.1
EMBEDDING_PROVIDER=local
```

When no AI key is configured, a **deterministic local fallback** runs. Non-generative operations work offline; generative operations are labelled and honest.
