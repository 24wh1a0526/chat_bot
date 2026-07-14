"""
memory.py — Persistent + session memory layer for the BVRIT chatbot.
======================================================================
Implements Day 5 / Session 2 (Memory) exercises 2-5:
  Ex.2  conversation summarisation once a session gets long
  Ex.3  persistent user profile storage (JSON file) across sessions
  Ex.4  personalised system-prompt injection based on the profile
  Ex.5  right-to-be-forgotten: "clear my data" + 30-day auto-expiry

Exercise 1 (basic multi-turn history) is already handled in app.py, which
builds `history` from st.session_state.messages and passes it into
rag.generate_answer() — that part needed no new code.

Storage backend: a single JSON file (data/user_profiles.json), keyed by
user_id. Good enough for a classroom demo; swap _load_store/_save_store
for SQLite later if you want something more production-grade.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field, asdict
from datetime import datetime, timedelta, timezone

from observability import logged_llm_call

PROFILE_STORE_PATH = os.environ.get("PROFILE_STORE_PATH", "data/user_profiles.json")
PROFILE_EXPIRY_DAYS = 30
SUMMARISE_EVERY_N_TURNS = 10  # one "turn" = one user message + one assistant reply


# ── Ex.3: the user profile schema ──────────────────────────────────────────
@dataclass
class UserProfile:
    user_id: str
    name: str | None = None
    branch_interest: str | None = None       # e.g. "CSE"
    language: str = "English"
    detail_level: str = "detailed"           # "detailed" | "brief"
    prior_topics: list[str] = field(default_factory=list)
    last_session_summary: str | None = None
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    last_accessed: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict:
        return asdict(self)

    def is_new(self) -> bool:
        """True if nothing has ever been learned about this user yet."""
        return not any([self.name, self.branch_interest, self.prior_topics])


# ── Ex.5 classification, for reference in your report ──────────────────────
# name                     -> NICE-TO-HAVE  (personal touch, not required for function)
# branch_interest          -> ESSENTIAL     (core personalisation signal)
# language                 -> ESSENTIAL     (needed to answer in the right language)
# detail_level             -> ESSENTIAL     (needed to format answers correctly)
# prior_topics             -> NICE-TO-HAVE  (improves continuity, not critical)
# last_session_summary     -> NICE-TO-HAVE  (convenience, regenerable from raw logs)
# full_conversation_transcripts -> SENSITIVE (never stored raw here — see Ex.2/3)
# fee_amounts_discussed    -> NICE-TO-HAVE  (low sensitivity, but not stored explicitly)
# scholarship_details      -> SENSITIVE     (can reveal category/caste/income status —
#                                            not stored as a separate field on purpose)


# ── storage backend ─────────────────────────────────────────────────────────
def _load_store() -> dict:
    if not os.path.exists(PROFILE_STORE_PATH):
        return {}
    try:
        with open(PROFILE_STORE_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return {}


def _save_store(store: dict) -> None:
    os.makedirs(os.path.dirname(PROFILE_STORE_PATH) or ".", exist_ok=True)
    with open(PROFILE_STORE_PATH, "w", encoding="utf-8") as f:
        json.dump(store, f, indent=2)


def load_profile(user_id: str) -> UserProfile:
    """Load a profile for this user, expiring it first if it's gone stale.
    Returns a brand-new (unsaved) profile if none exists yet."""
    _expire_if_stale(user_id)
    store = _load_store()
    data = store.get(user_id)
    if data is None:
        return UserProfile(user_id=user_id)
    return UserProfile(**data)


def save_profile(profile: UserProfile) -> None:
    store = _load_store()
    profile.last_accessed = datetime.now(timezone.utc).isoformat()
    store[profile.user_id] = profile.to_dict()
    _save_store(store)


def delete_profile(user_id: str) -> bool:
    """Ex.5 — the 'Clear my data' command. Returns True if something was deleted."""
    store = _load_store()
    if user_id in store:
        del store[user_id]
        _save_store(store)
        return True
    return False


def _expire_if_stale(user_id: str) -> None:
    store = _load_store()
    data = store.get(user_id)
    if not data:
        return
    last = datetime.fromisoformat(data["last_accessed"])
    if datetime.now(timezone.utc) - last > timedelta(days=PROFILE_EXPIRY_DAYS):
        del store[user_id]
        _save_store(store)


def run_expiry_sweep() -> list[str]:
    """Ex.5 — auto-expire rule. Call once at app start to sweep ALL users,
    not just whoever is currently logged in. Returns removed user_ids."""
    store = _load_store()
    now = datetime.now(timezone.utc)
    removed = []
    for uid, data in list(store.items()):
        last = datetime.fromisoformat(data["last_accessed"])
        if now - last > timedelta(days=PROFILE_EXPIRY_DAYS):
            del store[uid]
            removed.append(uid)
    if removed:
        _save_store(store)
    return removed


# ── Ex.4: personalised system-prompt injection ──────────────────────────────
def personalization_block(profile: UserProfile) -> str:
    """A short block appended to the grounding system prompt so the model
    adapts to this user without being re-told their details every message."""
    if profile.is_new():
        return ""

    lines = ["\n\nUSER PROFILE (personalise using this; still ground every fact in retrieved context):"]
    if profile.name:
        lines.append(f"- The user's name is {profile.name}.")
    if profile.branch_interest:
        lines.append(
            f"- They are interested in the {profile.branch_interest} branch. "
            f"If they ask about 'my branch' or don't name one, assume {profile.branch_interest}."
        )
    lines.append(
        "- They prefer brief, bulleted answers." if profile.detail_level == "brief"
        else "- They prefer detailed, complete prose answers."
    )
    if profile.language and profile.language.lower() != "english":
        lines.append(f"- Respond in {profile.language} where possible.")
    if profile.last_session_summary:
        lines.append(f"- Earlier session summary: {profile.last_session_summary}")
    return "\n".join(lines)


# ── Ex.2: summarise old turns once a session gets long ─────────────────────
SUMMARY_PROMPT = """Summarise the following conversation between a student and the \
BVRIT college FAQ chatbot in ONE short paragraph (3-5 sentences). You MUST preserve, \
if present: the user's name; which branches/topics they asked about; key facts \
discussed (specific fee amounts, dates, numbers); any stated preferences; and any \
unresolved follow-up question. Do not invent facts that weren't in the conversation.

