"""Warm heirloom-cookbook visual theme and CSS tokens for Andaaz Se."""

from __future__ import annotations

import streamlit as st

CUSTOM_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,500;9..144,700&family=Inter:wght@400;500;600;700&display=swap');

:root {
    --bg-cream: #FBF8F3;
    --bg-card: #FFFFFF;
    --bg-warm: #F5EFE4;
    --border-soft: #E5DAC8;
    --text-main: #2B2118;
    --text-muted: #6B5B4B;
    --accent-terracotta: #C24D2C;
    --accent-saffron: #D9822B;

    /* Strict evidence-source color system */
    --audio-bg: #EBF5EE;
    --audio-border: #3B8254;
    --audio-text: #1F5B35;

    --video-bg: #ECF2F9;
    --video-border: #3B6FA0;
    --video-text: #1E4973;

    --ai-bg: #F6F0FA;
    --ai-border: #8B5BA6;
    --ai-text: #5C3475;

    --unk-bg: #F3F2F0;
    --unk-border: #918B82;
    --unk-text: #544E46;
}

.stApp {
    background-color: var(--bg-cream);
    color: var(--text-main);
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
}

h1, h2, h3, .andaaz-serif {
    font-family: 'Fraunces', Georgia, 'Times New Roman', serif !important;
    color: var(--text-main) !important;
    letter-spacing: -0.015em;
}

/* Sidebar refinement */
section[data-testid="stSidebar"] {
    background-color: #F4EDE0;
    border-right: 1px solid var(--border-soft);
}

section[data-testid="stSidebar"] .stRadio > div {
    gap: 0.35rem;
}

/* Hide default footer clutter slightly */
footer {
    visibility: hidden;
}

/* Hero Banner */
.andaaz-hero {
    background: linear-gradient(135deg, #2F2016 0%, #5B2B1C 58%, #8E3A20 100%);
    color: #FDF8F0;
    border-radius: 18px;
    padding: 1.75rem 2rem;
    margin-bottom: 1.25rem;
    box-shadow: 0 10px 28px rgba(43, 33, 24, 0.14);
    position: relative;
    overflow: hidden;
}

.andaaz-hero h1 {
    color: #FFF9EF !important;
    font-size: 2.15rem;
    margin: 0.25rem 0 0.45rem 0;
    line-height: 1.15;
}

.andaaz-hero p {
    color: #F0DFC9;
    font-size: 1.0rem;
    margin: 0;
    max-width: 760px;
    line-height: 1.5;
}

.hero-eyebrow {
    display: inline-block;
    background: rgba(255, 248, 236, 0.16);
    border: 1px solid rgba(255, 248, 236, 0.30);
    color: #FFE4B8;
    font-size: 0.74rem;
    font-weight: 600;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    padding: 0.24rem 0.65rem;
    border-radius: 999px;
}

.local-mode-banner {
    background: #FFF7E6;
    border: 1px solid #E9C67B;
    border-left: 5px solid #D9822B;
    color: #6B460B;
    border-radius: 10px;
    padding: 0.65rem 0.95rem;
    font-size: 0.84rem;
    line-height: 1.45;
    margin-bottom: 0.9rem;
}

/* Cards */
.andaaz-card {
    background: var(--bg-card);
    border: 1px solid var(--border-soft);
    border-radius: 14px;
    padding: 1.1rem 1.25rem;
    margin-bottom: 0.85rem;
    box-shadow: 0 2px 8px rgba(43, 33, 24, 0.04);
}

.andaaz-card-warm {
    background: var(--bg-warm);
    border: 1px solid var(--border-soft);
    border-radius: 14px;
    padding: 1rem 1.2rem;
    margin-bottom: 0.85rem;
}

/* Metric tiles */
.metric-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(145px, 1fr));
    gap: 0.7rem;
    margin: 0.85rem 0 1rem 0;
}

.metric-tile {
    background: var(--bg-card);
    border: 1px solid var(--border-soft);
    border-radius: 12px;
    padding: 0.8rem 0.95rem;
    border-top: 3px solid var(--accent-terracotta);
}

.metric-tile.audio { border-top-color: var(--audio-border); }
.metric-tile.video { border-top-color: var(--video-border); }
.metric-tile.ai    { border-top-color: var(--ai-border); }
.metric-tile.unk   { border-top-color: var(--unk-border); }

.metric-label {
    font-size: 0.72rem;
    font-weight: 600;
    letter-spacing: 0.05em;
    text-transform: uppercase;
    color: var(--text-muted);
    margin-bottom: 0.25rem;
}

