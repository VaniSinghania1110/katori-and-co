import { motion, useReducedMotion } from 'framer-motion';
import { interpolateColorStops, shadeHex, type ColorStop } from '../../utils/colorLerp';
import type { CookingMethod, VisualIngredient } from '../../utils/stepScene';

interface KadhaiSvgProps {
  /** Normalized progress 0..1 */
  progress: number;
  colorStops: ColorStop[];
  garnishColor?: string;
  hasBubbles?: boolean;
  hasSteam?: boolean;
  isPlaying: boolean;
  isBurnt: boolean;
  stageLabel: string;
  method?: CookingMethod;
  methodLabel?: string;
  ingredients?: VisualIngredient[];
  ingredientLabels?: string[];
  compact?: boolean;
}

const BUBBLES = [
  { cx: 112, cy: 138, r: 5.0, delay: 0.0, dur: 1.9 },
  { cx: 148, cy: 126, r: 3.8, delay: 0.5, dur: 1.6 },
  { cx: 178, cy: 142, r: 5.2, delay: 0.9, dur: 2.1 },
  { cx: 132, cy: 150, r: 3.5, delay: 1.3, dur: 1.7 },
  { cx: 164, cy: 122, r: 4.4, delay: 0.3, dur: 2.0 },
];

/** Renders real ingredient pieces matched to what is happening in the current step */
function IngredientLayer({
  ingredients,
  isBurnt,
  fallbackColor,
  spread = 'wide',
}: {
  ingredients: VisualIngredient[];
  isBurnt: boolean;
  fallbackColor: string;
  spread?: 'wide' | 'round' | 'jar';
}) {
  const cy = spread === 'jar' ? 140 : 136;
  const rx = spread === 'jar' ? 38 : spread === 'round' ? 76 : 74;

  // Fallback subtle garnish specks if no specific ingredient matched
  if (ingredients.length === 0) {
    return (
      <g opacity={isBurnt ? 0.45 : 0.72}>
        {[
          [-38, -6],
          [-10, 8],
          [18, -4],
          [36, 10],
          [-22, -14],
          [6, 14],
        ].map(([dx, dy], i) => (
          <ellipse
            key={i}
            cx={150 + dx * (rx / 74)}
            cy={cy + dy}
            rx="5.5"
            ry="3"
            fill={isBurnt ? '#1D1410' : fallbackColor}
            transform={`rotate(${i * 23 - 15} ${150 + dx * (rx / 74)} ${cy + dy})`}
          />
        ))}
      </g>
    );
  }

  return (
    <g opacity={isBurnt ? 0.6 : 0.96}>
      {ingredients.includes('veggies') && (
        <g>
          {/* Colourful diced carrots, capsicum & peas */}
          <rect x="116" y={cy - 10} width="9" height="8" rx="2" fill="#E67E22" transform={`rotate(12 120 ${cy - 6})`} />
          <rect x="164" y={cy - 12} width="8" height="8" rx="2" fill="#4E9A47" transform={`rotate(-18 168 ${cy - 8})`} />
          <rect x="142" y={cy + 6} width="9" height="7" rx="2" fill="#D94E3B" transform={`rotate(8 146 ${cy + 9})`} />
          <circle cx="132" cy={cy + 2} r="4" fill="#5CA84E" />
          <circle cx="178" cy={cy + 4} r="3.8" fill="#E67E22" />
          <rect x="150" y={cy - 4} width="8" height="7" rx="2" fill="#F2B705" transform={`rotate(24 154 ${cy})`} />
        </g>
      )}
      {ingredients.includes('potato') && (
        <g>
          <rect x="112" y={cy - 6} width="12" height="9" rx="3" fill="#E6C26E" stroke="#A67F2D" strokeWidth="1" />
          <rect x="156" y={cy - 10} width="11" height="9" rx="3" fill="#E8C776" stroke="#A67F2D" strokeWidth="1" />
          <rect x="136" y={cy + 8} width="12" height="8" rx="3" fill="#DFB65E" stroke="#A67F2D" strokeWidth="1" />
        </g>
      )}
      {ingredients.includes('paneer') && (
        <g>
          <rect x="122" y={cy - 12} width="13" height="11" rx="2.5" fill="#FFF9EE" stroke="#D5C2A3" strokeWidth="1.2" />
          <rect x="162" y={cy + 2} width="12" height="10" rx="2.5" fill="#FFF7E6" stroke="#D5C2A3" strokeWidth="1.2" />
          <rect x="140" y={cy - 2} width="11" height="10" rx="2.5" fill="#FFFBF2" stroke="#D5C2A3" strokeWidth="1.2" />
        </g>
      )}
      {ingredients.includes('onion') && (
        <g fill="none" stroke="#F0D0DB" strokeWidth="3.2" strokeLinecap="round">
          <path d={`M 110 ${cy} Q 124 ${cy - 10} 134 ${cy - 2}`} />
          <path d={`M 152 ${cy + 8} Q 168 ${cy - 2} 178 ${cy + 6}`} />
          <path d={`M 134 ${cy - 10} Q 146 ${cy - 18} 156 ${cy - 10}`} />
        </g>
      )}
      {ingredients.includes('tomato') && (
        <g>
          <circle cx="128" cy={cy + 6} r="5.5" fill="#D93D2B" />
          <circle cx="170" cy={cy - 6} r="5" fill="#C93424" />
          <circle cx="148" cy={cy - 10} r="4.5" fill="#E04834" />
        </g>
      )}
      {ingredients.includes('dal') && (
        <g fill="#F0C75E">
          {[
            [118, 4], [134, -8], [154, 12], [172, -2], [186, 6], [142, 0], [160, -10],
          ].map(([x, dy], idx) => (
            <ellipse key={idx} cx={x} cy={cy + dy} rx="3.2" ry="2.2" />
          ))}
        </g>
      )}
      {ingredients.includes('nuts') && (
        <g fill="#C6893A" stroke="#7A481B" strokeWidth="1">
          <ellipse cx="124" cy={cy + 4} rx="6.5" ry="4" transform={`rotate(-18 124 ${cy + 4})`} />
          <ellipse cx="164" cy={cy - 4} rx="6.5" ry="4" transform={`rotate(24 164 ${cy - 4})`} />
          <ellipse cx="146" cy={cy + 10} rx="5.5" ry="3.6" transform={`rotate(8 146 ${cy + 10})`} />
        </g>
      )}
      {ingredients.includes('seeds') && (
        <g fill="#3B2416">
          {[
            [114, -4], [130, 10], [146, -12], [162, 6], [178, -8], [188, 2], [138, 2],
          ].map(([x, dy], idx) => (
            <ellipse key={idx} cx={x} cy={cy + dy} rx="2.6" ry="1.2" transform={`rotate(${idx * 35} ${x} ${cy + dy})`} />
          ))}
        </g>
      )}
      {ingredients.includes('chilli') && (
        <g>
          <ellipse cx="136" cy={cy - 4} rx="5.5" ry="2.4" fill="#B3261E" transform={`rotate(-25 136 ${cy - 4})`} />
          <ellipse cx="174" cy={cy + 8} rx="5" ry="2.2" fill="#2E7D32" transform={`rotate(20 174 ${cy + 8})`} />
        </g>
      )}
      {ingredients.includes('herbs') && (
        <g fill="#2E6B2F">
          <path d={`M 118 ${cy - 8} Q 126 ${cy - 18} 134 ${cy - 8} Q 126 ${cy - 2} 118 ${cy - 8} Z`} />
          <path d={`M 160 ${cy + 6} Q 168 ${cy - 4} 176 ${cy + 6} Q 168 ${cy + 12} 160 ${cy + 6} Z`} />
        </g>
      )}
      {ingredients.includes('coriander') && (
        <g fill="#3D8C3A" stroke="#285E26" strokeWidth="0.6">
          {[
            [116, -2], [132, -12], [144, 6], [156, -6], [168, 10], [182, -2], [126, 8], [150, -14],
          ].map(([x, dy], idx) => (
            <path
              key={idx}
              d={`M ${x} ${cy + dy} q 4 -5 9 0 q -4 5 -9 0 z`}
              transform={`rotate(${idx * 28 - 20} ${x} ${cy + dy})`}
            />
          ))}
        </g>
      )}
      {ingredients.includes('oil') && (
        <g fill="none" stroke="#FFF4C2" strokeWidth="1.6" opacity="0.85">
          <circle cx="118" cy={cy + 10} r="4.2" />
          <circle cx="176" cy={cy - 10} r="3.4" />
          <circle cx="152" cy={cy + 12} r="2.8" />
        </g>
      )}
    </g>
  );
}