Conversation:
{transcript}
"""


def maybe_summarise(history: list[dict], llm_client, model: str) -> tuple[list[dict], str | None]:
    """
    If `history` holds more than SUMMARISE_EVERY_N_TURNS turns, collapse
    everything except the most recent N turns into one summary paragraph,
    injected as a leading system message. Returns (new_history, summary_or_None).
    """
    turn_count = len(history) // 2
    if turn_count <= SUMMARISE_EVERY_N_TURNS:
        return history, None

    keep_from = len(history) - (SUMMARISE_EVERY_N_TURNS * 2)
    older, recent = history[:keep_from], history[keep_from:]

    transcript = "\n".join(f"{m['role']}: {m['content']}" for m in older)
    response = logged_llm_call(
        llm_client.chat.completions.create,
        model=model,
        prompt_version="A",
        user_query="[conversation summarisation]",
    )(
        model=model,
        messages=[{"role": "user", "content": SUMMARY_PROMPT.format(transcript=transcript)}],
        temperature=0.2,
        max_tokens=200,
    )
    summary = response.choices[0].message.content.strip()
    new_history = [{"role": "system", "content": f"[Earlier conversation summary: {summary}]"}] + recent
    return new_history, summary


# ── Ex.3/4 support: lightweight fact extraction after each turn ────────────
EXTRACTION_PROMPT = """From this single chat turn, extract any NEW facts about the \
user as JSON. Only include a key if it was clearly stated or implied in THIS turn — \
never guess. Keys (all optional): name, branch_interest (one of CSE, CSE_AIML, ECE, \
EEE, IT), language, detail_level ("brief" or "detailed"). Return ONLY a JSON object, \
e.g. {{"name": "Priya", "branch_interest": "CSE"}}, or {{}} if nothing new.

User said: {user_msg}
"""


def extract_profile_updates(llm_client, model: str, user_msg: str) -> dict:
    """Cheap best-effort extraction so the profile fills itself in without a
    form. Any failure just means no update this turn — never raises."""
    try:
        response = logged_llm_call(
            llm_client.chat.completions.create,
            model=model,
            prompt_version="A",
            user_query=f"[profile extraction] {user_msg[:100]}",
        )(
            model=model,
            messages=[{"role": "user", "content": EXTRACTION_PROMPT.format(user_msg=user_msg)}],
            temperature=0,
            max_tokens=100,
        )
        text = response.choices[0].message.content.strip()
        text = text.removeprefix("```json").removeprefix("```").removesuffix("```").strip()
        return json.loads(text)
    except Exception:
        return {}


def apply_updates(profile: UserProfile, updates: dict, topic: str | None = None) -> UserProfile:
    if updates.get("name"):
        profile.name = updates["name"]
    if updates.get("branch_interest"):
        profile.branch_interest = updates["branch_interest"].upper()
    if updates.get("language"):
        profile.language = updates["language"]
    if updates.get("detail_level"):
        profile.detail_level = updates["detail_level"]
    if topic and topic not in profile.prior_topics:
        profile.prior_topics.append(topic)
    return profile