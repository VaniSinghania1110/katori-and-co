import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight, BookOpen, Flame, Loader2, Search, Upload } from 'lucide-react';
import { api } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { KITCHEN_RECIPES } from '../data/kitchenRecipes';
import type { StructuredRecipe } from '../types/api';

export function MummyModePickerPage() {
  const { user } = useAuth();
  const [savedRecipes, setSavedRecipes] = useState<StructuredRecipe[]>([]);
  const [loading, setLoading] = useState(true);
  const [query, setQuery] = useState('');

  useEffect(() => {
    let active = true;
    setLoading(true);
    api
      .listRecipes()
      .then((list) => {
        if (active) setSavedRecipes(list);
      })
      .catch(() => {
        if (active) setSavedRecipes([]);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [user?.email]);

  const needle = query.trim().toLowerCase();
  const filteredSaved = needle
    ? savedRecipes.filter(
        (r) =>
          r.recipe_name.toLowerCase().includes(needle) ||
          (r.source_video_filename || '').toLowerCase().includes(needle)
      )
    : savedRecipes;

  const filteredDemo = needle
    ? KITCHEN_RECIPES.filter(
        (r) =>
          r.name.toLowerCase().includes(needle) ||
          r.hindiName.toLowerCase().includes(needle) ||
          r.tagline.toLowerCase().includes(needle)
      )
    : KITCHEN_RECIPES;

  return (
    <div className="mx-auto max-w-5xl space-y-7 pb-12 animate-fade-in">
      {/* Header */}
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div>
          <span className="inline-flex items-center gap-1.5 rounded-full bg-[#FFF2C2] px-3 py-1 text-xs font-semibold uppercase tracking-wider text-[#6E4400]">
            <Flame className="h-3.5 w-3.5 text-[#C24D2C]" />
            Mummy Mode
          </span>
          <h1 className="mt-2 font-serif text-2xl font-bold text-[#2B2118] sm:text-3xl">
            Kaunsi recipe banani hai?
          </h1>
          <p className="mt-1 text-sm text-[#665545]">
            Choose any recipe below to start step-by-step live cooking with animated utensils and colour cues.
          </p>
        </div>

        <Link
          to="/analyze"
          className="inline-flex min-h-[44px] shrink-0 items-center justify-center gap-2 rounded-xl bg-[#C24D2C] px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-[#9C381C]"
        >
          <Upload className="h-4 w-4" />
          Add New Recipe
        </Link>
      </div>

      {/* Search bar */}
      <div className="relative max-w-md">
        <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-[#9A8570]" />
        <input
          type="text"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Search your recipes..."
          aria-label="Search recipes for Mummy Mode"
          className="w-full rounded-xl border border-[#DECDB3] bg-white py-2.5 pl-10 pr-4 text-sm text-[#2B2118] shadow-sm focus:border-[#C24D2C] focus:outline-none"
        />
      </div>

      {/* Section 1: User's Saved / Uploaded Recipes */}
      <section className="space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="flex items-center gap-2 font-serif text-lg font-semibold text-[#2B2118]">
            <BookOpen className="h-4 w-4 text-[#C24D2C]" />
            {user ? `${user.name}'s Saved Recipes` : 'Your Saved & Video Recipes'}
            {!loading && (
              <span className="rounded-full bg-[#EFE4D0] px-2 py-0.5 text-xs font-semibold text-[#5C4A3A]">
                {filteredSaved.length}
              </span>
            )}
          </h2>
          {!user && (
            <Link to="/login" className="text-xs font-semibold text-[#C24D2C] hover:underline">
              Login for personal cookbook →
            </Link>
          )}
        </div>

        {loading ? (
          <div className="flex items-center gap-2 rounded-2xl border border-[#E4D5BC] bg-white p-6 text-sm text-[#6B5B4B]">
            <Loader2 className="h-4 w-4 animate-spin text-[#C24D2C]" />
            Loading recipes...
          </div>
        ) : filteredSaved.length === 0 ? (
          <div className="rounded-2xl border border-dashed border-[#D8C5AB] bg-white/80 p-6 text-sm text-[#6B5B4B]">
            {needle
              ? 'No saved recipes match your search.'
              : 'No uploaded recipes yet. Upload a cooking video or paste a YouTube link in Nuskha Lab to cook it step by step here.'}
          </div>
        ) : (
          <div className="grid gap-3.5 sm:grid-cols-2 lg:grid-cols-3">
            {filteredSaved.map((recipe) => (
              <Link
                key={recipe.recipe_id}
                to={`/cook/recipe/${recipe.recipe_id}`}
                state={{ recipe }}
                className="group flex flex-col justify-between rounded-2xl border border-[#E4D5BC] bg-white p-4 shadow-sm transition hover:-translate-y-0.5 hover:border-[#C24D2C] hover:shadow-md"
              >
                <div>
                  <div className="flex items-center justify-between gap-2 text-[11px] font-semibold">
                    <span className="rounded-full bg-[#EBF5EE] px-2.5 py-0.5 text-[#1F5B35]">
                      {recipe.steps.length} steps
                    </span>
                    <span className="text-[#8C7A68]">
                      {recipe.detected_languages.join(' · ') || 'Video'}
                    </span>
                  </div>
                  <h3 className="mt-2.5 font-serif text-base font-semibold leading-snug text-[#2B2118] group-hover:text-[#C24D2C]">
                    {recipe.recipe_name}
                  </h3>
                  <p className="mt-1 line-clamp-2 text-xs text-[#6B5B4B]">
                    {recipe.family_story || 'Saved from your cooking video.'}
                  </p>
                </div>

                <div className="mt-4 inline-flex items-center gap-1.5 text-xs font-semibold text-[#C24D2C]">
                  Start Mummy Mode
                  <ArrowRight className="h-3.5 w-3.5 transition group-hover:translate-x-0.5" />
                </div>
              </Link>
            ))}
          </div>
        )}
      </section>

      {/* Section 2: Quick Built-In Indian Kitchen Classics */}
      <section className="space-y-3">
        <h2 className="font-serif text-lg font-semibold text-[#2B2118]">
          Quick Kitchen Classics
          <span className="ml-2 rounded-full bg-[#EFE4D0] px-2 py-0.5 text-xs font-semibold text-[#5C4A3A]">
            {filteredDemo.length}
          </span>
        </h2>

        {filteredDemo.length === 0 ? (
          <p className="text-sm text-[#7A6652]">No classic recipes match your search.</p>
        ) : (
          <div className="grid gap-3.5 sm:grid-cols-2 lg:grid-cols-4">
            {filteredDemo.map((dish) => (
              <Link
                key={dish.slug}
                to={`/cook/${dish.slug}`}
                className="group flex flex-col justify-between rounded-2xl border border-[#E4D5BC] bg-white p-4 shadow-sm transition hover:-translate-y-0.5 hover:border-[#C24D2C] hover:shadow-md"
              >
                <div>
                  <div className="flex items-center gap-2.5">
                    <span
                      className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full border-2 border-[#D7DCE4] text-sm font-bold text-[#2B2118]/80"
                      style={{ backgroundColor: dish.bowlColor }}
                      aria-hidden="true"
                    >
                      {dish.name.charAt(0)}
                    </span>
                    <div className="min-w-0">
                      <h3 className="truncate font-serif text-sm font-semibold text-[#2B2118] group-hover:text-[#C24D2C]">
                        {dish.name}
                      </h3>
                      <div className="text-[11px] text-[#8C7A68]">{dish.hindiName}</div>
                    </div>
                  </div>
                  <p className="mt-2.5 line-clamp-2 text-xs text-[#6B5B4B]">{dish.tagline}</p>
                </div>

                <div className="mt-3 flex items-center justify-between text-xs font-semibold">
                  <span className="rounded-full bg-[#FFF2C2] px-2 py-0.5 text-[#6E4400]">
                    {dish.steps.length} steps
                  </span>
                  <span className="inline-flex items-center gap-1 text-[#C24D2C]">
                    Cook
                    <ArrowRight className="h-3.5 w-3.5 transition group-hover:translate-x-0.5" />
                  </span>
                </div>
              </Link>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
