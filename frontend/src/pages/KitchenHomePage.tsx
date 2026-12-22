import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { AnimatePresence, motion, useReducedMotion } from 'framer-motion';
import {
  ArrowRight,
  BookOpen,
  Clock,
  Flame,
  LifeBuoy,
  Scale,
  Upload,
} from 'lucide-react';
import { api } from '../api/client';
import { MasalaDabba } from '../components/utensils/MasalaDabba';
import { TasteRescueFab } from '../components/utensils/TasteRescueFab';
import { useAuth } from '../context/AuthContext';
import { KITCHEN_RECIPES, type DabbaCategory } from '../data/kitchenRecipes';
import type { StructuredRecipe } from '../types/api';

const CATEGORY_META: Record<DabbaCategory, { title: string; subtitle: string }> = {
  all: {
    title: 'Saari Classic Recipes',
    subtitle: 'Hand-picked ghar ka khana — tap Saamaan to scale or Banao to cook live.',
  },
  quick: {
    title: 'Quick Meals',
    subtitle: 'Jhatpat banne wali everyday dishes, zero fuss.',
  },
  sweets: {
    title: 'Meetha & Sweets',
    subtitle: 'Desi ghee ki khushbu aur slow-roasted golden colour.',
  },
  leftovers: {
    title: 'Leftovers Jugaad',
    subtitle: 'Bache hue khane ko naya swaad dene ke smart ideas.',
  },
};