.metric-value {
    font-family: 'Fraunces', Georgia, serif;
    font-size: 1.55rem;
    font-weight: 700;
    color: var(--text-main);
    line-height: 1.1;
}

.metric-sub {
    font-size: 0.75rem;
    color: var(--text-muted);
    margin-top: 0.2rem;
}

/* Badges */
.badge {
    display: inline-block;
    font-size: 0.70rem;
    font-weight: 700;
    letter-spacing: 0.04em;
    text-transform: uppercase;
    padding: 0.18rem 0.52rem;
    border-radius: 999px;
    margin-right: 0.3rem;
    margin-bottom: 0.2rem;
    vertical-align: middle;
}

.badge-audio { background: var(--audio-bg); color: var(--audio-text); border: 1px solid #B7DEC4; }
.badge-video { background: var(--video-bg); color: var(--video-text); border: 1px solid #B6D0E8; }
.badge-ai    { background: var(--ai-bg);    color: var(--ai-text);    border: 1px dashed #B997CE; }
.badge-unk   { background: var(--unk-bg);   color: var(--unk-text);   border: 1px solid #D3CEC6; }
.badge-ts    { background: #2B2118; color: #FFF8EC; font-family: ui-monospace, SFMono-Regular, monospace; border: none; }
.badge-approx {
    background: #FFF1D6;
    color: #8A4D08;
    border: 1px solid #E9C176;
    text-transform: none;
    font-weight: 600;
}

/* Step comparison panels */
.step-header-bar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 0.45rem;
    padding-bottom: 0.55rem;
    margin-bottom: 0.7rem;
    border-bottom: 1px solid var(--border-soft);
}

.step-title {
    font-family: 'Fraunces', Georgia, serif;
    font-size: 1.15rem;
    font-weight: 700;
    color: var(--text-main);
}

.original-box {
    background: var(--audio-bg);
    border: 1px solid #B7DEC4;
    border-left: 5px solid var(--audio-border);
    border-radius: 10px;
    padding: 0.85rem 1rem;
    height: 100%;
}

.ai-box {
    background: var(--ai-bg);
    border: 1px dashed var(--ai-border);
    border-left: 5px solid var(--ai-border);
    border-radius: 10px;
    padding: 0.85rem 1rem;
    height: 100%;
}

.video-cue-box {
    background: var(--video-bg);
    border: 1px solid #B6D0E8;
    border-left: 4px solid var(--video-border);
    border-radius: 10px;
    padding: 0.65rem 0.9rem;
    margin-top: 0.6rem;
    font-size: 0.86rem;
}

.panel-eyebrow {
    font-size: 0.70rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    margin-bottom: 0.35rem;
}

.panel-eyebrow.audio { color: var(--audio-text); }
.panel-eyebrow.ai    { color: var(--ai-text); }
.panel-eyebrow.video { color: var(--video-text); }

.approx-highlight {
    background: #FFE8B3;
    color: #6B3C04;
    padding: 0.05rem 0.32rem;
    border-radius: 4px;
    font-weight: 600;
    border-bottom: 1.5px solid #D9822B;
}

/* Primary button polish */
.stButton > button[kind="primary"] {
    background-color: var(--accent-terracotta);
    border-color: var(--accent-terracotta);
    color: #FFFFFF;
    font-weight: 600;
    border-radius: 10px;
    padding: 0.55rem 1.2rem;
}

.stButton > button[kind="primary"]:hover {
    background-color: #A33D20;
    border-color: #A33D20;
}

.stButton > button {
    border-radius: 10px;
}

/* Ledger items */
.ledger-item {
    border-radius: 9px;
    padding: 0.55rem 0.75rem;
    margin-bottom: 0.45rem;
    font-size: 0.84rem;
    line-height: 1.4;
}

.ledger-audio { background: var(--audio-bg); border-left: 3px solid var(--audio-border); }
.ledger-video { background: var(--video-bg); border-left: 3px solid var(--video-border); }
.ledger-ai    { background: var(--ai-bg);    border-left: 3px dashed var(--ai-border); }
.ledger-unk   { background: var(--unk-bg);   border-left: 3px solid var(--unk-border); }

.cookbook-card {
    background: var(--bg-card);
    border: 1px solid var(--border-soft);
    border-top: 4px solid var(--accent-terracotta);
    border-radius: 14px;
    padding: 1rem 1.15rem;
    margin-bottom: 0.75rem;
    box-shadow: 0 2px 6px rgba(43, 33, 24, 0.04);
}
</style>
"""


def inject_theme() -> None:
    """Inject custom Andaaz Se CSS into the active Streamlit app."""
    st.markdown(CUSTOM_CSS, unsafe_allow_html=True)
