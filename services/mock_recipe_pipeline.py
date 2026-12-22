"""Mock/local recipe generation pipeline for Andaaz Se (no AWS required).

This module transforms:
- `TranscriptResult` (from `LocalMockAudioProcessor`)
- `VideoExtractionResult` / `FrameObservation` list (from `VideoProcessor`)

into a schema-valid `StructuredRecipe` with strict separation between:
- Original spoken instructions (`EvidenceSource.AUDIO`)
- OpenCV-extracted visual cues (`EvidenceSource.VIDEO`)
- Mock AI-generated beginner suggestions (`EvidenceSource.AI_INFERRED`)
- Missing/unspecified details (`EvidenceSource.UNKNOWN`)

When AWS Bedrock + Strands Agents are integrated later, a cloud generator can
implement `RecipeGeneratorInterface` without changing the UI or schemas.
"""

from __future__ import annotations

import re
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

from pydantic import BaseModel, Field

from config.settings import get_settings
from models.schemas import (
    AnalysisJob,
    EvidenceSource,
    FrameObservation,
    IngredientItem,
    ProvenanceEntry,
    RecipeStep,
    StructuredRecipe,
    TranscriptResult,
    TranscriptSegment,
    TransparencyLedger,
)
from processing.audio_processor import (
    AudioProcessingOutput,
    AudioProcessorInterface,
    LocalMockAudioProcessor,
)
from processing.video_processor import (
    FrameExtractionConfig,
    VideoExtractionResult,
    VideoProcessor,
)
from services.storage_service import CookbookStorageService
from utils.helpers import (
    detect_approximate_expressions,
    format_timestamp,
    generate_job_id,
    sanitize_filename,
)
from utils.logging_utils import get_logger

logger = get_logger(__name__)


class LocalPipelineResult(BaseModel):
    """Complete bundle returned by a single local MVP analysis run."""

    job: AnalysisJob
    recipe: StructuredRecipe
    audio_output: AudioProcessingOutput
    video_result: Optional[VideoExtractionResult] = None
    frame_observations: List[FrameObservation] = Field(default_factory=list)
    saved_to_cookbook: bool = False
    is_mock_pipeline: bool = True


class RecipeGeneratorInterface(ABC):
    """Abstract contract for grounded recipe synthesis backends."""

    @abstractmethod
    def generate(
        self,
        transcript: TranscriptResult,
        frame_observations: List[FrameObservation],
        recipe_id: str,
        source_video_filename: Optional[str] = None,
        preset_key: Optional[str] = None,
        is_mock_transcript: bool = True,
        extra_warnings: Optional[List[str]] = None,
        custom_recipe_name: Optional[str] = None,
    ) -> StructuredRecipe:
        """Synthesize a StructuredRecipe grounded in transcript and frame observations."""