export function KitchenHomePage() {
  const { user } = useAuth();
  const [category, setCategory] = useState<DabbaCategory>('all');
  const [savedRecipes, setSavedRecipes] = useState<StructuredRecipe[]>([]);
  const reducedMotion = useReducedMotion();

  useEffect(() => {
    let active = true;
    api
      .listRecipes()
      .then((list) => {
        if (active) setSavedRecipes(list.slice(0, 3));
      })
      .catch(() => {
        if (active) setSavedRecipes([]);
      });
    return () => {
      active = false;
    };
  }, [user?.email]);

  const visibleRecipes =
    category === 'all'
      ? KITCHEN_RECIPES
      : KITCHEN_RECIPES.filter((r) => r.categories.includes(category));

  const meta = CATEGORY_META[category];

  return (
    <div className="mx-auto max-w-6xl space-y-12 pb-20">
      {/* 1. Editorial Kitchen Hero + Interactive Masala Dabba */}
      <section className="relative overflow-hidden rounded-[32px] border border-[#E8DAC3] bg-gradient-to-br from-[#FFFDF8] via-[#FAF2E3] to-[#F3E5CC] px-6 py-8 shadow-[0_14px_45px_-22px_rgba(43,33,24,0.2)] sm:px-10 sm:py-12">
        <div className="grid items-center gap-10 lg:grid-cols-[1.08fr_0.92fr]">
          {/* Left Copy & Actions */}
          <div className="space-y-5 text-center lg:text-left">
            <span className="inline-flex items-center gap-1.5 rounded-full border border-[#E6C56B] bg-[#FFF5CF] px-3.5 py-1 text-[11px] font-semibold uppercase tracking-widest text-[#6E4400]">
              Katori &amp; Co. · Ghar Jaisa Khana
            </span>

            <h1 className="font-serif text-4xl font-bold leading-[1.12] tracking-tight text-[#2B2118] sm:text-5xl">
              Naap nahi, <span className="text-[#C24D2C]">andaaza</span>{' '}
              <span className="text-[#9E2A2B]">chalta hai</span>.
            </h1>

            <p className="mx-auto max-w-lg text-[15px] leading-relaxed text-[#5E4E3F] sm:text-base lg:mx-0">
              Tap any katori inside the <strong>masala dabba</strong> to browse dishes, measure in
              real katoris &amp; chutkis, or turn any YouTube / MP4 cooking video into your own
              step-by-step recipe book.
            </p>

            {/* Primary & Secondary CTAs */}
            <div className="flex flex-wrap items-center justify-center gap-3 pt-1 lg:justify-start">
              <Link
                to="/cook"
                className="inline-flex min-h-[50px] items-center gap-2 rounded-2xl bg-[#C24D2C] px-6 py-3 text-sm font-semibold text-white shadow-[0_8px_20px_-6px_rgba(194,77,44,0.55)] transition hover:-translate-y-0.5 hover:bg-[#A33D20]"
              >
                <Flame className="h-4 w-4" />
                Mummy Mode Kholo
                <ArrowRight className="h-4 w-4" />
              </Link>
              <Link
                to="/analyze"
                className="inline-flex min-h-[50px] items-center gap-2 rounded-2xl border border-[#D8C7AE] bg-white px-5 py-3 text-sm font-semibold text-[#2B2118] shadow-sm transition hover:border-[#C24D2C] hover:text-[#C24D2C]"
              >
                <Upload className="h-4 w-4" />
                Video se Recipe Banao
              </Link>
            </div>

            {/* Subtle 3-Pillar Kitchen Strip */}
            <div className="flex flex-wrap items-center justify-center gap-x-5 gap-y-2 pt-3 text-xs font-medium text-[#6B5A49] lg:justify-start">
              <span className="inline-flex items-center gap-1.5">
                <Scale className="h-3.5 w-3.5 text-[#C24D2C]" />
                Katori &amp; chutki scaling
              </span>
              <span className="inline-flex items-center gap-1.5">
                <Flame className="h-3.5 w-3.5 text-[#D9822B]" />
                Live colour kadhai
              </span>
              <span className="inline-flex items-center gap-1.5">
                <LifeBuoy className="h-3.5 w-3.5 text-[#9E2A2B]" />
                Instant Taste Rescue
              </span>
            </div>
          </div>

          {/* Right Overhead Brushed-Steel Masala Dabba */}
          <div className="py-1">
            <MasalaDabba active={category} onSelect={setCategory} />
          </div>
        </div>
      </section>

      {/* 2. Filtered Classic Dishes (Tactile Warm Rows) */}
      <section className="space-y-5">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <h2 className="font-serif text-2xl font-bold text-[#2B2118] sm:text-3xl">
              {meta.title}
            </h2>
            <p className="mt-1 text-sm text-[#6B5B4B]">{meta.subtitle}</p>
          </div>
          <span className="rounded-full bg-[#EFE4D0] px-3 py-1 text-xs font-semibold text-[#5C4A3A]">
            {visibleRecipes.length} {visibleRecipes.length === 1 ? 'dish' : 'dishes'}
          </span>
        </div>

        <div className="grid gap-4 md:grid-cols-2">
          <AnimatePresence mode="popLayout">
            {visibleRecipes.map((recipe) => (
              <motion.article
                layout={!reducedMotion}
                key={recipe.slug}
                initial={reducedMotion ? undefined : { opacity: 0, y: 12 }}
                animate={{ opacity: 1, y: 0 }}
                exit={reducedMotion ? undefined : { opacity: 0, scale: 0.96 }}
                transition={{ duration: 0.24 }}
                className="group flex flex-col justify-between gap-4 rounded-3xl border border-[#E6D7C0] bg-white p-5 shadow-[0_6px_22px_-16px_rgba(43,33,24,0.2)] transition hover:-translate-y-0.5 hover:border-[#C24D2C]/55 hover:shadow-md"
              >
                <div className="flex items-start gap-4">
                  {/* Miniature overhead steel katori swatch */}
                  <div
                    className="relative flex h-14 w-14 shrink-0 items-center justify-center rounded-full border-4 border-[#CFD5DF] shadow-[0_6px_14px_rgba(43,33,24,0.16),inset_0_3px_8px_rgba(255,255,255,0.45)]"
                    style={{ backgroundColor: recipe.bowlColor }}
                    aria-hidden="true"
                  >
                    <span className="font-serif text-lg font-bold text-[#2B2118]/75">
                      {recipe.name.charAt(0)}
                    </span>
                  </div>

                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-baseline justify-between gap-1.5">
                      <h3 className="font-serif text-xl font-bold text-[#2B2118] group-hover:text-[#C24D2C]">
                        {recipe.name}
                      </h3>
                      <span className="text-xs font-medium text-[#8C7A68]">{recipe.hindiName}</span>
                    </div>
                    <p className="mt-1 text-sm leading-relaxed text-[#665545]">{recipe.tagline}</p>

                    <div className="mt-2.5 flex flex-wrap items-center gap-2 text-[11px] font-semibold">
                      <span className="inline-flex items-center gap-1 rounded-full bg-[#FFF2C2] px-2.5 py-0.5 text-[#6E4400]">
                        <Clock className="h-3 w-3" />
                        {recipe.totalTimeHint}
                      </span>
                      <span className="rounded-full bg-[#EBF5EE] px-2.5 py-0.5 text-[#1F5B35]">
                        {recipe.steps.length} steps
                      </span>
                    </div>
                  </div>
                </div>

                <div className="flex items-center gap-2.5 border-t border-[#F2E8D8] pt-3.5">
                  <Link
                    to={`/dish/${recipe.slug}`}
                    className="inline-flex min-h-[42px] flex-1 items-center justify-center gap-1.5 rounded-xl border border-[#DFD0B8] bg-[#FBF6EC] px-4 py-2 text-xs font-semibold text-[#2B2118] transition hover:bg-[#EFE4D0]"
                  >
                    Saamaan &amp; Scaling
                  </Link>
                  <Link
                    to={`/cook/${recipe.slug}`}
                    className="inline-flex min-h-[42px] flex-1 items-center justify-center gap-1.5 rounded-xl bg-[#C24D2C] px-4 py-2 text-xs font-semibold text-white transition hover:bg-[#9C381C]"
                  >
                    Mummy Mode
                    <ArrowRight className="h-3.5 w-3.5" />
                  </Link>
                </div>
              </motion.article>
            ))}
          </AnimatePresence>
        </div>
      </section>

      {/* 3. Personal Saved / Uploaded Recipes Peek */}
      {savedRecipes.length > 0 && (
        <section className="space-y-4">
          <div className="flex flex-wrap items-end justify-between gap-2">
            <div>
              <h2 className="flex items-center gap-2 font-serif text-xl font-bold text-[#2B2118] sm:text-2xl">
                <BookOpen className="h-5 w-5 text-[#C24D2C]" />
                {user ? `${user.name}'s Recipe Kitaab` : 'Recent From Nuskha Lab'}
              </h2>
              <p className="mt-0.5 text-sm text-[#6B5B4B]">
                Jump straight back into recipes created from your videos or YouTube links.
              </p>
            </div>
            <Link
              to="/cookbook"
              className="inline-flex items-center gap-1 text-xs font-semibold text-[#C24D2C] hover:underline"
            >
              Open Recipe Kitaab
              <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>

          <div className="grid gap-3.5 sm:grid-cols-2 lg:grid-cols-3">
            {savedRecipes.map((rec) => (
              <Link
                key={rec.recipe_id}
                to={`/cook/recipe/${rec.recipe_id}`}
                state={{ recipe: rec }}
                className="group flex flex-col justify-between rounded-2xl border border-[#E6D7C0] bg-white p-4 shadow-sm transition hover:-translate-y-0.5 hover:border-[#C24D2C]"
              >
                <div>
                  <span className="inline-block rounded-full bg-[#EBF5EE] px-2.5 py-0.5 text-[11px] font-semibold text-[#1F5B35]">
                    {rec.steps.length} steps
                  </span>
                  <h3 className="mt-2 font-serif text-base font-semibold leading-snug text-[#2B2118] group-hover:text-[#C24D2C]">
                    {rec.recipe_name}
                  </h3>
                  <p className="mt-1 line-clamp-2 text-xs text-[#6B5B4B]">
                    {rec.family_story || 'Saved from your cooking video.'}
                  </p>
                </div>
                <span className="mt-3 inline-flex items-center gap-1 text-xs font-semibold text-[#C24D2C]">
                  Cook in Mummy Mode
                  <ArrowRight className="h-3.5 w-3.5 transition group-hover:translate-x-0.5" />
                </span>
              </Link>
            ))}
          </div>
        </section>
      )}

      <TasteRescueFab dishName="Tadka Dal" fixes={KITCHEN_RECIPES[0].rescue} />
    </div>
  );
}
