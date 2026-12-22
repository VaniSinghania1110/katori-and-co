import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  BookOpen,
  FileText,
  Flame,
  Loader2,
  Search,
  Trash2,
  Upload,
} from 'lucide-react';
import { api } from '../api/client';
import { HeroBanner } from '../components/Badges';
import { useAuth } from '../context/AuthContext';
import type { StructuredRecipe } from '../types/api';

export function CookbookPage() {
  const { user } = useAuth();
  const [recipes, setRecipes] = useState<StructuredRecipe[]>([]);
  const [allLangs, setAllLangs] = useState<string[]>([]);
  const [q, setQ] = useState('');
  const [lang, setLang] = useState('All');
  const [onlyAndaaz, setOnlyAndaaz] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadRecipes = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await api.listRecipes({ q: q.trim() || undefined, lang, onlyAndaaz });
      setRecipes(data);
      if (!q && lang === 'All' && !onlyAndaaz) {
        const langs = Array.from(new Set(data.flatMap((r) => r.detected_languages))).sort();
        setAllLangs(langs);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load recipes.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadRecipes();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [lang, onlyAndaaz, user?.email]);

  const handleDelete = async (recipeId: string, name: string) => {
    try {
      await api.deleteRecipe(recipeId);
      setRecipes((prev) => prev.filter((r) => r.recipe_id !== recipeId));
    } catch (err) {
      setError(err instanceof Error ? err.message : `Could not delete ${name}.`);
    }
  };

  return (
    <div className="space-y-6 animate-fade-in">
      <HeroBanner
        eyebrow={user ? `Signed in as ${user.email}` : 'Shared Public Cookbook'}
        title={user ? `${user.name}'s Recipe Book` : 'My Family Cookbook'}
        subtitle="Search, filter, open in Mummy Mode, edit, or export your preserved recipes as heirloom PDF or JSON."
      />

      {!user && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-[#E9C67B] bg-[#FFF8DC] px-4 py-3 text-sm text-[#5E3A00]">
          <span>Sign in to keep your own private recipe book synced to your account.</span>
          <div className="flex gap-2">
            <Link to="/login" className="rounded-lg bg-white px-3.5 py-1.5 text-xs font-semibold text-[#2B2118] shadow-sm">
              Login
            </Link>
            <Link to="/signup" className="rounded-lg bg-[#C24D2C] px-3.5 py-1.5 text-xs font-semibold text-white">
              Sign up
            </Link>
          </div>
        </div>
      )}

      {/* Search & Filters */}
      <div className="flex flex-wrap items-center gap-3 rounded-2xl border border-[#E5DAC8] bg-white p-4 shadow-sm">
        <div className="relative min-w-[220px] flex-1">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[#9A8570]" />
          <input
            value={q}
            onChange={(e) => setQ(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter') void loadRecipes();
            }}
            placeholder="Search recipe name, ingredient, or filename..."
            className="w-full rounded-xl border border-[#DECDB3] bg-[#FBF8F3] py-2 pl-9 pr-3 text-sm text-[#2B2118] focus:border-[#C24D2C] focus:outline-none"
          />
        </div>
        <button
          type="button"
          onClick={() => void loadRecipes()}
          className="rounded-xl bg-[#2B2118] px-4 py-2 text-xs font-semibold text-[#FFF8EC]"
        >
          Search
        </button>
        <select
          value={lang}
          onChange={(e) => setLang(e.target.value)}
          className="rounded-xl border border-[#DECDB3] bg-[#FBF8F3] px-3 py-2 text-sm text-[#2B2118]"
        >
          <option value="All">All languages</option>
          {allLangs.map((l) => (
            <option key={l} value={l}>
              {l}
            </option>
          ))}
        </select>
        <label className="flex items-center gap-2 text-xs font-semibold text-[#5C4A3A]">
          <input
            type="checkbox"
            checked={onlyAndaaz}
            onChange={(e) => setOnlyAndaaz(e.target.checked)}
            className="accent-[#C24D2C]"
          />
          Only with andaaz cues
        </label>
      </div>

      {error && (
        <div className="rounded-xl border border-[#E4A6A6] bg-[#FDECEC] px-4 py-3 text-sm text-[#7A2424]">
          {error}
        </div>
      )}

      {loading ? (
        <div className="flex items-center gap-2 rounded-2xl border border-[#E5DAC8] bg-white p-10 text-sm text-[#6B5B4B]">
          <Loader2 className="h-4 w-4 animate-spin text-[#C24D2C]" />
          Loading cookbook...
        </div>
      ) : recipes.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-[#D8C9B2] bg-white p-10 text-center">
          <BookOpen className="mx-auto h-9 w-9 text-[#C24D2C]/70" />
          <p className="mt-3 text-sm text-[#6B5B4B]">No matching recipes in your cookbook yet.</p>
          <Link
            to="/analyze"
            className="mt-4 inline-flex items-center gap-2 rounded-xl bg-[#C24D2C] px-5 py-2.5 text-sm font-semibold text-white"
          >
            <Upload className="h-4 w-4" />
            Upload & Analyze Video
          </Link>
        </div>
      ) : (
        <div className="grid gap-5 md:grid-cols-2">
          {recipes.map((recipe) => {
            const andaaz = recipe.ingredients.filter((i) => !i.quantity_specified).length;
            return (
              <article
                key={recipe.recipe_id}
                className="flex flex-col justify-between rounded-2xl border border-[#E5DAC8] border-t-4 border-t-[#C24D2C] bg-white p-5 shadow-sm transition hover:-translate-y-0.5 hover:shadow-md"
              >
                <div>
                  <h2 className="font-serif text-xl font-bold text-[#2B2118]">{recipe.recipe_name}</h2>
                  <p className="mt-1.5 line-clamp-2 text-sm text-[#6B5B4B]">
                    {recipe.family_story || 'Preserved family recipe with transparent evidence.'}
                  </p>
                  <div className="mt-3 flex flex-wrap gap-1.5 text-[11px] font-bold">
                    <span className="rounded-full bg-[#EBF5EE] px-2.5 py-0.5 text-[#1F5B35]">
                      {recipe.steps.length} steps
                    </span>
                    <span className="rounded-full bg-[#ECF2F9] px-2.5 py-0.5 text-[#1E4973]">
                      {recipe.ingredients.length} ingredients
                    </span>
                    <span className="rounded-full bg-[#FFF1D6] px-2.5 py-0.5 text-[#8A4D08]">
                      {andaaz} andaaz
                    </span>
                    {recipe.detected_languages.map((l) => (
                      <span key={l} className="rounded-full bg-[#F3F2F0] px-2.5 py-0.5 text-[#544E46]">
                        {l}
                      </span>
                    ))}
                  </div>
                </div>

                <div className="mt-5 flex flex-wrap items-center gap-2 border-t border-[#F0E8DA] pt-3">
                  <Link
                    to={`/cook/recipe/${recipe.recipe_id}`}
                    state={{ recipe }}
                    className="inline-flex items-center justify-center gap-1 rounded-xl bg-[#F2B705] px-3 py-2 text-xs font-extrabold text-[#2B2118] transition hover:bg-[#E0A700]"
                  >
                    <Flame className="h-3.5 w-3.5 text-[#9E2A2B]" />
                    Cook ({recipe.steps.length})
                  </Link>
                  <Link
                    to={`/recipes/${recipe.recipe_id}`}
                    className="flex-1 rounded-xl bg-[#C24D2C] px-3 py-2 text-center text-xs font-bold text-white transition hover:bg-[#A33D20]"
                  >
                    Open Recipe
                  </Link>
                  <a
                    href={api.pdfUrl(recipe.recipe_id)}
                    className="inline-flex items-center gap-1 rounded-xl border border-[#DECDB3] bg-[#FBF8F3] px-3 py-2 text-xs font-semibold text-[#2B2118] hover:bg-[#EFE6D7]"
                  >
                    <FileText className="h-3.5 w-3.5" />
                    PDF
                  </a>
                  <button
                    type="button"
                    onClick={() => void handleDelete(recipe.recipe_id, recipe.recipe_name)}
                    aria-label={`Delete ${recipe.recipe_name}`}
                    className="rounded-xl border border-[#E4A6A6] bg-[#FDECEC] p-2 text-[#7A2424] hover:bg-[#FBD7D7]"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              </article>
            );
          })}
        </div>
      )}
    </div>
  );
}