# Curated preset metadata for realistic demo recipes (with strict evidence separation).
PRESET_RECIPE_BLUEPRINTS: Dict[str, Dict[str, object]] = {
    "tadka_dal": {
        "recipe_name": "Dadi's Tadka Dal",
        "family_story": (
            "A comforting, everyday home-style yellow lentil dal tempered with ghee, cumin, onions, "
            "and tomatoes — preserved directly in the speaker's traditional 'andaaz se' style."
        ),
        "ingredients": [
            ("Toor dal (split pigeon peas)", "ek katori toor dal", "1 small bowl (~katori)", True, EvidenceSource.AUDIO, "Mentioned directly in the opening prep step."),
            ("Water", "thoda sa paani", "Not exactly specified", False, EvidenceSource.AUDIO, "No exact cup/ml ratio was stated in the transcript."),
            ("Turmeric (Haldi)", "chutki bhar haldi", "A pinch (approximate)", False, EvidenceSource.AUDIO, "Traditional pinch measurement preserved verbatim."),
            ("Salt", "swaad anusaar namak", "To taste", False, EvidenceSource.AUDIO, "Depends on family preference."),
            ("Ghee", "thoda sa ghee", "A little (approximate)", False, EvidenceSource.AUDIO, "No exact tablespoon count given."),
            ("Cumin seeds (Jeera)", "jeera", None, False, EvidenceSource.AUDIO, "Quantity not specified in original instruction."),
            ("Onion (Pyaz)", "kati hui pyaz", None, False, EvidenceSource.AUDIO, "Size/count of onions not stated."),
            ("Ginger-garlic", "adrak lahsun", None, False, EvidenceSource.AUDIO, "Form (paste vs chopped) and amount not specified."),
            ("Tomato", "ek tamatar", "1 tomato", True, EvidenceSource.AUDIO, "Count specified directly in spoken step."),
            ("Red chilli powder", "thoda sa laal mirch powder andaaz se", "A little, by judgment", False, EvidenceSource.AUDIO, "Explicitly approximate ('andaaz se')."),
            ("Fresh coriander leaves", "mutthi bhar hara dhaniya", "A handful (approximate)", False, EvidenceSource.AUDIO, "Traditional handful measure preserved."),
        ],
        "tips": [
            "\"Bilkul dadi ke style mein\" — keep the dish simple and let the fresh ghee-jeera tadka carry the aroma.",
            "\"Dhimi aanch par pakao\" — gentle heat helps the dal turn creamy without scorching the base.",
        ],
        "common_mistakes": [
            "[MOCK AI] Letting ghee smoke on high heat before adding cumin can burn the jeera in seconds and turn the tadka bitter.",
            "[MOCK AI] Adding red chilli powder directly to very hot oil without lowering heat can dull its color and scorch it.",
            "[MOCK AI] Skipping the onion browning stage leaves a sharp raw smell in the finished dal.",
        ],
        "beginner_explanations": [
            "[MOCK AI] 'Ek katori' refers to a small Indian steel bowl (roughly 120–180 ml depending on household) — consistency matters more than exact volume.",
            "[MOCK AI] 'Tadakna' (crackling) means the cumin seeds puff up, sizzle steadily, and release a nutty aroma before darkening.",
            "[MOCK AI] 'Masala oil chhod de' means thin shiny droplets of ghee separate along the edges of the onion-tomato paste, signaling cooked moisture.",
        ],
    },
    "aloo_gobi": {
        "recipe_name": "Nani's Sukhi Aloo Gobi",
        "family_story": (
            "A rustic, water-free dry stir-fry of cauliflower and potatoes roasted in mustard oil "
            "and aromatic whole spices — taught with visual cues instead of strict timers."
        ),
        "ingredients": [
            ("Cauliflower florets (Gobhi)", "gobhi ke florets medium cut", "Medium-cut florets (count unspecified)", False, EvidenceSource.AUDIO, "Cut size stated; weight/head count not specified."),
            ("Potatoes (Aloo)", "aalu bhi barabar kaat lo", "Cut evenly with gobhi", False, EvidenceSource.AUDIO, "No exact count or weight given."),
            ("Mustard oil (Sarson ka tel)", "thoda sa sarson ka tel", "A little (approximate)", False, EvidenceSource.AUDIO, "Exact volume not stated."),
            ("Asafoetida (Hing)", "chutki bhar hing", "A pinch (approximate)", False, EvidenceSource.AUDIO, "Traditional pinch cue preserved."),
            ("Cumin seeds (Jeera)", "jeera", None, False, EvidenceSource.AUDIO, "Quantity not specified."),
            ("Turmeric & Coriander powder", "haldi aur dhaniya powder swaad anusaar", "To taste / judgment", False, EvidenceSource.AUDIO, "Exact spoon measures missing."),
            ("Garam masala", "thoda sa garam masala", "A little (approximate)", False, EvidenceSource.AUDIO, "Added at the finish."),
            ("Dried fenugreek (Kasuri methi)", "kasuri methi haath se crush karke", "Unspecified amount", False, EvidenceSource.AUDIO, "Crushed between palms before sprinkling."),
        ],
        "tips": [
            "Cut potatoes and cauliflower to matching sizes so both finish softening together.",
            "Crush kasuri methi between your palms at the end to wake up its fragrance.",
        ],
        "common_mistakes": [
            "[MOCK AI] Skipping the smoking point of mustard oil leaves a pungent raw bite in the final sabzi.",
            "[MOCK AI] Adding water unnecessarily turns dry sukhi aloo gobi mushy instead of lightly charred.",
            "[MOCK AI] Stirring aggressively once cauliflower softens breaks the florets into mash.",
        ],
        "beginner_explanations": [
            "[MOCK AI] 'Dhuan aane do' means gently heating mustard oil until faint wisps of smoke appear, then lowering the flame slightly before adding spices.",
            "[MOCK AI] 'Halka brown' refers to light golden edges on the potatoes and cauliflower tips, showing caramelized flavor before steaming under a lid.",
        ],
    },
    "masala_chai": {
        "recipe_name": "Amma's Kadak Masala Chai",
        "family_story": (
            "Strong morning spiced tea built on crushed fresh ginger, green cardamom, and patience "
            "while simmering — guided by colour change and rising aroma."
        ),
        "ingredients": [
            ("Water", "ek cup paani", "1 cup", True, EvidenceSource.AUDIO, "Directly specified in original instruction."),
            ("Fresh ginger (Adrak)", "fresh adrak", "Unspecified amount", False, EvidenceSource.AUDIO, "Freshly crushed before boiling."),
            ("Green cardamom (Elaichi)", "2 elaichi", "2 pods", True, EvidenceSource.AUDIO, "Exact pod count specified."),
            ("Black tea leaves (Chai patti)", "chai patti andaaz se", "By judgment (approximate)", False, EvidenceSource.AUDIO, "Strength varies by family preference."),
            ("Milk (Doodh)", "doodh", None, False, EvidenceSource.AUDIO, "Ratio to water not stated in transcript."),
            ("Sugar (Cheeni)", "cheeni swaad anusaar", "To taste", False, EvidenceSource.AUDIO, "Sweetness left to taste."),
        ],
        "tips": [
            "Freshly crush the ginger right before starting so the bright juices stay vibrant.",
            "Let the decoction change colour before adding milk for a fuller body.",
        ],
        "common_mistakes": [
            "[MOCK AI] Stepping away while milk reaches a boil — chai foams up and boils over within seconds.",
            "[MOCK AI] Adding delicate spices or milk before ginger has simmered in water yields weaker aroma.",
        ],
        "beginner_explanations": [
            "[MOCK AI] 'Colour change hone do' means letting the water steep from clear to a deep amber-brown tea decoction before pouring milk.",
            "[MOCK AI] Simmering gently for 1–2 minutes after the first rise helps meld the tea tannins with milk fats smoothly.",
        ],
    },
}


