import React from 'react';

export function WinProbLineChart({ timeline = [], teamAShort = 'TMA', teamBShort = 'TMB', height = 190 }) {
  if (!timeline || timeline.length < 2) {
    return (
      <div className="h-[140px] flex items-center justify-center text-xs text-[#A8B5CC] border border-dashed border-[#263754] rounded-xl bg-[#050914]/40">
        Waiting for more deliveries to plot probability trend...
      </div>
    );
  }

  const w = 600;
  const h = height;
  const pad = { top: 14, right: 14, bottom: 26, left: 36 };
  const innerW = w - pad.left - pad.right;
  const innerH = h - pad.top - pad.bottom;

  const xAt = (i) => pad.left + (i / Math.max(1, timeline.length - 1)) * innerW;
  const yAt = (val) => pad.top + (1 - Math.max(0, Math.min(100, val)) / 100) * innerH;

  const ptsA = timeline.map((p, i) => `${xAt(i).toFixed(1)},${yAt(p.team_a_prob).toFixed(1)}`).join(' ');
  const ptsB = timeline.map((p, i) => `${xAt(i).toFixed(1)},${yAt(p.team_b_prob).toFixed(1)}`).join(' ');
  const areaA = `${xAt(0).toFixed(1)},${(pad.top + innerH).toFixed(1)} ${ptsA} ${xAt(timeline.length - 1).toFixed(1)},${(pad.top + innerH).toFixed(1)}`;

  return (
    <div className="w-full overflow-x-auto">
      <svg viewBox={`0 0 ${w} ${h}`} className="w-full h-auto min-w-[280px]">
        <defs>
          <linearGradient id="wpBlueFill" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#1769FF" stopOpacity="0.32" />
            <stop offset="100%" stopColor="#1769FF" stopOpacity="0.02" />
          </linearGradient>
        </defs>

        {[0, 25, 50, 75, 100].map((tick) => {
          const y = yAt(tick);
          return (
            <g key={tick}>
              <line
                x1={pad.left}
                x2={w - pad.right}
                y1={y}
                y2={y}
                stroke={tick === 50 ? '#334E77' : '#1B2D49'}
                strokeDasharray={tick === 50 ? '4 4' : undefined}
                strokeWidth="1"
              />
              <text x={pad.left - 6} y={y + 4} textAnchor="end" fontSize="10" fill="#A8B5CC">
                {tick}%
              </text>
            </g>
          );
        })}

        <polygon fill="url(#wpBlueFill)" points={areaA} />
        <polyline fill="none" stroke="#1769FF" strokeWidth="2.5" strokeLinejoin="round" points={ptsA} />
        <polyline fill="none" stroke="#60A5FA" strokeWidth="2.5" strokeLinejoin="round" points={ptsB} />

        <text x={pad.left} y={h - 6} fontSize="10" fill="#A8B5CC">
          {timeline[0].overs} ov
        </text>
        <text x={w - pad.right} y={h - 6} textAnchor="end" fontSize="10" fill="#A8B5CC">
          {timeline[timeline.length - 1].overs} ov
        </text>
      </svg>
      <div className="flex items-center gap-5 text-[11px] text-[#A8B5CC] mt-1 px-1">
        <span className="inline-flex items-center gap-1.5">
          <span className="w-3 h-0.5 bg-[#1769FF] inline-block rounded" /> {teamAShort}
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="w-3 h-0.5 bg-[#60A5FA] inline-block rounded" /> {teamBShort}
        </span>
      </div>
    </div>
  );
}

export function RunsPerOverChart({ data = [], height = 210 }) {
  if (!data || data.length === 0) {
    return (
      <div className="h-[180px] flex items-center justify-center text-xs text-[#A8B5CC] border border-dashed border-[#263754] rounded-xl bg-[#050914]/40">
        No over data recorded yet.
      </div>
    );
  }

  const w = 640;
  const h = height;
  const pad = { top: 20, right: 16, bottom: 32, left: 36 };
  const innerW = w - pad.left - pad.right;
  const innerH = h - pad.top - pad.bottom;
  const maxRuns = Math.max(12, ...data.map((d) => Number(d.runs || 0)));
  const slotW = innerW / data.length;
  const barW = Math.max(10, Math.min(34, slotW * 0.65));

  return (
    <svg viewBox={`0 0 ${w} ${h}`} className="w-full h-auto min-w-[280px]">
      <defs>
        <linearGradient id="barInn1" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#60A5FA" />
          <stop offset="100%" stopColor="#1769FF" />
        </linearGradient>
        <linearGradient id="barInn2" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#7DD3FC" />
          <stop offset="100%" stopColor="#38BDF8" />
        </linearGradient>
      </defs>
      {[0, Math.round(maxRuns / 2), maxRuns].map((t) => {
        const y = pad.top + (1 - t / maxRuns) * innerH;
        return (
          <g key={t}>
            <line x1={pad.left} x2={w - pad.right} y1={y} y2={y} stroke="#1B2D49" strokeWidth="1" />
            <text x={pad.left - 6} y={y + 4} textAnchor="end" fontSize="10" fill="#A8B5CC">
              {t}
            </text>
          </g>
        );
      })}
      {data.map((d, i) => {
        const barH = (Number(d.runs || 0) / maxRuns) * innerH;
        const x = pad.left + i * slotW + (slotW - barW) / 2;
        const y = pad.top + innerH - barH;
        const fill = d.innings === 1 ? 'url(#barInn1)' : 'url(#barInn2)';
        return (
          <g key={`${d.innings}-${d.over}`}>
            <rect x={x} y={y} width={barW} height={Math.max(2, barH)} rx="5" fill={fill} opacity={d.completed ? 0.95 : 0.6}>
              <title>{`${d.label}: ${d.runs} runs, ${d.wickets} wkts`}</title>
            </rect>
            {d.wickets > 0 && (
              <circle cx={x + barW / 2} cy={Math.max(8, y - 7)} r="4" fill="#F43F5E" />
            )}
            <text x={x + barW / 2} y={h - 12} textAnchor="middle" fontSize="9.5" fill="#A8B5CC">
              O{d.over}
            </text>
          </g>
        );
      })}
    </svg>
  );
}

