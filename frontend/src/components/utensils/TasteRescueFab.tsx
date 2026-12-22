import { useState } from 'react';
import { AnimatePresence, motion, useReducedMotion } from 'framer-motion';
import { Droplets, Flame, LifeBuoy, Sparkles, X } from 'lucide-react';
import type { TasteRescueFixes } from '../../data/kitchenRecipes';

type RescueProblem = 'namakZyada' | 'bahutTeekha' | 'paaniZyada';

const PROBLEM_META: { key: RescueProblem; label: string; icon: typeof Flame; tint: string }[] = [
  { key: 'namakZyada', label: 'Namak zyada', icon: Sparkles, tint: 'bg-[#FFF3D6] text-[#7A4B08] border-[#E8C574]' },
  { key: 'bahutTeekha', label: 'Bahut teekha', icon: Flame, tint: 'bg-[#FCEBEB] text-[#9E2A2B] border-[#E3B2B2]' },
  { key: 'paaniZyada', label: 'Paani zyada', icon: Droplets, tint: 'bg-[#ECF2F9] text-[#1E4973] border-[#B6D0E8]' },
];

export function TasteRescueFab({
  dishName,
  fixes,
}: {
  dishName: string;
  fixes: TasteRescueFixes;
}) {
  const [open, setOpen] = useState(false);
  const [selected, setSelected] = useState<RescueProblem>('namakZyada');
  const reducedMotion = useReducedMotion();

  return (
    <>
      {/* Floating Action Button */}
      <motion.button
        type="button"
        onClick={() => setOpen(true)}
        whileHover={reducedMotion ? undefined : { scale: 1.04 }}
        whileTap={reducedMotion ? undefined : { scale: 0.96 }}
        className="fixed bottom-5 right-5 z-40 inline-flex min-h-[52px] items-center gap-2 rounded-full border-2 border-[#FFF8EC] bg-[#9E2A2B] px-5 py-3 text-sm font-bold text-[#FFF9EF] shadow-[0_10px_28px_rgba(158,42,43,0.4)] transition hover:bg-[#7E1F20] focus:outline-none focus:ring-4 focus:ring-[#F2B705]/60"
        aria-label="Taste Rescue — fix namak, teekha, ya paani"
      >
        <LifeBuoy className="h-5 w-5" />
        <span>Taste Rescue</span>
      </motion.button>

      {/* Bottom Sheet (mobile) / Centered Modal (desktop) */}
      <AnimatePresence>
        {open && (
          <div className="fixed inset-0 z-50 flex items-end justify-center sm:items-center sm:p-4">
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              onClick={() => setOpen(false)}
              className="absolute inset-0 bg-[#2B2118]/50 backdrop-blur-[2px]"
            />

            <motion.div
              role="dialog"
              aria-modal="true"
              aria-label={`Taste Rescue for ${dishName}`}
              initial={reducedMotion ? { opacity: 1 } : { opacity: 0, y: 40, scale: 0.98 }}
              animate={{ opacity: 1, y: 0, scale: 1 }}
              exit={reducedMotion ? { opacity: 0 } : { opacity: 0, y: 30, scale: 0.98 }}
              transition={{ type: 'spring', stiffness: 360, damping: 32 }}
              className="relative z-10 w-full max-w-lg rounded-t-3xl border border-[#E4D5BC] bg-[#FBF6EC] p-6 shadow-2xl sm:rounded-3xl"
            >
              <div className="flex items-start justify-between gap-3">
                <div>
                  <span className="inline-block rounded-full bg-[#FCEBEB] px-2.5 py-0.5 text-[11px] font-bold uppercase tracking-wider text-[#9E2A2B]">
                    Kitchen Rescue · {dishName}
                  </span>
                  <h2 className="mt-1.5 font-display text-2xl font-bold text-[#2B2118]">
                    Kya gadbad ho gayi?
                  </h2>
                </div>
                <button
                  type="button"
                  onClick={() => setOpen(false)}
                  aria-label="Close Taste Rescue"
                  className="flex h-10 w-10 items-center justify-center rounded-full bg-white text-[#5C4A3A] shadow-sm hover:bg-[#EFE4D0]"
                >
                  <X className="h-5 w-5" />
                </button>
              </div>

              <div className="mt-4 grid grid-cols-3 gap-2">
                {PROBLEM_META.map(({ key, label, icon: Icon, tint }) => {
                  const active = selected === key;
                  return (
                    <button
                      key={key}
                      type="button"
                      onClick={() => setSelected(key)}
                      className={`flex min-h-[60px] flex-col items-center justify-center gap-1 rounded-2xl border-2 px-2 py-2.5 text-center text-xs font-bold transition ${
                        active
                          ? `${tint} shadow-sm scale-[1.02]`
                          : 'border-[#E4D5BC] bg-white text-[#665545] hover:border-[#C24D2C]/50'
                      }`}
                    >
                      <Icon className="h-4 w-4" />
                      <span>{label}</span>
                    </button>
                  );
                })}
              </div>

              <div className="mt-5 rounded-2xl border border-[#E4D5BC] bg-white p-4">
                <div className="text-xs font-bold uppercase tracking-wider text-[#C24D2C]">
                  Ghar wale aasaan upay ({dishName})
                </div>
                <ul className="mt-3 space-y-2.5">
                  {fixes[selected].map((fix, idx) => (
                    <li
                      key={idx}
                      className="flex items-start gap-2.5 text-sm leading-relaxed text-[#2B2118]"
                    >
                      <span className="mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-[#FFF2C2] font-display text-xs font-bold text-[#7A4B08]">
                        {idx + 1}
                      </span>
                      <span>{fix}</span>
                    </li>
                  ))}
                </ul>
              </div>

              <button
                type="button"
                onClick={() => setOpen(false)}
                className="mt-5 min-h-[48px] w-full rounded-2xl bg-[#2B2118] py-3 text-sm font-bold text-[#FFF9EF] transition hover:bg-[#433325]"
              >
                Samajh gaya, wapas chalo!
              </button>
            </motion.div>
          </div>
        )}
      </AnimatePresence>
    </>
  );
}
