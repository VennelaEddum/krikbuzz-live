import React from 'react';
import { Clock, Sparkles } from 'lucide-react';
import { BallChip, deliveryBadgeText } from './LoadingState';

export function BallByBallFeed({ balls = [], maxItems = 40 }) {
  const ordered = [...balls].sort((a, b) => Number(b.seq) - Number(a.seq)).slice(0, maxItems);

  return (
    <div className="bg-[#182438] border border-[#24344F] rounded-2xl overflow-hidden">
      <div className="px-5 py-3.5 border-b border-[#24344F] flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Sparkles className="w-4 h-4 text-[#00D084]" />
          <h3 className="text-sm font-bold">Ball-by-Ball Commentary</h3>
        </div>
        <span className="text-[11px] text-[#9CA3AF]">{balls.length} deliveries loaded</span>
      </div>

      <div className="divide-y divide-[#1F2F49] max-h-[540px] overflow-y-auto">
        {ordered.length === 0 && (
          <div className="py-12 text-center text-sm text-[#9CA3AF]">
            Connected to live stream. Waiting for the next delivery...
          </div>
        )}
        {ordered.map((b, idx) => {
          const ts = b.timestamp
            ? new Date(b.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' })
            : '';
          const badge = deliveryBadgeText(b);
          const isHighlight = b.wicket || b.runs >= 4;
          return (
            <div
              key={b.seq}
              className={`px-5 py-3.5 flex items-start gap-3.5 transition ${
                idx === 0 ? 'animate-ball-in bg-[#00D084]/[0.05]' : ''
              } ${b.wicket ? 'border-l-2 border-l-[#EF4444]' : b.runs === 6 ? 'border-l-2 border-l-[#00D084]' : ''}`}
            >
              <div className="flex flex-col items-center gap-1 shrink-0 w-12">
                <span className="text-xs font-extrabold text-white">
                  {b.over}.{b.ball}
                </span>
                <BallChip ball={b} size="sm" />
              </div>

              <div className="flex-1 min-w-0">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2 flex-wrap">
                    <span
                      className={`text-xs font-bold uppercase tracking-wide ${
                        b.wicket
                          ? 'text-[#EF4444]'
                          : b.runs === 6
                          ? 'text-[#00D084]'
                          : b.runs === 4
                          ? 'text-[#00D084]'
                          : b.delivery_type === 'wide' || b.delivery_type === 'no_ball'
                          ? 'text-[#FACC15]'
                          : 'text-gray-300'
                      }`}
                    >
                      {badge}
                    </span>
                    <span className="text-[11px] text-[#9CA3AF]">
                      #{b.seq} • Inn {b.innings}
                    </span>
                    {isHighlight && (
                      <span className="text-[10px] px-1.5 py-0.5 rounded bg-[#0B1220] text-[#9CA3AF] border border-[#24344F]">
                        {b.total_runs} run{b.total_runs === 1 ? '' : 's'}
                      </span>
                    )}
                  </div>
                  {ts && (
                    <span className="inline-flex items-center gap-1 text-[11px] text-[#9CA3AF]">
                      <Clock className="w-3 h-3" /> {ts}
                    </span>
                  )}
                </div>
                <p className="text-sm text-gray-200 mt-1 leading-relaxed">
                  {b.commentary || `${b.bowler} to ${b.striker}, ${badge}.`}
                </p>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
