import type { ReactNode } from 'react';
import type { EvidenceSource } from '../types/api';
import { formatTimestamp } from '../api/client';

export function SourceBadge({ source }: { source: EvidenceSource | string }) {
  const s = String(source).toLowerCase();
  if (s === 'audio') {
    return (
      <span className="inline-flex items-center gap-1 rounded-full border border-[#B7DEC4] bg-[#EBF5EE] px-2.5 py-0.5 text-[11px] font-bold uppercase tracking-wide text-[#1F5B35]">
        Audio
      </span>
    );
  }
  if (s === 'video') {
    return (
      <span className="inline-flex items-center gap-1 rounded-full border border-[#B6D0E8] bg-[#ECF2F9] px-2.5 py-0.5 text-[11px] font-bold uppercase tracking-wide text-[#1E4973]">
        Video
      </span>
    );
  }
  if (s === 'ai_inferred') {
    return (
      <span className="inline-flex items-center gap-1 rounded-full border border-dashed border-[#B997CE] bg-[#F6F0FA] px-2.5 py-0.5 text-[11px] font-bold uppercase tracking-wide text-[#5C3475]">
        AI Note
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1 rounded-full border border-[#D3CEC6] bg-[#F3F2F0] px-2.5 py-0.5 text-[11px] font-bold uppercase tracking-wide text-[#544E46]">
      Unknown
    </span>
  );
}

export function TimestampChip({ seconds }: { seconds: number }) {
  return (
    <span className="inline-flex items-center rounded-full bg-[#2B2118] px-2.5 py-0.5 font-mono text-[11px] font-semibold text-[#FFF8EC]">
      {formatTimestamp(seconds)}
    </span>
  );
}

export function HighlightedText({
  text,
  phrases,
}: {
  text: string;
  phrases?: string[];
}) {
  const cleanPhrases = Array.from(
    new Set(
      (phrases && phrases.length > 0
        ? phrases
        : [
            'thoda sa',
            'thodi si',
            'andaaz se',
            'ek chutki',
            'chutki bhar',
            'mutthi bhar',
            'swaad anusaar',
            'zarurat ke hisaab se',
            'golden brown hone tak',
            'hone tak',
            'dhimi aanch',
            'jab tak',
            'colour change',
            'color change',
            'थोड़ा सा',
            'थोड़ी सी',
            'स्वाद अनुसार',
            'स्वादानुसार',
            'एक चुटकी',
            'चुटकी भर',
            'अंदाज़ से',
            'अंदाज से',
            'मुट्ठी भर',
            'धीमी आंच',
            'तेज़ आंच',
            'ज़रूरत के हिसाब से',
            'रंग बदलने',
            'सुनहरा होने तक',
          ]
      )
        .map((p) => p.trim())
        .filter(Boolean)
    )
  ).sort((a, b) => b.length - a.length);

  if (cleanPhrases.length === 0) return <>{text}</>;

  const escaped = cleanPhrases.map((p) => p.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'));
  const regex = new RegExp(`(${escaped.join('|')})`, 'gi');
  const parts = text.split(regex);

  return (
    <>
      {parts.map((part, idx) =>
        cleanPhrases.some((p) => p.toLowerCase() === part.toLowerCase()) ? (
          <mark key={idx} className="approx-highlight">
            {part}
          </mark>
        ) : (
          <span key={idx}>{part}</span>
        )
      )}
    </>
  );
}

export function HeroBanner({
  eyebrow,
  title,
  subtitle,
  actions,
}: {
  eyebrow: string;
  title: string;
  subtitle: string;
  actions?: ReactNode;
}) {
  return (
    <section className="hero-gradient relative overflow-hidden rounded-2xl px-6 py-7 text-[#FDF8F0] shadow-lg md:px-9 md:py-9">
      <div className="pointer-events-none absolute -right-12 -top-12 h-52 w-52 rounded-full bg-[#D9822B]/20 blur-3xl" />
      <div className="pointer-events-none absolute -bottom-16 left-1/3 h-44 w-44 rounded-full bg-[#FFF2D8]/10 blur-3xl" />
      <div className="relative z-10">
        <span className="inline-block rounded-full border border-[#FFF8EC]/30 bg-[#FFF8EC]/15 px-3 py-1 text-[11px] font-semibold uppercase tracking-[0.09em] text-[#FFE4B8]">
          {eyebrow}
        </span>
        <h1 className="mt-3 font-serif text-3xl font-bold leading-tight text-[#FFF9EF] md:text-4xl">
          {title}
        </h1>
        <p className="mt-2.5 max-w-3xl text-sm leading-relaxed text-[#F0DFC9] md:text-base">
          {subtitle}
        </p>
        {actions && <div className="mt-5 flex flex-wrap gap-3">{actions}</div>}
      </div>
    </section>
  );
}

export function MetricTile({
  label,
  value,
  sub,
  accent = 'terracotta',
}: {
  label: string;
  value: string | number;
  sub?: string;
  accent?: 'terracotta' | 'audio' | 'video' | 'ai' | 'unk';
}) {
  const borderClass = {
    terracotta: 'border-t-[#C24D2C]',
    audio: 'border-t-[#3B8254]',
    video: 'border-t-[#3B6FA0]',
    ai: 'border-t-[#8B5BA6]',
    unk: 'border-t-[#918B82]',
  }[accent];

  return (
    <div
      className={`rounded-xl border border-[#E5DAC8] border-t-[3px] bg-white p-4 shadow-sm transition hover:-translate-y-0.5 hover:shadow-md ${borderClass}`}
    >
      <div className="text-[11px] font-semibold uppercase tracking-wider text-[#6B5B4B]">
        {label}
      </div>
      <div className="mt-1 font-serif text-2xl font-bold text-[#2B2118]">{value}</div>
      {sub && <div className="mt-0.5 text-xs text-[#7D6C5B]">{sub}</div>}
    </div>
  );
}