# Keyword dictionary for transcript-aware extraction when user pastes custom text.
_INGREDIENT_KEYWORDS: List[Tuple[str, str]] = [
    (r"\btoor\s*dal\b|\bdal\b|\blentils?\b", "Dal / Lentils"),
    (r"\bghee\b", "Ghee"),
    (r"\bsarson\s*ka\s*tel\b|\bmustard\s*oil\b", "Mustard oil"),
    (r"\boil\b|\btel\b", "Cooking oil"),
    (r"\bbutter\b|\bmakkhan\b", "Butter"),
    (r"\bjeera\b|\bcumin\b", "Cumin seeds (Jeera)"),
    (r"\bhing\b|\basafoetida\b", "Asafoetida (Hing)"),
    (r"\bhaldi\b|\bturmeric\b", "Turmeric (Haldi)"),
    (r"\bnamak\b|\bsalt\b", "Salt"),
    (r"\b(?:laal|lal|red)\s*mirch\b|\bchilli\s*powder\b|\bchili\b", "Red chilli powder"),
    (r"\bgaram\s*masala\b", "Garam masala"),
    (r"\bdhaniya\s*powder\b|\bcoriander\s*powder\b", "Coriander powder"),
    (r"\bhara\s*dhaniya\b|\bcoriander\b|\bcilantro\b", "Fresh coriander"),
    (r"\bkasuri\s*methi\b", "Kasuri methi"),
    (r"\bpyaz\b|\bpyaaz\b|\bonions?\b", "Onion"),
    (r"\btamatar\b|\btomato(?:es)?\b", "Tomato"),
    (r"\badrak\b|\bginger\b", "Ginger"),
    (r"\blahsun\b|\bgarlic\b", "Garlic"),
    (r"\bpaani\b|\bpani\b|\bwater\b", "Water"),
    (r"\bdoodh\b|\bmilk\b", "Milk"),
    (r"\bcheeni\b|\bchini\b|\bsugar\b", "Sugar"),
    (r"\bchai\s*patti\b|\btea\s*leaves?\b", "Tea leaves"),
    (r"\belaichi\b|\bcardamom\b", "Cardamom (Elaichi)"),
    (r"\bgobhi\b|\bcauliflower\b", "Cauliflower (Gobhi)"),
    (r"\baalu\b|\baloo\b|\bpotato(?:es)?\b", "Potato (Aloo)"),
    (r"\bpaneer\b", "Paneer"),
    (r"\bchawal\b|\brice\b", "Rice"),
    (r"\bmatar\b|\bpeas\b", "Peas (Matar)"),
    (r"\bpalak\b|\bspinach\b", "Spinach (Palak)"),
    (r"\bcurd\b|\bdahi\b|\byogurt\b", "Curd / Yogurt"),
    (r"\bcream\b|\bmalai\b", "Cream / Malai"),
    (r"\bpepper\b|\bkaali\s*mirch\b", "Black pepper"),
    (r"\blemon\b|\bnimbu\b", "Lemon"),
]

