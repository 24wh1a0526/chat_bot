"""Shared brand palette, logo, hero banner, and CSS for every Streamlit page.

Import this from app.py and from any page under pages/ so the chat UI and
the evaluation dashboard always look like the same product.
"""
import base64
import os

import streamlit as st

# ── Brand palette ──────────────────────────────────────────────────────────
BRAND_GREEN = "#6CB33F"
BRAND_ORANGE = "#F5821F"
BRAND_PURPLE = "#92278F"
BRAND_TEAL = "#1ABC9C"
BRAND_BLUE = "#3498DB"

BG_DARK = "#0d0d14"
CARD_DARK = "#181820"
CARD_DARK_ALT = "#21212b"
CARD_DARK_HOVER = "#2a2a36"
TEXT_LIGHT = "#eaeaef"
TEXT_MUTED = "#9a9aad"

LOGO_PATH = "assets/logo.png"
CAMPUS_PHOTO_PATH = "assets/college.jpeg"  # fixed: matches actual file


def inject_css():
    st.markdown(f"""
    <style>
        /* ── Global reset & page background ───────────────────────────── */
        .stApp {{
            background:
                radial-gradient(ellipse at 10% 0%, rgba(146, 39, 143, 0.25) 0%, transparent 50%),
                radial-gradient(ellipse at 90% 0%, rgba(245, 130, 31, 0.22) 0%, transparent 50%),
                radial-gradient(ellipse at 50% 100%, rgba(108, 179, 63, 0.18) 0%, transparent 50%),
                {BG_DARK};
            background-attachment: fixed;
        }}

        /* ── Native Streamlit header/toolbar (the white strip with Deploy/menu) ── */
        header[data-testid="stHeader"] {{
            background: transparent !important;
        }}
        div[data-testid="stDecoration"] {{
            display: none;
        }}
        div[data-testid="stToolbar"] button svg {{
            fill: {TEXT_LIGHT} !important;
        }}

        /* ── Text defaults ─────────────────────────────────────────────── */
        html, body, [class*="css"] {{
            color: {TEXT_LIGHT} !important;
        }}
        p, li, span, label, h1, h2, h3, h4, h5, h6 {{
            color: {TEXT_LIGHT} !important;
        }}
        a {{
            color: {BRAND_TEAL} !important;
            text-decoration: none;
        }}
        a:hover {{
            color: {BRAND_ORANGE} !important;
            text-decoration: underline;
        }}
        a, button, .stButton > button {{
            transition: all 0.25s ease;
        }}

        /* ── Scrollbar styling ─────────────────────────────────────────── */
        ::-webkit-scrollbar {{
            width: 6px;
            height: 6px;
        }}
        ::-webkit-scrollbar-track {{
            background: {BG_DARK};
        }}
        ::-webkit-scrollbar-thumb {{
            background: {BRAND_PURPLE};
            border-radius: 3px;
        }}
        ::-webkit-scrollbar-thumb:hover {{
            background: {BRAND_ORANGE};
        }}

        /* ── Sidebar ───────────────────────────────────────────────────── */
        [data-testid="stSidebar"] {{
            background: linear-gradient(180deg, {CARD_DARK} 0%, #14141e 100%);
            border-right: 2px solid rgba(108, 179, 63, 0.3);
            backdrop-filter: blur(4px);
        }}
        [data-testid="stSidebar"] .sidebar-content {{
            padding: 0.5rem 1rem;
        }}
        [data-testid="stSidebar"] h4,
        [data-testid="stSidebar"] h5,
        [data-testid="stSidebar"] p,
        [data-testid="stSidebar"] span,
        [data-testid="stSidebar"] label {{
            color: {TEXT_LIGHT} !important;
        }}

        /* ── Main content area ─────────────────────────────────────────── */
        .main > div:first-child {{
            padding-top: 0.5rem;
        }}
        .block-container {{
            background: rgba(24, 24, 32, 0.82);
            backdrop-filter: blur(8px);
            -webkit-backdrop-filter: blur(8px);
            border-radius: 24px;
            padding: 1.5rem 2.5rem 3rem 2.5rem;
            margin-top: 1rem;
            margin-bottom: 1rem;
            box-shadow:
                0 8px 40px rgba(0,0,0,0.45),
                inset 0 1px 0 rgba(255,255,255,0.04);
            border: 1px solid rgba(255,255,255,0.04);
            color: {TEXT_LIGHT};
        }}

        /* ── Gradient title ────────────────────────────────────────────── */
        .brand-title {{
            font-size: 2.2rem;
            font-weight: 800;
            letter-spacing: -0.5px;
            background: linear-gradient(135deg, {BRAND_PURPLE} 0%, {BRAND_ORANGE} 50%, {BRAND_GREEN} 100%);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            background-clip: text;
            margin-bottom: 0;
            text-shadow: 0 0 40px rgba(146, 39, 143, 0.3);
        }}
        .brand-rule {{
            height: 3px;
            border-radius: 2px;
            background: linear-gradient(90deg, {BRAND_PURPLE} 0%, {BRAND_ORANGE} 40%, {BRAND_GREEN} 75%, transparent 100%);
            margin: 0.6rem 0 1.2rem 0;
            border: none;
        }}

        /* ── Hero banner (campus photo) ────────────────────────────────── */
        .hero-banner {{
            position: relative;
            width: 100%;
            height: 300px;
            border-radius: 20px;
            background-size: cover;
            background-position: center 20%;
            margin-bottom: 1.8rem;
            overflow: hidden;
            box-shadow:
                0 8px 32px rgba(0,0,0,0.5),
                inset 0 1px 0 rgba(255,255,255,0.06);
            border: 1px solid rgba(255,255,255,0.04);
        }}
        .hero-banner::after {{
            content: "";
            position: absolute;
            inset: 0;
            background: linear-gradient(180deg,
                rgba(13, 13, 20, 0.15) 0%,
                rgba(13, 13, 20, 0.40) 40%,
                rgba(13, 13, 20, 0.92) 100%);
            pointer-events: none;
        }}
        .hero-overlay {{
            position: absolute;
            left: 0; right: 0; bottom: 0;
            padding: 1.5rem 2rem;
            z-index: 2;
            display: flex;
            align-items: flex-end;
            gap: 1.2rem;
        }}
        .hero-logo-wrap {{
            background: rgba(255,255,255,0.95);
            border-radius: 16px;
            padding: 10px 16px;
            box-shadow: 0 4px 20px rgba(0,0,0,0.4);
            flex-shrink: 0;
        }}
        .hero-logo-wrap img {{
            height: 48px;
            display: block;
        }}
        .hero-text-wrap {{
            flex: 1;
        }}
        .hero-text-wrap .brand-title {{
            font-size: 2rem;
            margin-bottom: 0.1rem;
        }}
        .hero-subtitle {{
            color: {TEXT_MUTED};
            font-size: 0.95rem;
            margin: 0.2rem 0 0 0;
            -webkit-text-fill-color: {TEXT_MUTED};
            text-shadow: 0 1px 4px rgba(0,0,0,0.6);
        }}

        /* ── Buttons ───────────────────────────────────────────────────── */
        .stButton > button {{
            border: 1.5px solid rgba(146, 39, 143, 0.5);
            color: {BRAND_PURPLE};
            background: rgba(33, 33, 43, 0.8);
            border-radius: 10px;
            font-weight: 500;
            padding: 0.35rem 1rem;
            backdrop-filter: blur(2px);
            transition: all 0.25s ease;
        }}
        .stButton > button:hover {{
            border-color: {BRAND_ORANGE};
            color: {BRAND_ORANGE};
            background: rgba(33, 33, 43, 1);
            box-shadow: 0 0 20px rgba(245, 130, 31, 0.2);
            transform: translateY(-1px);
        }}
        .stButton > button:active {{
            transform: translateY(0);
        }}

        /* ── Select boxes ──────────────────────────────────────────────── */
        div[data-baseweb="select"] > div {{
            background-color: {CARD_DARK_ALT} !important;
            border-color: rgba(255,255,255,0.08) !important;
            border-radius: 10px !important;
        }}
        div[data-baseweb="select"] > div:hover {{
            border-color: {BRAND_PURPLE} !important;
        }}

        /* ── Slider ────────────────────────────────────────────────────── */
        div[data-baseweb="slider"] div[role="slider"] {{
            background-color: {BRAND_ORANGE} !important;
            box-shadow: 0 0 12px rgba(245, 130, 31, 0.4) !important;
        }}
        div[data-baseweb="slider"] div[aria-valuenow] {{
            background: {BRAND_ORANGE} !important;
        }}

        /* ── Chat input ────────────────────────────────────────────────── */
        .stChatInput {{
            position: relative;
            z-index: 10;
        }}
        .stChatInput textarea {{
            background: rgba(33, 33, 43, 0.9) !important;
            backdrop-filter: blur(4px);
            color: {TEXT_LIGHT} !important;
            border-radius: 14px !important;
            border: 1.5px solid rgba(255,255,255,0.06) !important;
            padding: 0.75rem 1rem !important;
            font-size: 0.95rem;
            transition: all 0.25s ease;
            resize: none;
        }}
        .stChatInput textarea:focus {{
            border-color: {BRAND_GREEN} !important;
            box-shadow: 0 0 0 2px rgba(108, 179, 63, 0.2), 0 0 20px rgba(108, 179, 63, 0.08) !important;
        }}
        .stChatInput textarea::placeholder {{
            color: {TEXT_MUTED};
            opacity: 0.7;
        }}

        /* ── Chat message bubbles ──────────────────────────────────────── */
        [data-testid="stChatMessage"] {{
            background: rgba(33, 33, 43, 0.85);
            backdrop-filter: blur(4px);
            border-radius: 16px;
            padding: 0.9rem 1.2rem;
            box-shadow: 0 2px 12px rgba(0,0,0,0.25);
            margin-bottom: 0.8rem;
            border: 1px solid rgba(255,255,255,0.03);
            transition: all 0.2s ease;
        }}
        [data-testid="stChatMessage"]:hover {{
            border-color: rgba(255,255,255,0.06);
            box-shadow: 0 4px 16px rgba(0,0,0,0.35);
        }}
        [data-testid="stChatMessage"] p {{
            color: {TEXT_LIGHT};
            line-height: 1.6;
        }}
        /* User message accent */
        [data-testid="stChatMessage"][data-testid*="user"] {{
            border-left: 3px solid {BRAND_PURPLE};
        }}
        /* Assistant message accent */
        [data-testid="stChatMessage"][data-testid*="assistant"] {{
            border-left: 3px solid {BRAND_GREEN};
        }}

        /* ── Success / warning / error boxes ───────────────────────────── */
        .stAlert {{
            border-radius: 12px;
            backdrop-filter: blur(4px);
        }}
        div[data-baseweb="notification"] {{
            border-radius: 12px !important;
        }}

        /* ── Starter question chips ────────────────────────────────────── */
        .starter-chips {{
            display: flex;
            flex-wrap: wrap;
            gap: 0.6rem;
            margin-top: 0.5rem;
        }}
        .starter-chip {{
            background: rgba(33, 33, 43, 0.8);
            border: 1.5px solid rgba(255,255,255,0.06);
            border-radius: 20px;
            padding: 0.4rem 1.2rem;
            color: {TEXT_MUTED};
            font-size: 0.85rem;
            cursor: pointer;
            transition: all 0.25s ease;
            backdrop-filter: blur(2px);
        }}
        .starter-chip:hover {{
            border-color: {BRAND_PURPLE};
            color: {TEXT_LIGHT};
            background: rgba(33, 33, 43, 1);
            box-shadow: 0 0 20px rgba(146, 39, 143, 0.15);
            transform: translateY(-2px);
        }}

        /* ── Divider ───────────────────────────────────────────────────── */
        hr {{
            border-color: rgba(255,255,255,0.06) !important;
            margin: 1rem 0 !important;
        }}

        /* ── Status indicators ─────────────────────────────────────────── */
        .status-live {{
            display: inline-flex;
            align-items: center;
            gap: 0.4rem;
            background: rgba(108, 179, 63, 0.15);
            border: 1px solid rgba(108, 179, 63, 0.3);
            border-radius: 20px;
            padding: 0.3rem 0.8rem;
            color: {BRAND_GREEN};
            font-size: 0.85rem;
            font-weight: 500;
        }}
        .status-live::before {{
            content: "";
            width: 8px;
            height: 8px;
            background: {BRAND_GREEN};
            border-radius: 50%;
            animation: pulse-dot 1.5s ease-in-out infinite;
        }}
        @keyframes pulse-dot {{
            0%, 100% {{ opacity: 1; transform: scale(1); }}
            50% {{ opacity: 0.5; transform: scale(0.8); }}
        }}
        .status-offline {{
            display: inline-flex;
            align-items: center;
            gap: 0.4rem;
            background: rgba(255, 77, 77, 0.12);
            border: 1px solid rgba(255, 77, 77, 0.25);
            border-radius: 20px;
            padding: 0.3rem 0.8rem;
            color: #ff4d4d;
            font-size: 0.85rem;
            font-weight: 500;
        }}
        .status-offline::before {{
            content: "";
            width: 8px;
            height: 8px;
            background: #ff4d4d;
            border-radius: 50%;
        }}

        /* ── Spinner ───────────────────────────────────────────────────── */
        .stSpinner {{
            color: {BRAND_PURPLE} !important;
        }}
    </style>
    """, unsafe_allow_html=True)


