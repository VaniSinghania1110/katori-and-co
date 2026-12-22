import { useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import {
  AlertCircle,
  ArrowRight,
  CheckCircle2,
  Cloud,
  FileEdit,
  Flame,
  Loader2,
  RotateCcw,
} from 'lucide-react';
import { api } from '../api/client';
import { HeroBanner, TimestampChip } from '../components/Badges';
import type { JobRecord } from '../types/api';

const STAGES = [
  { label: 'Validate & Extract OpenCV Keyframes', threshold: 0.25 },
  { label: 'Process Audio / Speech Transcript', threshold: 0.55 },
  { label: 'Analyze Visual Cues', threshold: 0.78 },
  { label: 'Synthesize Grounded Recipe & Ledger', threshold: 0.92 },
  { label: 'Save to Cookbook', threshold: 1.0 },
];

export function RecipeGenerationPage() {
  const { jobId } = useParams<{ jobId: string }>();
  const navigate = useNavigate();
  const [job, setJob] = useState<JobRecord | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [retrying, setRetrying] = useState(false);

  const [manualTranscript, setManualTranscript] = useState('');
  const [resuming, setResuming] = useState(false);
  const [pollTrigger, setPollTrigger] = useState(0);

  useEffect(() => {
    if (!jobId) return;
    let active = true;
    let timer: number | undefined;

    const poll = async () => {
      try {
        const data = await api.getJob(jobId);
        if (!active) return;
        setJob(data);
        setError(null);
        if (data.status === 'QUEUED' || data.status === 'RUNNING') {
          timer = window.setTimeout(poll, 700);
        }
      } catch (err) {
        if (!active) return;
        setError(err instanceof Error ? err.message : 'Failed to fetch job status.');
      }
    };

    void poll();
    return () => {
      active = false;
      if (timer) window.clearTimeout(timer);
    };
  }, [jobId, pollTrigger]);

  const handleRetry = async () => {
    if (!jobId) return;
    setRetrying(true);
    setError(null);
    try {
      const res = await api.retryJob(jobId);
      navigate(`/jobs/${res.job_id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Retry failed.');
    } finally {
      setRetrying(false);
    }
  };

  const handleResume = async () => {
    if (!jobId) return;
    const cleaned = manualTranscript.trim();
    if (!cleaned) {
      setError('Please enter a Hindi, English, or Hinglish transcript before resuming.');
      return;
    }
    setResuming(true);
    setError(null);
    try {
      await api.resumeJobWithTranscript(jobId, cleaned);
      setPollTrigger((n) => n + 1);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to resume processing.');
    } finally {
      setResuming(false);
    }
  };

  const pct = Math.round((job?.progress ?? 0) * 100);
  const isPendingTranscript = job?.status === 'PENDING_TRANSCRIPT';

  return (
    <div className="space-y-6 animate-fade-in">
      <HeroBanner
        eyebrow={`Recipe Generation · Job ${jobId?.slice(0, 18) ?? ''}`}
        title={
          job?.status === 'COMPLETED'
            ? 'Your Family Recipe Is Ready!'
            : isPendingTranscript
              ? 'Manual Transcript Needed to Continue'
              : job?.status === 'FAILED'
                ? 'Processing Encountered an Error'
                : 'Crafting Your Grounded Recipe...'
        }
        subtitle={job?.stage_message || 'Connecting to backend pipeline...'}
      />

      {error && (
        <div className="rounded-xl border border-[#E4A6A6] bg-[#FDECEC] px-4 py-3 text-sm text-[#7A2424]">
          {error}
        </div>
      )}

      {/* Progress Bar & Stepper */}
      <section className="rounded-2xl border border-[#E5DAC8] bg-white p-6 shadow-sm">
        <div className="mb-2 flex items-center justify-between text-sm font-semibold">
          <span className="text-[#2B2118]">{job?.stage_message ?? 'Initializing...'}</span>
          <span className="font-mono text-[#C24D2C]">{pct}%</span>
        </div>
        <div className="h-3 w-full overflow-hidden rounded-full bg-[#EFE6D7]">
          <div
            className={`h-full rounded-full transition-all duration-500 ${
              job?.status === 'FAILED'
                ? 'bg-[#B33939]'
                : isPendingTranscript
                  ? 'bg-[#D9822B]'
                  : job?.status === 'COMPLETED'
                    ? 'bg-[#3B8254]'
                    : 'bg-[#C24D2C]'
            }`}
            style={{ width: `${Math.max(4, pct)}%` }}
          />
        </div>

        <ul className="mt-6 space-y-2.5">
          {STAGES.map((stage) => {
            const done =
              (job?.progress ?? 0) >= stage.threshold &&
              job?.status !== 'FAILED' &&
              !(isPendingTranscript && stage.threshold >= 0.55);
            const running =
              !done && job?.status === 'RUNNING' && (job?.progress ?? 0) >= stage.threshold - 0.25;
            const paused = isPendingTranscript && stage.threshold === 0.55;
            return (
              <li
                key={stage.label}
                className={`flex items-center gap-3 rounded-xl px-3.5 py-2.5 text-sm ${
                  done
                    ? 'bg-[#EBF5EE] text-[#1F5B35] font-medium'
                    : paused
                      ? 'bg-[#FFF3D6] text-[#8A4D08] font-semibold'
                      : running
                        ? 'bg-[#FFF7E6] text-[#8A4D08] font-medium'
                        : 'bg-[#FBF8F3] text-[#8A7967]'
                }`}
              >
                {done ? (
                  <CheckCircle2 className="h-4 w-4 shrink-0" />
                ) : paused ? (
                  <AlertCircle className="h-4 w-4 shrink-0" />
                ) : running ? (
                  <Loader2 className="h-4 w-4 shrink-0 animate-spin" />
                ) : (
                  <span className="h-2.5 w-2.5 shrink-0 rounded-full bg-[#CFC2AE]" />
                )}
                {stage.label}
                {paused && <span className="ml-auto text-xs uppercase">Unavailable / Pending</span>}
              </li>
            );
          })}
        </ul>

        {/* Graceful Transcribe Fallback Panel */}
        {isPendingTranscript && (
          <div className="mt-6 space-y-4 rounded-2xl border border-[#E8CFA0] bg-[#FFF8E8] p-5">
            <div className="flex items-start gap-2.5 text-sm text-[#6B460B]">
              <AlertCircle className="mt-0.5 h-5 w-5 shrink-0 text-[#B86A08]" />
              <div>
                <div className="font-semibold">
                  Amazon Transcribe is unavailable ({job.transcription_status || 'UNAVAILABLE'})
                </div>
                <p className="mt-1 text-xs leading-relaxed">
                  {job.error_message ||
                    'No fake or preset transcript was generated. Paste the spoken instructions below to resume using the preserved video evidence.'}
                </p>
                {job.source_video_s3_uri && (
                  <p className="mt-2 inline-flex items-center gap-1.5 rounded-lg bg-white/80 px-2.5 py-1 font-mono text-[11px] text-[#1F5B35]">
                    <Cloud className="h-3.5 w-3.5" />
                    Video safely preserved in S3: {job.source_video_s3_uri}
                  </p>
                )}
              </div>
            </div>

            <label className="block text-xs font-semibold text-[#5C4A3A]">
              Provide manual Hindi, English, or Hinglish transcript (optional [MM:SS] timestamps)
              <textarea
                rows={5}
                value={manualTranscript}
                onChange={(e) => setManualTranscript(e.target.value)}
                placeholder={'[00:05] Kadhai mein thoda sa ghee garam karo.\n[00:15] Ek chutki hing aur jeera daal kar golden brown hone tak bhuno.'}
                className="mt-1.5 w-full rounded-xl border border-[#DECDB3] bg-white p-3 text-sm font-normal text-[#2B2118] focus:border-[#B85234] focus:outline-none"
              />
            </label>

            <div className="flex flex-wrap items-center gap-3">
              <button
                type="button"
                onClick={handleResume}
                disabled={resuming}
                className="inline-flex items-center gap-2 rounded-xl bg-[#B85234] px-5 py-2.5 text-sm font-semibold text-white shadow transition hover:bg-[#993E23] disabled:opacity-60"
              >
                {resuming ? <Loader2 className="h-4 w-4 animate-spin" /> : <FileEdit className="h-4 w-4" />}
                Resume with Manual Transcript
              </button>
              <button
                type="button"
                onClick={handleRetry}
                disabled={retrying}
                className="inline-flex items-center gap-1.5 rounded-xl border border-[#DECDB3] bg-white px-4 py-2.5 text-xs font-semibold text-[#2B2118] hover:bg-[#F3ECE0]"
              >
                <RotateCcw className="h-3.5 w-3.5" />
                Retry Amazon Transcribe
              </button>
            </div>
          </div>
        )}

        {job?.status === 'FAILED' && (
          <div className="mt-5 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#E4A6A6] bg-[#FDECEC] p-4">
            <div className="flex items-start gap-2 text-sm text-[#7A2424]">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{job.error_message}</span>
            </div>
            <button
              type="button"
              onClick={handleRetry}
              disabled={retrying}
              className="inline-flex items-center gap-1.5 rounded-xl bg-[#2B2118] px-4 py-2 text-xs font-semibold text-[#FFF8EC]"
            >
              <RotateCcw className="h-3.5 w-3.5" />
              Retry Job
            </button>
          </div>
        )}

        {job?.status === 'COMPLETED' && job.recipe && (
          <div className="mt-6 flex flex-wrap items-center justify-between gap-4 rounded-xl border border-[#B7DEC4] bg-[#EBF5EE] p-4">
            <div>
              <div className="font-serif text-lg font-bold text-[#1B3824]">
                {job.recipe.recipe_name}
              </div>
              <div className="mt-0.5 text-xs text-[#355E42]">
                {job.recipe.ingredients.length} ingredients · {job.recipe.steps.length} steps ·{' '}
                {job.frames.length} extracted keyframes
              </div>
              {job.transcript_source_label && (
                <div className="mt-1.5 inline-flex items-center gap-1.5 rounded-full bg-white/80 px-2.5 py-0.5 text-[11px] font-semibold text-[#2B2118]">
                  <span
                    className={`h-2 w-2 rounded-full ${
                      job.transcript_origin === 'manual'
                        ? 'bg-[#D9822B]'
                        : job.transcript_origin === 'aws_transcribe'
                          ? 'bg-[#3B8254]'
                          : 'bg-[#8B5BA6]'
                    }`}
                  />
                  {job.transcript_source_label}
                </div>
              )}
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <Link
                to={`/cook/recipe/${job.recipe.recipe_id}`}
                state={{ recipe: job.recipe }}
                className="inline-flex items-center gap-2 rounded-xl bg-[#C24D2C] px-4 py-2.5 text-sm font-semibold text-white shadow transition hover:bg-[#9C381C]"
              >
                <Flame className="h-4 w-4" />
                Mummy Mode ({job.recipe.steps.length} steps)
              </Link>
              <Link
                to={`/recipes/${job.recipe.recipe_id}`}
                state={{ job }}
                className="inline-flex items-center gap-2 rounded-xl bg-[#1F5B35] px-5 py-2.5 text-sm font-semibold text-white shadow transition hover:bg-[#174628]"
              >
                Open Recipe Details
                <ArrowRight className="h-4 w-4" />
              </Link>
            </div>
          </div>
        )}
      </section>

      {/* Extracted Keyframes Preview */}
      {job?.frames && job.frames.length > 0 && (
        <section className="rounded-2xl border border-[#E5DAC8] bg-white p-6 shadow-sm">
          <h2 className="mb-3 font-serif text-xl font-bold text-[#2B2118]">
            Extracted OpenCV Keyframes ({job.frames.length})
          </h2>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {job.frames.map((frame) => (
              <div
                key={`${frame.frame_index}-${frame.timestamp_seconds}`}
                className="overflow-hidden rounded-xl border border-[#E5DAC8] bg-[#FBF8F3]"
              >
                <img
                  src={api.mediaUrl(frame.image_url)}
                  alt={`Keyframe at ${frame.formatted_timestamp}`}
                  className="aspect-video w-full object-cover"
                />
                <div className="p-2.5 text-xs">
                  <div className="flex items-center justify-between">
                    <TimestampChip seconds={frame.timestamp_seconds} />
                    <span className="text-[11px] font-semibold text-[#1E4973]">
                      Δ {frame.change_score.toFixed(2)}
                    </span>
                  </div>
                  <div className="mt-1.5 font-medium text-[#2B2118]">{frame.dominant_tone}</div>
                </div>
              </div>
            ))}
          </div>
        </section>
      )}
    </div>
  );
}