_EXACT_QTY_RE = re.compile(
    r"\b(\d+(?:\.\d+)?(?:/\d+)?\s*(?:cup|cups|tbsp|tsp|tablespoon|teaspoon|gm|g|kg|ml|l|katori|piece|pieces|clove|cloves|pod|pods|elaichi|tamatar))\b",
    re.IGNORECASE,
)


def _extract_ingredients_from_transcript(segments: List[TranscriptSegment]) -> List[IngredientItem]:
    """Heuristic local extractor preserving exact spoken phrases without inventing measurements."""
    found: Dict[str, IngredientItem] = {}
    for seg in segments:
        text = seg.text
        lower = text.lower()
        for pattern, canonical in _INGREDIENT_KEYWORDS:
            if canonical in found:
                continue
            match = re.search(pattern, lower, flags=re.IGNORECASE)
            if not match:
                continue

            # Grab a tight local clause around the ingredient so neighboring spices'
            # approximate expressions (e.g. "jeera aur chutki bhar hing") do not bleed over.
            clause_start = 0
            for sep in re.finditer(r"[,.;:\-—]|\b(?:aur|and|phir|then|with|ke\s+saath)\b", lower[: match.start()]):
                clause_start = sep.end()
            clause_end = len(text)
            sep_after = re.search(
                r"[,.;:\-—]|\b(?:aur|and|phir|then|jab\s+tak|until|daal|dalo|garam|bhuno|pakao)\b",
                lower[match.end() :],
            )
            if sep_after:
                clause_end = match.end() + sep_after.start()

            start_i = max(clause_start, match.start() - 28)
            end_i = min(clause_end, match.end() + 20)
            excerpt = text[start_i:end_i].strip(" ,.;:-—") or match.group(0)

            qty_match = _EXACT_QTY_RE.search(excerpt)
            approx_phrases = detect_approximate_expressions(excerpt)

            if qty_match:
                qty_text = qty_match.group(1)
                qty_specified = True
                notes = f"Explicit quantity spoken around {format_timestamp(seg.start_time)}."
            elif approx_phrases:
                qty_text = f"Approximate ({', '.join(approx_phrases)})"
                qty_specified = False
                notes = "Approximate expression preserved verbatim; no exact measurement fabricated."
            else:
                qty_text = None
                qty_specified = False
                notes = "Mentioned without an explicit quantity in the spoken transcript."

            found[canonical] = IngredientItem(
                name=canonical,
                original_expression=excerpt,
                approximate_quantity=qty_text,
                quantity_specified=qty_specified,
                source=EvidenceSource.AUDIO,
                notes=notes,
            )
    return list(found.values())


