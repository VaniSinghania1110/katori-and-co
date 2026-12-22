"""Reusable HTML-safe UI components for Andaaz Se."""

from __future__ import annotations

import html
import re
from typing import Iterable, List, Optional

import streamlit as st

from models.schemas import EvidenceSource, ProvenanceEntry
from utils.helpers import format_timestamp


def esc(text: Optional[str]) -> str:
    """Safely HTML-escape text for styled Streamlit markdown blocks."""
    return html.escape(text or "")


def render_hero(eyebrow: str, title: str, subtitle: str) -> None:
    st.markdown(
        f"""
        <div class="andaaz-hero">
            <span class="hero-eyebrow">{esc(eyebrow)}</span>
            <h1>{esc(title)}</h1>
            <p>{esc(subtitle)}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_local_mode_banner() -> None:
    st.markdown(
        """
        <div class="local-mode-banner">
            <strong>Local MVP Mode Active</strong> — Running entirely on your machine with OpenCV,
            local JSON storage, and mock speech/AI pipelines. <strong>No AWS credentials or cloud calls are made.</strong>
        </div>
        """,
        unsafe_allow_html=True,
    )


def source_badge_html(source: EvidenceSource | str) -> str:
    value = source.value if isinstance(source, EvidenceSource) else str(source).lower()
    mapping = {
        "audio": ("badge-audio", "🎙️ Original Audio"),
        "video": ("badge-video", "🎞️ OpenCV Frame"),
        "ai_inferred": ("badge-ai", "✨ Mock AI Suggestion"),
        "unknown": ("badge-unk", "❓ Not Specified"),
    }
    cls, label = mapping.get(value, ("badge-unk", value))
    return f'<span class="badge {cls}">{label}</span>'


def timestamp_badge_html(seconds: float) -> str:
    return f'<span class="badge badge-ts">⏱ {format_timestamp(seconds)}</span>'


def highlight_approximate_phrases_html(text: str, phrases: Iterable[str]) -> str:
    """Escape text and highlight approximate Hindi/Hinglish/English cooking cues."""
    safe = esc(text)
    sorted_phrases = sorted({p.strip() for p in phrases if p and p.strip()}, key=len, reverse=True)
    for phrase in sorted_phrases:
        pattern = re.compile(re.escape(esc(phrase)), re.IGNORECASE)
        safe = pattern.sub(lambda m: f'<span class="approx-highlight">{m.group(0)}</span>', safe)
    return safe


def render_metric_strip(items: List[dict]) -> None:
    """Render a horizontal responsive strip of styled metric tiles."""
    tiles = []
    for item in items:
        variant = item.get("variant", "")
        sub = f'<div class="metric-sub">{esc(item["sub"])}</div>' if item.get("sub") else ""
        tiles.append(
            f"""
            <div class="metric-tile {esc(variant)}">
                <div class="metric-label">{esc(item['label'])}</div>
                <div class="metric-value">{esc(str(item['value']))}</div>
                {sub}
            </div>
            """
        )
    st.markdown(f'<div class="metric-grid">{"".join(tiles)}</div>', unsafe_allow_html=True)


def render_ledger_list(entries: List[ProvenanceEntry], variant: str, empty_message: str) -> None:
    if not entries:
        st.caption(empty_message)
        return
    chunks: List[str] = []
    for entry in entries:
        ts_html = timestamp_badge_html(entry.timestamp_seconds) if entry.timestamp_seconds is not None else ""
        excerpt_html = (
            f'<div style="color:#4F4337;margin-top:0.2rem;">{esc(entry.evidence_excerpt)}</div>'
            if entry.evidence_excerpt
            else ""
        )
        chunks.append(
            f"""
            <div class="ledger-item ledger-{esc(variant)}">
                {ts_html}<strong>{esc(entry.claim)}</strong>
                {excerpt_html}
            </div>
            """
        )
    st.markdown("".join(chunks), unsafe_allow_html=True)
