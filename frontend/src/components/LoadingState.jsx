import React from 'react';
import { Loader2 } from 'lucide-react';

export function LoadingState({ label = 'Loading match data...' }) {
  return (
    <div className="flex flex-col items-center justify-center py-16 text-[#A8B5CC] gap-3">
      <Loader2 className="w-7 h-7 animate-spin text-[#60A5FA]" />
      <p className="text-sm">{label}</p>
    </div>
  );
}

export function BallChip({ ball, size = 'md' }) {
  const isWicket = Boolean(ball.wicket);
  const dt = ball.delivery_type || 'legal';
  const runs = Number(ball.runs || 0);
  const total = Number(ball.total_runs || 0);

  let label = String(runs);
  let cls = 'bg-[#101D35] text-gray-200 border-[#263754]';

  if (isWicket) {
    label = 'W';
    cls = 'bg-[#F43F5E] text-white border-[#FB7185] font-extrabold';
  } else if (dt === 'wide') {
    label = total > 1 ? `${total}wd` : 'Wd';
    cls = 'bg-[#FACC15]/15 text-[#FACC15] border-[#FACC15]/40 font-semibold';
  } else if (dt === 'no_ball') {
    label = runs > 0 ? `${runs}nb` : 'Nb';
    cls = 'bg-[#FACC15]/15 text-[#FACC15] border-[#FACC15]/40 font-semibold';
  } else if (dt === 'bye') {
    label = `${ball.extras}b`;
    cls = 'bg-[#17294A] text-[#60A5FA] border-[#60A5FA]/40 font-semibold';
  } else if (dt === 'leg_bye') {
    label = `${ball.extras}lb`;
    cls = 'bg-[#17294A] text-[#60A5FA] border-[#60A5FA]/40 font-semibold';
  } else if (runs === 6) {
    label = '6';
    cls = 'bg-[#1769FF] text-white border-[#60A5FA] font-extrabold';
  } else if (runs === 4) {
    label = '4';
    cls = 'bg-[#38BDF8]/20 text-[#38BDF8] border-[#38BDF8]/55 font-extrabold';
  } else if (runs === 0) {
    label = '•';
    cls = 'bg-[#080E1B] text-[#64748B] border-[#1E2F4A]';
  }

  const sizeCls = size === 'sm' ? 'min-w-[26px] h-[26px] text-[11px] px-1' : 'min-w-[32px] h-[32px] text-xs px-1.5';

  return (
    <span
      title={`${ball.over}.${ball.ball} — ${ball.commentary || label}`}
      className={`inline-flex items-center justify-center rounded-full border ${sizeCls} ${cls}`}
    >
      {label}
    </span>
  );
}

export function deliveryBadgeText(ball) {
  if (ball.wicket) return 'WICKET!';
  if (ball.delivery_type === 'wide') return `WIDE (+${ball.extras})`;
  if (ball.delivery_type === 'no_ball') return `NO BALL (+${ball.total_runs})`;
  if (ball.delivery_type === 'bye') return `${ball.extras} BYE${ball.extras > 1 ? 'S' : ''}`;
  if (ball.delivery_type === 'leg_bye') return `${ball.extras} LEG BYE${ball.extras > 1 ? 'S' : ''}`;
  if (ball.runs === 6) return 'SIX!';
  if (ball.runs === 4) return 'FOUR!';
  if (ball.runs === 0) return 'Dot ball';
  return `${ball.runs} run${ball.runs === 1 ? '' : 's'}`;
}