def _build_beginner_explanation_for_step(text: str, approx_phrases: List[str]) -> str:
    """Create a clearly marked mock AI beginner tip grounded in the step text."""
    lower = text.lower()
    notes: List[str] = []

    if "ghee" in lower or "tel" in lower or "oil" in lower:
        notes.append("Heat the fat gently first; shimmering surface means it is ready without burning spices.")
    if "jeera" in lower or "tadak" in lower or "cumin" in lower:
        notes.append("Listen for a light sizzle/crackle rather than waiting for dark brown smoke.")
    if "pyaz" in lower or "onion" in lower or "colour change" in lower or "color change" in lower or "sunehra" in lower:
        notes.append("Look for translucent edges turning pale golden — stir occasionally so pieces brown evenly.")
    if "oil chhod" in lower or "masala" in lower:
        notes.append("Wait until the paste thickens slightly and small shiny droplets appear along the pan edge.")
    if "dhimi aanch" in lower or "simmer" in lower or "low" in lower:
        notes.append("Keep the burner on low-medium and stir once in a while to prevent sticking.")
    if "namak" in lower or "salt" in lower or "swaad anusaar" in lower:
        notes.append("Start conservatively with seasoning and taste near the end before adding more.")
    if "elaichi" in lower or "chai" in lower or "doodh" in lower:
        notes.append("Stay near the stove as milk mixtures foam up rapidly once they reach a boil.")
    if "kasuri methi" in lower or "dhaniya" in lower or "garnish" in lower:
        notes.append("Finishing herbs add fresh aroma best when added right after turning off the heat.")

    if approx_phrases and not notes:
        joined = ", ".join(f"'{p}'" for p in approx_phrases[:3])
        notes.append(f"The speaker uses judgment-based phrasing ({joined}); adjust slowly and rely on aroma/color cues.")
    elif not notes:
        notes.append("Follow the original cue closely and taste or check tenderness before moving to the next step.")

    return " ".join(notes)


def _match_observation_for_segment(
    seg: TranscriptSegment,
    observations: List[FrameObservation],
) -> Optional[FrameObservation]:
    """Find the closest OpenCV keyframe inside or nearest to a transcript segment."""
    if not observations:
        return None
    midpoint = (seg.start_time + seg.end_time) / 2.0
    in_range = [o for o in observations if seg.start_time - 1.5 <= o.timestamp_seconds <= seg.end_time + 1.5]
    pool = in_range if in_range else observations
    return min(pool, key=lambda o: abs(o.timestamp_seconds - midpoint))


def _infer_duration_note(text: str) -> str:
    """Return timing only if explicitly spoken; otherwise state it was not specified."""
    m = re.search(
        r"\b(\d+(?:\s*[-–to]+\s*\d+)?\s*(?:sec|secs|second|seconds|min|mins|minute|minutes|hr|hour|hours))\b",
        text,
        re.IGNORECASE,
    )
    if m:
        return f"Spoken timing cue: {m.group(1)}"
    lower = text.lower()
    if "jab tak" in lower or "until" in lower or "hone tak" in lower:
        return "Cue-based (no fixed clock time specified in original video)."
    return "Not specified in the original video."


