import os
from dotenv import load_dotenv

load_dotenv(override=True)

# ── OpenRouter ───────────────────────────────────────────────────────────
OPENROUTER_API_KEY = os.environ.get("OPENROUTER_API_KEY", "")
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"

if not OPENROUTER_API_KEY:
    raise RuntimeError(
        "OPENROUTER_API_KEY is not set. Copy .env.example to .env in this "
        "same folder and paste in your key from https://openrouter.ai/keys"
    )

# ── Models ───────────────────────────────────────────────────────────────
# Chatbot generation model (the system under test)
CHAT_MODEL = os.environ.get("CHAT_MODEL", "openai/gpt-4o-mini")

# Embedding model — MUST stay identical between ingest.py and rag.py,
# or retrieval breaks (vectors from different models aren't comparable).
EMBED_MODEL = os.environ.get("EMBED_MODEL", "openai/text-embedding-3-small")
EMBED_DIMENSIONS = 1536

# Test-case generator — use a strong model, quality of tests matters most here
TEST_GEN_MODEL = os.environ.get("TEST_GEN_MODEL", "openai/gpt-4o")

# LLM-as-judge — deliberately a different model family than CHAT_MODEL to avoid self-bias
#JUDGE_MODEL = os.environ.get("JUDGE_MODEL", "anthropic/claude-3.5-sonnet")
JUDGE_MODEL = os.environ.get("JUDGE_MODEL", "anthropic/claude-haiku-4.5")

# ── Retrieval settings ──────────────────────────────────────────────────
CHUNK_SIZE = int(os.environ.get("CHUNK_SIZE", 800))       # characters
CHUNK_OVERLAP = int(os.environ.get("CHUNK_OVERLAP", 120))  # characters
DEFAULT_TOP_K = int(os.environ.get("DEFAULT_TOP_K", 5))

# ── Paths ────────────────────────────────────────────────────────────────
KB_DOCX_PATH = os.environ.get("KB_DOCX_PATH", "data/BVRIT_Knowledge_Base.docx")
CHROMA_DIR = os.environ.get("CHROMA_DIR", "chroma_store")
CHROMA_COLLECTION = "bvrith_kb"

COLLEGE_NAME = "BVRIT HYDERABAD College of Engineering for Women"
FALLBACK_CONTACT = "admissions office at 92471 64714 or info@bvrithyderabad.edu.in"

# Response-time SLA used by the Performance evaluation dimension (seconds)
PERFORMANCE_SLA_SECONDS = float(os.environ.get("PERFORMANCE_SLA_SECONDS", 10))
