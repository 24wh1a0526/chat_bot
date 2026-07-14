# BVRIT HYDERABAD — College FAQ Chatbot

A RAG-powered chatbot that answers questions about BVRIT HYDERABAD College of Engineering for Women, grounded entirely in an official knowledge-base document — with visible citations and graceful refusal for anything outside that document.

Built for: GenAI & Agentic AI Engineering · Day 4 Afternoon Lab — College FAQ Chatbot.

## How it works

```
BVRIT_Knowledge_Base.docx
        │  (ingest.py)
        ▼
  chunk by section → embed → ChromaDB (persistent)
        │
        ▼
   user question ──► retrieve top-k relevant chunks ──► grounded LLM answer + citations
                            (rag.py)                          (rag.py)
                                     │
                                     ▼
                              Streamlit chat UI
                                  (app.py)
```

All generation is done via [OpenRouter](https://openrouter.ai), so one API key covers both the embedding model and the chat model.

## Project structure

```
college_faq_chatbot/
├── data/
│   └── BVRIT_Knowledge_Base.docx   # Phase 0 — the grounding document
├── config.py                        # models, chunk size/overlap, top-k, paths
├── ingest.py                        # Phase 1 — load, chunk, embed, index
├── rag.py                           # Phase 2+3 — retriever + grounded generation
├── app.py                           # Phase 4 — Streamlit chat UI
├── requirements.txt
├── .env.example                     # copy to .env and add your key
└── chroma_store/                    # created automatically by ingest.py (persisted index)
```

## Setup

1. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
2. Copy `.env.example` to `.env` and add your OpenRouter key:
   ```
   OPENROUTER_API_KEY=sk-or-v1-your-key-here
   ```
   Get a key at [openrouter.ai/keys](https://openrouter.ai/keys) — make sure the account has credit added under Settings → Credits.
3. Build the vector index (run once, and again any time you edit the `.docx`):
   ```bash
   python ingest.py
   ```
   This prints the section and chunk counts, then reloads the index from disk to confirm persistence works.
4. Launch the chatbot:
   ```bash
   streamlit run app.py
   ```

## Verifying retrieval in isolation

Before trusting the chatbot's answers, sanity-check retrieval on its own:

```bash
python rag.py
```

This runs three test queries and prints which chunks come back for each — the single most useful debugging step in any RAG system. If the wrong chunks are being retrieved, no amount of prompt tuning in `rag.py` will fix the final answer.

## Key design choices

- **Section-aware chunking** — `ingest.py` parses the `.docx` by its own `Heading 1` styles (not a generic text loader), so every chunk is tagged with its real section name (`About`, `Admissions`, `Fee Structure`, etc.) as metadata.
- **Section filter in the UI** — the sidebar dropdown scopes retrieval to one section via ChromaDB metadata filtering, sharply improving precision for section-specific questions (e.g. "what's the CSE fee?" → Fee Structure only).
- **Citations, not page numbers** — since a `.docx` doesn't have fixed pages the way a PDF does, answers cite `[Section Name]` rather than a page number. This is called out explicitly in the grounding prompt.
- **Refusal is enforced, not assumed** — the system prompt explicitly instructs the model to say "I don't have that information" rather than fall back on outside knowledge, and the UI flags such responses with a visible `REFUSED` badge.
- **Multi-turn context** — prior conversation turns are passed into every new call, so follow-ups like "tell me more about the first one" resolve correctly against the previous answer.

## Configuration

All tunables live in `config.py` and can be overridden via `.env`:

| Variable | Default | Purpose |
|---|---|---|
| `CHAT_MODEL` | `openai/gpt-4o-mini` | Generation model (the chatbot itself) |
| `EMBED_MODEL` | `openai/text-embedding-3-small` | Must stay identical between ingest and query time |
| `CHUNK_SIZE` / `CHUNK_OVERLAP` | `800` / `120` | Characters per chunk |
| `DEFAULT_TOP_K` | `5` | Chunks retrieved per query |
| `TEST_GEN_MODEL` / `JUDGE_MODEL` | `openai/gpt-4o` / `anthropic/claude-3.5-sonnet` | Used by the Phase 5 evaluation suite (see below) |

## Troubleshooting

| Symptom | Likely cause |
|---|---|
| `Knowledge base index not found` | Run `python ingest.py` before `streamlit run app.py` |
| `AuthenticationError: User not found` | Invalid/placeholder key in `.env` |
| `insufficient_quota` / `402` | OpenRouter account has no credit — top up at openrouter.ai/settings/credits |
| Retrieval returns irrelevant chunks | Try a smaller `CHUNK_SIZE`, or use the section filter dropdown |
| App still fails after fixing `.env` | Restart Streamlit — env vars are only read on startup |

## What's not built yet

Phase 5 (the 8-dimension test suite, LLM-as-judge, RAGAS scoring, and evaluation dashboard) is the next piece — not included in this drop.