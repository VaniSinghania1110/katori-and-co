import { useEffect, useMemo, useRef, useState } from 'react';
import { Link, useLocation, useNavigate, useParams } from 'react-router-dom';
import { AnimatePresence, motion, useReducedMotion } from 'framer-motion';
import {
  AlertTriangle,
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  Globe,
  Loader2,
  Pause,
  Play,
  RotateCcw,
  Sparkles,
  Upload,
  Zap,
} from 'lucide-react';
import { api } from '../api/client';
import { KadhaiSvg } from '../components/utensils/KadhaiSvg';
import { TasteRescueFab } from '../components/utensils/TasteRescueFab';
import { getRecipeBySlug, KITCHEN_RECIPES, type KitchenRecipe } from '../data/kitchenRecipes';
import type { StructuredRecipe, TargetLanguage, TranslatedRecipeView } from '../types/api';
import { formatMmSs, getCookingStage, interpolateColorStops } from '../utils/colorLerp';
import { structuredRecipeToKitchenRecipe } from '../utils/recipeToMummy';
import { detectStepScene } from '../utils/stepScene';

export function MummyModePage() {
  const { slug, recipeId } = useParams<{ slug?: string; recipeId?: string }>();
  const navigate = useNavigate();
  const location = useLocation();
  const reducedMotion = useReducedMotion();

  const passedRecipe = (location.state as { recipe?: StructuredRecipe } | null)?.recipe ?? null;
  const [loadedRecipe, setLoadedRecipe] = useState<StructuredRecipe | null>(
    recipeId && passedRecipe?.recipe_id === recipeId ? passedRecipe : null
  );
  const [loadingRecipe, setLoadingRecipe] = useState(Boolean(recipeId && passedRecipe?.recipe_id !== recipeId));
  const [loadError, setLoadError] = useState<string | null>(null);
  const [savedRecipes, setSavedRecipes] = useState<StructuredRecipe[]>([]);

  useEffect(() => {
    let active = true;
    api
      .listRecipes()
      .then((list) => {
        if (active) setSavedRecipes(list);
      })
      .catch(() => {
        // Offline / pure-frontend demo mode: silently keep built-in quick recipes
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (!recipeId) {
      setLoadedRecipe(null);
      setLoadingRecipe(false);
      setLoadError(null);
      return;
    }
    if (passedRecipe?.recipe_id === recipeId) {
      setLoadedRecipe(passedRecipe);
      setLoadingRecipe(false);
      setLoadError(null);
      return;
    }
    let active = true;
    setLoadingRecipe(true);
    setLoadError(null);
    api
      .getRecipe(recipeId)
      .then((data) => {
        if (!active) return;
        setLoadedRecipe(data);
      })
      .catch((err) => {
        if (!active) return;
        setLoadError(err instanceof Error ? err.message : 'Could not load uploaded recipe.');
      })
      .finally(() => {
        if (active) setLoadingRecipe(false);
      });
    return () => {
      active = false;
    };
  }, [recipeId, passedRecipe]);

  const recipe: KitchenRecipe = useMemo(() => {
    if (recipeId && loadedRecipe) {
      return structuredRecipeToKitchenRecipe(loadedRecipe);
    }
    return getRecipeBySlug(slug);
  }, [recipeId, loadedRecipe, slug]);

  const isUploadedRecipe = Boolean(recipeId && loadedRecipe);

  const [stepIdx, setStepIdx] = useState(0);
  const [elapsedSeconds, setElapsedSeconds] = useState(0);
  const [isPlaying, setIsPlaying] = useState(true);
  const [stoppedAt, setStoppedAt] = useState<{ progress: number; stage: string } | null>(null);
  const [demoFast, setDemoFast] = useState(false); // 10x speed toggle for judges!
  const [selectedLang, setSelectedLang] = useState<TargetLanguage>('original');
  const [translation, setTranslation] = useState<TranslatedRecipeView | null>(null);
  const [translating, setTranslating] = useState(false);

  const lastTickRef = useRef<number | null>(null);

  const step = recipe.steps[stepIdx] ?? recipe.steps[0];
  const progress = Math.max(0, Math.min(1, elapsedSeconds / Math.max(1, step.targetSeconds)));
  const status = getCookingStage(progress, step.perfectRange);

  // Reset step & translation state smoothly when switching recipes
  useEffect(() => {
    setStepIdx(0);
    setElapsedSeconds(0);
    setIsPlaying(true);
    setStoppedAt(null);
    setSelectedLang('original');
    setTranslation(null);
  }, [recipe.slug]);

  const handleLanguageSelect = async (lang: TargetLanguage) => {
    setSelectedLang(lang);
    if (lang === 'original') {
      setTranslation(null);
      return;
    }
    if (!isUploadedRecipe || !recipeId) {
      setTranslation({
        language: lang,
        language_label: lang,
        status: 'unavailable',
        source: 'none',
        is_live_ai_translation: false,
        notice: 'Quick demo steps are already shown in Hinglish. Upload your video to request live translation.',
        ingredients: [],
        steps: [],
        grandmas_special_tips: [],
        beginner_explanations: [],
        common_mistakes: [],
      });
      return;
    }
    setTranslating(true);
    try {
      const view = await api.translateRecipe(recipeId, lang, false);
      setTranslation(view);
    } catch {
      setTranslation({
        language: lang,
        language_label: lang,
        status: 'unavailable',
        source: 'none',
        is_live_ai_translation: false,
        notice: 'Live translation unavailable right now (Bedrock login pending). Showing original text.',
        ingredients: [],
        steps: [],
        grandmas_special_tips: [],
        beginner_explanations: [],
        common_mistakes: [],
      });
    } finally {
      setTranslating(false);
    }
  };

  const translatedStep =
    selectedLang !== 'original' && translation?.status === 'translated'
      ? translation.steps.find((s) => s.step_number === stepIdx + 1)
      : undefined;
  const displayedTitle =
    selectedLang !== 'original' && translation?.status === 'translated' && translation.recipe_name
      ? translation.recipe_name
      : recipe.name;
  const displayedInstruction =
    translatedStep?.translated_instruction || step.instruction;
  const displayedTip =
    translatedStep?.beginner_explanation || step.tip;

  // Reset timer/colour when moving to Next / Back step
  const goToStep = (nextIdx: number) => {
    const clamped = Math.max(0, Math.min(recipe.steps.length - 1, nextIdx));
    setStepIdx(clamped);
    setElapsedSeconds(0);
    setStoppedAt(null);
    setIsPlaying(true);
    lastTickRef.current = null;
  };

  // Continuous 60fps requestAnimationFrame loop so food colour deepens silky-smoothly
  useEffect(() => {
    if (!isPlaying || stoppedAt !== null || progress >= 1) {
      lastTickRef.current = null;
      return;
    }
    let rafId = 0;
    const speedMultiplier = demoFast ? 10 : 1;

    const frame = (now: number) => {
      if (lastTickRef.current === null) {
        lastTickRef.current = now;
      } else {
        const dt = Math.min(0.2, (now - lastTickRef.current) / 1000);
        lastTickRef.current = now;
        setElapsedSeconds((prev) => Math.min(step.targetSeconds, prev + dt * speedMultiplier));
      }
      rafId = window.requestAnimationFrame(frame);
    };

    rafId = window.requestAnimationFrame(frame);
    return () => window.cancelAnimationFrame(rafId);
  }, [isPlaying, stoppedAt, progress, demoFast, step.targetSeconds]);

  const handleHoGaya = () => {
    setIsPlaying(false);
    setStoppedAt({ progress, stage: status.stage });
  };

  const handleResetStep = () => {
    setElapsedSeconds(0);
    setStoppedAt(null);
    setIsPlaying(true);
    lastTickRef.current = null;
  };

  // Build smooth CSS linear gradient matching this step's exact colour stops
  const stripGradient = `linear-gradient(90deg, ${step.colorStops
    .map((s) => `${s.hex} ${Math.round(s.at * 100)}%`)
    .join(', ')})`;

  const currentColorHex = interpolateColorStops(progress, step.colorStops);
  const scene = useMemo(
    () => detectStepScene(step.title, step.instruction),
    [step.title, step.instruction]
  );

  // Only show sensoryCue when it adds distinct information (no duplicate quote box!)
  const showSensoryCue =
    Boolean(step.sensoryCue) &&
    step.sensoryCue.trim().toLowerCase() !== step.instruction.trim().toLowerCase();

  if (loadingRecipe) {
    return (
      <div className="mx-auto flex max-w-xl flex-col items-center justify-center gap-3 py-20 text-center text-sm text-[#6B5B4B]">
        <Loader2 className="h-6 w-6 animate-spin text-[#C24D2C]" />
        <span>Loading your recipe steps into Mummy Mode…</span>
      </div>
    );
  }

  if (recipeId && (loadError || !loadedRecipe)) {
    return (
      <div className="mx-auto max-w-xl rounded-3xl border border-[#E4A6A6] bg-[#FDECEC] p-8 text-center text-[#7A2424]">
        <p className="font-semibold">{loadError || 'Uploaded recipe not found.'}</p>
        <div className="mt-4 flex flex-wrap justify-center gap-2">
          <Link
            to="/analyze"
            className="inline-flex min-h-[44px] items-center gap-1.5 rounded-xl bg-[#C24D2C] px-4 py-2 text-xs font-bold text-white"
          >
            <Upload className="h-4 w-4" />
            Upload Video
          </Link>
          <Link
            to="/cook/tadka-dal"
            className="inline-flex min-h-[44px] items-center gap-1.5 rounded-xl bg-[#2B2118] px-4 py-2 text-xs font-bold text-white"
          >
            Open Demo Recipe
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="mx-auto flex max-w-5xl flex-col gap-3 pb-16 lg:h-[calc(100vh-92px)] lg:justify-between lg:pb-2">
      {/* Compact Top Bar */}
      <div className="flex shrink-0 flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Link
            to={isUploadedRecipe && recipeId ? `/recipes/${recipeId}` : `/dish/${recipe.slug}`}
            className="inline-flex min-h-[40px] items-center gap-1.5 rounded-full border border-[#E4D5BC] bg-white px-3.5 py-1.5 text-xs font-semibold text-[#2B2118] shadow-sm transition hover:border-[#C24D2C] sm:text-sm"
          >
            <ArrowLeft className="h-4 w-4" />
            {isUploadedRecipe ? 'Full Recipe' : 'Recipe Dekho'}
          </Link>
          {!isUploadedRecipe && (
            <Link
              to="/analyze"
              className="inline-flex min-h-[40px] items-center gap-1.5 rounded-full bg-[#FFF2C2] px-3 py-1.5 text-xs font-bold text-[#6E4400] transition hover:bg-[#F2B705]/40"
            >
              <Upload className="h-3.5 w-3.5" />
              Upload Video
            </Link>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {/* Demo 10x speed toggle for judges */}
          <button
            type="button"
            onClick={() => setDemoFast((v) => !v)}
            className={`inline-flex min-h-[40px] items-center gap-1.5 rounded-full border-2 px-3 py-1 text-xs font-bold transition ${
              demoFast
                ? 'border-[#9E2A2B] bg-[#FCEBEB] text-[#9E2A2B] shadow-sm'
                : 'border-[#E4D5BC] bg-white text-[#5C4A3A] hover:border-[#F2B705]'
            }`}
            aria-pressed={demoFast}
          >
            <Zap className="h-3.5 w-3.5" />
            Demo {demoFast ? '10x ON' : '1x'}
          </button>

          {/* Quick dish switcher pill: built-in demos + uploaded video recipes! */}
          <select
            aria-label="Choose recipe for Mummy Mode"
            value={isUploadedRecipe && recipeId ? `recipe:${recipeId}` : `slug:${recipe.slug}`}
            onChange={(e) => {
              const val = e.target.value;
              if (val.startsWith('recipe:')) {
                navigate(`/cook/recipe/${val.slice('recipe:'.length)}`);
              } else {
                navigate(`/cook/${val.slice('slug:'.length)}`);
              }
            }}
            className="min-h-[40px] max-w-[230px] rounded-full border border-[#E4D5BC] bg-white px-3 text-xs font-semibold text-[#2B2118]"
          >
            <optgroup label="Quick Demo Recipes">
              {KITCHEN_RECIPES.map((r) => (
                <option key={r.slug} value={`slug:${r.slug}`}>
                  {r.name} ({r.steps.length} steps)
                </option>
              ))}
            </optgroup>
            {savedRecipes.length > 0 && (
              <optgroup label="Your Uploaded Video Recipes">
                {savedRecipes.map((r) => (
                  <option key={r.recipe_id} value={`recipe:${r.recipe_id}`}>
                    {r.recipe_name} ({r.steps.length} steps)
                  </option>
                ))}
              </optgroup>
            )}
          </select>
        </div>
      </div>

      {/* Zero-Scroll Single-Viewport 2-Column Cockpit Card */}
      <AnimatePresence mode="wait">
        <motion.section
          key={`${recipe.slug}-${step.id}`}
          initial={reducedMotion ? { opacity: 1 } : { opacity: 0, x: 16 }}
          animate={{ opacity: 1, x: 0 }}
          exit={reducedMotion ? { opacity: 0 } : { opacity: 0, x: -16 }}
          transition={{ duration: 0.24 }}
          className="grid flex-1 grid-cols-1 gap-4 overflow-hidden rounded-[26px] border-2 border-[#E4D5BC] bg-white p-4 shadow-[0_10px_30px_-14px_rgba(43,33,24,0.16)] sm:p-6 lg:grid-cols-[1.08fr_0.92fr] lg:grid-rows-[1fr_auto] lg:gap-x-6 lg:gap-y-3"
        >
          {/* TOP-LEFT: Step info, cue & tip */}
          <div className="space-y-2.5 lg:col-start-1 lg:row-start-1 lg:self-center">
            {/* Step Progress Header */}
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="inline-flex items-center gap-1.5 rounded-full bg-[#FFF2C2] px-3 py-1 text-[11px] font-semibold uppercase tracking-wider text-[#6E4400]">
                Step {stepIdx + 1} of {recipe.steps.length} · {displayedTitle}
                {isUploadedRecipe ? ' (From Video)' : ''}
              </span>
              <span className="font-mono text-xs font-bold text-[#5E6472] sm:text-sm">
                {formatMmSs(elapsedSeconds)} / {formatMmSs(step.targetSeconds)}
              </span>
            </div>

            {/* Compact Step Jump Bar (scales cleanly for 3 to 20+ steps) */}
            {recipe.steps.length > 1 && (
              <div className="flex flex-wrap gap-1" role="navigation" aria-label="Jump to step">
                {recipe.steps.map((s, idx) => (
                  <button
                    key={s.id}
                    type="button"
                    onClick={() => goToStep(idx)}
                    aria-label={`Go to step ${idx + 1}: ${s.title}`}
                    aria-current={idx === stepIdx ? 'step' : undefined}
                    className={`h-2 min-w-[14px] max-w-[34px] flex-1 rounded-full transition ${
                      idx === stepIdx
                        ? 'bg-[#C24D2C]'
                        : idx < stepIdx
                          ? 'bg-[#3B8254]/70'
                          : 'bg-[#E4D5BC] hover:bg-[#D4BFA0]'
                    }`}
                  />
                ))}
              </div>
            )}

            <h1 className="font-serif text-lg font-semibold leading-snug text-[#2B2118] sm:text-xl">
              {step.title}
            </h1>
            <p className="text-[15px] font-normal leading-relaxed text-[#3A2D21]">
              {displayedInstruction}
            </p>

            {/* Compact Language Selector for Mummy Mode */}
            <div className="flex flex-wrap items-center gap-1.5" role="group" aria-label="Recipe language">
              <Globe className="h-3.5 w-3.5 text-[#7A6652]" />
              {(
                [
                  { code: 'original', label: 'Original' },
                  { code: 'hi', label: 'हिन्दी' },
                  { code: 'en', label: 'English' },
                  { code: 'hinglish', label: 'Hinglish' },
                ] as { code: TargetLanguage; label: string }[]
              ).map((opt) => (
                <button
                  key={opt.code}
                  type="button"
                  onClick={() => void handleLanguageSelect(opt.code)}
                  className={`rounded-full px-2.5 py-0.5 text-[11px] font-medium transition ${
                    selectedLang === opt.code
                      ? 'bg-[#2B2118] text-[#FFF8EC]'
                      : 'border border-[#E4D5BC] bg-[#FBF6EC] text-[#5C4A3A] hover:border-[#C24D2C]'
                  }`}
                >
                  {opt.label}
                </button>
              ))}
              {translating && <Loader2 className="h-3 w-3 animate-spin text-[#C24D2C]" />}
            </div>

            {/* Sensory Cue Pill (only when distinct from instruction) */}
            {showSensoryCue && (
              <div className="inline-flex items-center gap-2 rounded-xl border border-[#F2B705]/60 bg-[#FFF8DC] px-3 py-2 text-xs font-semibold text-[#5E3A00] sm:text-[13px]">
                <Sparkles className="h-3.5 w-3.5 shrink-0 text-[#C27D00]" />
                <span>{step.sensoryCue}</span>
              </div>
            )}

            {/* Burnt Warning Banner */}
            {status.isBurnt && (
              <motion.div
                role="alert"
                initial={reducedMotion ? undefined : { scale: 0.97, opacity: 0 }}
                animate={{ scale: 1, opacity: 1 }}
                className="flex items-center gap-2 rounded-xl border-2 border-[#9E2A2B] bg-[#FCEBEB] px-3 py-2 text-xs font-bold text-[#7A191A]"
              >
                <AlertTriangle className="h-4 w-4 shrink-0" />
                <span>Jal gaya! Gas turant band karo ya &ldquo;Taste Rescue&rdquo; kholo!</span>
              </motion.div>
            )}

            {/* Stopped ("Ho gaya!") Confirmation Banner */}
            {stoppedAt && (
              <div
                role="status"
                className={`flex items-center gap-2 rounded-xl border-2 px-3 py-2 text-xs font-bold ${
                  stoppedAt.stage === 'Perfect'
                    ? 'border-[#3B8254] bg-[#EBF5EE] text-[#1F5B35]'
                    : stoppedAt.stage === 'Jal gaya'
                      ? 'border-[#9E2A2B] bg-[#FCEBEB] text-[#7A191A]'
                      : 'border-[#D9822B] bg-[#FFF4DC] text-[#7A4B08]'
                }`}
              >
                <CheckCircle2 className="h-4 w-4 shrink-0" />
                <span>
                  Ho gaya! Stopped at stage <strong>{stoppedAt.stage}</strong> (
                  {Math.round(stoppedAt.progress * 100)}%).
                </span>
              </div>
            )}

            {/* Compact Mummy Tip */}
            <p className="text-xs font-normal italic text-[#7A6652]">
              Tip: {displayedTip}
            </p>
          </div>

          {/* RIGHT COLUMN (spans both rows on desktop): Step-Aware Utensil + Ingredients + Stage Colour Strip */}
          <div className="flex flex-col justify-center rounded-2xl border border-[#EFE4D0] bg-[#FBF6EC]/75 p-4 lg:col-start-2 lg:row-span-2 lg:row-start-1">
            <KadhaiSvg
              progress={progress}
              colorStops={step.colorStops}
              garnishColor={step.garnishColor}
              hasBubbles={step.hasBubbles}
              hasSteam={step.hasSteam}
              isPlaying={isPlaying && !stoppedAt}
              isBurnt={status.isBurnt}
              stageLabel={status.stage}
              method={scene.method}
              methodLabel={scene.methodLabel}
              ingredients={scene.ingredients}
              ingredientLabels={scene.ingredientLabels}
              compact
            />

            {/* Stage Label (NEVER rely on colour alone!) */}
            <div className="mt-4 flex flex-wrap items-center justify-between gap-1.5">
              <span
                className={`inline-flex items-center gap-1 rounded-full px-3 py-1 text-[11px] font-extrabold uppercase tracking-wide ${
                  status.isBurnt
                    ? 'bg-[#9E2A2B] text-white'
                    : status.isPerfect
                      ? 'bg-[#1F5B35] text-white'
                      : status.stage === 'Sunehra'
                        ? 'bg-[#F2B705] text-[#2B2118]'
                        : 'bg-[#EDE3D1] text-[#4E3E30]'
                }`}
              >
                Stage: {status.stage}
              </span>
              <span className="text-[11px] font-semibold text-[#5C4A3A]">{status.hinglishHint}</span>
            </div>

            {/* Colour Strip: Kaccha – Sunehra – Perfect – Jal gaya */}
            <div className="relative mt-2 pt-1.5">
              <div
                className="h-5 w-full overflow-hidden rounded-full border-2 border-[#2B2118]/15 shadow-inner"
                style={{ background: stripGradient }}
                aria-hidden="true"
              />
              <div
                className="pointer-events-none absolute top-0 -translate-x-1/2"
                style={{ left: `${progress * 100}%` }}
              >
                <div
                  className="h-8 w-3 rounded-full border-[2.5px] border-[#2B2118] shadow-md"
                  style={{ backgroundColor: currentColorHex }}
                />
              </div>
              <div className="mt-1.5 grid grid-cols-4 text-[10px] font-bold text-[#5C4A3A] sm:text-[11px]">
                <span className="text-left">Kaccha</span>
                <span className="text-center">Sunehra</span>
                <span className="text-center text-[#1F5B35]">Perfect</span>
                <span className="text-right text-[#9E2A2B]">Jal gaya</span>
              </div>
            </div>
          </div>

          {/* BOTTOM-LEFT (single DOM block for both desktop & mobile — great accessibility!): Controls & Next/Back */}
          <div className="space-y-2.5 lg:col-start-1 lg:row-start-2">
            <div className="grid grid-cols-3 gap-2">
              <button
                type="button"
                onClick={() => {
                  if (stoppedAt) setStoppedAt(null);
                  setIsPlaying((v) => !v);
                }}
                className="flex min-h-[46px] items-center justify-center gap-1.5 rounded-xl border-2 border-[#5E6472]/35 bg-[#F4F6F8] px-2 text-xs font-bold text-[#2B2118] transition hover:bg-[#E7EBEF] sm:text-sm"
              >
                {isPlaying && !stoppedAt ? <Pause className="h-4 w-4" /> : <Play className="h-4 w-4" />}
                <span>{isPlaying && !stoppedAt ? 'Roko' : 'Chalu karo'}</span>
              </button>
              <button
                type="button"
                onClick={handleHoGaya}
                className="flex min-h-[46px] items-center justify-center gap-1.5 rounded-xl bg-[#1F5B35] px-2 text-xs font-extrabold text-white shadow-sm transition hover:bg-[#174628] sm:text-sm"
              >
                <CheckCircle2 className="h-4 w-4" />
                <span>Ho gaya!</span>
              </button>
              <button
                type="button"
                onClick={handleResetStep}
                className="flex min-h-[46px] items-center justify-center gap-1.5 rounded-xl border-2 border-[#E4D5BC] bg-[#FBF6EC] px-2 text-xs font-bold text-[#5C4A3A] transition hover:bg-[#EFE4D0] sm:text-sm"
              >
                <RotateCcw className="h-4 w-4" />
                <span>Phir se</span>
              </button>
            </div>

            <div className="grid grid-cols-2 gap-2.5">
              <button
                type="button"
                onClick={() => goToStep(stepIdx - 1)}
                disabled={stepIdx === 0}
                className="flex min-h-[50px] items-center justify-center gap-2 rounded-2xl border-2 border-[#2B2118] bg-white px-4 text-sm font-extrabold text-[#2B2118] transition hover:bg-[#F4EAD7] disabled:cursor-not-allowed disabled:opacity-40"
              >
                <ArrowLeft className="h-4 w-4" />
                Peechhe
              </button>

              {stepIdx < recipe.steps.length - 1 ? (
                <button
                  type="button"
                  onClick={() => goToStep(stepIdx + 1)}
                  className="flex min-h-[50px] items-center justify-center gap-2 rounded-2xl bg-[#C24D2C] px-4 text-sm font-extrabold text-white shadow-md transition hover:bg-[#9C381C]"
                >
                  Agla Step
                  <ArrowRight className="h-4 w-4" />
                </button>
              ) : (
                <Link
                  to={isUploadedRecipe && recipeId ? `/recipes/${recipeId}` : `/dish/${recipe.slug}`}
                  className="flex min-h-[50px] items-center justify-center gap-2 rounded-2xl bg-[#F2B705] px-4 text-sm font-extrabold text-[#2B2118] shadow-md transition hover:bg-[#E0A700]"
                >
                  Khaana Taiyaar!
                  <Sparkles className="h-4 w-4" />
                </Link>
              )}
            </div>
          </div>
        </motion.section>
      </AnimatePresence>

      {/* Floating Taste Rescue Button */}
      <TasteRescueFab dishName={recipe.name} fixes={recipe.rescue} />
    </div>
  );
}
