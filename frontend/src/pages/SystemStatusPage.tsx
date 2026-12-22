import { useEffect, useState } from 'react';
import { Loader2, RefreshCw, ShieldCheck, Trash2 } from 'lucide-react';
import { api } from '../api/client';
import { HeroBanner, MetricTile } from '../components/Badges';
import { useAppMode } from '../context/ModeContext';

export function SystemStatusPage() {
  const { health, refreshHealth } = useAppMode();
  const [checkingAws, setCheckingAws] = useState(false);
  const [awsVerifyResult, setAwsVerifyResult] = useState<Record<string, unknown> | null>(null);
  const [clearing, setClearing] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void refreshHealth();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleVerifyAws = async () => {
    setCheckingAws(true);
    setError(null);
    setNotice(null);
    try {
      const res = await api.verifyAws();
      setAwsVerifyResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'AWS verification failed.');
    } finally {
      setCheckingAws(false);
    }
  };

  const handleClearCache = async () => {
    setClearing(true);
    setError(null);
    try {
      const res = await api.clearCache();
      setNotice(`Cleared ${res.cleared} cached response file(s).`);
      await refreshHealth();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to clear cache.');
    } finally {
      setClearing(false);
    }
  };

  return (
    <div className="space-y-6 animate-fade-in">
      <HeroBanner
        eyebrow="Secret-Free Diagnostics · FastAPI + AWS"
        title="System Status & $25 Credit Safety"
        subtitle="Inspect local runtimes, OpenCV/PDF tools, modular AWS readiness, and cached Bedrock responses. No live AWS calls run unless you click the explicit read-only verify button."
        actions={
          <button
            type="button"
            onClick={() => void refreshHealth()}
            className="inline-flex items-center gap-2 rounded-xl border border-[#FFF8EC]/35 bg-[#FFF8EC]/15 px-4 py-2 text-xs font-bold text-[#FFF8EC] hover:bg-[#FFF8EC]/25"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh Status
          </button>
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
        <MetricTile label="Python" value={health?.python_version ?? '—'} sub="Backend runtime" accent="audio" />
        <MetricTile label="OpenCV" value={health?.opencv_version ?? '—'} sub="Frame extraction" accent="video" />
        <MetricTile label="FastAPI" value={health?.fastapi_version ?? '—'} sub="REST API" />
        <MetricTile label="Cookbook" value={health?.cookbook_count ?? 0} sub={health?.storage_status?.active_mode ?? 'local_json'} accent="ai" />
        <MetricTile
          label="AWS Config"
          value={health?.aws_config.config_ready && health?.aws_config.credentials_found ? 'READY' : 'MOCK'}
          sub={health?.aws_config.region ?? '(not set)'}
          accent={health?.aws_config.config_ready ? 'audio' : 'unk'}
        />
      </div>

      {/* Modular Architecture Table */}
      <section className="overflow-x-auto rounded-2xl border border-[#E5DAC8] bg-white shadow-sm">
        <div className="border-b border-[#E5DAC8] bg-[#F5EFE4] px-5 py-3.5 font-serif text-lg font-bold text-[#2B2118]">
          Modular Architecture Readiness
        </div>
        <table className="w-full min-w-[600px] text-left text-sm">
          <thead className="border-b border-[#E5DAC8] text-xs uppercase tracking-wider text-[#6B5B4B]">
            <tr>
              <th className="px-5 py-3">Module</th>
              <th className="px-5 py-3">Implementation</th>
              <th className="px-5 py-3">Status</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#F0E8DA]">
            {(health?.modules ?? []).map((m) => (
              <tr key={m.module}>
                <td className="px-5 py-3 font-semibold text-[#2B2118]">{m.module}</td>
                <td className="px-5 py-3 font-mono text-xs text-[#6B5B4B]">{m.implementation}</td>
                <td className="px-5 py-3">
                  <span
                    className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                      m.status.startsWith('Active') || m.status === 'Ready'
                        ? 'bg-[#EBF5EE] text-[#1F5B35]'
                        : 'bg-[#FFF1D6] text-[#8A4D08]'
                    }`}
                  >
                    {m.status}
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      <div className="grid gap-6 lg:grid-cols-2">
        {/* $25 Budget Guardrails */}
        <section className="rounded-2xl border border-[#E5DAC8] bg-white p-6 shadow-sm">
          <h2 className="flex items-center gap-2 font-serif text-xl font-bold text-[#2B2118]">
            <ShieldCheck className="h-5 w-5 text-[#1F5B35]" />
            $25 AWS Credit Safety Guardrails
          </h2>
          <dl className="mt-4 divide-y divide-[#F0E8DA] text-sm">
            {(health?.guardrails ?? []).map((g) => (
              <div key={g.name} className="flex flex-col gap-0.5 py-2.5 sm:flex-row sm:justify-between">
                <dt className="font-semibold text-[#5C4A3A]">{g.name}</dt>
                <dd className="text-right text-xs text-[#2B2118] sm:max-w-[60%]">{g.value}</dd>
              </div>
            ))}
            <div className="flex flex-col gap-0.5 py-2.5 sm:flex-row sm:justify-between">
              <dt className="font-semibold text-[#5C4A3A]">PDF Devanagari Font</dt>
              <dd className="text-right text-xs text-[#2B2118]">{health?.pdf_font ?? '—'}</dd>
            </div>
            <div className="flex flex-col gap-0.5 py-2.5 sm:flex-row sm:justify-between">
              <dt className="font-semibold text-[#5C4A3A]">ffmpeg / ffprobe</dt>
              <dd className="text-right text-xs text-[#2B2118]">
                {health?.ffmpeg_available ? 'Installed' : 'Not installed (optional)'}
              </dd>
            </div>
          </dl>

          <button
            type="button"
            disabled={clearing}
            onClick={handleClearCache}
            className="mt-4 inline-flex items-center gap-2 rounded-xl border border-[#DECDB3] bg-[#FBF8F3] px-4 py-2 text-xs font-semibold text-[#2B2118] hover:bg-[#EFE6D7]"
          >
            <Trash2 className="h-3.5 w-3.5" />
            Clear Local Disk Cache ({health?.cache_stats.entries ?? 0} entries)
          </button>
        </section>

        {/* On-Demand Read-Only AWS Verify */}
        <section className="rounded-2xl border border-[#E5DAC8] bg-white p-6 shadow-sm">
          <h2 className="font-serif text-xl font-bold text-[#2B2118]">
            On-Demand Read-Only AWS Check (Free)
          </h2>
          <p className="mt-1.5 text-xs leading-relaxed text-[#6B5B4B]">
            Runs only read-only checks (<code>sts:GetCallerIdentity</code>, <code>s3:HeadBucket</code>,{' '}
            <code>bedrock:ListInferenceProfiles</code>). Nothing is uploaded, created, or charged.
          </p>
          <button
            type="button"
            disabled={checkingAws}
            onClick={handleVerifyAws}
            className="mt-4 inline-flex items-center gap-2 rounded-xl bg-[#2B2118] px-4 py-2.5 text-xs font-bold text-[#FFF8EC] transition hover:bg-[#463628]"
          >
            {checkingAws && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
            Verify AWS Connectivity (Read-Only)
          </button>

          <pre className="mt-4 max-h-64 overflow-auto rounded-xl border border-[#E5DAC8] bg-[#FBF8F3] p-3 text-[11px] text-[#2B2118]">
            {JSON.stringify(awsVerifyResult ?? health?.aws_config ?? {}, null, 2)}
          </pre>
        </section>
      </div>
    </div>
  );
}
