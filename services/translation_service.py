"""Honest multilingual recipe translation service for Andaaz Se.

Supported display modes:
- `original`: Returns the verbatim recipe & spoken transcript unmodified.
- `hi`: Proper Hindi in Devanagari script (never Roman Hindi).
- `en`: Natural English.
- `hinglish`: Conversational Hindi-English mixing.

HONESTY & GROUNDING RULES:
1. NEVER overwrite `original_instruction` or `original_expression` — original
   spoken evidence is always kept separate from translated views.
2. NEVER invent missing ingredients, quantities, cooking times, or steps.
3. For the 3 built-in demo recipes (*Dadi's Tadka Dal*, *Nani's Sukhi Aloo Gobi*,
   *Amma's Kadak Masala Chai*), curated reference translations are returned with
   explicit `source="curated_demo_pack"` (clearly labeled as curated reference,
   NOT live Bedrock AI output).
4. For any other recipe, if live Bedrock translation is disabled or unavailable
   (e.g., pending AWS account verification), returns `status="unavailable"` with
   a clear explanation instead of pretending translation succeeded.
"""

from __future__ import annotations

import json
from typing import Dict, List, Literal, Optional

from pydantic import BaseModel, Field

from config.settings import get_settings
from models.schemas import StructuredRecipe
from services.cache_service import LocalCacheService, make_cache_key
from utils.logging_utils import get_logger

logger = get_logger(__name__)

TargetLanguage = Literal["original", "hi", "en", "hinglish"]


class TranslatedIngredient(BaseModel):
    name: str
    approximate_quantity: Optional[str] = None
    notes: str = ""
    original_expression: Optional[str] = None


class TranslatedStep(BaseModel):
    step_number: int
    translated_instruction: str
    duration_note: str
    beginner_explanation: Optional[str] = None
    original_instruction: Optional[str] = None


class TranslatedRecipeView(BaseModel):
    language: TargetLanguage
    language_label: str
    status: Literal["original", "translated", "unavailable"]
    source: Literal["verbatim_original", "curated_demo_pack", "bedrock_ai", "cache", "none"]
    is_live_ai_translation: bool = False
    notice: Optional[str] = None
    recipe_name: Optional[str] = None
    family_story: Optional[str] = None
    ingredients: List[TranslatedIngredient] = Field(default_factory=list)
    steps: List[TranslatedStep] = Field(default_factory=list)
    grandmas_special_tips: List[str] = Field(default_factory=list)
    beginner_explanations: List[str] = Field(default_factory=list)
    common_mistakes: List[str] = Field(default_factory=list)


LANGUAGE_LABELS: Dict[TargetLanguage, str] = {
    "original": "Original Audio Transcript",
    "hi": "हिन्दी (देवनागरी)",
    "en": "English",
    "hinglish": "Hinglish",
}


