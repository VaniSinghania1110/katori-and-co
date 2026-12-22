import { motion, useReducedMotion } from 'framer-motion';
import { Clock, Cookie, Soup, UtensilsCrossed } from 'lucide-react';
import type { DabbaCategory } from '../../data/kitchenRecipes';

interface MasalaDabbaProps {
  active: DabbaCategory;
  onSelect: (category: DabbaCategory) => void;
}

const COMPARTMENTS: {
  id: DabbaCategory;
  label: string;
  spiceName: string;
  sub: string;
  spiceBg: string;
  speckColor: string;
  glow: string;
  ring: string;
  pillActive: string;
  pos: string;
  icon: typeof Clock;
}[] = [
  {
    id: 'quick',
    label: 'Quick Meals',
    spiceName: 'Haldi',
    sub: '15–25 min',
    spiceBg: 'radial-gradient(circle at 36% 30%, #FFE67A 0%, #F2B705 56%, #B87B00 100%)',
    speckColor: '#9E6200',
    glow: '0 14px 32px rgba(242, 183, 5, 0.52)',
    ring: '#8C5B00',
    pillActive: 'border-[#D99B00] bg-[#FFF5CF] text-[#6E4400]',
    pos: 'top-[12%] left-[12%]',
    icon: Clock,
  },
  {
    id: 'sweets',
    label: 'Sweets',
    spiceName: 'Kesar-Mirch',
    sub: 'Meetha',
    spiceBg: 'radial-gradient(circle at 36% 30%, #F6AD6E 0%, #C8532F 58%, #7F260F 100%)',
    speckColor: '#6E1E0B',
    glow: '0 14px 32px rgba(194, 77, 44, 0.48)',
    ring: '#6A200C',
    pillActive: 'border-[#C24D2C] bg-[#FDF0EA] text-[#8F2F14]',
    pos: 'top-[12%] right-[12%]',
    icon: Cookie,
  },
  {
    id: 'leftovers',
    label: 'Leftovers',
    spiceName: 'Laal Mirch',
    sub: 'Jugaad',
    spiceBg: 'radial-gradient(circle at 36% 30%, #EE7B7C 0%, #A32C2D 60%, #5F1415 100%)',
    speckColor: '#4D0F10',
    glow: '0 14px 32px rgba(158, 42, 43, 0.46)',
    ring: '#4F1011',
    pillActive: 'border-[#9E2A2B] bg-[#FCEBEB] text-[#7A191A]',
    pos: 'bottom-[12%] left-[12%]',
    icon: Soup,
  },
  {
    id: 'all',
    label: 'All Recipes',
    spiceName: 'Dhaniya',
    sub: 'Saari 4',
    spiceBg: 'radial-gradient(circle at 36% 30%, #99D185 0%, #4E8F43 60%, #2A5623 100%)',
    speckColor: '#1E4019',
    glow: '0 14px 32px rgba(78, 143, 67, 0.46)',
    ring: '#23471D',
    pillActive: 'border-[#3B8254] bg-[#EBF5EE] text-[#1F5B35]',
    pos: 'bottom-[12%] right-[12%]',
    icon: UtensilsCrossed,
  },
];

// Decorative subtle spice texture dots inside each bowl
const SPECK_OFFSETS = [
  { x: '26%', y: '24%' },
  { x: '72%', y: '26%' },
  { x: '22%', y: '68%' },
  { x: '76%', y: '64%' },
  { x: '48%', y: '80%' },
  { x: '60%', y: '18%' },
];

