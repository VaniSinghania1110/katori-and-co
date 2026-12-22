import type {
  DemoPreset,
  JobRecord,
  StructuredRecipe,
  SystemHealth,
  TargetLanguage,
  TranslatedRecipeView,
} from '../types/api';

const API_BASE = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '');
export const AUTH_TOKEN_KEY = 'andaaz_auth_token';

export interface AuthUser {
  user_id: string;
  email: string;
  name: string;
  created_at: string;
}

export interface AuthResponse {
  token: string;
  user: AuthUser;
  storage_backend: string;
}

function authHeaders(existing?: HeadersInit): HeadersInit {
  let token: string | null = null;
  try {
    token = localStorage.getItem(AUTH_TOKEN_KEY);
  } catch {
    token = null;
  }
  if (!token) return existing || {};
  return {
    ...(existing as Record<string, string> | undefined),
    Authorization: `Bearer ${token}`,
  };
}

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: authHeaders(init?.headers),
  });
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const data = await res.json();
      if (data?.detail) detail = String(data.detail);
    } catch {
      // Keep default status message
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

export const api = {
  getHealth: () => requestJson<SystemHealth>('/api/health'),

  signup: (name: string, email: string, password: string) =>
    requestJson<AuthResponse>('/api/auth/signup', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ name, email, password }),
    }),

  login: (email: string, password: string) =>
    requestJson<AuthResponse>('/api/auth/login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email, password }),
    }),

  me: () => requestJson<AuthUser>('/api/auth/me'),

  verifyAws: () =>
    requestJson<{
      sts: Record<string, unknown>;
      s3: Record<string, unknown> | null;
      bedrock: Record<string, unknown> | null;
    }>('/api/aws/verify', { method: 'POST' }),

  clearCache: () =>
    requestJson<{ cleared: number; stats: { entries: number; size_kb: number } }>('/api/cache', {
      method: 'DELETE',
    }),

  listDemoPresets: () => requestJson<DemoPreset[]>('/api/demo/presets'),

  seedDemoRecipes: () =>
    requestJson<{ created: number; recipes: StructuredRecipe[] }>('/api/demo/seed', {
      method: 'POST',
    }),

  listRecipes: (params?: { q?: string; lang?: string; onlyAndaaz?: boolean }) => {
    const qs = new URLSearchParams();
    if (params?.q) qs.set('q', params.q);
    if (params?.lang && params.lang !== 'All') qs.set('lang', params.lang);
    if (params?.onlyAndaaz) qs.set('only_andaaz', 'true');
    const query = qs.toString();
    return requestJson<StructuredRecipe[]>(`/api/recipes${query ? `?${query}` : ''}`);
  },

  getRecipe: (recipeId: string) => requestJson<StructuredRecipe>(`/api/recipes/${recipeId}`),

  updateRecipe: (
    recipeId: string,
    payload: Partial<
      Pick<
        StructuredRecipe,
        'recipe_name' | 'family_story' | 'preparation_time' | 'cooking_time' | 'grandmas_special_tips' | 'steps' | 'ingredients'
      >
    >
  ) =>
    requestJson<StructuredRecipe>(`/api/recipes/${recipeId}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),

  deleteRecipe: (recipeId: string) =>
    requestJson<{ deleted: boolean; recipe_id: string }>(`/api/recipes/${recipeId}`, {
      method: 'DELETE',
    }),

  pdfUrl: (recipeId: string) => `${API_BASE}/api/recipes/${recipeId}/export/pdf`,
  jsonUrl: (recipeId: string) => `${API_BASE}/api/recipes/${recipeId}/export/json`,
  mediaUrl: (path: string) => {
    if (!path) return '';
    if (/^https?:\/\//i.test(path)) return path;
    return `${API_BASE}${path.startsWith('/') ? '' : '/'}${path}`;
  },

  translateRecipe: (
    recipeId: string,
    targetLanguage: TargetLanguage,
    allowLiveBedrock = false
  ) =>
    requestJson<TranslatedRecipeView>(`/api/recipes/${recipeId}/translate`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        target_language: targetLanguage,
        allow_live_bedrock: allowLiveBedrock,
      }),
    }),

  startAnalysis: (formData: FormData) =>
    requestJson<{ job_id: string; status: string; mode: string; message: string }>(
      '/api/recipes/analyze',
      { method: 'POST', body: formData }
    ),

  retryJob: (jobId: string) =>
    requestJson<{ job_id: string; status: string; mode: string; message: string }>(
      `/api/recipes/analyze/${jobId}/retry`,
      { method: 'POST' }
    ),

  resumeJobWithTranscript: (jobId: string, manualTranscript: string, languageOptions?: string[]) =>
    requestJson<{ job_id: string; status: string; mode: string; message: string }>(
      `/api/recipes/analyze/${jobId}/resume`,
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          manual_transcript: manualTranscript,
          language_options: languageOptions,
        }),
      }
    ),

  listJobs: () => requestJson<JobRecord[]>('/api/jobs'),
  getJob: (jobId: string) => requestJson<JobRecord>(`/api/jobs/${jobId}`),
};

export function formatTimestamp(seconds: number): string {
  const total = Math.max(0, Math.round(seconds));
  const h = Math.floor(total / 3600);
  const m = Math.floor((total % 3600) / 60);
  const s = total % 60;
  const pad = (n: number) => String(n).padStart(2, '0');
  return h > 0 ? `${pad(h)}:${pad(m)}:${pad(s)}` : `${pad(m)}:${pad(s)}`;
}
