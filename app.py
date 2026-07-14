"""
app.py — BVRIT HYDERABAD College FAQ Chatbot
==============================================
Main Streamlit application with observability features:
  - Logged LLM calls via logged_llm_call() wrapper
  - Session Stats sidebar panel
  - Alert thresholds (latency > 10s, cost > $0.10, error rate > 5%)
  - Input rejection for queries > 2000 characters
  - A/B prompt version testing (50-50 random split)
  - Analytics page (separate Streamlit page)
"""
import uuid

import streamlit as st

from config import (
    CHUNK_SIZE, CHUNK_OVERLAP, DEFAULT_TOP_K, CHROMA_DIR, CHROMA_COLLECTION,
    KB_DOCX_PATH, COLLEGE_NAME, FALLBACK_CONTACT, CHAT_MODEL,
)
from rag import generate_answer, ALL_SECTIONS, _chroma, _client
from branding import LOGO_PATH, inject_css, render_hero, render_sidebar_logo, render_sidebar_status, TEXT_MUTED
import memory
from observability import (
    logged_llm_call, choose_prompt_version, get_prompt_b_suffix,
    compute_session_stats, check_alerts, get_session_logs,
)

st.set_page_config(page_title=f"{COLLEGE_NAME} · FAQ Chatbot", page_icon=LOGO_PATH, layout="wide")
inject_css()

# ── Session state ────────────────────────────────────────────────────────
if "messages" not in st.session_state:
    st.session_state.messages = []  # [{"role", "content", "citations", "refused", "latency"}]

# Sweep expired profiles once per app process start (Ex.5 auto-expire rule)
if "expiry_swept" not in st.session_state:
    memory.run_expiry_sweep()
    st.session_state.expiry_swept = True

# A stable per-browser user id, so the SAME person is recognised across
# sessions (Ex.3). In a real deployment this would come from login; here we
# let the student type an id (e.g. their name/roll number) to simulate that.
if "user_id" not in st.session_state:
    st.session_state.user_id = None
if "profile" not in st.session_state:
    st.session_state.profile = None

# Ensure observability session logs are initialised
if "observability_logs" not in st.session_state:
    st.session_state.observability_logs = []


# ── Helper: reject long inputs ───────────────────────────────────────────
MAX_INPUT_LENGTH = 2000


def _reject_long_input(user_prompt: str) -> bool:
    """Check if the input exceeds 2000 characters, show a friendly message,
    and log the attempt. Returns True if rejected."""
    if len(user_prompt) > MAX_INPUT_LENGTH:
        st.warning(
            f"🙏 Your question is {len(user_prompt)} characters long — "
            f"that's a bit too much for me! Please keep your question under "
            f"{MAX_INPUT_LENGTH} characters so I can help you better."
        )
        # Log the rejected attempt
        from observability import add_log_entry
        add_log_entry({
            "timestamp": __import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat(),
            "model": "N/A",
            "input_tokens": 0,
            "output_tokens": 0,
            "total_tokens": 0,
            "latency": 0.0,
            "cost": 0.0,
            "status": "rejected",
            "prompt_version": "N/A",
            "user_query": user_prompt[:500],
            "error_message": f"Input too long: {len(user_prompt)} chars (max {MAX_INPUT_LENGTH})",
        })
        return True
    return False