class MockRecipeGenerator(RecipeGeneratorInterface):
    """Deterministic local recipe generator implementing full transparency tracking."""

    def generate(
        self,
        transcript: TranscriptResult,
        frame_observations: List[FrameObservation],
        recipe_id: str,
        source_video_filename: Optional[str] = None,
        preset_key: Optional[str] = None,
        is_mock_transcript: bool = True,
        extra_warnings: Optional[List[str]] = None,
        custom_recipe_name: Optional[str] = None,
    ) -> StructuredRecipe:
        warnings = list(extra_warnings or [])
        warnings.append(
            "Local mock recipe pipeline active: Amazon Bedrock and Strands Agents are NOT called. "
            "AI-inferred tips and beginner explanations are clearly labeled as [MOCK AI]."
        )

        clean_custom_name = (custom_recipe_name or "").strip() or None
        blueprint = PRESET_RECIPE_BLUEPRINTS.get(preset_key or "") if (is_mock_transcript and not clean_custom_name) else None

        if blueprint:
            recipe_name = str(blueprint["recipe_name"])
            family_story = str(blueprint["family_story"])
            ingredients = [
                IngredientItem(
                    name=item[0],
                    original_expression=item[1],
                    approximate_quantity=item[2],
                    quantity_specified=item[3],
                    source=item[4],
                    notes=item[5],
                )
                for item in blueprint["ingredients"]  # type: ignore[index]
            ]
            grandmas_tips = list(blueprint["tips"])  # type: ignore[arg-type]
            common_mistakes = list(blueprint["common_mistakes"])  # type: ignore[arg-type]
            beginner_explanations = list(blueprint["beginner_explanations"])  # type: ignore[arg-type]
        else:
            if clean_custom_name:
                recipe_name = clean_custom_name
            else:
                stem = Path(source_video_filename).stem if source_video_filename else "Family Recipe"
                clean_title = re.sub(r"[_-]+", " ", stem).strip().title() or "Family Recipe"
                recipe_name = f"Homemade {clean_title}"
            family_story = (
                "Captured from your uploaded cooking session and pasted transcript. "
                "Original spoken phrasing is kept intact alongside clearly labeled local mock guidance."
            )
            ingredients = _extract_ingredients_from_transcript(transcript.segments)
            grandmas_tips = [
                f"Preserved spoken cue: \"{seg.text}\""
                for seg in transcript.segments
                if seg.approximate_phrases
            ][:3]
            common_mistakes = [
                "[MOCK AI] Rushing heat-sensitive steps (like oil tempering or simmering) without checking visual cues first.",
                "[MOCK AI] Over-correcting approximate measurements ('thoda sa', 'swaad anusaar') all at once instead of adjusting gradually.",
            ]
            beginner_explanations = [
                "[MOCK AI] This recipe was structured locally using keyword and approximate-phrase parsing rather than a cloud LLM.",
                "[MOCK AI] When an instruction omits exact grams or minutes, check color, aroma, and texture cues before progressing.",
            ]

        steps: List[RecipeStep] = []
        visual_indicators: List[str] = []
        ledger = TransparencyLedger()

        for idx, seg in enumerate(transcript.segments, start=1):
            matched_obs = _match_observation_for_segment(seg, frame_observations)
            step_tags = [EvidenceSource.AUDIO]
            step_visuals: List[str] = []
            timestamps = [seg.start_time]

            if matched_obs:
                step_tags.append(EvidenceSource.VIDEO)
                step_visuals.extend(matched_obs.color_and_texture_cues[:2])
                if matched_obs.timestamp_seconds not in timestamps:
                    timestamps.append(matched_obs.timestamp_seconds)

            explanation = _build_beginner_explanation_for_step(seg.text, seg.approximate_phrases)
            step_tags.append(EvidenceSource.AI_INFERRED)

            duration_note = _infer_duration_note(seg.text)
            steps.append(
                RecipeStep(
                    step_number=idx,
                    original_instruction=seg.text,
                    instruction=seg.text,
                    duration_note=duration_note,
                    visual_indicators=step_visuals,
                    beginner_explanation=f"[MOCK AI] {explanation}",
                    source_tags=step_tags,
                    source_timestamps=sorted(timestamps),
                    contains_ai_inference=True,
                )
            )

            ledger.from_audio.append(
                ProvenanceEntry(
                    claim=f"Step {idx} spoken instruction",
                    source=EvidenceSource.AUDIO,
                    timestamp_seconds=seg.start_time,
                    evidence_excerpt=seg.text,
                )
            )
            ledger.ai_inferred.append(
                ProvenanceEntry(
                    claim=f"Step {idx} beginner explanation (mock AI)",
                    source=EvidenceSource.AI_INFERRED,
                    timestamp_seconds=seg.start_time,
                    evidence_excerpt=explanation,
                )
            )
            if "Not specified" in duration_note or "Cue-based" in duration_note:
                ledger.unknown.append(
                    ProvenanceEntry(
                        claim=f"Exact clock duration for Step {idx} was not specified",
                        source=EvidenceSource.UNKNOWN,
                        timestamp_seconds=seg.start_time,
                        evidence_excerpt=duration_note,
                    )
                )

        for obs in frame_observations:
            summary_text = obs.raw_summary or (
                obs.color_and_texture_cues[0] if obs.color_and_texture_cues else "Frame extracted"
            )
            visual_indicators.append(f"[{format_timestamp(obs.timestamp_seconds)}] {summary_text}")
            ledger.from_video.append(
                ProvenanceEntry(
                    claim=f"OpenCV keyframe observation (#{obs.frame_index})",
                    source=EvidenceSource.VIDEO,
                    timestamp_seconds=obs.timestamp_seconds,
                    evidence_excerpt=summary_text,
                )
            )

        for ing in ingredients:
            if not ing.quantity_specified:
                ledger.unknown.append(
                    ProvenanceEntry(
                        claim=f"Exact measurement missing for '{ing.name}'",
                        source=EvidenceSource.UNKNOWN,
                        evidence_excerpt=ing.original_expression or "No quantity stated",
                    )
                )

        for tip in common_mistakes:
            ledger.ai_inferred.append(
                ProvenanceEntry(
                    claim="Potential beginner mistake (mock AI)",
                    source=EvidenceSource.AI_INFERRED,
                    evidence_excerpt=tip,
                )
            )

        if not ingredients:
            ledger.unknown.append(
                ProvenanceEntry(
                    claim="No recognizable ingredients were parsed from the provided transcript",
                    source=EvidenceSource.UNKNOWN,
                    evidence_excerpt="Add more explicit ingredient names in the transcript panel to refine extraction.",
                )
            )

        return StructuredRecipe(
            recipe_id=recipe_id,
            recipe_name=recipe_name,
            family_story=family_story,
            ingredients=ingredients,
            preparation_time="Not specified in the original video.",
            cooking_time="Not specified in the original video.",
            steps=steps,
            visual_cooking_indicators=visual_indicators,
            grandmas_special_tips=grandmas_tips,
            common_mistakes=common_mistakes,
            beginner_explanations=beginner_explanations,
            transparency=ledger,
            detected_languages=transcript.detected_languages,
            source_video_filename=source_video_filename,
            source_video_s3_uri=None,
            analysis_warnings=warnings,
        )