def _img_to_base64(path: str) -> str | None:
    if not os.path.exists(path):
        return None
    with open(path, "rb") as f:
        return base64.b64encode(f.read()).decode()


def render_hero(title: str, subtitle: str):
    """Campus-photo hero banner with a dark gradient overlay, logo, and
    gradient title on top. Falls back to the plain logo+title header if the
    campus photo isn't found."""
    campus_b64 = _img_to_base64(CAMPUS_PHOTO_PATH)
    logo_b64 = _img_to_base64(LOGO_PATH)

    if campus_b64:
        st.markdown(f"""
        <div class="hero-banner" style="background-image: url('data:image/jpeg;base64,{campus_b64}');">
            <div class="hero-overlay">
                <div class="hero-logo-wrap">
                    {f'<img src="data:image/png;base64,{logo_b64}" alt="College Logo">' if logo_b64 else ''}
                </div>
                <div class="hero-text-wrap">
                    <p class="brand-title">{title}</p>
                    <p class="hero-subtitle">{subtitle}</p>
                </div>
            </div>
        </div>
        """, unsafe_allow_html=True)
    else:
        render_header(title, subtitle)


def render_sidebar_logo():
    """The logo with a subtle glass-morphism card on the dark sidebar."""
    logo_b64 = _img_to_base64(LOGO_PATH)
    if logo_b64:
        st.markdown(f"""
        <div style="
            background: rgba(255,255,255,0.92);
            backdrop-filter: blur(6px);
            border-radius: 16px;
            padding: 14px 16px;
            margin-bottom: 1rem;
            text-align: center;
            box-shadow: 0 4px 24px rgba(0,0,0,0.3);
            border: 1px solid rgba(255,255,255,0.1);
        ">
            <img src="data:image/png;base64,{logo_b64}"
                 style="max-width:100%; height:auto; display:block; margin:0 auto;">
        </div>
        """, unsafe_allow_html=True)
    else:
        st.image(LOGO_PATH, use_container_width=True)


