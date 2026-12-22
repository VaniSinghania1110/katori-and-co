import { useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { motion, useReducedMotion } from 'framer-motion';
import { ArrowLeft, ChefHat, Flame, Minus, Plus } from 'lucide-react';
import { IngredientVessel } from '../components/utensils/IngredientVessel';
import { TasteRescueFab } from '../components/utensils/TasteRescueFab';
import {
  getRecipeBySlug,
  KATORI_SIZE_META,
  type KatoriSize,
} from '../data/kitchenRecipes';

const SPICE_LABELS = ['Bilkul Halka', 'Halka', 'Medium', 'Chatpata', 'Teekha!'];

function formatAndaazCount(value: number, vessel: string): string {
  if (vessel === 'pinch') {
    const rounded = Math.max(1, Math.round(value));
    return `${rounded} chutki`;
  }
  if (vessel === 'handful') {
    const rounded = value < 0.75 ? 'aadhi' : value < 1.35 ? '1' : value < 1.85 ? '1.5' : String(Math.round(value * 2) / 2);
    return `${rounded} mutthi`;
  }
  const rounded = Math.round(value * 4) / 4;
  if (rounded === 0.25) return `¼ ${vessel}`;
  if (rounded === 0.5) return `½ ${vessel}`;
  if (rounded === 0.75) return `¾ ${vessel}`;
  return `${rounded} ${vessel}${rounded > 1 ? 's' : ''}`;
}

export function KitchenRecipePage() {
  const { slug } = useParams<{ slug?: string }>();
  const recipe = getRecipeBySlug(slug);
  const reducedMotion = useReducedMotion();

  const [servings, setServings] = useState(recipe.baseServings);
  const [katoriSize, setKatoriSize] = useState<KatoriSize>('normal');
  const [spiceLevel, setSpiceLevel] = useState(2); // 0 = Halka, 4 = Teekha

  const servingFactor = servings / Math.max(1, recipe.baseServings);
  const katoriFactor = KATORI_SIZE_META[katoriSize].factor;
  const spiceMultiplier = [0.4, 0.7, 1.0, 1.4, 1.85][spiceLevel] ?? 1.0;

  return (
    <div className="mx-auto max-w-4xl space-y-6 pb-24">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <Link
          to="/"
          className="inline-flex min-h-[44px] items-center gap-1.5 rounded-full border border-[#E4D5BC] bg-white px-4 py-2 text-sm font-semibold text-[#2B2118] shadow-sm transition hover:border-[#C24D2C]"
        >
          <ArrowLeft className="h-4 w-4" />
          Masala Dabba
        </Link>
        <span className="rounded-full bg-[#FFF2C2] px-3.5 py-1.5 text-xs font-bold text-[#6E4400]">
          {recipe.totalTimeHint}
        </span>
      </div>

      {/* Dish Hero Header */}
      <motion.section
        initial={reducedMotion ? undefined : { opacity: 0, y: 12 }}
        animate={{ opacity: 1, y: 0 }}
        className="hero-gradient relative overflow-hidden rounded-[28px] p-6 text-[#FFF9EF] shadow-lg sm:p-8"
      >
        <div className="relative z-10 flex flex-col justify-between gap-5 sm:flex-row sm:items-end">
          <div>
            <span className="text-xs font-bold uppercase tracking-widest text-[#FFE4A0]">
              {recipe.hindiName} · Katori &amp; Co.
            </span>
            <h1 className="mt-1 font-display text-3xl font-extrabold leading-tight sm:text-4xl">
              {recipe.name}
            </h1>
            <p className="mt-2 max-w-xl text-sm leading-relaxed text-[#F5E3C8] sm:text-base">
              {recipe.tagline}
            </p>
          </div>
          <Link
            to={`/cook/${recipe.slug}`}
            className="inline-flex min-h-[54px] shrink-0 items-center justify-center gap-2 rounded-2xl bg-[#F2B705] px-6 py-3 text-base font-extrabold text-[#2B2118] shadow-md transition hover:-translate-y-0.5 hover:bg-[#FFD038]"
          >
            <ChefHat className="h-5 w-5" />
            Mummy Mode mein banao →
          </Link>
        </div>
      </motion.section>

      {/* Interactive Scaling Controls: Katori Size, Servings, Halka -> Teekha */}
      <section className="grid gap-4 rounded-[26px] border-2 border-[#E4D5BC] bg-white p-5 shadow-sm sm:grid-cols-3 sm:p-6">
        {/* Katori Size */}
        <div>
          <div className="text-xs font-bold uppercase tracking-wider text-[#665545]">
            Katori Size
          </div>
          <div className="mt-2.5 flex gap-1.5">
            {(['chhoti', 'normal', 'badi'] as KatoriSize[]).map((sz) => (
              <button
                key={sz}
                type="button"
                onClick={() => setKatoriSize(sz)}
                className={`flex min-h-[48px] flex-1 flex-col items-center justify-center rounded-xl border-2 px-1.5 text-xs font-bold transition ${
                  katoriSize === sz
                    ? 'border-[#C24D2C] bg-[#FDF0EA] text-[#9C381C]'
                    : 'border-[#E4D5BC] bg-[#FBF6EC] text-[#665545]'
                }`}
              >
                <span>{KATORI_SIZE_META[sz].label}</span>
                <span className="text-[10px] font-medium opacity-75">
                  {KATORI_SIZE_META[sz].hint}
                </span>
              </button>
            ))}
          </div>
        </div>

        {/* Servings */}
        <div>
          <div className="text-xs font-bold uppercase tracking-wider text-[#665545]">
            Kitne Log? (Servings)
          </div>
          <div className="mt-2.5 flex min-h-[48px] items-center justify-between rounded-xl border-2 border-[#E4D5BC] bg-[#FBF6EC] px-2">
            <button
              type="button"
              aria-label="Decrease servings"
              onClick={() => setServings((s) => Math.max(1, s - 1))}
              className="flex h-10 w-10 items-center justify-center rounded-lg bg-white text-[#2B2118] shadow-sm hover:bg-[#EFE4D0]"
            >
              <Minus className="h-4 w-4" />
            </button>
            <span className="font-display text-xl font-extrabold text-[#2B2118]">
              {servings} log
            </span>
            <button
              type="button"
              aria-label="Increase servings"
              onClick={() => setServings((s) => Math.min(8, s + 1))}
              className="flex h-10 w-10 items-center justify-center rounded-lg bg-white text-[#2B2118] shadow-sm hover:bg-[#EFE4D0]"
            >
              <Plus className="h-4 w-4" />
            </button>
          </div>
        </div>

        {/* Halka -> Teekha Spice Slider */}
        <div>
          <div className="flex items-center justify-between text-xs font-bold uppercase tracking-wider text-[#665545]">
            <span>Mirchi Slider</span>
            <span className="inline-flex items-center gap-1 rounded-full bg-[#FCEBEB] px-2 py-0.5 text-[11px] font-extrabold normal-case text-[#9E2A2B]">
              <Flame className="h-3 w-3" />
              {SPICE_LABELS[spiceLevel]}
            </span>
          </div>
          <input
            type="range"
            min={0}
            max={4}
            step={1}
            value={spiceLevel}
            onChange={(e) => setSpiceLevel(Number(e.target.value))}
            aria-label="Halka to Teekha spice slider"
            className="mt-4 h-2.5 w-full cursor-pointer accent-[#9E2A2B]"
          />
          <div className="mt-1 flex justify-between text-[11px] font-bold text-[#7A6652]">
            <span>Halka</span>
            <span>Teekha</span>
          </div>
        </div>
      </section>

      {/* Ingredients as Visibly Filling Vessels */}
      <section className="space-y-3">
        <h2 className="font-display text-2xl font-bold text-[#2B2118]">
          Saamaan (Katori, Chammach &amp; Chutki mein)
        </h2>

        <div className="grid gap-3 sm:grid-cols-2">
          {recipe.ingredients.map((ing) => {
            const rawCount =
              ing.baseCount *
              servingFactor *
              (ing.scalesWithKatori ? 1 / katoriFactor : 1) *
              (ing.isChilli ? spiceMultiplier : 1);

            // Visual fill reacts smoothly to servings, katori size, and spice slider!
            const baseVisual = (ing.unitFill ?? 0.65) * (ing.isChilli ? spiceMultiplier : Math.min(1.4, servingFactor * 0.85));
            const visualFill = Math.max(0.16, Math.min(1.0, baseVisual));

            const vesselColor = ing.isChilli
              ? '#B3261E'
              : ing.name.toLowerCase().includes('haldi')
                ? '#F2B705'
                : ing.name.toLowerCase().includes('dhaniya')
                  ? '#4E8F43'
                  : ing.name.toLowerCase().includes('paani')
                    ? '#74B3CE'
                    : ing.name.toLowerCase().includes('ghee') || ing.name.toLowerCase().includes('tel')
                      ? '#E5B23E'
                      : recipe.bowlColor;

            return (
              <div
                key={ing.id}
                className={`flex items-center gap-3.5 rounded-2xl border-2 bg-white p-3.5 shadow-sm transition ${
                  ing.isChilli ? 'border-[#E6B8B8] bg-[#FFF8F8]' : 'border-[#E4D5BC]'
                }`}
              >
                <IngredientVessel type={ing.vessel} fill={visualFill} color={vesselColor} />
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-baseline justify-between gap-1">
                    <h3 className="font-display text-lg font-bold leading-snug text-[#2B2118]">
                      {ing.name}
                    </h3>
                    <span
                      className={`rounded-full px-2.5 py-0.5 text-xs font-extrabold ${
                        ing.isChilli
                          ? 'bg-[#FCEBEB] text-[#9E2A2B]'
                          : 'bg-[#FFF2C2] text-[#6E4400]'
                      }`}
                    >
                      {formatAndaazCount(rawCount, ing.vessel)}
                    </span>
                  </div>
                  <p className="mt-0.5 text-xs text-[#665545]">{ing.hinglishNote}</p>
                </div>
              </div>
            );
          })}
        </div>
      </section>

      {/* Bottom Primary Launch CTA */}
      <div className="flex justify-center pt-2">
        <Link
          to={`/cook/${recipe.slug}`}
          className="inline-flex min-h-[58px] w-full max-w-md items-center justify-center gap-2 rounded-2xl bg-[#C24D2C] px-8 py-4 text-lg font-extrabold text-white shadow-lg transition hover:-translate-y-0.5 hover:bg-[#9C381C]"
        >
          <ChefHat className="h-5 w-5" />
          Chalo Mummy Mode shuru karein!
        </Link>
      </div>

      <TasteRescueFab dishName={recipe.name} fixes={recipe.rescue} />
    </div>
  );
}