class LocalPipelineOrchestrator:
    """Runs the complete local MVP pipeline end-to-end with zero AWS calls."""

    def __init__(
        self,
        video_processor: Optional[VideoProcessor] = None,
        audio_processor: Optional[AudioProcessorInterface] = None,
        recipe_generator: Optional[RecipeGeneratorInterface] = None,
        storage_service: Optional[CookbookStorageService] = None,
    ) -> None:
        self.settings = get_settings()
        self.settings.ensure_local_dirs()
        self.uploads_dir = self.settings.local_data_dir / "uploads"
        self.uploads_dir.mkdir(parents=True, exist_ok=True)
        self.video_processor = video_processor or VideoProcessor()
        self.audio_processor = audio_processor or LocalMockAudioProcessor()
        self.recipe_generator = recipe_generator or MockRecipeGenerator()
        self.storage_service = storage_service or CookbookStorageService()

    def save_uploaded_video(self, filename: str, file_bytes: bytes, job_id: str) -> Path:
        """Persist uploaded video bytes safely inside data/uploads/<job_id>/."""
        safe_name = sanitize_filename(filename)
        run_dir = self.uploads_dir / job_id
        run_dir.mkdir(parents=True, exist_ok=True)
        target = run_dir / safe_name
        target.write_bytes(file_bytes)
        return target

    def run(
        self,
        video_path: Optional[Path | str] = None,
        video_filename: Optional[str] = None,
        enable_visual_analysis: bool = True,
        frame_config: Optional[FrameExtractionConfig] = None,
        custom_transcript: Optional[str] = None,
        preset_key: Optional[str] = "tadka_dal",
        custom_recipe_name: Optional[str] = None,
        language_options: Optional[List[str]] = None,
        extract_wav: bool = False,
        auto_save: bool = False,
        progress_callback: Optional[Callable[[float, str], None]] = None,
    ) -> LocalPipelineResult:
        """Execute validation -> OpenCV frames -> local audio -> mock recipe synthesis."""
        job_id = generate_job_id("andaaz")
        display_filename = video_filename or (Path(video_path).name if video_path else f"{preset_key or 'demo'}_preset.mp4")

        job = AnalysisJob(
            job_id=job_id,
            filename=display_filename,
            s3_uri=None,
            language_mode="multi" if (language_options and len(language_options) > 1) else "single",
            status="RUNNING",
        )

        video_result: Optional[VideoExtractionResult] = None
        frame_observations: List[FrameObservation] = []
        duration_seconds = 60.0
        extra_warnings: List[str] = []

        try:
            # Stage 1: Modular OpenCV frame extraction
            if video_path is not None and enable_visual_analysis:
                if progress_callback:
                    progress_callback(0.10, "Running modular OpenCV frame extraction...")
                processor = VideoProcessor(frame_config) if frame_config else self.video_processor
                video_result = processor.extract_keyframes(
                    video_path=video_path,
                    job_id=job_id,
                    progress_callback=(
                        (lambda frac, msg: progress_callback(0.10 + frac * 0.40, msg))
                        if progress_callback
                        else None
                    ),
                )
                duration_seconds = max(10.0, video_result.metadata.duration_seconds)
                frame_observations = video_result.to_frame_observations()
                extra_warnings.extend(video_result.extraction_warnings)
            elif video_path is not None and not enable_visual_analysis:
                if progress_callback:
                    progress_callback(0.25, "Validating video metadata (visual extraction disabled)...")
                processor = VideoProcessor(frame_config) if frame_config else self.video_processor
                meta = processor.validate_video(video_path)
                duration_seconds = max(10.0, meta.duration_seconds)
                extra_warnings.append("Visual frame extraction was turned off for this run.")
            else:
                if progress_callback:
                    progress_callback(0.20, "Running in recipe preset demo mode (no video uploaded)...")
                extra_warnings.append("No video file uploaded — generated from selected local demo preset.")

            # Stage 2: Local audio processing interface
            if progress_callback:
                progress_callback(0.55, "Running local audio-processing interface...")
            audio_output = self.audio_processor.transcribe(
                video_path=video_path,
                duration_seconds=duration_seconds,
                language_options=language_options or ["hi-IN", "en-IN"],
                job_id=job_id,
                custom_transcript=custom_transcript,
                preset_key=preset_key,
                extract_wav=extract_wav,
            )
            extra_warnings.extend(audio_output.warnings)

            # Stage 3: Mock grounded recipe generation
            if progress_callback:
                progress_callback(0.78, "Synthesizing structured recipe with transparency ledger...")
            recipe = self.recipe_generator.generate(
                transcript=audio_output.transcript,
                frame_observations=frame_observations,
                recipe_id=job_id,
                source_video_filename=display_filename,
                preset_key=preset_key,
                is_mock_transcript=audio_output.is_mock_transcript,
                extra_warnings=extra_warnings,
                custom_recipe_name=custom_recipe_name,
            )

            # Stage 4: Optional local JSON cookbook save
            saved = False
            if auto_save:
                if progress_callback:
                    progress_callback(0.92, "Saving recipe to local cookbook...")
                self.storage_service.save_recipe(recipe)
                saved = True

            job.status = "COMPLETED"
            if progress_callback:
                progress_callback(1.0, "Analysis complete!")

            return LocalPipelineResult(
                job=job,
                recipe=recipe,
                audio_output=audio_output,
                video_result=video_result,
                frame_observations=frame_observations,
                saved_to_cookbook=saved,
                is_mock_pipeline=True,
            )

        except Exception as exc:
            job.status = "FAILED"
            job.error_message = str(exc)
            logger.exception("Local pipeline failed for %s: %s", display_filename, exc)
            raise
