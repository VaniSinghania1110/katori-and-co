import { useEffect, useState } from 'react';
import { Link, useLocation, useParams } from 'react-router-dom';
import {
  AlertCircle,
  ArrowLeft,
  Check,
  Edit3,
  Eye,
  EyeOff,
  FileText,
  Flame,
  Globe,
  Info,
  Loader2,
  Save,
  Sparkles,
  X,
} from 'lucide-react';
import { api } from '../api/client';
import { HighlightedText, TimestampChip } from '../components/Badges';
import type {
  JobRecord,
  ProvenanceEntry,
  StructuredRecipe,
  TargetLanguage,
  TranslatedRecipeView,
} from '../types/api';

const LANG_OPTIONS: { code: TargetLanguage; label: string; short: string }[] = [
  { code: 'hi', label: 'हिन्दी (देवनागरी)', short: 'हिन्दी' },
  { code: 'en', label: 'English', short: 'English' },
  { code: 'hinglish', label: 'Hinglish', short: 'Hinglish' },
  { code: 'original', label: 'Original Audio Transcript', short: 'Original' },
];

function LedgerSection({
  title,
  subtitle,
  entries,
  tone,
}: {
  title: string;
  subtitle: string;
  entries: ProvenanceEntry[];
  tone: 'audio' | 'video' | 'ai' | 'unknown';
}) {
  const styles = {
    audio: { bar: 'border-l-[#3B8254]', bg: 'bg-[#F1F8F3]', dot: 'bg-[#3B8254]', heading: 'text-[#1F5B35]' },
    video: { bar: 'border-l-[#3B6FA0]', bg: 'bg-[#F2F6FB]', dot: 'bg-[#3B6FA0]', heading: 'text-[#1E4973]' },
    ai: { bar: 'border-l-[#8B5BA6]', bg: 'bg-[#F8F3FB]', dot: 'bg-[#8B5BA6]', heading: 'text-[#5C3475]' },
    unknown: { bar: 'border-l-[#918B82]', bg: 'bg-[#F6F5F3]', dot: 'bg-[#918B82]', heading: 'text-[#544E46]' },
  }[tone];

  return (
    <section className="rounded-2xl border border-[#EAE0D0] bg-white p-5 sm:p-6">
      <div className="mb-4 flex items-start justify-between gap-3">
        <div>
          <h3 className={`flex items-center gap-2 font-serif text-lg font-bold ${styles.heading}`}>
            <span className={`h-2.5 w-2.5 rounded-full ${styles.dot}`} />
            {title}
          </h3>
          <p className="mt-0.5 text-xs text-[#7A6A5A]">{subtitle}</p>
        </div>
        <span className="rounded-full bg-[#F5EFE4] px-2.5 py-0.5 text-xs font-semibold text-[#5C4A3A]">
          {entries.length}
        </span>
      </div>

      {entries.length === 0 ? (
        <p className="text-sm text-[#8E7F6F]">No items recorded in this category.</p>
      ) : (
        <ul className="space-y-2.5">
          {entries.map((entry, idx) => (
            <li
              key={idx}
              className={`rounded-xl border-l-[3px] px-4 py-3 text-sm ${styles.bar} ${styles.bg}`}
            >
              <div className="flex flex-wrap items-center gap-2 font-medium text-[#2B2118]">
                {entry.timestamp_seconds != null && <TimestampChip seconds={entry.timestamp_seconds} />}
                <span>{entry.claim}</span>
              </div>
              {entry.evidence_excerpt && (
                <p className="mt-1.5 text-[13px] leading-relaxed text-[#524538]">
                  {entry.evidence_excerpt}
                </p>
              )}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

export function RecipeDetailsPage() {
  const { recipeId } = useParams<{ recipeId: string }>();
  const location = useLocation();
  const passedJob = (location.state as { job?: JobRecord } | null)?.job;

  const [recipe, setRecipe] = useState<StructuredRecipe | null>(passedJob?.recipe ?? null);
  const [loading, setLoading] = useState(!passedJob?.recipe);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  // Multilingual state
  const [selectedLang, setSelectedLang] = useState<TargetLanguage>('original');
  const [translation, setTranslation] = useState<TranslatedRecipeView | null>(null);
  const [translating, setTranslating] = useState(false);

  // Focused 2-view toggle (replaces cluttered multi-tab strip)
  const [activeView, setActiveView] = useState<'guide' | 'ledger'>('guide');
  const [showAiNotes, setShowAiNotes] = useState(true);

  // Edit & save state
  const [editing, setEditing] = useState(false);
  const [saving, setSaving] = useState(false);
  const [draftName, setDraftName] = useState('');
  const [draftStory, setDraftStory] = useState('');
  const [draftPrep, setDraftPrep] = useState('');
  const [draftCook, setDraftCook] = useState('');
  const [draftTips, setDraftTips] = useState('');

  useEffect(() => {
    if (!recipeId) return;
    let active = true;
    setLoading(true);
    setSelectedLang('original');
    setTranslation(null);

    api
      .getRecipe(recipeId)
      .then((data) => {
        if (!active) return;
        setRecipe(data);
        setDraftName(data.recipe_name);
        setDraftStory(data.family_story || '');
        setDraftPrep(data.preparation_time);
        setDraftCook(data.cooking_time);
        setDraftTips(data.grandmas_special_tips.join('\n'));
        setError(null);
      })
      .catch((err) => {
        if (!active) return;
        setError(err instanceof Error ? err.message : 'Could not load recipe.');
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [recipeId]);

  const handleLanguageChange = async (lang: TargetLanguage) => {
    if (!recipe || lang === selectedLang) return;
    setSelectedLang(lang);
    setNotice(null);

    if (lang === 'original') {
      setTranslation(null);
      return;
    }

    setTranslating(true);
    try {
      // Never triggers paid Bedrock calls automatically — only cached/curated or explicit unavailable notice
      const view = await api.translateRecipe(recipe.recipe_id, lang, false);
      setTranslation(view);
    } catch (err) {
      setTranslation({
        language: lang,
        language_label: LANG_OPTIONS.find((o) => o.code === lang)?.label || lang,
        status: 'unavailable',
        source: 'none',
        is_live_ai_translation: false,
        notice:
          err instanceof Error
            ? `Translation could not be fetched (${err.message}). Showing original evidence unchanged.`
            : 'Translation is currently unavailable. Showing original evidence unchanged.',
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

  const handleSaveEdit = async () => {
    if (!recipe) return;
    setSaving(true);
    setError(null);
    setNotice(null);
    try {
      const updated = await api.updateRecipe(recipe.recipe_id, {
        recipe_name: draftName,
        family_story: draftStory,
        preparation_time: draftPrep,
        cooking_time: draftCook,
        grandmas_special_tips: draftTips
          .split('\n')
          .map((t) => t.trim())
          .filter(Boolean),
      });
      setRecipe(updated);
      setSelectedLang('original');
      setTranslation(null);
      setEditing(false);
      setNotice('Recipe updated and saved to your cookbook.');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to save changes.');
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center gap-3 py-20 text-sm text-[#6B5B4B]">
        <Loader2 className="h-5 w-5 animate-spin text-[#B85234]" />
        Loading recipe…
      </div>
    );
  }

  if (error || !recipe) {
    return (
      <div className="mx-auto max-w-xl rounded-2xl border border-[#E4A6A6] bg-[#FDECEC] p-8 text-center text-[#7A2424]">
        <p className="font-medium">{error || 'Recipe not found.'}</p>
        <Link
          to="/cookbook"
          className="mt-4 inline-flex items-center gap-1.5 rounded-xl bg-[#2B2118] px-4 py-2 text-xs font-semibold text-white"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          Back to My Cookbook
        </Link>
      </div>
    );
  }

  const hasActiveTranslation =
    selectedLang !== 'original' && translation?.status === 'translated';
  const isHindiView = hasActiveTranslation && selectedLang === 'hi';

  const displayName = hasActiveTranslation && translation?.recipe_name
    ? translation.recipe_name
    : recipe.recipe_name;
  const displayStory = hasActiveTranslation && translation?.family_story
    ? translation.family_story
    : recipe.family_story;
  const displayTips = hasActiveTranslation && translation?.grandmas_special_tips.length
    ? translation.grandmas_special_tips
    : recipe.grandmas_special_tips;
  const displayBeginner = hasActiveTranslation && translation?.beginner_explanations.length
    ? translation.beginner_explanations
    : recipe.beginner_explanations;
  const displayMistakes = hasActiveTranslation && translation?.common_mistakes.length
    ? translation.common_mistakes
    : recipe.common_mistakes;

  const approxCount = recipe.ingredients.filter((i) => !i.quantity_specified).length;
  const langCodes = recipe.detected_languages.length > 0 ? recipe.detected_languages.join(' · ') : 'Audio';

  return (
    <div className="mx-auto max-w-6xl space-y-8 animate-fade-in">
      {/* Subtle Breadcrumb */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Link
          to="/cookbook"
          className="inline-flex items-center gap-1.5 text-sm font-medium text-[#7A6652] transition hover:text-[#B85234]"
        >
          <ArrowLeft className="h-4 w-4" />
          Back to Cookbook
        </Link>
        <span className="text-xs text-[#8C7A68]">
          {recipe.source_video_filename || 'Saved family recipe'} · {langCodes}
        </span>
      </div>

      {/* 1. Editorial Recipe Header */}
      <header className="rounded-3xl border border-[#EAE0D0] bg-white px-6 py-7 shadow-[0_6px_30px_-14px_rgba(43,33,24,0.12)] sm:px-9 sm:py-9">
        <div className="mb-3 h-1 w-14 rounded-full bg-[#B85234]" />
        <div className="flex flex-col justify-between gap-6 lg:flex-row lg:items-start">
          <div className="max-w-2xl">
            <h1
              className={`font-serif text-3xl font-bold leading-snug text-[#2B2118] sm:text-4xl ${
                isHindiView ? 'tracking-normal' : ''
              }`}
              lang={isHindiView ? 'hi' : 'en'}
            >
              {displayName}
            </h1>
            {hasActiveTranslation && displayName !== recipe.recipe_name && (
              <p className="mt-1 text-sm text-[#8C7A68]">
                Original title: <span className="font-medium text-[#5C4A3A]">{recipe.recipe_name}</span>
              </p>
            )}
            <p
              className="mt-3 text-[15px] leading-relaxed text-[#5E4E3F] sm:text-base"
              lang={isHindiView ? 'hi' : 'en'}
            >
              {displayStory || 'A preserved family recipe with transparent separation between original instructions and AI guidance.'}
            </p>
          </div>

          {/* Refined Action Cluster */}
          <div className="flex flex-wrap items-center gap-2.5 lg:shrink-0">
            <Link
              to={`/cook/recipe/${recipe.recipe_id}`}
              state={{ recipe }}
              className="inline-flex items-center gap-1.5 rounded-xl bg-[#F2B705] px-4 py-2.5 text-sm font-bold text-[#2B2118] shadow-sm transition hover:bg-[#E0A700]"
            >
              <Flame className="h-4 w-4 text-[#9E2A2B]" />
              Mummy Mode ({recipe.steps.length})
            </Link>
            <button
              type="button"
              onClick={() => setEditing((v) => !v)}
              className="inline-flex items-center gap-1.5 rounded-xl border border-[#DED2BE] bg-[#FBF8F3] px-4 py-2.5 text-sm font-medium text-[#2B2118] transition hover:border-[#B85234] hover:text-[#B85234]"
            >
              {editing ? <X className="h-4 w-4" /> : <Edit3 className="h-4 w-4" />}
              {editing ? 'Cancel' : 'Edit'}
            </button>
            <a
              href={api.pdfUrl(recipe.recipe_id)}
              className="inline-flex items-center gap-1.5 rounded-xl bg-[#B85234] px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-[#993E23]"
            >
              <FileText className="h-4 w-4" />
              Download PDF
            </a>
          </div>
        </div>

        {/* 2. Compact Summary Strip (Hairline Dividers — Zero Box Clutter) */}
        <div className="mt-7 grid grid-cols-2 gap-4 border-t border-[#EFE6D8] pt-5 sm:grid-cols-4 sm:gap-6">
          <div>
            <div className="text-[11px] font-semibold uppercase tracking-wider text-[#8C7A68]">
              Ingredients
            </div>
            <div className="mt-1 font-serif text-xl font-bold text-[#2B2118]">
              {recipe.ingredients.length}
              <span className="ml-1.5 font-sans text-xs font-normal text-[#8A5A1A]">
                ({approxCount} andaaz)
              </span>
            </div>
          </div>
          <div>
            <div className="text-[11px] font-semibold uppercase tracking-wider text-[#8C7A68]">
              Steps
            </div>
            <div className="mt-1 font-serif text-xl font-bold text-[#2B2118]">
              {recipe.steps.length}
            </div>
          </div>
          <div>
            <div className="text-[11px] font-semibold uppercase tracking-wider text-[#8C7A68]">
              Cooking Time
            </div>
            <div className="mt-1 text-sm font-semibold leading-snug text-[#2B2118]">
              {recipe.cooking_time.includes('Not specified') ? 'Not specified' : recipe.cooking_time}
            </div>
          </div>
          <div>
            <div className="text-[11px] font-semibold uppercase tracking-wider text-[#8C7A68]">
              Observed Evidence
            </div>
            <div className="mt-1 font-serif text-xl font-bold text-[#1F5B35]">
              {recipe.transparency.from_audio.length + recipe.transparency.from_video.length}
              <span className="ml-1.5 font-sans text-xs font-normal text-[#6B5B4B]">
                audio &amp; video
              </span>
            </div>
          </div>
        </div>
      </header>

      {/* Save Success Notice */}
      {notice && (
        <div className="flex items-center gap-2 rounded-xl border border-[#C6E2CF] bg-[#F1F8F3] px-4 py-3 text-sm font-medium text-[#1F5B35]">
          <Check className="h-4 w-4 shrink-0" />
          {notice}
        </div>
      )}

      {/* Inline Editor */}
      {editing && (
        <section className="space-y-4 rounded-2xl border border-[#E5CFA9] bg-[#FFFDF8] p-6 shadow-sm">
          <h2 className="font-serif text-xl font-bold text-[#2B2118]">Edit Family Recipe</h2>
          <div className="grid gap-4 sm:grid-cols-2">
            <label className="text-sm font-medium text-[#5C4A3A]">
              Recipe Title
              <input
                value={draftName}
                onChange={(e) => setDraftName(e.target.value)}
                className="mt-1.5 w-full rounded-xl border border-[#DFD2BE] bg-white px-3.5 py-2.5 text-sm text-[#2B2118] focus:border-[#B85234] focus:outline-none"
              />
            </label>
            <div className="grid grid-cols-2 gap-3">
              <label className="text-sm font-medium text-[#5C4A3A]">
                Prep Time
                <input
                  value={draftPrep}
                  onChange={(e) => setDraftPrep(e.target.value)}
                  className="mt-1.5 w-full rounded-xl border border-[#DFD2BE] bg-white px-3.5 py-2.5 text-sm text-[#2B2118] focus:border-[#B85234] focus:outline-none"
                />
              </label>
              <label className="text-sm font-medium text-[#5C4A3A]">
                Cook Time
                <input
                  value={draftCook}
                  onChange={(e) => setDraftCook(e.target.value)}
                  className="mt-1.5 w-full rounded-xl border border-[#DFD2BE] bg-white px-3.5 py-2.5 text-sm text-[#2B2118] focus:border-[#B85234] focus:outline-none"
                />
              </label>
            </div>
          </div>
          <label className="block text-sm font-medium text-[#5C4A3A]">
            Family Story
            <textarea
              rows={2}
              value={draftStory}
              onChange={(e) => setDraftStory(e.target.value)}
              className="mt-1.5 w-full rounded-xl border border-[#DFD2BE] bg-white p-3.5 text-sm text-[#2B2118] focus:border-[#B85234] focus:outline-none"
            />
          </label>
          <label className="block text-sm font-medium text-[#5C4A3A]">
            Original Cook&apos;s Tips (one per line)
            <textarea
              rows={3}
              value={draftTips}
              onChange={(e) => setDraftTips(e.target.value)}
              className="mt-1.5 w-full rounded-xl border border-[#DFD2BE] bg-white p-3.5 text-sm text-[#2B2118] focus:border-[#B85234] focus:outline-none"
            />
          </label>
          <div className="flex items-center gap-3">
            <button
              type="button"
              disabled={saving}
              onClick={handleSaveEdit}
              className="inline-flex items-center gap-2 rounded-xl bg-[#B85234] px-5 py-2.5 text-sm font-semibold text-white transition hover:bg-[#993E23] disabled:opacity-60"
            >
              {saving ? <Loader2 className="h-4 w-4 animate-spin" /> : <Save className="h-4 w-4" />}
              Save Changes
            </button>
            <button
              type="button"
              onClick={() => setEditing(false)}
              className="text-sm font-medium text-[#7A6652] hover:text-[#2B2118]"
            >
              Discard
            </button>
          </div>
        </section>
      )}

      {/* 3. Language Selector & Focused View Controls */}
      <div className="space-y-3">
        <div className="flex flex-col justify-between gap-4 rounded-2xl border border-[#EAE0D0] bg-[#F7F2E8] p-3 sm:p-4 lg:flex-row lg:items-center">
          {/* Language Switcher */}
          <div className="flex flex-wrap items-center gap-2">
            <span className="mr-1 inline-flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-[#6B5B4B]">
              <Globe className="h-3.5 w-3.5 text-[#B85234]" />
              Language
            </span>
            <div className="flex flex-wrap gap-1 rounded-xl bg-white p-1 shadow-sm" role="group" aria-label="Recipe language selector">
              {LANG_OPTIONS.map((opt) => (
                <button
                  key={opt.code}
                  type="button"
                  onClick={() => void handleLanguageChange(opt.code)}
                  className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition sm:text-[13px] ${
                    selectedLang === opt.code
                      ? 'bg-[#2B2118] text-[#FFF8EC] shadow-sm'
                      : 'text-[#5C4A3A] hover:bg-[#F3ECE0] hover:text-[#2B2118]'
                  }`}
                >
                  {opt.label}
                </button>
              ))}
            </div>
            {translating && <Loader2 className="h-4 w-4 animate-spin text-[#B85234]" />}
          </div>

          {/* 2-View Switch + AI Toggle */}
          <div className="flex flex-wrap items-center gap-2.5">
            <div className="inline-flex rounded-xl bg-white p-1 shadow-sm">
              <button
                type="button"
                onClick={() => setActiveView('guide')}
                className={`rounded-lg px-3.5 py-1.5 text-xs font-semibold transition ${
                  activeView === 'guide' ? 'bg-[#B85234] text-white' : 'text-[#5C4A3A] hover:text-[#2B2118]'
                }`}
              >
                Recipe Guide
              </button>
              <button
                type="button"
                onClick={() => setActiveView('ledger')}
                className={`rounded-lg px-3.5 py-1.5 text-xs font-semibold transition ${
                  activeView === 'ledger' ? 'bg-[#B85234] text-white' : 'text-[#5C4A3A] hover:text-[#2B2118]'
                }`}
              >
                Transparency Ledger
              </button>
            </div>

            {activeView === 'guide' && (
              <button
                type="button"
                onClick={() => setShowAiNotes((v) => !v)}
                className={`inline-flex items-center gap-1.5 rounded-xl border px-3 py-1.5 text-xs font-semibold transition ${
                  showAiNotes
                    ? 'border-[#D5BFE4] bg-[#F8F3FB] text-[#5C3475]'
                    : 'border-[#C6E2CF] bg-[#F1F8F3] text-[#1F5B35]'
                }`}
              >
                {showAiNotes ? <Eye className="h-3.5 w-3.5" /> : <EyeOff className="h-3.5 w-3.5" />}
                {showAiNotes ? 'AI Notes On' : 'Original Only'}
              </button>
            )}
          </div>
        </div>

        {/* Honest Translation Provenance / Unavailable Banner */}
        {selectedLang !== 'original' && translation && (
          <div
            className={`flex items-start gap-2.5 rounded-xl border px-4 py-3 text-sm ${
              translation.status === 'unavailable'
                ? 'border-[#E8CFA0] bg-[#FFF8E8] text-[#7A4E0B]'
                : translation.is_live_ai_translation
                  ? 'border-[#D5BFE4] bg-[#F8F3FB] text-[#5C3475]'
                  : 'border-[#DCE5F0] bg-[#F4F7FB] text-[#2B4E72]'
            }`}
            role="status"
          >
            {translation.status === 'unavailable' ? (
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            ) : (
              <Info className="mt-0.5 h-4 w-4 shrink-0" />
            )}
            <div>
              <strong className="font-semibold">
                {translation.status === 'unavailable'
                  ? 'Translation Unavailable'
                  : translation.source === 'curated_demo_pack'
                    ? 'Curated Reference Translation (Not Live AI)'
                    : 'AI Translation'}
                :
              </strong>{' '}
              {translation.notice}
            </div>
          </div>
        )}
      </div>

      {/* 4. MAIN VIEW: Recipe Guide (Clean 2-Column Editorial Layout) */}
      {activeView === 'guide' && (
        <div className="grid gap-8 lg:grid-cols-[320px_1fr] lg:items-start">
          {/* LEFT: Ingredients Column (Sticky on Desktop) */}
          <aside className="rounded-2xl border border-[#EAE0D0] bg-[#FAF6EE] p-6 lg:sticky lg:top-20">
            <h2 className="font-serif text-2xl font-bold text-[#2B2118]">
              {isHindiView ? 'सामग्री' : 'Ingredients'}
            </h2>
            <p className="mt-1 text-xs text-[#7A6A5A]">
              {isHindiView
                ? 'अंदाज़ वाले पारंपरिक माप सुरक्षित रखे गए हैं।'
                : 'Green dot = exact count · Amber dot = approximate / andaaz.'}
            </p>

            <ul className="mt-5 divide-y divide-[#EAE0D0]">
              {recipe.ingredients.map((ing, idx) => {
                const trIng = hasActiveTranslation ? translation?.ingredients[idx] : undefined;
                const ingName = trIng?.name || ing.name;
                const ingQty = trIng?.approximate_quantity ?? ing.approximate_quantity;
                const exact = ing.quantity_specified;

                return (
                  <li key={idx} className="py-3.5 first:pt-0 last:pb-0">
                    <div className="flex items-start gap-2.5">
                      <span
                        className={`mt-1.5 h-2 w-2 shrink-0 rounded-full ${
                          exact ? 'bg-[#3B8254]' : 'bg-[#D9822B]'
                        }`}
                        title={exact ? 'Explicitly specified' : 'Approximate / unspecified'}
                      />
                      <div className="min-w-0 flex-1">
                        <div
                          className="text-[15px] font-semibold leading-snug text-[#2B2118]"
                          lang={isHindiView ? 'hi' : 'en'}
                        >
                          {ingName}
                        </div>
                        <div
                          className={`mt-0.5 text-sm ${
                            exact ? 'font-medium text-[#1F5B35]' : 'text-[#8A5A1A]'
                          }`}
                          lang={isHindiView ? 'hi' : 'en'}
                        >
                          <HighlightedText
                            text={ingQty || (isHindiView ? 'मात्रा नहीं बताई गई' : 'Not specified')}
                          />
                        </div>
                        {hasActiveTranslation && ing.original_expression && (
                          <div className="mt-1 text-xs text-[#7D6C5B]">
                            Original: &ldquo;{ing.original_expression}&rdquo;
                          </div>
                        )}
                      </div>
                    </div>
                  </li>
                );
              })}
            </ul>
          </aside>

          {/* RIGHT: Instructions + Tips */}
          <div className="space-y-8">
            <section className="space-y-5">
              <div className="flex flex-wrap items-baseline justify-between gap-2">
                <h2 className="font-serif text-2xl font-bold text-[#2B2118]">
                  {isHindiView ? 'बनाने की विधि' : 'Step-by-Step Instructions'}
                </h2>
                <span className="text-xs text-[#7A6A5A]">
                  {showAiNotes
                    ? 'Original evidence shown separately from AI notes'
                    : 'Showing original evidence only'}
                </span>
              </div>

              <ol className="space-y-5">
                {recipe.steps.map((step, idx) => {
                  const trStep = hasActiveTranslation ? translation?.steps[idx] : undefined;
                  const origText = step.original_instruction || step.instruction;
                  const stepDuration = trStep?.duration_note || step.duration_note;
                  const aiText = (
                    trStep?.beginner_explanation ||
                    step.beginner_explanation ||
                    ''
                  )
                    .replace('[MOCK AI]', '')
                    .trim();

                  return (
                    <li
                      key={step.step_number}
                      className="rounded-2xl border border-[#EAE0D0] bg-white p-6 shadow-[0_2px_12px_-6px_rgba(43,33,24,0.08)]"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-3">
                        <div className="flex items-center gap-3">
                          <span className="font-serif text-2xl font-bold text-[#B85234]">
                            {String(step.step_number).padStart(2, '0')}
                          </span>
                          {step.source_timestamps[0] != null && (
                            <TimestampChip seconds={step.source_timestamps[0]} />
                          )}
                        </div>
                        <span className="text-xs text-[#7A6A5A]" lang={isHindiView ? 'hi' : 'en'}>
                          {stepDuration}
                        </span>
                      </div>

                      {/* Primary translated instruction when viewing Hindi/English/Hinglish */}
                      {hasActiveTranslation && trStep && (
                        <p
                          className="mt-4 text-base font-medium leading-relaxed text-[#2B2118]"
                          lang={isHindiView ? 'hi' : 'en'}
                        >
                          <HighlightedText text={trStep.translated_instruction} />
                        </p>
                      )}

                      {/* Preserved Original Spoken Evidence (Always Untouched!) */}
                      <div className="mt-4 rounded-xl border-l-4 border-l-[#3B8254] bg-[#F1F8F3] px-4 py-3.5">
                        <div className="text-[11px] font-bold uppercase tracking-wider text-[#1F5B35]">
                          {hasActiveTranslation
                            ? 'Original Spoken Evidence (Unchanged)'
                            : 'Original Spoken Instruction'}
                        </div>
                        <p className="mt-1.5 text-[15px] leading-relaxed text-[#1B3824]">
                          <HighlightedText text={origText} />
                        </p>
                      </div>

                      {/* Clearly Separated AI Beginner Explanation */}
                      {showAiNotes && aiText && (
                        <div className="mt-3 rounded-xl border border-dashed border-[#C7A9DC] border-l-4 border-l-[#8B5BA6] bg-[#F8F3FB] px-4 py-3.5">
                          <div className="flex items-center gap-1.5 text-[11px] font-bold uppercase tracking-wider text-[#5C3475]">
                            <Sparkles className="h-3.5 w-3.5" />
                            AI-Inferred Beginner Explanation
                          </div>
                          <p
                            className="mt-1.5 text-sm leading-relaxed text-[#422357]"
                            lang={isHindiView ? 'hi' : 'en'}
                          >
                            {aiText}
                          </p>
                        </div>
                      )}

                      {/* Visual cue line (subtle, only when present) */}
                      {step.visual_indicators.length > 0 && (
                        <p className="mt-3 text-xs text-[#315D87]">
                          <strong className="font-semibold">Visual cue:</strong>{' '}
                          {step.visual_indicators.join(' · ')}
                        </p>
                      )}
                    </li>
                  );
                })}
              </ol>
            </section>

            {/* Tips & Mistakes — Clean 2-column calm block */}
            <section className="grid gap-5 sm:grid-cols-2">
              <div className="rounded-2xl border-l-4 border-l-[#3B8254] bg-[#F1F8F3] p-5">
                <h3 className="font-serif text-lg font-bold text-[#1F5B35]">
                  {isHindiView ? 'मूल सुझाव' : "Cook's Tips (From Video)"}
                </h3>
                <ul
                  className="mt-3 space-y-2 text-sm leading-relaxed text-[#1D3B27]"
                  lang={isHindiView ? 'hi' : 'en'}
                >
                  {displayTips.length > 0 ? (
                    displayTips.map((tip, i) => <li key={i}>• {tip}</li>)
                  ) : (
                    <li className="text-[#4B6F56]">No explicit tips were spoken.</li>
                  )}
                </ul>
              </div>

              {showAiNotes && (
                <div className="rounded-2xl border border-dashed border-[#C7A9DC] border-l-4 border-l-[#8B5BA6] bg-[#F8F3FB] p-5">
                  <h3 className="font-serif text-lg font-bold text-[#5C3475]">
                    {isHindiView ? 'नए रसोइयों के लिए सुझाव (AI)' : 'AI Beginner Notes & Pitfalls'}
                  </h3>
                  <ul
                    className="mt-3 space-y-2 text-sm leading-relaxed text-[#422357]"
                    lang={isHindiView ? 'hi' : 'en'}
                  >
                    {displayBeginner.map((note, i) => (
                      <li key={`b-${i}`}>• {note.replace('[MOCK AI]', '').trim()}</li>
                    ))}
                    {displayMistakes.map((mistake, i) => (
                      <li key={`m-${i}`}>
                        • <strong>Watch out:</strong> {mistake.replace('[MOCK AI]', '').trim()}
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </section>
          </div>
        </div>
      )}

      {/* 5. TRANSPARENCY LEDGER VIEW */}
      {activeView === 'ledger' && (
        <div className="grid gap-5 md:grid-cols-2">
          <LedgerSection
            title="Observed — Audio"
            subtitle="Directly grounded in spoken instructions."
            entries={recipe.transparency.from_audio}
            tone="audio"
          />
          <LedgerSection
            title="Observed — Video"
            subtitle="Directly extracted from cooking video keyframes."
            entries={recipe.transparency.from_video}
            tone="video"
          />
          <LedgerSection
            title="AI-Inferred"
            subtitle="Helpful beginner explanations & pitfalls not spoken in the video."
            entries={recipe.transparency.ai_inferred}
            tone="ai"
          />
          <LedgerSection
            title="Uncertain / Not Specified"
            subtitle="Missing quantities, heat levels, or clock times kept honest."
            entries={recipe.transparency.unknown}
            tone="unknown"
          />
        </div>
      )}
    </div>
  );
}
