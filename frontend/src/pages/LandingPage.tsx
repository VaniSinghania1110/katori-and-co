import { Link } from 'react-router-dom';
import {
  ArrowRight,
  BookOpen,
  Eye,
  Mic,
  ShieldCheck,
  Sparkles,
  Upload,
} from 'lucide-react';
import { HeroBanner, HighlightedText, SourceBadge } from '../components/Badges';

export function LandingPage() {
  return (
    <div className="space-y-10 animate-fade-in">
      <HeroBanner
        eyebrow="Winter Hacks 2026 · Culinary Heritage Preservation"
        title="Preserve Every “Thoda Sa” & “Andaaz Se” Forever."
        subtitle="Grandmother's recipes live in spoken stories, colour shifts, and kitchen intuition — not sterile spreadsheets. Katori & Co. transforms cooking videos into grounded, beginner-friendly recipes while clearly separating original instructions from AI suggestions."
        actions={
          <>
            <Link
              to="/analyze"
              className="inline-flex items-center gap-2 rounded-xl bg-[#C24D2C] px-5 py-3 text-sm font-semibold text-white shadow-md transition hover:-translate-y-0.5 hover:bg-[#A33D20]"
            >
              <Upload className="h-4 w-4" />
              Upload Cooking Video
            </Link>
            <Link
              to="/dashboard"
              className="inline-flex items-center gap-2 rounded-xl border border-[#FFF8EC]/35 bg-[#FFF8EC]/10 px-5 py-3 text-sm font-semibold text-[#FFF8EC] transition hover:bg-[#FFF8EC]/20"
            >
              Open Dashboard
              <ArrowRight className="h-4 w-4" />
            </Link>
          </>
        }
      />

      {/* Live Preview Comparison Card */}
      <section className="rounded-2xl border border-[#E5DAC8] bg-white p-6 shadow-sm md:p-8">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
          <div>
            <span className="text-xs font-bold uppercase tracking-wider text-[#C24D2C]">
              Signature Transparency Promise
            </span>
            <h2 className="mt-1 font-serif text-2xl font-bold text-[#2B2118]">
              Original Spoken Wisdom vs. AI-Inferred Help
            </h2>
          </div>
          <div className="flex flex-wrap gap-1.5">
            <SourceBadge source="audio" />
            <SourceBadge source="video" />
            <SourceBadge source="ai_inferred" />
            <SourceBadge source="unknown" />
          </div>
        </div>

        <div className="grid gap-4 md:grid-cols-2">
          <div className="rounded-xl border border-[#B7DEC4] border-l-[5px] border-l-[#3B8254] bg-[#EBF5EE] p-5">
            <div className="mb-2 text-[11px] font-bold uppercase tracking-wider text-[#1F5B35]">
              Original Spoken Instruction (Verbatim Evidence)
            </div>
            <p className="text-base leading-relaxed text-[#1B3824]">
              “<HighlightedText text="Thoda sa ghee garam karo, ek chutki hing daal kar golden brown hone tak bhuno." />”
            </p>
            <p className="mt-3 text-xs font-medium text-[#355E42]">
              Timing: Cue-based (no fixed clock time specified in the original video)
            </p>
          </div>

          <div className="rounded-xl border border-dashed border-[#8B5BA6] border-l-[5px] border-l-[#8B5BA6] bg-[#F6F0FA] p-5">
            <div className="mb-2 text-[11px] font-bold uppercase tracking-wider text-[#5C3475]">
              AI-Inferred Beginner Suggestion (Not in Original Video)
            </div>
            <p className="text-sm leading-relaxed text-[#422357]">
              Heat the ghee gently until shimmering rather than smoking. Listen for a light sizzle when adding spices and stir constantly so they turn pale golden without burning.
            </p>
            <p className="mt-3 text-xs text-[#6D4B83]">
              Clearly separated & toggleable off in Original Evidence Only mode.
            </p>
          </div>
        </div>
      </section>

      {/* Three Heritage Pillars */}
      <section className="grid gap-5 md:grid-cols-3">
        <article className="rounded-2xl border border-[#E5DAC8] bg-white p-6 shadow-sm transition hover:-translate-y-0.5 hover:shadow-md">
          <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-[#EBF5EE] text-[#1F5B35]">
            <Mic className="h-5 w-5" />
          </div>
          <h3 className="mt-4 font-serif text-xl font-bold text-[#2B2118]">
            Multilingual Speech Preservation
          </h3>
          <p className="mt-2 text-sm leading-relaxed text-[#6B5B4B]">
            Supports Hindi, English, and Hinglish code-switching via Amazon Transcribe — flagging expressions like “zarurat ke hisaab se” and “ek chutki” without inventing fake gram counts.
          </p>
        </article>

        <article className="rounded-2xl border border-[#E5DAC8] bg-white p-6 shadow-sm transition hover:-translate-y-0.5 hover:shadow-md">
          <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-[#ECF2F9] text-[#1E4973]">
            <Eye className="h-5 w-5" />
          </div>
          <h3 className="mt-4 font-serif text-xl font-bold text-[#2B2118]">
            OpenCV + Bedrock Visual Cues
          </h3>
          <p className="mt-2 text-sm leading-relaxed text-[#6B5B4B]">
            Extracts distinct cooking stage keyframes locally with HSV scene-change detection, paired optionally with low-cost Amazon Nova Lite multimodal analysis.
          </p>
        </article>

        <article className="rounded-2xl border border-[#E5DAC8] bg-white p-6 shadow-sm transition hover:-translate-y-0.5 hover:shadow-md">
          <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-[#FFF3D6] text-[#8A4D08]">
            <ShieldCheck className="h-5 w-5" />
          </div>
          <h3 className="mt-4 font-serif text-xl font-bold text-[#2B2118]">
            $25 Budget-Safe Architecture
          </h3>
          <p className="mt-2 text-sm leading-relaxed text-[#6B5B4B]">
            Runs completely free in Local Mock Mode. In AWS Cloud Mode, persistent SHA-256 disk caching, duration caps, and temp S3 video cleanup protect your hackathon credits.
          </p>
        </article>
      </section>

      {/* Pipeline Strip */}
      <section className="rounded-2xl border border-[#E5DAC8] bg-[#F5EFE4] p-6 text-center md:p-7">
        <div className="text-xs font-bold uppercase tracking-wider text-[#8A4D08]">
          End-to-End Architecture
        </div>
        <div className="mt-3 flex flex-wrap items-center justify-center gap-2 text-xs font-semibold text-[#2B2118] md:text-sm">
          <span className="rounded-lg bg-white px-3 py-1.5 shadow-sm">Video Upload</span>
          <span className="text-[#C24D2C]">→</span>
          <span className="rounded-lg bg-[#ECF2F9] px-3 py-1.5 text-[#1E4973]">OpenCV Keyframes</span>
          <span className="text-[#C24D2C]">→</span>
          <span className="rounded-lg bg-[#EBF5EE] px-3 py-1.5 text-[#1F5B35]">S3 + Transcribe</span>
          <span className="text-[#C24D2C]">→</span>
          <span className="rounded-lg bg-[#F6F0FA] px-3 py-1.5 text-[#5C3475]">Bedrock + Strands Agent</span>
          <span className="text-[#C24D2C]">→</span>
          <span className="inline-flex items-center gap-1 rounded-lg bg-[#2B2118] px-3 py-1.5 text-[#FFF8EC]">
            <BookOpen className="h-3.5 w-3.5" />
            Cookbook · PDF · JSON
          </span>
        </div>
      </section>

      {/* Bottom CTA */}
      <section className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-[#E5DAC8] bg-white px-6 py-5 shadow-sm">
        <div className="flex items-center gap-3">
          <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-[#FFF3D6] text-[#C24D2C]">
            <Sparkles className="h-5 w-5" />
          </span>
          <div>
            <div className="font-serif text-lg font-bold text-[#2B2118]">
              Ready to try it in seconds?
            </div>
            <div className="text-xs text-[#6B5B4B]">
              No video file or AWS keys needed — test with our built-in Hinglish family recipes or demo video.
            </div>
          </div>
        </div>
        <Link
          to="/cookbook"
          className="inline-flex items-center gap-2 rounded-xl border border-[#2B2118] px-4 py-2 text-sm font-semibold text-[#2B2118] transition hover:bg-[#2B2118] hover:text-[#FFF8EC]"
        >
          Explore My Cookbook
          <ArrowRight className="h-4 w-4" />
        </Link>
      </section>
    </div>
  );
}
