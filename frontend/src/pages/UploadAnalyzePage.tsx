import { useEffect, useState, type FormEvent } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  AlertTriangle,
  BookOpen,
  Cloud,
  FileText,
  Film,
  Globe,
  Link2,
  Loader2,
  Lock,
  LogIn,
  Sparkles,
  Upload,
} from 'lucide-react';
import { api } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { useAppMode } from '../context/ModeContext';

type InputSource = 'upload' | 'youtube' | 'preset';
type PrefLang = 'hinglish' | 'hi' | 'en';

const SOURCE_OPTIONS: { key: InputSource; label: string; sub: string; icon: typeof Film }[] = [
  { key: 'upload', label: 'Upload Video', sub: 'MP4 or MOV', icon: Film },
  { key: 'youtube', label: 'YouTube Link', sub: 'Watch or Shorts URL', icon: Link2 },
  { key: 'preset', label: 'Transcript / Steps', sub: 'Paste or type', icon: FileText },
];

const LANG_OPTIONS: { key: PrefLang; label: string; hint: string }[] = [
  { key: 'hinglish', label: 'Hinglish', hint: 'hi-IN + en-IN' },
  { key: 'hi', label: 'हिन्दी (Hindi)', hint: 'Devanagari / hi-IN' },
  { key: 'en', label: 'English', hint: 'en-IN' },
];