export function MasalaDabba({ active, onSelect }: MasalaDabbaProps) {
  const reducedMotion = useReducedMotion();

  return (
    <div className="mx-auto flex w-full max-w-[410px] flex-col items-center gap-5">
      <div className="relative aspect-square w-full max-w-[330px] sm:max-w-[375px]">
        {/* Warm sunlit counter halo behind the dabba */}
        <div
          className="pointer-events-none absolute -inset-4 rounded-full bg-gradient-to-br from-[#F2B705]/25 via-[#C24D2C]/12 to-transparent blur-2xl"
          aria-hidden="true"
        />

        {/* Soft realistic table drop shadow */}
        <div
          className="pointer-events-none absolute inset-3 translate-y-4 rounded-full bg-[#2B2118]/22 blur-xl"
          aria-hidden="true"
        />

        {/* Outer Brushed Steel Masala Dabba Tin */}
        <div
          className="absolute inset-0 rounded-full border-[8px] border-[#C8CDD6] shadow-[0_18px_42px_rgba(43,33,24,0.22),inset_0_5px_16px_rgba(255,255,255,0.68),inset_0_-10px_20px_rgba(43,48,58,0.34)]"
          style={{
            background:
              'conic-gradient(from 30deg, #E7EBF0, #AEB5C2, #F4F6F9, #8C93A1, #DCE1E8, #9EA6B5, #E7EBF0)',
          }}
          aria-hidden="true"
        />

        {/* Inner brushed steel recessed basin */}
        <div
          className="absolute inset-[16px] rounded-full border-2 border-[#4C5260]/55 shadow-[inset_0_10px_24px_rgba(24,28,36,0.48)]"
          style={{
            background: 'radial-gradient(circle at 42% 36%, #99A0AE 0%, #686E7C 62%, #4B505C 100%)',
          }}
          aria-hidden="true"
        />

        {/* Delicate steel lathe groove inside basin */}
        <div
          className="pointer-events-none absolute inset-[26px] rounded-full border border-white/15"
          aria-hidden="true"
        />

        {/* 4 Lifting, Glowing Spice-Bowl Katoris */}
        {COMPARTMENTS.map((comp) => {
          const isActive = active === comp.id;
          const Icon = comp.icon;
          return (
            <motion.button
              key={comp.id}
              type="button"
              onClick={() => onSelect(comp.id)}
              aria-pressed={isActive}
              whileHover={reducedMotion ? undefined : { scale: 1.06, y: -5 }}
              whileTap={reducedMotion ? undefined : { scale: 0.96 }}
              animate={
                isActive && !reducedMotion
                  ? { scale: 1.06, y: -4 }
                  : { scale: 1, y: 0 }
              }
              transition={{ type: 'spring', stiffness: 320, damping: 22 }}
              style={{
                boxShadow: isActive
                  ? `${comp.glow}, 0 0 0 3px rgba(255,249,236,0.95), inset 0 5px 12px rgba(255,255,255,0.42)`
                  : '0 8px 18px rgba(24,28,36,0.34), inset 0 3px 8px rgba(255,255,255,0.38)',
              }}
              className={`absolute ${comp.pos} flex h-[35%] w-[35%] cursor-pointer flex-col items-center justify-center rounded-full border-[5px] p-1 text-center focus:outline-none focus:ring-4 focus:ring-[#F2B705] ${
                isActive ? 'z-20 border-[#ECEFF4]' : 'z-10 border-[#CFD5DF]'
              }`}
            >
              {/* Filled spice mound inside steel katori */}
              <span
                className="absolute inset-0 overflow-hidden rounded-full"
                style={{ background: comp.spiceBg, border: `1.5px solid ${comp.ring}` }}
                aria-hidden="true"
              >
                {/* Top-left glossy rim highlight */}
                <span className="absolute left-[14%] top-[10%] h-[28%] w-[46%] rounded-full bg-white/25 blur-[2px]" />
                {/* Handcrafted spice texture specks */}
                {SPECK_OFFSETS.map((o, i) => (
                  <span
                    key={i}
                    className="absolute h-1 w-1 rounded-full opacity-35"
                    style={{ left: o.x, top: o.y, backgroundColor: comp.speckColor }}
                  />
                ))}
              </span>

              <span className="relative z-10 flex flex-col items-center text-[#FFFDF7] drop-shadow-[0_1px_2px_rgba(0,0,0,0.48)]">
                <Icon className="h-5 w-5 sm:h-5 sm:w-5" />
                <span className="mt-0.5 font-serif text-[12px] font-bold leading-tight sm:text-[13px]">
                  {comp.label}
                </span>
                <span className="text-[9.5px] font-medium opacity-90 sm:text-[10px]">
                  {comp.sub}
                </span>
              </span>
            </motion.button>
          );
        })}

        {/* Brushed Steel Center Knob */}
        <div
          className="pointer-events-none absolute left-1/2 top-1/2 z-30 flex h-13 w-13 -translate-x-1/2 -translate-y-1/2 items-center justify-center rounded-full border-[3px] border-[#5E6472] bg-gradient-to-br from-[#FAFBFD] via-[#D8DDE5] to-[#8F96A4] text-center shadow-[0_6px_16px_rgba(24,28,36,0.4),inset_0_2px_5px_rgba(255,255,255,0.8)] sm:h-14 sm:w-14"
          aria-hidden="true"
        >
          <span className="font-serif text-[8.5px] font-bold uppercase leading-tight tracking-wide text-[#2B2118]">
            Katori
            <br />
            &amp; Co.
          </span>
        </div>
      </div>

      {/* Tactile Quick-Select Pills beneath the dabba */}
      <div className="flex flex-wrap items-center justify-center gap-2" role="group" aria-label="Masala dabba filter pills">
        {COMPARTMENTS.map((comp) => {
          const isActive = active === comp.id;
          return (
            <button
              key={comp.id}
              type="button"
              onClick={() => onSelect(comp.id)}
              aria-pressed={isActive}
              className={`rounded-full border px-3 py-1 text-xs font-semibold transition ${
                isActive
                  ? `${comp.pillActive} shadow-sm`
                  : 'border-[#E4D5BC] bg-white/80 text-[#665545] hover:border-[#C24D2C]/50 hover:text-[#2B2118]'
              }`}
            >
              {comp.label}
            </button>
          );
        })}
      </div>
    </div>
  );
}
