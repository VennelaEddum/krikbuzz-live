import React from 'react';

/** Crisp architectural night-stadium floodlight backdrop (zero external links, zero 404s). */
export function StadiumBackdrop() {
  return (
    <div className="pointer-events-none absolute inset-0 overflow-hidden" aria-hidden="true">
      {/* Overhead floodlight beams */}
      <div
        className="absolute -top-24 left-[8%] w-[42vw] h-[420px] rounded-full opacity-45 blur-3xl"
        style={{ background: 'radial-gradient(circle, rgba(23,105,255,0.42) 0%, transparent 70%)' }}
      />
      <div
        className="absolute -top-20 right-[12%] w-[38vw] h-[400px] rounded-full opacity-35 blur-3xl"
        style={{ background: 'radial-gradient(circle, rgba(96,165,250,0.45) 0%, transparent 68%)' }}
      />
      <div
        className="absolute bottom-[-180px] right-[18%] w-[55vw] h-[360px] rounded-full opacity-30 blur-3xl"
        style={{ background: 'radial-gradient(circle, rgba(59,130,246,0.35) 0%, transparent 72%)' }}
      />

      {/* Subtle stadium bowl & cricket pitch perspective lines */}
      <svg
        viewBox="0 0 1440 520"
        preserveAspectRatio="xMidYMax slice"
        className="absolute inset-0 w-full h-full opacity-45"
      >
        <defs>
          <linearGradient id="tierLine" x1="0" y1="0" x2="1" y2="0">
            <stop offset="0%" stopColor="#60A5FA" stopOpacity="0" />
            <stop offset="50%" stopColor="#60A5FA" stopOpacity="0.32" />
            <stop offset="100%" stopColor="#60A5FA" stopOpacity="0" />
          </linearGradient>
        </defs>
        {/* Stadium bowl tiers */}
        <ellipse cx="980" cy="540" rx="760" ry="260" fill="none" stroke="url(#tierLine)" strokeWidth="1.2" />
        <ellipse cx="980" cy="540" rx="640" ry="210" fill="none" stroke="url(#tierLine)" strokeWidth="1" />
        <ellipse cx="980" cy="540" rx="510" ry="155" fill="none" stroke="url(#tierLine)" strokeWidth="1" />
        <ellipse cx="980" cy="540" rx="330" ry="92" fill="none" stroke="url(#tierLine)" strokeWidth="1.4" />
        {/* Light tower flares */}
        <circle cx="1160" cy="88" r="2.8" fill="#FFFFFF" opacity="0.9" />
        <circle cx="1174" cy="84" r="2.2" fill="#93C5FD" opacity="0.85" />
        <circle cx="1186" cy="90" r="2.5" fill="#FFFFFF" opacity="0.85" />
        <circle cx="720" cy="64" r="2" fill="#93C5FD" opacity="0.65" />
        <circle cx="732" cy="60" r="2.4" fill="#FFFFFF" opacity="0.7" />
        {/* Subtle crowd bokeh dots */}
        {Array.from({ length: 28 }).map((_, i) => (
          <circle
            key={i}
            cx={640 + ((i * 53) % 780)}
            cy={160 + ((i * 37) % 190)}
            r={1.1 + (i % 3) * 0.4}
            fill={i % 2 === 0 ? '#60A5FA' : '#FFFFFF'}
            opacity={0.14 + (i % 4) * 0.05}
          />
        ))}
      </svg>
    </div>
  );
}