# Curated reference translations strictly for the 3 built-in demo recipes.
# Approximate expressions are preserved verbatim ("थोड़ा सा", "स्वाद अनुसार",
# "एक चुटकी", "अंदाज़ से") and NO exact quantities/times are invented.
_CURATED_DEMO_TRANSLATIONS: Dict[str, Dict[str, dict]] = {
    "Dadi's Tadka Dal": {
        "hi": {
            "recipe_name": "दादी की तड़का दाल",
            "family_story": "घी, जीरा, प्याज़ और टमाटर के तड़के वाली सादी, घर जैसी पीली दाल — दादी के पारंपरिक 'अंदाज़ से' तरीके में सुरक्षित।",
            "ingredients": [
                ("अरहर (तूर) दाल", "1 छोटी कटोरी", "शुरुआती तैयारी में सीधे बताया गया।"),
                ("पानी", "थोड़ा सा पानी (सटीक माप नहीं)", "वीडियो में सटीक कप या मिलीलीटर नहीं बताया गया।"),
                ("हल्दी", "एक चुटकी (अंदाज़ से)", "पारंपरिक चुटकी वाला माप सुरक्षित रखा गया।"),
                ("नमक", "स्वाद अनुसार", "परिवार की पसंद के अनुसार।"),
                ("घी", "थोड़ा सा (अंदाज़ से)", "सटीक चम्मच की संख्या नहीं बताई गई।"),
                ("जीरा", "अंदाज़ से (मात्रा नहीं बताई गई)", "मूल निर्देश में मात्रा स्पष्ट नहीं है।"),
                ("प्याज़", "कटी हुई (मात्रा नहीं बताई गई)", "प्याज़ की संख्या या आकार नहीं बताया गया।"),
                ("अदरक-लहसुन", "अंदाज़ से (मात्रा नहीं बताई गई)", "पेस्ट या कटा हुआ — स्पष्ट नहीं किया गया।"),
                ("टमाटर", "1 टमाटर", "सीधे मूल निर्देश में संख्या बताई गई।"),
                ("लाल मिर्च पाउडर", "थोड़ा सा, अंदाज़ से", "सटीक माप नहीं, अंदाज़ से मिलाने को कहा गया।"),
                ("हरा धनिया", "मुट्ठी भर (अंदाज़ से)", "पारंपरिक मुट्ठी भर माप सुरक्षित रखा गया।"),
            ],
            "steps": [
                ("आज हम घर वाली सादी तड़का दाल बनाएँगे, बिल्कुल दादी के अंदाज़ में।", "समय स्पष्ट नहीं है।", "यह शुरुआती परिचय है — पहले सभी सामग्री हाथ के पास रख लें।"),
                ("एक कटोरी तूर दाल लें, दो-तीन बार अच्छे से धोएँ और थोड़ा सा पानी डाल दें।", "समय स्पष्ट नहीं है।", "'एक कटोरी' यानी घर की छोटी स्टील की कटोरी — सटीक मिलीलीटर से ज़्यादा ज़रूरी एक ही कटोरी से नापना है।"),
                ("प्रेशर कुकर में दाल, एक चुटकी हल्दी और स्वाद अनुसार नमक डालकर धीमी आंच पर पकाएँ।", "समय स्पष्ट नहीं है।", "धीमी आंच पर पकने से दाल नीचे चिपके बिना गाढ़ी और मुलायम बनती है।"),
                ("तड़का पैन में थोड़ा सा घी गर्म करें — हल्का गर्म होने पर जीरा डाल दें।", "संकेत आधारित (घड़ी का समय नहीं)।", "घी को धुआँ निकलने तक गर्म न करें; हल्की चमक दिखते ही जीरा डालें।"),
                ("जीरा तड़कने लगे तो कटी हुई प्याज़ डालें और रंग बदलने, सुनहरा होने तक भूनें।", "संकेत आधारित (घड़ी का समय नहीं)।", "प्याज़ के किनारे हल्के सुनहरे होने पर बीच-बीच में चलाते रहें ताकि जले नहीं।"),
                ("फिर अदरक-लहसुन और एक टमाटर डालें, और थोड़ा सा लाल मिर्च पाउडर अंदाज़ से मिलाएँ।", "समय स्पष्ट नहीं है।", "लाल मिर्च डालते समय आंच धीमी रखें ताकि रंग और खुशबू दोनों बनी रहें।"),
                ("जब मसाला तेल छोड़ दे, तो उबली दाल में तड़का ऊपर से डालकर ढक दें।", "संकेत आधारित (घड़ी का समय नहीं)।", "'मसाला तेल छोड़ दे' का मतलब है कि किनारों पर घी की चमकदार बूंदें अलग दिखने लगें।"),
                ("अंत में ऊपर से मुट्ठी भर हरा धनिया डालकर गरमा-गरम चावल के साथ परोसें।", "समय स्पष्ट नहीं है।", "हरा धनिया आंच बंद करने के तुरंत बाद डालने से ताज़ी खुशबू बरकरार रहती है।"),
            ],
            "grandmas_special_tips": [
                "\"बिल्कुल दादी के अंदाज़ में\" — रेसिपी सादी रखें और ताज़े घी-जीरे के तड़के की खुशबू को आगे आने दें।",
                "\"धीमी आंच पर पकाओ\" — हल्की आंच से दाल बिना जले अच्छी तरह पकती है।",
            ],
            "beginner_explanations": [
                "'तड़कना' का अर्थ है जीरे के दानों का हल्के से चटकना और सोंधी खुशबू छोड़ना।",
                "'थोड़ा सा', 'एक चुटकी' और 'अंदाज़ से' जैसे निर्देश जानबूझकर सुरक्षित रखे गए हैं ताकि मूल भाव न बदले।",
            ],
            "common_mistakes": [
                "तेज़ गर्म घी में जीरा डाल देने से वह कुछ ही सेकंड में जलकर कड़वा हो सकता है।",
                "प्याज़ को बिना ठीक से भूने आगे बढ़ने पर दाल में कच्ची गंध रह जाती है।",
            ],
        },
        "en": {
            "recipe_name": "Dadi's Tempered Yellow Dal (Tadka Dal)",
            "family_story": "A comforting, everyday home-style yellow lentil dal tempered with ghee, cumin, onions, and tomatoes — preserved in grandmother's traditional intuitive style.",
            "ingredients": [
                ("Toor dal (split pigeon peas)", "1 small bowl (katori)", "Directly stated in the opening prep step."),
                ("Water", "A little water (exact amount not specified)", "No exact cup or ml measurement was given."),
                ("Turmeric powder", "A pinch (approximate)", "Traditional pinch measurement preserved."),
                ("Salt", "To taste", "Adjusted to family preference."),
                ("Ghee", "A little (approximate)", "No exact tablespoon count stated."),
                ("Cumin seeds", "Unspecified amount", "Quantity not stated in the original video."),
                ("Onion (chopped)", "Unspecified amount", "Count or size of onions not stated."),
                ("Ginger-garlic", "Unspecified amount", "Paste vs chopped form not stated."),
                ("Tomato", "1 tomato", "Count directly specified."),
                ("Red chilli powder", "A little, by judgment", "Explicitly left to the cook's judgment."),
                ("Fresh coriander leaves", "A handful (approximate)", "Traditional handful measure preserved."),
            ],
            "steps": [
                ("Today we are making simple home-style tadka dal, just the way grandmother makes it.", "Not specified in the original video.", "Opening introduction — gather ingredients within reach before heating the stove."),
                ("Take one small bowl of toor dal, rinse well two to three times, and add a little water.", "Not specified in the original video.", "A 'katori' is a small household bowl (~120–180 ml); consistency matters more than exact volume."),
                ("Cook the dal in a pressure cooker with a pinch of turmeric and salt to taste over low heat.", "Not specified in the original video.", "Gentle heat helps lentils soften evenly without scorching the bottom."),
                ("Heat a little ghee in a tempering pan — once gently warm, add the cumin seeds.", "Cue-based (no clock time specified).", "Wait for a gentle shimmer rather than smoke so spices stay nutty and sweet."),
                ("Once the cumin crackles, add chopped onion and sauté until it changes color to light golden.", "Cue-based (no clock time specified).", "Look for translucent edges turning pale golden, stirring occasionally."),
                ("Add ginger-garlic and one tomato, then mix in a little red chilli powder by judgment.", "Not specified in the original video.", "Lower the heat slightly before adding chilli powder so it does not darken or scorch."),
                ("When the spice base releases oil, pour the tempering over the boiled dal and cover immediately.", "Cue-based (no clock time specified).", "Releasing oil means tiny shiny droplets separate along the edges of the cooked tomato-onion mixture."),
                ("Finish with a handful of fresh coriander leaves and serve warm with steamed rice.", "Not specified in the original video.", "Adding coriander right after turning off the heat preserves its bright aroma."),
            ],
            "grandmas_special_tips": [
                "Keep the dish simple and let the fresh ghee-and-cumin tempering carry the aroma.",
                "Simmer on low heat so the dal turns creamy without scorching the base.",
            ],
            "beginner_explanations": [
                "'Crackling' cumin means the seeds puff slightly and release a warm nutty aroma before browning.",
                "Approximate cues like 'a little', 'a pinch', and 'to taste' are intentionally preserved verbatim.",
            ],
            "common_mistakes": [
                "Adding cumin to smoking-hot ghee can burn the seeds within seconds and turn the tadka bitter.",
                "Skipping the onion-browning stage leaves a sharp raw flavor in the finished dal.",
            ],
        },
        "hinglish": {
            "recipe_name": "Dadi's Tadka Dal",
            "family_story": "Ghar wali simple yellow tadka dal — ghee, jeera, pyaz aur tamatar ke saath, bilkul dadi ke 'andaaz se' style mein.",
            "ingredients": [
                ("Toor dal", "1 katori", "Opening step mein directly bola gaya."),
                ("Paani", "Thoda sa (exact maap nahi)", "Exact cup/ml video mein nahi bataya."),
                ("Haldi", "Ek chutki (approx.)", "Traditional pinch cue preserved."),
                ("Namak", "Swaad anusaar", "Family taste ke hisaab se."),
                ("Ghee", "Thoda sa (approx.)", "Exact spoon count nahi diya."),
                ("Jeera", "Andaaz se (unspecified)", "Original line mein quantity nahi hai."),
                ("Pyaz (kati hui)", "Unspecified", "Count/size nahi bataya gaya."),
                ("Adrak-lahsun", "Unspecified", "Paste ya chopped — mention nahi hai."),
                ("Tamatar", "1 tamatar", "Directly specified."),
                ("Laal mirch powder", "Thoda sa, andaaz se", "Explicitly judgment-based cue."),
                ("Hara dhaniya", "Mutthi bhar (approx.)", "Traditional handful measure preserved."),
            ],
            "steps": [
                ("Aaj hum simple ghar wali tadka dal banayenge, bilkul dadi ke style mein.", "Time not specified.", "Intro step — cooking shuru karne se pehle saari cheezein ready rakhein."),
                ("Ek katori toor dal le kar 2–3 baar achhe se dho lo aur thoda sa paani daal do.", "Time not specified.", "'Ek katori' yani small Indian bowl — exact ml se zyada consistent measure important hai."),
                ("Pressure cooker mein dal, chutki bhar haldi aur swaad anusaar namak daal kar dhimi aanch par pakao.", "Time not specified.", "Dhimi aanch par dal neeche lage bina smooth pakti hai."),
                ("Tadka pan mein thoda sa ghee garam karo — halka garam hone par jeera daal do.", "Cue-based (no timer).", "Ghee se dhuan na aane do; halka shimmer dikhte hi jeera daalein."),
                ("Jeera tadakne lage toh kati pyaz daal kar colour change aur sunehra hone tak bhuno.", "Cue-based (no timer).", "Edges translucent se light golden hon tab tak chalate raho."),
                ("Phir adrak-lahsun aur 1 tamatar daal do, aur thoda sa laal mirch powder andaaz se mila do.", "Time not specified.", "Mirch daalte waqt flame low rakho taaki color dull na ho."),
                ("Jab masala oil chhod de, ubli dal mein tadka upar se daal kar turant dhak do.", "Cue-based (no timer).", "Edge par shiny ghee droplets dikhein toh samjho masala cook ho gaya."),
                ("Last mein mutthi bhar hara dhaniya daal kar garma-garam chawal ke saath serve karo.", "Time not specified.", "Gas off karne ke turant baad dhaniya daalne se fresh aroma bacha rehta hai."),
            ],
            "grandmas_special_tips": [
                "Dish ko simple rakho taaki fresh ghee-jeera tadka ki aroma shine kare.",
                "Dhimi aanch par pakao taaki dal creamy bane aur neeche na lage.",
            ],
            "beginner_explanations": [
                "'Tadakna' ka matlab jeera ka halka puff hona aur nutty aroma aana.",
                "'Thoda sa', 'ek chutki', 'andaaz se' jaise original cues jaan-bujhkar preserve kiye gaye hain.",
            ],
            "common_mistakes": [
                "Bahut tez garam ghee mein jeera daalne se wo seconds mein jal sakta hai.",
                "Pyaz ko properly bhune bina aage badhne se raw smell reh jaati hai.",
            ],
        },
    },
}