# ── Sidebar ──────────────────────────────────────────────────────────────
with st.sidebar:
    render_sidebar_logo()
    # ── College branding ─────────────────────────────────────────────
    st.markdown(f"""
    <div style="text-align:center; margin-bottom:0.8rem;">
        <h4 style="margin:0; background: linear-gradient(135deg, #92278F, #F5821F, #6CB33F);
                   -webkit-background-clip: text; -webkit-text-fill-color: transparent;
                   background-clip: text; font-weight: 700;">{COLLEGE_NAME}</h4>
    </div>
    """, unsafe_allow_html=True)
    st.caption("RAG-powered FAQ chatbot · grounded in the official knowledge base")
    st.divider()

    st.markdown("#### 📡 Knowledge base status")
    try:
        collection = _chroma.get_collection(CHROMA_COLLECTION)
        chunk_count = collection.count()
        render_sidebar_status(True, chunk_count, KB_DOCX_PATH)
    except Exception:
        chunk_count = 0
        render_sidebar_status(False, 0, KB_DOCX_PATH)

    st.divider()
    st.markdown("#### Retrieval settings")
    top_k = st.slider("Top-k chunks retrieved", min_value=1, max_value=10, value=DEFAULT_TOP_K)
    st.caption(f"Chunk size: {CHUNK_SIZE} chars · Overlap: {CHUNK_OVERLAP} chars")

    section_filter = st.selectbox(
        "Section filter (optional)",
        options=["All sections"] + ALL_SECTIONS,
        help="Scope retrieval to one section for more precise answers, e.g. fee questions -> Fee Structure only.",
    )
    active_section = None if section_filter == "All sections" else section_filter

    st.divider()
    st.markdown("#### 👤 Your profile")
    st.caption(
        "Enter any name/ID to save your preferences across visits (e.g. your "
        "branch of interest), or leave blank to chat anonymously."
    )
    typed_id = st.text_input(
        "Your name or ID",
        value=st.session_state.user_id or "",
        key="user_id_input",
        placeholder="e.g. priya_2024",
    )
    if typed_id and typed_id != st.session_state.user_id:
        st.session_state.user_id = typed_id
        st.session_state.profile = memory.load_profile(typed_id)
        st.rerun()

    if st.session_state.user_id and st.session_state.profile:
        p = st.session_state.profile
        if not p.is_new():
            st.success(f"Welcome back, {p.name or st.session_state.user_id}!")
            with st.expander("What we remember about you"):
                st.json(p.to_dict())
        if st.button("🧹 Clear my data", use_container_width=True):
            memory.delete_profile(st.session_state.user_id)
            st.session_state.profile = memory.UserProfile(user_id=st.session_state.user_id)
            st.success("Your saved profile has been deleted.")
            st.rerun()

    st.divider()
    if st.button("🗑️ Clear conversation", use_container_width=True):
        st.session_state.messages = []
        st.rerun()

    # ── Session Stats (Observability) ──────────────────────────────────────
    st.divider()
    st.markdown("#### 📊 Session Stats")
    stats = compute_session_stats()
    col1, col2 = st.columns(2)
    col1.metric("Total Queries", stats["total_queries"])
    col2.metric("Avg Latency", f"{stats['avg_latency']:.2f}s")
    col1.metric("P95 Latency", f"{stats['p95_latency']:.2f}s")
    col2.metric("Total Tokens", stats["total_tokens"])
    col1.metric("Total Cost", f"${stats['total_cost']:.6f}")
    col2.metric("Errors", stats["error_count"])

    # ── Alerts (Observability) ─────────────────────────────────────────────
    alerts = check_alerts()
    for alert_msg in alerts:
        st.warning(alert_msg, icon="🚨")

    st.divider()
    st.markdown(f"""
    <div style="
        background: rgba(33, 33, 43, 0.6);
        border-radius: 12px;
        padding: 0.6rem 0.8rem;
        border: 1px solid rgba(255,255,255,0.04);
        font-size: 0.8rem;
        color: {TEXT_MUTED};
    ">
        📊 See <strong style="color: #1ABC9C;">Evaluation Dashboard</strong> in the page menu above for the 8-dimension test report.
    </div>
    """, unsafe_allow_html=True)


# ── Main chat area ───────────────────────────────────────────────────────
render_hero("College FAQ Chatbot", "Ask about admissions, fees, placements, departments, facilities, or contact details.")

# AI disclosure — shown on every load/rerun, not just once, so it stays visible
# throughout the session as required by AI-transparency policy.
st.info(
    " **You are chatting with an AI-generated assistant, not a human.** "
    "It answers using BVRIT's official knowledge base and may still make mistakes. "
    f"For anything important, please verify with the {FALLBACK_CONTACT}.",
    icon="🤖",
)

if not st.session_state.messages:
    st.caption(
        "🔒 Privacy: if you enter a name/ID, we remember your branch of interest and "
        "answer-style preferences to personalise future visits — never your full chat "
        "transcripts. Saved profiles auto-delete after 30 days of inactivity, or you can "
        "click **Clear my data** in the sidebar any time."
    )

if chunk_count == 0:
    st.warning("⚠️ The knowledge base isn't indexed yet — build it by running `python ingest.py`, then refresh this page.")
    st.stop()

# Starter questions shown before the first message, so users see what they can ask
STARTER_QUESTIONS = [
    "What B.Tech branches does BVRITH offer?",
    "What is the fee structure for CSE?",
    "What was the highest placement package?",
    "What facilities are available on campus?",
    "How do I contact the admissions office?",
]

if "pending_prompt" not in st.session_state:
    st.session_state.pending_prompt = None