export function ScoreProgressionChart({ data = [], height = 210 }) {
  if (!data || data.length < 2) {
    return (
      <div className="h-[180px] flex items-center justify-center text-xs text-[#A8B5CC] border border-dashed border-[#263754] rounded-xl bg-[#050914]/40">
        Score progression will appear as overs complete.
      </div>
    );
  }

  const inn1 = data.filter((d) => d.innings === 1);
  const inn2 = data.filter((d) => d.innings === 2);
  const maxOvers = Math.max(1, ...data.map((d) => Number(d.over_num || 0)));
  const maxRuns = Math.max(20, ...data.map((d) => Number(d.runs || 0)));

  const w = 640;
  const h = height;
  const pad = { top: 18, right: 16, bottom: 28, left: 40 };
  const innerW = w - pad.left - pad.right;
  const innerH = h - pad.top - pad.bottom;

  const toPts = (arr) =>
    arr
      .map((d) => {
        const x = pad.left + (Number(d.over_num || 0) / maxOvers) * innerW;
        const y = pad.top + (1 - Number(d.runs || 0) / maxRuns) * innerH;
        return `${x.toFixed(1)},${y.toFixed(1)}`;
      })
      .join(' ');

  return (
    <svg viewBox={`0 0 ${w} ${h}`} className="w-full h-auto min-w-[280px]">
      {[0, Math.round(maxRuns / 2), maxRuns].map((r) => {
        const y = pad.top + (1 - r / maxRuns) * innerH;
        return (
          <g key={r}>
            <line x1={pad.left} x2={w - pad.right} y1={y} y2={y} stroke="#1B2D49" strokeWidth="1" />
            <text x={pad.left - 6} y={y + 4} textAnchor="end" fontSize="10" fill="#A8B5CC">
              {r}
            </text>
          </g>
        );
      })}
      {inn1.length >= 2 && <polyline fill="none" stroke="#1769FF" strokeWidth="2.5" points={toPts(inn1)} />}
      {inn2.length >= 2 && <polyline fill="none" stroke="#60A5FA" strokeWidth="2.5" points={toPts(inn2)} />}
      <text x={pad.left} y={h - 6} fontSize="10" fill="#A8B5CC">0 ov</text>
      <text x={w - pad.right} y={h - 6} textAnchor="end" fontSize="10" fill="#A8B5CC">{maxOvers.toFixed(1)} ov</text>
    </svg>
  );
}

export function HorizontalBarList({ items = [], valueKey = 'value', labelKey = 'label', subKey = null, color = '#1769FF' }) {
  if (!items.length) {
    return <p className="text-xs text-[#A8B5CC] py-4 text-center">No statistics recorded yet.</p>;
  }
  const maxVal = Math.max(1, ...items.map((x) => Number(x[valueKey] || 0)));
  return (
    <div className="space-y-3">
      {items.map((item, idx) => {
        const val = Number(item[valueKey] || 0);
        const pct = Math.min(100, (val / maxVal) * 100);
        return (
          <div key={idx} className="space-y-1">
            <div className="flex items-center justify-between text-xs gap-2">
              <span className="font-semibold text-[#F8FAFC] truncate">{item[labelKey]}</span>
              <span className="text-[#A8B5CC] shrink-0">
                <strong className="text-[#F8FAFC]">{val}</strong>
                {subKey && item[subKey] ? ` · ${item[subKey]}` : ''}
              </span>
            </div>
            <div className="h-2 rounded-full bg-[#050914] overflow-hidden border border-[#263754]/60">
              <div className="h-full rounded-full transition-all duration-300" style={{ width: `${pct}%`, backgroundColor: color }} />
            </div>
          </div>
        );
      })}
    </div>
  );
}