export function UploadAnalyzePage() {
  const { user, loading: authLoading } = useAuth();
  const { mode, health } = useAppMode();
  const navigate = useNavigate();

  const [source, setSource] = useState<InputSource>('youtube');
  const [recipeName, setRecipeName] = useState('');
  const [preferredLanguage, setPreferredLanguage] = useState<PrefLang>('hinglish');

  // Input payloads
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [youtubeUrl, setYoutubeUrl] = useState('');
  const [transcriptText, setTranscriptText] = useState('');

  // AWS Cloud Mode approval (hidden when in Mock Mode)
  const [awsConfirmed, setAwsConfirmed] = useState(false);

  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!selectedFile) {
      setPreviewUrl(null);
      return;
    }
    const url = URL.createObjectURL(selectedFile);
    setPreviewUrl(url);
    return () => URL.revokeObjectURL(url);
  }, [selectedFile]);

  const awsReady = Boolean(health?.aws_config.config_ready && health?.aws_config.credentials_found);
  const dynamoReady = Boolean(health?.storage_status?.dynamodb_configured);

  if (authLoading) {
    return (
      <div className="flex items-center justify-center gap-2 py-20 text-sm text-[#6B5B4B]">
        <Loader2 className="h-5 w-5 animate-spin text-[#C24D2C]" />
        Loading Nuskha Lab…
      </div>
    );
  }

  if (!user) {
    return (
      <div className="mx-auto max-w-xl py-8 sm:py-12 animate-fade-in">
        <div className="rounded-[28px] border-2 border-[#E4D5BC] bg-white p-7 text-center shadow-sm sm:p-10">
          <span className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-[#FDF1EC] text-[#C24D2C]">
            <Lock className="h-7 w-7" />
          </span>
          <span className="mt-4 inline-block rounded-full bg-[#FFF2C2] px-3 py-1 text-[11px] font-semibold uppercase tracking-wider text-[#6E4400]">
            Nuskha Lab · Members Only
          </span>
          <h1 className="mt-3 font-serif text-2xl font-bold text-[#2B2118] sm:text-3xl">
            Sign up to create your own recipe book
          </h1>
          <p className="mx-auto mt-2 max-w-md text-sm leading-relaxed text-[#665545]">
            Uploading MP4 videos, extracting YouTube cooking steps, and saving custom recipes to
            your personal <strong>Recipe Kitaab</strong> is available for signed-in users.
          </p>

          <div className="mt-6 flex flex-wrap items-center justify-center gap-3">
            <Link
              to="/signup"
              state={{ from: '/analyze' }}
              className="inline-flex min-h-[48px] items-center justify-center gap-2 rounded-xl bg-[#C24D2C] px-6 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-[#9C381C]"
            >
              <Sparkles className="h-4 w-4" />
              Sign up &amp; Start
            </Link>
            <Link
              to="/login"
              state={{ from: '/analyze' }}
              className="inline-flex min-h-[48px] items-center justify-center gap-2 rounded-xl border border-[#DECDB3] bg-[#FBF6EC] px-6 py-2.5 text-sm font-semibold text-[#2B2118] transition hover:border-[#C24D2C]"
            >
              <LogIn className="h-4 w-4 text-[#C24D2C]" />
              Login
            </Link>
          </div>
        </div>
      </div>
    );
  }

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);

    if (source === 'upload' && !selectedFile) {
      setError('Please choose an MP4 or MOV cooking video first.');
      return;
    }
    if (source === 'youtube' && !youtubeUrl.trim()) {
      setError('Please paste a YouTube cooking video link first.');
      return;
    }
    if (source === 'preset' && !transcriptText.trim()) {
      setError('Please paste or type your cooking instructions / transcript.');
      return;
    }
    if (mode === 'aws' && !awsConfirmed) {
      setError('Please tick the AWS confirmation checkbox before running live cloud services.');
      return;
    }

    const fd = new FormData();
    fd.append('mode', mode);
    fd.append('video_source', source);
    fd.append('recipe_name', recipeName.trim());
    fd.append('preferred_language', preferredLanguage);
    fd.append('language_options', preferredLanguage === 'hi' ? 'hi-IN' : preferredLanguage === 'en' ? 'en-IN' : 'hi-IN,en-IN');
    fd.append('youtube_url', source === 'youtube' ? youtubeUrl.trim() : '');
    fd.append('custom_transcript', transcriptText.trim());
    fd.append('preset_key', '');
    // OpenCV & cost-safety settings stay silently in the backend — never cluttered in UI
    fd.append('enable_visual_analysis', source === 'upload' ? 'true' : 'false');
    fd.append('auto_save', 'true');
    fd.append('upload_outputs_to_s3', mode === 'aws' ? 'true' : 'false');
    fd.append('delete_temp_video_after', 'true');
    fd.append('enable_bedrock_vision', mode === 'aws' && source === 'upload' ? 'true' : 'false');
    fd.append('use_strands_agent', mode === 'aws' ? 'true' : 'false');
    fd.append('aws_cost_confirmed', String(awsConfirmed));

    if (source === 'upload' && selectedFile) {
      fd.append('file', selectedFile);
    }

    setSubmitting(true);
    try {
      const res = await api.startAnalysis(fd);
      navigate(`/jobs/${res.job_id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not start recipe generation.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="mx-auto max-w-3xl space-y-6 pb-16 animate-fade-in">
      {/* Clean Hero Header */}
      <section className="hero-gradient rounded-[28px] p-6 text-[#FFF9EF] shadow-lg sm:p-8">
        <span className="inline-flex items-center gap-1.5 rounded-full bg-white/15 px-3 py-1 text-xs font-bold uppercase tracking-wider text-[#FFE4A0]">
          <Sparkles className="h-3.5 w-3.5" />
          {mode === 'aws' ? 'AWS Cloud Powered · ap-south-1' : 'Local Studio · Auto-Saved to Cookbook'}
        </span>
        <h1 className="mt-2 font-display text-3xl font-extrabold leading-tight sm:text-4xl">
          Apni Recipe Book Banao
        </h1>
        <p className="mt-2 max-w-xl text-sm leading-relaxed text-[#F5E3C8] sm:text-base">
          Apni dish ka naam likho, aur <strong>MP4 video</strong>, <strong>YouTube link</strong>, ya{' '}
          <strong>transcript</strong> do. Hum har step extract karke tumhare cookbook aur{' '}
          <strong>Mummy Mode</strong> mein save kar denge.
        </p>
      </section>

      {/* Subtle Cloud / Storage Status Banner */}
      {mode === 'aws' ? (
        awsReady ? (
          <div className="flex items-start gap-2.5 rounded-2xl border border-[#B7DEC4] bg-[#EBF5EE] px-4 py-3 text-sm text-[#1F5B35]">
            <Cloud className="mt-0.5 h-4 w-4 shrink-0" />
            <span>
              <strong>AWS Cloud Ready</strong> ({health?.aws_config.region}) — Uses S3, Transcribe/Bedrock &amp; DynamoDB when approved below.
            </span>
          </div>
        ) : (
          <div className="flex items-start gap-2.5 rounded-2xl border border-[#E4A6A6] bg-[#FDECEC] px-4 py-3 text-sm text-[#7A2424]">
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>
              AWS credentials are not configured yet. Switch to <strong>Mock Mode</strong> in the top bar or check System Status.
            </span>
          </div>
        )
      ) : (
        <div className="flex items-center gap-2 rounded-2xl border border-[#E9C67B]/70 bg-[#FFF8DC] px-4 py-2.5 text-xs font-medium text-[#6B460B]">
          <BookOpen className="h-4 w-4 shrink-0 text-[#C27D00]" />
          <span>
            {dynamoReady
              ? 'Mock AI Mode active (zero Bedrock/Transcribe charges). Generated recipes save locally and sync to your AWS DynamoDB cookbook.'
              : 'Mock AI Mode active (zero AWS charges). Generated recipes save automatically to My Cookbook.'}
          </span>
        </div>
      )}

      <form
        onSubmit={handleSubmit}
        className="space-y-6 rounded-[28px] border-2 border-[#E4D5BC] bg-white p-6 shadow-sm sm:p-8"
      >
        {/* Step 1: Dish Name + Preferred Language */}
        <div className="space-y-4">
          <div>
            <label htmlFor="recipe-name-input" className="block font-display text-lg font-bold text-[#2B2118]">
              1. Aaj kya bana rahe ho?
            </label>
            <input
              id="recipe-name-input"
              type="text"
              value={recipeName}
              onChange={(e) => setRecipeName(e.target.value)}
              placeholder="e.g. Mummy ki Pav Bhaji, Aloo Paratha, Besan Ladoo…"
              className="mt-2 w-full rounded-2xl border-2 border-[#E4D5BC] bg-[#FBF6EC] px-4 py-3.5 text-base font-medium text-[#2B2118] placeholder:text-[#A39281] focus:border-[#C24D2C] focus:bg-white focus:outline-none"
            />
            <p className="mt-1 text-xs text-[#7A6652]">
              Blank chhodoge toh YouTube title ya file name se automatic naam le lenge.
            </p>
          </div>

          <div>
            <div className="flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-[#665545]">
              <Globe className="h-3.5 w-3.5 text-[#C24D2C]" />
              Preferred Language
            </div>
            <div className="mt-2 grid grid-cols-3 gap-2">
              {LANG_OPTIONS.map((opt) => {
                const active = preferredLanguage === opt.key;
                return (
                  <button
                    key={opt.key}
                    type="button"
                    onClick={() => setPreferredLanguage(opt.key)}
                    aria-pressed={active}
                    className={`flex min-h-[50px] flex-col items-center justify-center rounded-2xl border-2 px-2 py-2 text-center transition ${
                      active
                        ? 'border-[#C24D2C] bg-[#FDF1EC] text-[#9C381C] shadow-sm'
                        : 'border-[#E4D5BC] bg-[#FBF6EC] text-[#5C4A3A] hover:border-[#C24D2C]/45'
                    }`}
                  >
                    <span className="text-sm font-bold">{opt.label}</span>
                    <span className="text-[10px] opacity-75">{opt.hint}</span>
                  </button>
                );
              })}
            </div>
          </div>
        </div>

        <hr className="border-[#EFE6D6]" />

        {/* Step 2: Source Picker (MP4 / YouTube / Transcript) */}
        <div className="space-y-4">
          <div className="font-display text-lg font-bold text-[#2B2118]">
            2. Source choose karo
          </div>

          <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-3">
            {SOURCE_OPTIONS.map(({ key, label, sub, icon: Icon }) => {
              const active = source === key;
              return (
                <button
                  key={key}
                  type="button"
                  onClick={() => {
                    setSource(key);
                    setError(null);
                  }}
                  aria-pressed={active}
                  className={`flex min-h-[68px] flex-col items-center justify-center gap-0.5 rounded-2xl border-2 px-3 py-3 text-center transition ${
                    active
                      ? 'border-[#C24D2C] bg-[#FDF1EC] text-[#9C381C] shadow-sm'
                      : 'border-[#E4D5BC] bg-[#FBF6EC] text-[#5C4A3A] hover:border-[#C24D2C]/45'
                  }`}
                >
                  <Icon className="h-5 w-5" />
                  <span className="text-sm font-extrabold">{label}</span>
                  <span className="text-[11px] opacity-75">{sub}</span>
                </button>
              );
            })}
          </div>

          {/* YouTube Link Input */}
          {source === 'youtube' && (
            <div className="space-y-2 rounded-2xl border border-[#E4D5BC] bg-[#FBF6EC] p-4">
              <label htmlFor="youtube-url-input" className="block text-sm font-bold text-[#2B2118]">
                Paste YouTube Cooking Video Link
              </label>
              <input
                id="youtube-url-input"
                type="url"
                value={youtubeUrl}
                onChange={(e) => setYoutubeUrl(e.target.value)}
                placeholder="https://www.youtube.com/watch?v=... or https://youtu.be/..."
                className="w-full rounded-xl border border-[#D8C5AB] bg-white px-4 py-3 text-sm text-[#2B2118] placeholder:text-[#A39281] focus:border-[#C24D2C] focus:outline-none"
              />
              <p className="text-xs leading-relaxed text-[#665545]">
                Hum video ke real timestamped captions nikaal kar har cooking step ko tumhari Recipe Book aur Mummy Mode mein save karenge.
              </p>
            </div>
          )}

          {/* MP4 / MOV Upload Input */}
          {source === 'upload' && (
            <div className="space-y-3">
              <label className="flex cursor-pointer flex-col items-center justify-center rounded-2xl border-2 border-dashed border-[#D8C5AB] bg-[#FBF6EC] px-4 py-8 text-center transition hover:border-[#C24D2C]">
                <Upload className="h-8 w-8 text-[#C24D2C]" />
                <span className="mt-2 text-sm font-bold text-[#2B2118]">
                  {selectedFile ? selectedFile.name : 'Click to upload an MP4 or MOV video'}
                </span>
                <span className="mt-1 text-xs text-[#7A6652]">
                  Video processing happens automatically in the background (max 200 MB)
                </span>
                <input
                  type="file"
                  accept=".mp4,.mov,video/mp4,video/quicktime"
                  className="hidden"
                  onChange={(e) => setSelectedFile(e.target.files?.[0] ?? null)}
                />
              </label>

              {previewUrl && (
                <video
                  src={previewUrl}
                  controls
                  className="max-h-56 w-full rounded-2xl border border-[#E4D5BC] bg-black"
                />
              )}

              {/* Optional spoken note for MP4 when using local mode */}
              <div>
                <label htmlFor="optional-tx" className="block text-xs font-semibold text-[#665545]">
                  Optional: Paste spoken notes / transcript (recommended in Mock Mode)
                </label>
                <textarea
                  id="optional-tx"
                  rows={3}
                  value={transcriptText}
                  onChange={(e) => setTranscriptText(e.target.value)}
                  placeholder="Optional — agar video mein audio unclear ho ya AWS Transcribe off ho toh yahan steps likh do..."
                  className="mt-1.5 w-full rounded-xl border border-[#DECDB3] bg-[#FBF6EC] p-3 text-sm text-[#2B2118] focus:border-[#C24D2C] focus:bg-white focus:outline-none"
                />
              </div>
            </div>
          )}

          {/* Transcript / Spoken Steps Input */}
          {source === 'preset' && (
            <div className="space-y-2">
              <label htmlFor="transcript-input" className="block text-sm font-bold text-[#2B2118]">
                Paste or type cooking instructions
              </label>
              <textarea
                id="transcript-input"
                rows={7}
                value={transcriptText}
                onChange={(e) => setTranscriptText(e.target.value)}
                placeholder={
                  'Har line ek step ban jayegi (timestamps optional):\n[00:05] Kadhai mein thoda sa ghee garam karo.\n[00:18] Jeera aur chutki bhar hing daal kar tadakne do.\n[00:32] Pyaz ko sunehra hone tak bhuno...'
                }
                className="w-full rounded-2xl border border-[#D8C5AB] bg-[#FBF6EC] p-4 text-sm leading-relaxed text-[#2B2118] placeholder:text-[#A39281] focus:border-[#C24D2C] focus:bg-white focus:outline-none"
              />
              <p className="text-xs text-[#665545]">
                Jitne steps tum likhoge, utne hi dynamic steps Recipe Book aur Mummy Mode mein banenge.
              </p>
            </div>
          )}
        </div>

        {/* AWS Cloud Approval Box (Only shown when user switches top bar to AWS Cloud) */}
        {mode === 'aws' && (
          <div className="rounded-2xl border border-[#C7D9EA] bg-[#F3F7FB] p-4 text-xs text-[#1E4973]">
            <div className="flex items-center gap-1.5 font-bold uppercase tracking-wider">
              <Cloud className="h-4 w-4" />
              AWS Services That Will Run
            </div>
            <p className="mt-1.5 leading-relaxed">
              {source === 'upload'
                ? 'S3 (temp video + recipe JSON) · Amazon Transcribe (audio) · Amazon Bedrock (Nova Lite) · DynamoDB (cookbook save).'
                : 'Amazon Bedrock (Nova Lite) · S3 (recipe JSON) · DynamoDB (cookbook save).'}
            </p>
            <label className="mt-3 flex items-center gap-2 border-t border-[#C7D9EA] pt-2.5 text-sm font-semibold text-[#7A2424]">
              <input
                type="checkbox"
                checked={awsConfirmed}
                onChange={(e) => setAwsConfirmed(e.target.checked)}
                className="h-4 w-4 accent-[#9E2A2B]"
              />
              I approve running live AWS calls on my account
            </label>
          </div>
        )}

        {error && (
          <div
            role="alert"
            className="rounded-2xl border-2 border-[#E4A6A6] bg-[#FDECEC] px-4 py-3 text-sm font-semibold text-[#7A2424]"
          >
            {error}
          </div>
        )}

        {/* Primary CTA */}
        <div className="flex flex-col items-stretch justify-between gap-3 pt-1 sm:flex-row sm:items-center">
          <button
            type="submit"
            disabled={submitting}
            className="inline-flex min-h-[56px] items-center justify-center gap-2 rounded-2xl bg-[#C24D2C] px-8 py-3.5 text-base font-extrabold text-white shadow-md transition hover:-translate-y-0.5 hover:bg-[#9C381C] disabled:opacity-60"
          >
            {submitting ? <Loader2 className="h-5 w-5 animate-spin" /> : <Sparkles className="h-5 w-5" />}
            {submitting ? 'Recipe Book ban rahi hai…' : 'Recipe Book Banao →'}
          </button>
          <span className="text-center text-xs font-medium text-[#7A6652] sm:text-right">
            Automatically saved to My Cookbook
          </span>
        </div>
      </form>
    </div>
  );
}
