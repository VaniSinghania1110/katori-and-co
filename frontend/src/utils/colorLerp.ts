export interface ColorStop {
  /** Progress ratio from 0.0 (start / kaccha) to 1.0 (burnt / jal gaya) */
  at: number;
  hex: string;
}

export type StageName = 'Kaccha' | 'Sunehra' | 'Perfect' | 'Jal gaya';

export interface StageStatus {
  stage: StageName;
  hinglishHint: string;
  isBurnt: boolean;
  isPerfect: boolean;
}

function hexToRgb(hex: string): [number, number, number] {
  const clean = hex.replace('#', '');
  const num = parseInt(clean.length === 3 ? clean.split('').map((c) => c + c).join('') : clean, 16);
  return [(num >> 16) & 255, (num >> 8) & 255, num & 255];
}

function rgbToHex(r: number, g: number, b: number): string {
  const clamp = (n: number) => Math.max(0, Math.min(255, Math.round(n)));
  return (
    '#' +
    [clamp(r), clamp(g), clamp(b)]
      .map((n) => n.toString(16).padStart(2, '0'))
      .join('')
  );
}

/**
 * Smoothly interpolate RGB colour across ordered colour stops.
 * Guarantees continuous transitions with zero discrete jumps.
 */
export function interpolateColorStops(progress: number, stops: ColorStop[]): string {
  if (stops.length === 0) return '#d9a441';
  const sorted = [...stops].sort((a, b) => a.at - b.at);
  const t = Math.max(0, Math.min(1, progress));

  if (t <= sorted[0].at) return sorted[0].hex;
  if (t >= sorted[sorted.length - 1].at) return sorted[sorted.length - 1].hex;

  for (let i = 0; i < sorted.length - 1; i++) {
    const left = sorted[i];
    const right = sorted[i + 1];
    if (t >= left.at && t <= right.at) {
      const span = Math.max(0.0001, right.at - left.at);
      const localT = (t - left.at) / span;
      const [r1, g1, b1] = hexToRgb(left.hex);
      const [r2, g2, b2] = hexToRgb(right.hex);
      return rgbToHex(
        r1 + (r2 - r1) * localT,
        g1 + (g2 - g1) * localT,
        b1 + (b2 - b1) * localT
      );
    }
  }
  return sorted[sorted.length - 1].hex;
}

/** Slightly darken a hex colour for kadhai shading/rims */
export function shadeHex(hex: string, factor: number): string {
  const [r, g, b] = hexToRgb(hex);
  return rgbToHex(r * factor, g * factor, b * factor);
}

/** Map normalized cooking progress (0..1) to an accessible text stage */
export function getCookingStage(progress: number, perfectRange: [number, number] = [0.62, 0.8]): StageStatus {
  const [pStart, pEnd] = perfectRange;
  if (progress < 0.32) {
    return { stage: 'Kaccha', hinglishHint: 'Abhi kaccha hai — dheemi aanch par rakho.', isBurnt: false, isPerfect: false };
  }
  if (progress < pStart) {
    return { stage: 'Sunehra', hinglishHint: 'Colour badal raha hai — nazar rakho!', isBurnt: false, isPerfect: false };
  }
  if (progress <= pEnd) {
    return { stage: 'Perfect', hinglishHint: 'Bilkul sahi rang! Ab "Ho gaya!" dabao.', isBurnt: false, isPerfect: true };
  }
  return { stage: 'Jal gaya', hinglishHint: 'Arre! Zyada pak gaya — gas turant band karo!', isBurnt: true, isPerfect: false };
}

export function formatMmSs(seconds: number): string {
  const safe = Math.max(0, Math.floor(seconds));
  const m = Math.floor(safe / 60);
  const s = safe % 60;
  return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
}
