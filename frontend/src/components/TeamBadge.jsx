import React from 'react';

const TEAM_PALETTES = {
  MUM: 'from-[#3B82F6] to-[#0B1F4D] text-[#F8FAFC] border-[#60A5FA]/50',
  BLR: 'from-[#BE123C] to-[#4C0519] text-[#F8FAFC] border-[#FB7185]/45',
  CSK: 'from-[#CA8A04] to-[#713F12] text-[#F8FAFC] border-[#FACC15]/50',
  KKR: 'from-[#6D28D9] to-[#2E1065] text-[#FDE047] border-[#A78BFA]/45',
  DEL: 'from-[#1E40AF] to-[#991B1B] text-[#F8FAFC] border-[#60A5FA]/45',
  HYD: 'from-[#C2410C] to-[#7C2D12] text-[#F8FAFC] border-[#FB923C]/45',
};

export function TeamBadge({ short = 'TM', active = false, size = 'md' }) {
  const palette =
    TEAM_PALETTES[(short || '').toUpperCase()] ||
    'from-[#1769FF] to-[#17294A] text-[#F8FAFC] border-[#60A5FA]/45';
  const sizeCls =
    size === 'lg'
      ? 'w-14 h-14 text-lg rounded-2xl'
      : size === 'sm'
      ? 'w-9 h-9 text-xs rounded-xl'
      : 'w-12 h-12 text-sm rounded-xl';

  return (
    <div
      className={`${sizeCls} bg-gradient-to-br ${palette} border flex items-center justify-center font-display font-extrabold tracking-wider shrink-0 shadow-lg shadow-black/40 ${
        active ? 'ring-2 ring-[#60A5FA]/60 ring-offset-2 ring-offset-[#080F20]' : ''
      }`}
    >
      {(short || 'TM').slice(0, 3).toUpperCase()}
    </div>
  );
}
