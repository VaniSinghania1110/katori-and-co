"""Heirloom-styled PDF export generator for Andaaz Se recipes.

Font licensing & Unicode strategy (never redistributes proprietary fonts):
1. Prefers an open-licensed SIL OFL font placed locally at
   `assets/fonts/NotoSansDevanagari-Regular.ttf` (+ optional Bold variant).
2. Falls back to already-installed OS Devanagari fonts at runtime (e.g., Windows
   `Nirmala.ttf` / `NirmalaB.ttf` or Linux `NotoSansDevanagari-Regular.ttf`)
   without copying or bundling them into the repository.
3. Falls back safely to core PDF `Helvetica` (Latin-1 transliterated) if no
   Unicode font is available on the host.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Iterable, Optional, Tuple

from fpdf import FPDF

logging.getLogger("fontTools.subset").setLevel(logging.ERROR)
logging.getLogger("fontTools").setLevel(logging.ERROR)

from config.settings import PROJECT_ROOT
from models.schemas import StructuredRecipe
from utils.helpers import format_timestamp

_UNICODE_FONT_CANDIDATES: Tuple[Tuple[Path, Optional[Path], str], ...] = (
    # SIL Open Font License (redistributable if user places it here)
    (
        PROJECT_ROOT / "assets" / "fonts" / "NotoSansDevanagari-Regular.ttf",
        PROJECT_ROOT / "assets" / "fonts" / "NotoSansDevanagari-Bold.ttf",
        "NotoSansDevanagari (OFL)",
    ),
    # Installed OS fonts (used strictly locally at runtime; never copied to repo)
    (
        Path(r"C:\Windows\Fonts\Nirmala.ttf"),
        Path(r"C:\Windows\Fonts\NirmalaB.ttf"),
        "Windows Nirmala UI (local system font)",
    ),
    (
        Path("/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf"),
        Path("/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf"),
        "Linux Noto Sans Devanagari (local system font)",
    ),
    (
        Path("/usr/share/fonts/opentype/noto/NotoSansDevanagari-Regular.ttf"),
        Path("/usr/share/fonts/opentype/noto/NotoSansDevanagari-Bold.ttf"),
        "Linux Noto Sans Devanagari OTF (local system font)",
    ),
)


def detect_unicode_font() -> Tuple[Optional[Path], Optional[Path], str]:
    """Return `(regular_ttf, bold_ttf, label)` for the best local Unicode Devanagari font."""
    for regular, bold, label in _UNICODE_FONT_CANDIDATES:
        if regular.exists() and regular.is_file():
            return regular, (bold if bold and bold.exists() else regular), label
    return None, None, "Helvetica (Latin-1 fallback)"


def _normalize_text(text: Optional[str], unicode_enabled: bool) -> str:
    """Clean control chars/emojis safely while preserving Devanagari when Unicode font is active."""
    raw = text or ""
    if unicode_enabled:
        # Remove supplementary-plane emoji (U+10000+) that typical text TTF fonts lack
        return "".join(ch for ch in raw if ord(ch) <= 0xFFFF)

    replacements = {
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2013": "-",
        "\u2014": "--",
        "\u2026": "...",
        "\u2192": "->",
        "\u00b7": "|",
        "\u2022": "-",
        "\u00a0": " ",
        "\u0964": ".",  # Devanagari danda
    }
    for src, dst in replacements.items():
        raw = raw.replace(src, dst)
    return raw.encode("latin-1", errors="replace").decode("latin-1")


class _RecipePDF(FPDF):
    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.font_family_name = "Helvetica"
        self.unicode_enabled = False
        self.font_label = "Helvetica (Latin-1 fallback)"
        self._init_fonts()

    def _init_fonts(self) -> None:
        regular, bold, label = detect_unicode_font()
        if regular is not None:
            try:
                self.add_font("AndaazUnicode", "", str(regular))
                self.add_font("AndaazUnicode", "B", str(bold or regular))
                # Map italic to regular when separate italic Devanagari TTF isn't present
                self.add_font("AndaazUnicode", "I", str(regular))
                self.font_family_name = "AndaazUnicode"
                self.unicode_enabled = True
                self.font_label = label
                return
            except Exception:
                pass
        self.font_family_name = "Helvetica"
        self.unicode_enabled = False
        self.font_label = "Helvetica (Latin-1 fallback)"

    def safe(self, text: Optional[str]) -> str:
        return _normalize_text(text, self.unicode_enabled)

    def header(self) -> None:
        if self.page_no() == 1:
            return
        self.set_font(self.font_family_name, "I", 8)
        self.set_text_color(120, 102, 82)
        self.cell(0, 6, self.safe("Andaaz Se  |  Preserved Family Recipe"), align="L")
        self.ln(8)

    def footer(self) -> None:
        self.set_y(-13)
        self.set_font(self.font_family_name, "I", 8)
        self.set_text_color(130, 115, 100)
        self.cell(
            0,
            8,
            self.safe(
                f"Andaaz Se  |  Original evidence clearly separated from AI suggestions  |  Page {self.page_no()}"
            ),
            align="C",
        )


def _section_heading(pdf: _RecipePDF, title: str, r: int = 194, g: int = 77, b: int = 44) -> None:
    pdf.ln(3)
    pdf.set_font(pdf.font_family_name, "B", 12)
    pdf.set_text_color(r, g, b)
    pdf.cell(0, 7, pdf.safe(title), new_x="LMARGIN", new_y="NEXT")
    pdf.set_draw_color(229, 218, 200)
    pdf.line(pdf.get_x(), pdf.get_y(), pdf.w - pdf.r_margin, pdf.get_y())
    pdf.ln(2.5)
    pdf.set_text_color(43, 33, 24)


def _bullet_list(pdf: _RecipePDF, items: Iterable[str]) -> None:
    pdf.set_font(pdf.font_family_name, "", 9.5)
    pdf.set_text_color(43, 33, 24)
    for item in items:
        pdf.multi_cell(0, 5.4, pdf.safe(f"- {item}"), new_x="LMARGIN", new_y="NEXT")
        pdf.ln(0.8)


def generate_recipe_pdf_bytes(recipe: StructuredRecipe) -> bytes:
    """Render a `StructuredRecipe` into clean, downloadable PDF bytes."""
    pdf = _RecipePDF(orientation="P", unit="mm", format="A4")
    pdf.set_auto_page_break(auto=True, margin=16)
    pdf.set_margins(15, 14, 15)
    pdf.add_page()

    # Warm terracotta hero header banner
    pdf.set_fill_color(91, 43, 28)
    pdf.rect(0, 0, 210, 36, style="F")
    pdf.set_xy(15, 9)
    pdf.set_font(pdf.font_family_name, "B", 8)
    pdf.set_text_color(255, 224, 178)
    pdf.cell(0, 4, pdf.safe("ANDAAZ SE  |  GROUNDED FAMILY RECIPE"), new_x="LMARGIN", new_y="NEXT")
    pdf.set_x(15)
    pdf.set_font(pdf.font_family_name, "B", 18)
    pdf.set_text_color(255, 249, 239)
    pdf.multi_cell(180, 9, pdf.safe(recipe.recipe_name), new_x="LMARGIN", new_y="NEXT")
    pdf.set_xy(15, 27)
    pdf.set_font(pdf.font_family_name, "I", 9)
    pdf.set_text_color(240, 223, 201)
    langs = ", ".join(recipe.detected_languages) if recipe.detected_languages else "Not detected"
    pdf.cell(
        0,
        5,
        pdf.safe(f"Source: {recipe.source_video_filename or 'N/A'}  |  Languages: {langs}"),
        new_x="LMARGIN",
        new_y="NEXT",
    )

    pdf.set_y(42)

    if recipe.family_story:
        pdf.set_font(pdf.font_family_name, "I", 10)
        pdf.set_text_color(92, 74, 58)
        pdf.multi_cell(0, 5.6, pdf.safe(recipe.family_story), new_x="LMARGIN", new_y="NEXT")
        pdf.ln(2)

    # Meta summary bar
    pdf.set_fill_color(245, 239, 228)
    pdf.set_font(pdf.font_family_name, "", 8.5)
    pdf.set_text_color(60, 48, 36)
    meta_text = (
        f"Prep time: {recipe.preparation_time}   |   Cook time: {recipe.cooking_time}   |   "
        f"Audio cues: {len(recipe.transparency.from_audio)}   |   "
        f"Visual cues: {len(recipe.transparency.from_video)}   |   "
        f"AI notes: {len(recipe.transparency.ai_inferred)}   |   "
        f"Unknown: {len(recipe.transparency.unknown)}"
    )
    pdf.multi_cell(0, 6, pdf.safe(meta_text), fill=True, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)

    # Ingredients
    _section_heading(pdf, "Ingredients (Preserving Original Expressions)")
    if not recipe.ingredients:
        pdf.set_font(pdf.font_family_name, "I", 9.5)
        pdf.cell(
            0,
            6,
            pdf.safe("No ingredients were extracted from the original evidence."),
            new_x="LMARGIN",
            new_y="NEXT",
        )
    else:
        for ing in recipe.ingredients:
            status = "Exact" if ing.quantity_specified else "Approximate / Unspecified"
            qty = ing.approximate_quantity or "Not specified"
            orig = f' ("{ing.original_expression}")' if ing.original_expression else ""
            pdf.set_font(pdf.font_family_name, "B", 9.5)
            pdf.set_text_color(43, 33, 24)
            line_title = f"- {ing.name}  [{ing.source.value.upper()} | {status}]"
            pdf.multi_cell(0, 5.2, pdf.safe(line_title), new_x="LMARGIN", new_y="NEXT")
            pdf.set_font(pdf.font_family_name, "", 8.8)
            pdf.set_text_color(85, 70, 56)
            detail = f"    Quantity: {qty}{orig}" + (f"  --  {ing.notes}" if ing.notes else "")
            pdf.multi_cell(0, 4.8, pdf.safe(detail), new_x="LMARGIN", new_y="NEXT")
            pdf.ln(0.8)

    # Steps
    _section_heading(pdf, "Step-by-Step Instructions (Original vs. AI Suggestion)")
    for step in recipe.steps:
        ts_str = ", ".join(format_timestamp(t) for t in step.source_timestamps[:2]) or "--:--"
        tags_str = ", ".join(t.value.upper() for t in step.source_tags)
        pdf.set_font(pdf.font_family_name, "B", 10.5)
        pdf.set_text_color(43, 33, 24)
        pdf.cell(0, 6, pdf.safe(f"Step {step.step_number}   [{ts_str}]   ({tags_str})"), new_x="LMARGIN", new_y="NEXT")

        # Original instruction box
        pdf.set_fill_color(235, 245, 238)
        pdf.set_font(pdf.font_family_name, "", 9.3)
        pdf.set_text_color(27, 56, 36)
        orig_text = f"ORIGINAL SPOKEN INSTRUCTION: {step.original_instruction or step.instruction}\nTiming: {step.duration_note}"
        pdf.multi_cell(0, 5.2, pdf.safe(orig_text), fill=True, new_x="LMARGIN", new_y="NEXT")

        # AI-inferred suggestion box
        if step.beginner_explanation:
            pdf.set_fill_color(246, 240, 250)
            pdf.set_font(pdf.font_family_name, "I", 9.0)
            pdf.set_text_color(66, 35, 87)
            ai_clean = step.beginner_explanation.replace("[MOCK AI]", "").strip()
            pdf.multi_cell(
                0,
                5.0,
                pdf.safe(f"AI-INFERRED BEGINNER SUGGESTION (not in original video): {ai_clean}"),
                fill=True,
                new_x="LMARGIN",
                new_y="NEXT",
            )
        pdf.ln(2.5)

    # Tips & Mistakes
    if recipe.grandmas_special_tips:
        _section_heading(pdf, "Original Cook's Tips (From Audio/Video)", r=31, g=91, b=53)
        _bullet_list(pdf, recipe.grandmas_special_tips)

    if recipe.beginner_explanations or recipe.common_mistakes:
        _section_heading(pdf, "AI-Inferred Beginner Notes & Common Mistakes", r=92, g=52, b=117)
        if recipe.beginner_explanations:
            _bullet_list(pdf, [e.replace("[MOCK AI]", "").strip() for e in recipe.beginner_explanations])
        if recipe.common_mistakes:
            _bullet_list(pdf, [f"Watch out: {m.replace('[MOCK AI]', '').strip()}" for m in recipe.common_mistakes])

    # Transparency summary
    _section_heading(pdf, "4-Way Transparency Ledger Summary", r=30, g=73, b=115)
    summary_lines = [
        f"From Audio (direct speech): {len(recipe.transparency.from_audio)} item(s)",
        f"From Video (visual frames): {len(recipe.transparency.from_video)} item(s)",
        f"AI-Inferred (suggestions): {len(recipe.transparency.ai_inferred)} item(s)",
        f"Unknown / Not Specified: {len(recipe.transparency.unknown)} item(s)",
    ]
    _bullet_list(pdf, summary_lines)

    out = pdf.output()
    return bytes(out) if isinstance(out, (bytes, bytearray)) else bytes(out.encode("latin-1"))
