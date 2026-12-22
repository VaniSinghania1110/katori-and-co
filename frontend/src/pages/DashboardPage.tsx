import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowRight,
  BookOpen,
  Clock,
  Loader2,
  Sparkles,
  Upload,
} from 'lucide-react';
import { api } from '../api/client';
import { HeroBanner, MetricTile } from '../components/Badges';
import { useAppMode } from '../context/ModeContext';
import type { JobRecord, StructuredRecipe } from '../types/api';

export function DashboardPage() {
  const { mode, health, refreshHealth } = useAppMode();
  const [recipes, setRecipes] = useState<StructuredRecipe[]>([]);
  const [jobs, setJobs] = useState<JobRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [seeding, setSeeding] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const loadData = async () => {
    setLoading(true);
    setError(null);
    try {
      const [recList, jobList] = await Promise.all([api.listRecipes(), api.listJobs()]);
      setRecipes(recList);
      setJobs(jobList);
      await refreshHealth();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not connect to FastAPI backend.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadData();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleSeed = async () => {
    setSeeding(true);
    setNotice(null);
    setError(null);
    try {
      const res = await api.seedDemoRecipes();
      setNotice(`Added ${res.created} sample family recipes to My Cookbook!`);
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to seed sample recipes.');
    } finally {
      setSeeding(false);
    }
  };

  const totalSteps = recipes.reduce((acc, r) => acc + r.steps.length, 0);
  const totalAndaaz = recipes.reduce(
    (acc, r) => acc + r.ingredients.filter((i) => !i.quantity_specified).length,
    0
  );

  return (
    <div className="space-y-6 animate-fade-in">
      <HeroBanner
        eyebrow={mode === 'mock' ? 'Local Mock Mode · Safe Default' : 'AWS Cloud Mode Selected'}
        title="Kitchen Dashboard"
        subtitle="Track preserved family recipes, recent video analysis jobs, cache savings, and launch a new cooking video analysis in one click."
        actions={
          <>
            <Link
              to="/analyze"
              className="inline-flex items-center gap-2 rounded-xl bg-[#C24D2C] px-4 py-2.5 text-sm font-semibold text-white shadow transition hover:bg-[#A33D20]"
            >
              <Upload className="h-4 w-4" />
              Upload & Analyze
            </Link>
            <button
              type="button"
              onClick={handleSeed}
              disabled={seeding}
              className="inline-flex items-center gap-2 rounded-xl border border-[#FFF8EC]/35 bg-[#FFF8EC]/15 px-4 py-2.5 text-sm font-semibold text-[#FFF8EC] transition hover:bg-[#FFF8EC]/25 disabled:opacity-60"
            >
              {seeding ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
              Load 3 Sample Recipes
            </button>
          </>
        }
      />

      {notice && (
        <div className="rounded-xl border border-[#B7DEC4] bg-[#EBF5EE] px-4 py-3 text-sm font-medium text-[#1F5B35]">
          {notice}
        </div>
      )}
      {error && (
        <div className="rounded-xl border border-[#E4A6A6] bg-[#FDECEC] px-4 py-3 text-sm font-medium text-[#7A2424]">
          {error}
        </div>
      )}

      <div className="grid grid-cols-2 gap-4 md:grid-cols-5">
        <MetricTile label="Saved Recipes" value={recipes.length} sub="Local cookbook JSON" />
        <MetricTile label="Cooking Steps" value={totalSteps} sub="Preserved verbatim" accent="audio" />
        <MetricTile label="Andaaz Cues" value={totalAndaaz} sub="Never fabricated" accent="video" />
        <MetricTile
          label="Cached Responses"
          value={health?.cache_stats.entries ?? 0}
          sub={`${health?.cache_stats.size_kb ?? 0} KB saved`}
          accent="ai"
        />
        <MetricTile
          label="Credit Guard"
          value="$25 Cap"
          sub={health?.aws_config.config_ready ? 'AWS Ready' : 'Mock Safe Mode'}
          accent="unk"
        />
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        {/* Recent Recipes */}
        <section className="lg:col-span-2">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="font-serif text-2xl font-bold text-[#2B2118]">Recent Recipes</h2>
            <Link to="/cookbook" className="text-xs font-semibold text-[#C24D2C] hover:underline">
              View all →
            </Link>
          </div>
          {loading ? (
            <div className="flex items-center gap-2 rounded-xl border border-[#E5DAC8] bg-white p-8 text-sm text-[#6B5B4B]">
              <Loader2 className="h-4 w-4 animate-spin text-[#C24D2C]" />
              Loading recipes...
            </div>
          ) : recipes.length === 0 ? (
            <div className="rounded-xl border border-dashed border-[#D8C9B2] bg-white p-8 text-center">
              <BookOpen className="mx-auto h-8 w-8 text-[#C24D2C]/70" />
              <p className="mt-2 text-sm text-[#6B5B4B]">
                No recipes saved yet. Upload a cooking video or click <strong>Load 3 Sample Recipes</strong> above.
              </p>
            </div>
          ) : (
            <div className="grid gap-4 sm:grid-cols-2">
              {recipes.slice(0, 4).map((r) => {
                const andaaz = r.ingredients.filter((i) => !i.quantity_specified).length;
                return (
                  <Link
                    key={r.recipe_id}
                    to={`/recipes/${r.recipe_id}`}
                    className="group rounded-xl border border-[#E5DAC8] border-t-4 border-t-[#C24D2C] bg-white p-4 shadow-sm transition hover:-translate-y-0.5 hover:shadow-md"
                  >
                    <h3 className="font-serif text-lg font-bold text-[#2B2118] group-hover:text-[#C24D2C]">
                      {r.recipe_name}
                    </h3>
                    <p className="mt-1 line-clamp-2 text-xs text-[#6B5B4B]">
                      {r.family_story || 'Grounded family recipe with transparent evidence.'}
                    </p>
                    <div className="mt-3 flex flex-wrap gap-1.5 text-[11px] font-semibold">
                      <span className="rounded-full bg-[#EBF5EE] px-2 py-0.5 text-[#1F5B35]">
                        {r.steps.length} steps
                      </span>
                      <span className="rounded-full bg-[#ECF2F9] px-2 py-0.5 text-[#1E4973]">
                        {r.ingredients.length} ingredients
                      </span>
                      <span className="rounded-full bg-[#FFF1D6] px-2 py-0.5 text-[#8A4D08]">
                        {andaaz} andaaz
                      </span>
                    </div>
                  </Link>
                );
              })}
            </div>
          )}
        </section>

        {/* Recent Analysis Jobs */}
        <section>
          <h2 className="mb-3 font-serif text-2xl font-bold text-[#2B2118]">Recent Jobs</h2>
          <div className="space-y-2.5">
            {jobs.length === 0 ? (
              <div className="rounded-xl border border-[#E5DAC8] bg-white p-5 text-xs text-[#6B5B4B]">
                No background video analysis jobs yet. Start one from <strong>Upload & Analyze</strong>.
              </div>
            ) : (
              jobs.slice(0, 6).map((job) => (
                <Link
                  key={job.job_id}
                  to={`/jobs/${job.job_id}`}
                  className="flex items-center justify-between gap-3 rounded-xl border border-[#E5DAC8] bg-white p-3.5 shadow-sm transition hover:border-[#C24D2C]/50"
                >
                  <div className="min-w-0">
                    <div className="truncate text-sm font-semibold text-[#2B2118]">{job.filename}</div>
                    <div className="mt-0.5 flex items-center gap-1.5 text-[11px] text-[#7A6652]">
                      <Clock className="h-3 w-3" />
                      {job.mode.toUpperCase()} · {job.status}
                    </div>
                  </div>
                  <ArrowRight className="h-4 w-4 shrink-0 text-[#9A8570]" />
                </Link>
              ))
            )}
          </div>
        </section>
      </div>
    </div>
  );
}