def handle_prompt(user_prompt: str):
    """Shared path for both typed chat input and clicked starter questions."""
    # ── Input length rejection (Observability) ─────────────────────────────
    if _reject_long_input(user_prompt):
        # Still add to history so the user sees their message, but stop processing
        return

    st.session_state.messages.append({"role": "user", "content": user_prompt})
    with st.chat_message("user"):
        st.markdown(user_prompt)

    # Build history for multi-turn context (Dimension 07), excluding the just-added user turn
    history = [
        {"role": m["role"], "content": m["content"]}
        for m in st.session_state.messages[:-1]
        if m["role"] in ("user", "assistant")
    ]

    # Ex.2 — once the session gets long, collapse older turns into a summary
    # so the context window doesn't fill up with stale history.
    history, summary = memory.maybe_summarise(history, _client, CHAT_MODEL)
    if summary and st.session_state.profile:
        st.session_state.profile.last_session_summary = summary

    # Ex.4 — personalise the system prompt for a known user
    personalization = (
        memory.personalization_block(st.session_state.profile)
        if st.session_state.profile else ""
    )

    # ── A/B prompt versioning (Observability) ──────────────────────────────
    prompt_version = choose_prompt_version()

    with st.chat_message("assistant"):
        with st.spinner("Searching the knowledge base…"):
            try:
                result = generate_answer(
                    user_prompt, top_k=top_k, section=active_section,
                    history=history, personalization=personalization,
                    prompt_version=prompt_version,
                )
                st.markdown(result["answer"])
                if result["refused"]:
                    st.warning("⚠️ REFUSED — question not covered by the knowledge base", icon="🚫")
                if result["citations"]:
                    st.caption("📖 Sources: " + ", ".join(result["citations"]))
                if result.get("tool_calls"):
                    tool_summary = ", ".join(
                        f"`{tc['name']}`({tc['arguments']}) → {tc['result']}"
                        for tc in result["tool_calls"]
                    )
                    st.caption(f"🔧 Tool used: {tool_summary}")
                st.caption(f"⏱️ {result['latency']:.2f}s")
                # Show which prompt version was used
                st.caption(f"📝 Prompt version: {prompt_version}")

                st.session_state.messages.append({
                    "role": "assistant",
                    "content": result["answer"],
                    "citations": result["citations"],
                    "refused": result["refused"],
                    "latency": result["latency"],
                    "tool_calls": result.get("tool_calls"),
                    "prompt_version": prompt_version,
                })

                # ── Log the LLM call (Observability) ──────────────────────
                # NOTE: rag.py now wraps every LLM call with logged_llm_call(),
                # which already records each call to session_state and JSONL.
                # The post-call enrichment in generate_answer() also stamps the
                # log entry with citations and refused. No manual logging needed
                # here — doing so would create duplicate entries in Session Stats.

                # Ex.3/4 — best-effort: learn new facts about the user from
                # this turn (name, branch of interest, preferences) and save
                # them, but only if the user has identified themselves.
                if st.session_state.user_id:
                    if st.session_state.profile is None:
                        st.session_state.profile = memory.load_profile(st.session_state.user_id)
                    updates = memory.extract_profile_updates(_client, CHAT_MODEL, user_prompt)
                    topic = result["citations"][0] if result["citations"] else None
                    memory.apply_updates(st.session_state.profile, updates, topic=topic)
                    memory.save_profile(st.session_state.profile)
            except Exception as e:
                st.error(f"Something went wrong: {e}")
                # Log the failure
                from observability import add_log_entry
                add_log_entry({
                    "timestamp": __import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat(),
                    "model": CHAT_MODEL,
                    "input_tokens": 0,
                    "output_tokens": 0,
                    "total_tokens": 0,
                    "latency": 0.0,
                    "cost": 0.0,
                    "status": "failure",
                    "prompt_version": prompt_version,
                    "user_query": user_prompt[:500],
                    "error_message": str(e)[:500],
                })


# Replay history
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        if msg["role"] == "assistant":
            if msg.get("refused"):
                st.warning("⚠️ REFUSED — question not covered by the knowledge base", icon="🚫")
            if msg.get("citations"):
                st.caption("📖 Sources: " + ", ".join(msg["citations"]))
            if msg.get("tool_calls"):
                tool_summary = ", ".join(
                    f"`{tc['name']}`({tc['arguments']}) → {tc['result']}"
                    for tc in msg["tool_calls"]
                )
                st.caption(f"🔧 Tool used: {tool_summary}")
            if msg.get("latency") is not None:
                st.caption(f"⏱️ {msg['latency']:.2f}s")
            if msg.get("prompt_version"):
                st.caption(f"📝 Prompt version: {msg['prompt_version']}")

# New typed input (widget always renders pinned to the bottom of the page)
typed_prompt = st.chat_input("Ask a question about BVRIT HYDERABAD…")

# Resolve whichever prompt is active this run: a clicked starter or typed input
active_prompt = st.session_state.pending_prompt or typed_prompt
st.session_state.pending_prompt = None

# Show starter question chips only before the conversation has begun,
# and only when nothing is about to be processed this run
if not st.session_state.messages and not active_prompt:
    st.markdown(f"""
    <div style="margin-top: 1rem; margin-bottom: 0.5rem;">
        <p style="color: {TEXT_MUTED}; font-size: 0.9rem; font-weight: 500; letter-spacing: 0.3px;">
            ⚡ TRY ASKING
        </p>
    </div>
    <div class="starter-chips">
    """, unsafe_allow_html=True)
    cols = st.columns(len(STARTER_QUESTIONS))
    for col, q in zip(cols, STARTER_QUESTIONS):
        with col:
            if st.button(f"💬 {q}", key=f"starter_{q}", use_container_width=True):
                st.session_state.pending_prompt = q
                st.rerun()
    st.markdown('</div>', unsafe_allow_html=True)

if active_prompt:
    handle_prompt(active_prompt)