export function KadhaiSvg({
  progress,
  colorStops,
  garnishColor = '#FFF3D1',
  hasBubbles = true,
  hasSteam = true,
  isPlaying,
  isBurnt,
  stageLabel,
  method = 'kadhai',
  methodLabel,
  ingredients = [],
  ingredientLabels = [],
  compact = false,
}: KadhaiSvgProps) {
  const prefersReducedMotion = useReducedMotion();
  const animate = isPlaying && !prefersReducedMotion;

  const foodHex = interpolateColorStops(progress, colorStops);
  const foodEdge = shadeHex(foodHex, 0.8);
  const foodHighlight = shadeHex(foodHex, 1.12);
  const steamStroke = isBurnt ? '#4A3F3A' : '#CFC3B4';

  const renderSteam = (topY = 98, count = 3) =>
    hasSteam
      ? Array.from({ length: count }, (_, idx) => {
          const sx = count === 2 ? 132 + idx * 36 : 114 + idx * 36;
          return (
            <motion.path
              key={sx}
              d={`M ${sx} ${topY} C ${sx - 10} ${topY - 22}, ${sx + 12} ${topY - 38}, ${sx - 3} ${topY - 62}`}
              fill="none"
              stroke={steamStroke}
              strokeWidth={isBurnt ? 5 : 3.4}
              strokeLinecap="round"
              opacity={isBurnt ? 0.55 : isPlaying ? 0.55 : 0.22}
              animate={
                animate || (isBurnt && !prefersReducedMotion)
                  ? {
                      y: [4, -12],
                      opacity: isBurnt ? [0.2, 0.65, 0] : [0, 0.58, 0],
                    }
                  : undefined
              }
              transition={{
                repeat: Infinity,
                duration: isBurnt ? 1.5 : 2.5,
                delay: idx * 0.6,
                ease: 'easeOut',
              }}
            />
          );
        })
      : null;

  return (
    <div className={`relative mx-auto w-full select-none ${compact ? 'max-w-[270px]' : 'max-w-[320px] sm:max-w-[350px]'}`}>
      <svg
        viewBox="0 0 300 228"
        className="w-full drop-shadow-[0_12px_20px_rgba(43,33,24,0.14)]"
        role="img"
        aria-label={`Animated ${methodLabel || method} stage: ${stageLabel}`}
      >
        <defs>
          <radialGradient id="foodSurfaceGrad" cx="42%" cy="38%" r="65%">
            <stop offset="0%" stopColor={foodHighlight} />
            <stop offset="72%" stopColor={foodHex} />
            <stop offset="100%" stopColor={foodEdge} />
          </radialGradient>
          <linearGradient id="steelRimGrad" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stopColor="#E6EAF0" />
            <stop offset="50%" stopColor="#9FA6B3" />
            <stop offset="100%" stopColor="#5E6472" />
          </linearGradient>
          <linearGradient id="kadhaiBodyGrad" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#595F6C" />
            <stop offset="100%" stopColor="#2F333C" />
          </linearGradient>
        </defs>

        {/* --- SCENE 1: STEEL PLATE (Cooling / Transfer / Serving) --- */}
        {method === 'plate' && (
          <g>
            {renderSteam(100, 2)}
            {/* Soft table shadow */}
            <ellipse cx="150" cy="182" rx="118" ry="18" fill="#2B2118" opacity="0.1" />
            {/* Steel plate base */}
            <ellipse cx="150" cy="150" rx="122" ry="44" fill="url(#steelRimGrad)" stroke="#494E59" strokeWidth="2.5" />
            <ellipse cx="150" cy="148" rx="102" ry="34" fill="#F0F3F6" stroke="#8C93A1" strokeWidth="1.8" />
            {/* Mounded cooked veggies / dish cooling on the plate */}
            <ellipse cx="150" cy="144" rx="78" ry="26" fill="url(#foodSurfaceGrad)" stroke={foodEdge} strokeWidth="1.5" />
            <path d="M 86 144 Q 150 96 214 144 Z" fill="url(#foodSurfaceGrad)" opacity="0.92" />
            <IngredientLayer ingredients={ingredients} isBurnt={isBurnt} fallbackColor={garnishColor} spread="wide" />
          </g>
        )}

        {/* --- SCENE 2: CAST-IRON TAWA (Chilla / Dosa / Paratha / Flip) --- */}
        {method === 'tawa' && (
          <g>
            {/* Gas flame glow under tawa */}
            <motion.ellipse
              cx="150"
              cy="192"
              rx="68"
              ry="10"
              fill={isBurnt ? '#9E2A2B' : '#F2B705'}
              opacity={isPlaying ? 0.34 : 0.14}
              animate={animate ? { opacity: [0.24, 0.44, 0.24] } : undefined}
              transition={{ repeat: Infinity, duration: 1.6 }}
            />
            {renderSteam(102, 3)}
            {/* Long wooden handle */}
            <path d="M 244 150 L 292 132" stroke="#3E434D" strokeWidth="10" strokeLinecap="round" />
            <path d="M 264 142 L 294 130" stroke="#7A4424" strokeWidth="12" strokeLinecap="round" />
            {/* Flat iron tawa disc */}
            <ellipse cx="146" cy="158" rx="112" ry="32" fill="#252830" />
            <ellipse cx="146" cy="150" rx="110" ry="30" fill="#3B404C" stroke="#1E2026" strokeWidth="2.5" />
            {/* Spreading golden chilla / paratha */}
            <ellipse cx="146" cy="147" rx="84" ry="22" fill="url(#foodSurfaceGrad)" stroke={foodEdge} strokeWidth="2" />
            {/* Subtle toasted spots as progress advances */}
            <g fill={shadeHex(foodHex, 0.62)} opacity={Math.min(0.85, progress * 0.9)}>
              <ellipse cx="122" cy="144" rx="10" ry="4" />
              <ellipse cx="164" cy="150" rx="12" ry="4.5" />
              <ellipse cx="144" cy="138" rx="8" ry="3" />
            </g>
            <IngredientLayer ingredients={ingredients} isBurnt={isBurnt} fallbackColor={garnishColor} spread="round" />
          </g>
        )}

        {/* --- SCENE 3: MIXER / BLENDER JAR (Grind / Paste / Puree) --- */}
        {method === 'blend' && (
          <g>
            {/* Mixer base */}
            <rect x="92" y="168" width="116" height="42" rx="14" fill="#F2F4F7" stroke="#5E6472" strokeWidth="2.5" />
            <circle cx="150" cy="189" r="9" fill="#C24D2C" />
            {/* Steel jar body */}
            <path
              d="M 104 82 L 196 82 L 188 170 L 112 170 Z"
              fill="url(#steelRimGrad)"
              stroke="#494E59"
              strokeWidth="2.5"
            />
            {/* Handle */}
            <path d="M 194 98 C 226 98, 226 150, 190 150" fill="none" stroke="#494E59" strokeWidth="9" strokeLinecap="round" />
            {/* Transparent lid */}
            <rect x="98" y="64" width="104" height="20" rx="8" fill="#E8F1F8" fillOpacity="0.85" stroke="#5E6472" strokeWidth="2" />
            {/* Swirling paste level inside cutaway window */}
            <rect x="116" y="114" width="68" height="46" rx="10" fill="url(#foodSurfaceGrad)" stroke={foodEdge} strokeWidth="1.5" />
            <motion.ellipse
              cx="150"
              cy="137"
              rx="20"
              ry="7"
              fill="none"
              stroke="#FFFFFF"
              strokeOpacity="0.55"
              strokeWidth="2.5"
              animate={animate ? { rotate: [0, 360] } : undefined}
              transition={{ repeat: Infinity, duration: 1.4, ease: 'linear' }}
              style={{ transformOrigin: '150px 137px' }}
            />
            <IngredientLayer ingredients={ingredients} isBurnt={isBurnt} fallbackColor={garnishColor} spread="jar" />
          </g>
        )}

        {/* --- SCENE 4: STEEL MIXING BOWL (Soak / Wash / Chop / Batter Prep) --- */}
        {method === 'bowl' && (
          <g>
            <ellipse cx="150" cy="196" rx="76" ry="12" fill="#2B2118" opacity="0.1" />
            <path
              d="M 52 126 C 56 186, 98 202, 150 202 C 202 202, 244 186, 248 126 Z"
              fill="url(#steelRimGrad)"
              stroke="#494E59"
              strokeWidth="2.5"
            />
            <ellipse cx="150" cy="126" rx="100" ry="34" fill="#D7DCE4" stroke="#494E59" strokeWidth="2.5" />
            <ellipse cx="150" cy="128" rx="88" ry="27" fill="url(#foodSurfaceGrad)" stroke={foodEdge} strokeWidth="1.5" />
            {/* Gentle ripple ring */}
            <motion.ellipse
              cx="150"
              cy="128"
              rx="42"
              ry="12"
              fill="none"
              stroke="#FFFFFF"
              strokeOpacity="0.45"
              strokeWidth="2"
              animate={animate ? { scale: [0.85, 1.15, 0.85], opacity: [0.25, 0.65, 0.25] } : undefined}
              transition={{ repeat: Infinity, duration: 2.2 }}
              style={{ transformOrigin: '150px 128px' }}
            />
            <IngredientLayer ingredients={ingredients} isBurnt={isBurnt} fallbackColor={garnishColor} spread="wide" />
          </g>
        )}

        {/* --- SCENE 5: CLASSIC KADHAI (Cook / Sauté / Boil / Fry / Tadka) --- */}
        {method === 'kadhai' && (
          <g>
            <motion.ellipse
              cx="150"
              cy="206"
              rx={isBurnt ? 72 : 60}
              ry="9"
              fill={isBurnt ? '#9E2A2B' : '#F2B705'}
              opacity={isPlaying ? 0.34 : 0.14}
              animate={animate ? { opacity: [0.26, 0.44, 0.26], scaleX: [0.96, 1.05, 0.96] } : undefined}
              transition={{ repeat: Infinity, duration: 1.8, ease: 'easeInOut' }}
              style={{ transformOrigin: '150px 206px' }}
            />
            {renderSteam(96, 3)}
            <path d="M 46 122 C 12 118, 10 150, 48 150" fill="none" stroke="#494E59" strokeWidth="11" strokeLinecap="round" />
            <path d="M 46 122 C 12 118, 10 150, 48 150" fill="none" stroke="#7A8190" strokeWidth="3.5" strokeLinecap="round" opacity="0.7" />
            <path d="M 254 122 C 288 118, 290 150, 252 150" fill="none" stroke="#494E59" strokeWidth="11" strokeLinecap="round" />
            <path d="M 254 122 C 288 118, 290 150, 252 150" fill="none" stroke="#7A8190" strokeWidth="3.5" strokeLinecap="round" opacity="0.7" />
            <path
              d="M 44 128 C 46 186, 94 206, 150 206 C 206 206, 254 186, 256 128 Z"
              fill="url(#kadhaiBodyGrad)"
              stroke="#252830"
              strokeWidth="2.5"
            />
            <path d="M 68 162 C 86 186, 114 196, 144 198" fill="none" stroke="#FFFFFF" strokeOpacity="0.14" strokeWidth="5" strokeLinecap="round" />
            <ellipse cx="150" cy="128" rx="108" ry="38" fill="url(#steelRimGrad)" stroke="#2B2E36" strokeWidth="2.5" />
            <ellipse cx="150" cy="130" rx="96" ry="31" fill="url(#foodSurfaceGrad)" stroke={foodEdge} strokeWidth="1.5" />
            <IngredientLayer ingredients={ingredients} isBurnt={isBurnt} fallbackColor={garnishColor} spread="wide" />
            <path d="M 88 121 C 110 107, 160 105, 198 116" fill="none" stroke="#FFFFFF" strokeOpacity={isBurnt ? 0.08 : 0.34} strokeWidth="4" strokeLinecap="round" />
            {hasBubbles &&
              BUBBLES.map((b, i) => (
                <motion.circle
                  key={i}
                  cx={b.cx}
                  cy={b.cy - 6}
                  r={b.r}
                  fill="none"
                  stroke="#FFFFFF"
                  strokeOpacity={isBurnt ? 0.2 : 0.65}
                  strokeWidth="1.8"
                  animate={animate ? { scale: [0.35, 1.2, 0.35], opacity: [0.1, 0.72, 0.05] } : undefined}
                  transition={{ repeat: Infinity, duration: b.dur, delay: b.delay, ease: 'easeInOut' }}
                  style={{ transformOrigin: `${b.cx}px ${b.cy - 6}px` }}
                />
              ))}
          </g>
        )}
      </svg>

      {/* Dynamic method + detected ingredients pill row */}
      <div className="mt-1 flex flex-wrap items-center justify-center gap-1.5 text-[11px] font-semibold">
        {methodLabel && (
          <span className="rounded-full bg-[#2B2118] px-2.5 py-0.5 text-[#FFF8EC]">
            {methodLabel}
          </span>
        )}
        {ingredientLabels.map((lbl) => (
          <span
            key={lbl}
            className="rounded-full border border-[#E4D5BC] bg-[#FBF6EC] px-2 py-0.5 text-[#5C4A3A]"
          >
            {lbl}
          </span>
        ))}
        <span className="inline-flex items-center gap-1 rounded-full border border-[#E4D5BC] bg-white px-2 py-0.5 font-mono uppercase text-[#2B2118]">
          <span className="h-2.5 w-2.5 rounded-full border border-[#2B2118]/25" style={{ backgroundColor: foodHex }} />
          {foodHex}
        </span>
      </div>
    </div>
  );
}
