import { useId } from 'react';
import { motion, useReducedMotion } from 'framer-motion';
import type { VesselType } from '../../data/kitchenRecipes';

interface IngredientVesselProps {
  type: VesselType;
  /** Visual fill level 0.1 .. 1.0 */
  fill: number;
  color: string;
}

export function IngredientVessel({ type, fill, color }: IngredientVesselProps) {
  const reducedMotion = useReducedMotion();
  const uid = useId();
  const clamped = Math.max(0.08, Math.min(1, fill));
  const clipId = `vessel-fill-${type}-${uid.replace(/:/g, '')}`;

  const transition = reducedMotion ? { duration: 0 } : { type: 'spring' as const, stiffness: 220, damping: 24 };

  if (type === 'katori') {
    const fillTop = 58 - clamped * 36;
    return (
      <svg viewBox="0 0 80 68" className="h-14 w-16 shrink-0" aria-hidden="true">
        <defs>
          <clipPath id={clipId}>
            <path d="M 10 22 C 12 52, 24 60, 40 60 C 56 60, 68 52, 70 22 Z" />
          </clipPath>
        </defs>
        {/* Bowl interior background */}
        <path
          d="M 10 22 C 12 52, 24 60, 40 60 C 56 60, 68 52, 70 22 Z"
          fill="#E8EDF2"
          stroke="#5E6472"
          strokeWidth="2.5"
        />
        {/* Animated fill */}
        <motion.rect
          x="6"
          width="68"
          height="50"
          fill={color}
          clipPath={`url(#${clipId})`}
          initial={false}
          animate={{ y: fillTop }}
          transition={transition}
        />
        {/* Metallic steel rim */}
        <ellipse cx="40" cy="22" rx="31" ry="8" fill="#D7DCE4" fillOpacity="0.45" stroke="#4D5360" strokeWidth="2.5" />
        {/* Shine */}
        <path d="M 20 34 C 22 46, 26 51, 32 53" fill="none" stroke="#FFFFFF" strokeOpacity="0.6" strokeWidth="2.5" strokeLinecap="round" />
      </svg>
    );
  }

  if (type === 'spoon') {
    return (
      <svg viewBox="0 0 80 68" className="h-14 w-16 shrink-0" aria-hidden="true">
        {/* Handle */}
        <path d="M 42 36 L 72 16" stroke="#5E6472" strokeWidth="6" strokeLinecap="round" />
        <path d="M 42 36 L 72 16" stroke="#9AA1AE" strokeWidth="2.2" strokeLinecap="round" />
        {/* Spoon bowl */}
        <ellipse cx="28" cy="40" rx="20" ry="12" fill="#E6EBF0" stroke="#4D5360" strokeWidth="2.5" />
        {/* Animated heap of spice/oil inside spoon */}
        <motion.ellipse
          cx="28"
          cy="39"
          fill={color}
          initial={false}
          animate={{ rx: 4 + clamped * 13, ry: 3 + clamped * 7.5 }}
          transition={transition}
        />
      </svg>
    );
  }

  if (type === 'pinch') {
    return (
      <svg viewBox="0 0 80 68" className="h-14 w-16 shrink-0" aria-hidden="true">
        {/* Hand-drawn thumb & index pinch */}
        <path
          d="M 22 10 C 26 24, 30 30, 36 33"
          fill="none"
          stroke="#C58B61"
          strokeWidth="6"
          strokeLinecap="round"
        />
        <path
          d="M 56 12 C 50 26, 46 30, 40 33"
          fill="none"
          stroke="#B57A50"
          strokeWidth="6"
          strokeLinecap="round"
        />
        {/* Falling pinch mound */}
        <motion.ellipse
          cx="39"
          cy="52"
          fill={color}
          initial={false}
          animate={{ rx: 6 + clamped * 16, ry: 3 + clamped * 7 }}
          transition={transition}
        />
        <motion.circle cx="38" cy="39" r={2.2 + clamped * 1.4} fill={color} />
        <motion.circle cx="43" cy="44" r={1.8 + clamped * 1.2} fill={color} />
      </svg>
    );
  }

  // handful (mutthi)
  return (
    <svg viewBox="0 0 80 68" className="h-14 w-16 shrink-0" aria-hidden="true">
      {/* Cupped palm */}
      <path
        d="M 10 38 C 12 56, 26 60, 40 60 C 56 60, 68 54, 70 36"
        fill="#D29A70"
        stroke="#8F5D3A"
        strokeWidth="2.5"
        strokeLinecap="round"
      />
      {/* Animated mound in palm */}
      <motion.path
        fill={color}
        stroke="#2B2118"
        strokeOpacity="0.18"
        strokeWidth="1.5"
        initial={false}
        animate={{
          d: `M 16 38 Q 40 ${34 - clamped * 24} 64 38 Q 40 49 16 38 Z`,
        }}
        transition={transition}
      />
    </svg>
  );
}