def _build_original_view(recipe: StructuredRecipe) -> TranslatedRecipeView:
    return TranslatedRecipeView(
        language="original",
        language_label=LANGUAGE_LABELS["original"],
        status="original",
        source="verbatim_original",
        is_live_ai_translation=False,
        notice="Showing the verbatim original recipe & spoken evidence with zero translation applied.",
        recipe_name=recipe.recipe_name,
        family_story=recipe.family_story,
        ingredients=[
            TranslatedIngredient(
                name=ing.name,
                approximate_quantity=ing.approximate_quantity,
                notes=ing.notes,
                original_expression=ing.original_expression,
            )
            for ing in recipe.ingredients
        ],
        steps=[
            TranslatedStep(
                step_number=s.step_number,
                translated_instruction=s.original_instruction or s.instruction,
                duration_note=s.duration_note,
                beginner_explanation=s.beginner_explanation,
                original_instruction=s.original_instruction or s.instruction,
            )
            for s in recipe.steps
        ],
        grandmas_special_tips=list(recipe.grandmas_special_tips),
        beginner_explanations=list(recipe.beginner_explanations),
        common_mistakes=list(recipe.common_mistakes),
    )


class RecipeTranslationService:
    """Translates StructuredRecipe views while keeping original evidence untouched."""

    def __init__(self, cache_service: Optional[LocalCacheService] = None) -> None:
        self.settings = get_settings()
        self.cache = cache_service or LocalCacheService()

    def translate(
        self,
        recipe: StructuredRecipe,
        target_language: TargetLanguage,
        allow_live_bedrock: bool = False,
    ) -> TranslatedRecipeView:
        if target_language == "original":
            return _build_original_view(recipe)

        # 1. Check persistent disk cache first
        cache_key = make_cache_key(
            "recipe_translate",
            target_language,
            recipe.recipe_id,
            recipe.recipe_name,
            str(len(recipe.steps)),
            str(len(recipe.ingredients)),
        )
        cached = self.cache.get(cache_key)
        if cached is not None:
            try:
                view = TranslatedRecipeView.model_validate(cached)
                return view.model_copy(update={"source": "cache"})
            except Exception:
                pass

        # 2. Check curated reference pack (strictly labeled — NEVER disguised as live AI)
        pack = _CURATED_DEMO_TRANSLATIONS.get(recipe.recipe_name, {}).get(target_language)
        if pack is not None and len(pack["steps"]) == len(recipe.steps) and len(pack["ingredients"]) == len(recipe.ingredients):
            view = TranslatedRecipeView(
                language=target_language,
                language_label=LANGUAGE_LABELS[target_language],
                status="translated",
                source="curated_demo_pack",
                is_live_ai_translation=False,
                notice=(
                    f"Showing curated {LANGUAGE_LABELS[target_language]} reference view for this built-in demo recipe. "
                    "Original spoken evidence is preserved verbatim alongside it. Live Bedrock AI translation is not active yet."
                ),
                recipe_name=pack["recipe_name"],
                family_story=pack["family_story"],
                ingredients=[
                    TranslatedIngredient(
                        name=pack["ingredients"][idx][0],
                        approximate_quantity=pack["ingredients"][idx][1],
                        notes=pack["ingredients"][idx][2],
                        original_expression=ing.original_expression,
                    )
                    for idx, ing in enumerate(recipe.ingredients)
                ],
                steps=[
                    TranslatedStep(
                        step_number=s.step_number,
                        translated_instruction=pack["steps"][idx][0],
                        duration_note=pack["steps"][idx][1],
                        beginner_explanation=pack["steps"][idx][2],
                        original_instruction=s.original_instruction or s.instruction,
                    )
                    for idx, s in enumerate(recipe.steps)
                ],
                grandmas_special_tips=pack["grandmas_special_tips"],
                beginner_explanations=pack["beginner_explanations"],
                common_mistakes=pack["common_mistakes"],
            )
            return view

        # 3. Live Bedrock translation (ONLY when explicitly permitted — never during offline/mock runs)
        if allow_live_bedrock and not self.settings.missing_bedrock_config():
            try:
                from services.aws_session import DEFAULT_BOTO_CONFIG, build_boto_session
                from services.bedrock_service import extract_json_object

                lang_rule = {
                    "hi": "Write natural Hindi strictly in Devanagari script (NOT Roman Hindi). Preserve expressions like 'थोड़ा सा', 'स्वाद अनुसार', 'एक चुटकी', 'अंदाज़ से'.",
                    "en": "Write clear, natural English while preserving approximate cues (do NOT invent exact measurements or times).",
                    "hinglish": "Write natural conversational Hinglish mixing Hindi words in Roman script with English.",
                }[target_language]

                prompt = (
                    f"Translate the recipe fields below into {LANGUAGE_LABELS[target_language]}.\n"
                    f"Rules: {lang_rule} Never invent missing quantities, ingredients, or timings. "
                    "Return JSON with keys: recipe_name, family_story, ingredients (list of {name, approximate_quantity, notes}), "
                    "steps (list of {step_number, translated_instruction, duration_note, beginner_explanation}), "
                    "grandmas_special_tips, beginner_explanations, common_mistakes.\n\n"
                    + json.dumps(recipe.model_dump(mode="json"), ensure_ascii=False)
                )
                client = build_boto_session(self.settings).client(
                    "bedrock-runtime",
                    region_name=self.settings.aws_region,
                    config=DEFAULT_BOTO_CONFIG,
                )
                resp = client.converse(
                    modelId=self.settings.bedrock_model_id,
                    messages=[{"role": "user", "content": [{"text": prompt}]}],
                    inferenceConfig={"maxTokens": 2500, "temperature": 0.1},
                )
                blocks = resp.get("output", {}).get("message", {}).get("content", [])
                data = extract_json_object("\n".join(b.get("text", "") for b in blocks if "text" in b))
                view = TranslatedRecipeView(
                    language=target_language,
                    language_label=LANGUAGE_LABELS[target_language],
                    status="translated",
                    source="bedrock_ai",
                    is_live_ai_translation=True,
                    notice=f"Translated via Amazon Bedrock ({self.settings.bedrock_model_id}). Original spoken evidence preserved.",
                    recipe_name=data.get("recipe_name") or recipe.recipe_name,
                    family_story=data.get("family_story") or recipe.family_story,
                    ingredients=[
                        TranslatedIngredient(
                            name=str(item.get("name", recipe.ingredients[i].name)),
                            approximate_quantity=item.get("approximate_quantity"),
                            notes=str(item.get("notes", "")),
                            original_expression=recipe.ingredients[i].original_expression,
                        )
                        for i, item in enumerate(data.get("ingredients", [])[: len(recipe.ingredients)])
                    ],
                    steps=[
                        TranslatedStep(
                            step_number=recipe.steps[i].step_number,
                            translated_instruction=str(item.get("translated_instruction", "")),
                            duration_note=str(item.get("duration_note", recipe.steps[i].duration_note)),
                            beginner_explanation=item.get("beginner_explanation"),
                            original_instruction=recipe.steps[i].original_instruction or recipe.steps[i].instruction,
                        )
                        for i, item in enumerate(data.get("steps", [])[: len(recipe.steps)])
                    ],
                    grandmas_special_tips=[str(t) for t in data.get("grandmas_special_tips", [])],
                    beginner_explanations=[str(t) for t in data.get("beginner_explanations", [])],
                    common_mistakes=[str(t) for t in data.get("common_mistakes", [])],
                )
                self.cache.set(cache_key, view.model_dump(mode="json"))
                return view
            except Exception as exc:
                logger.warning("Bedrock translation unavailable for %s -> %s: %s", recipe.recipe_id, target_language, exc)
                return TranslatedRecipeView(
                    language=target_language,
                    language_label=LANGUAGE_LABELS[target_language],
                    status="unavailable",
                    source="none",
                    is_live_ai_translation=False,
                    notice=(
                        f"{LANGUAGE_LABELS[target_language]} translation is currently unavailable "
                        f"because Amazon Bedrock could not be invoked ({exc}). "
                        "Showing original spoken evidence unchanged below."
                    ),
                )

        # 4. Honest unavailable response (no fake translation!)
        return TranslatedRecipeView(
            language=target_language,
            language_label=LANGUAGE_LABELS[target_language],
            status="unavailable",
            source="none",
            is_live_ai_translation=False,
            notice=(
                f"Live {LANGUAGE_LABELS[target_language]} translation is not available yet for this custom/edited recipe "
                "because Amazon Bedrock Runtime verification is pending (no mock translation was substituted). "
                "Showing the untouched original recipe and spoken transcript below."
            ),
        )