def render_sidebar_status(live: bool, chunk_count: int, source: str):
    """Render a live/offline status badge for the knowledge base index."""
    if live:
        st.markdown(f"""
        <div style="margin-bottom:0.6rem;">
            <div class="status-live">LIVE — {chunk_count} chunks indexed</div>
            <p style="color:{TEXT_MUTED}; font-size:0.75rem; margin-top:0.4rem;">Source: <code>{source}</code></p>
        </div>
        """, unsafe_allow_html=True)
    else:
        st.markdown(f"""
        <div style="margin-bottom:0.6rem;">
            <div class="status-offline">OFFLINE — No index found</div>
            <p style="color:{TEXT_MUTED}; font-size:0.75rem; margin-top:0.4rem;">Run <code>python ingest.py</code> first</p>
        </div>
        """, unsafe_allow_html=True)


def render_header(title: str, subtitle: str):
    """Plain logo + gradient title header, used when no campus photo is available
    (e.g. the dashboard page, or as a fallback)."""
    header_col1, header_col2 = st.columns([1, 5])
    with header_col1:
        st.image(LOGO_PATH, width=140)
    with header_col2:
        st.markdown(f'<p class="brand-title">{title}</p>', unsafe_allow_html=True)
        st.caption(subtitle)
    st.markdown('<div class="brand-rule"></div>', unsafe_allow_html=True)