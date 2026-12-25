import React from 'react';

export function BattingBowlingTables({ match }) {
  if (!match) return null;

  const activeBatters = [match.striker, match.non_striker].filter(Boolean);
  const currentBowler = match.current_bowler;
  const fullBatters = match.batting_card || [];
  const fullBowlers = match.bowling_card || [];

  return (
    <div className="grid grid-cols-1 xl:grid-cols-2 gap-5">
      {/* Batting Card */}
      <div className="ott-card rounded-2xl overflow-hidden">
        <div className="px-5 py-3.5 border-b border-[#263754] flex items-center justify-between">
          <h3 className="text-xs font-extrabold uppercase tracking-wider text-white">Batting · {match.batting_team}</h3>
          <span className="text-[11px] text-[#60A5FA] font-bold">
            {match.total_fours ?? 0} fours · {match.total_sixes ?? 0} sixes
          </span>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="text-[10px] uppercase tracking-wider text-[#A8B5CC] bg-[#050914]">
                <th className="text-left py-2.5 px-4 font-semibold">Batter</th>
                <th className="text-right py-2.5 px-2.5 font-semibold">R</th>
                <th className="text-right py-2.5 px-2.5 font-semibold">B</th>
                <th className="text-right py-2.5 px-2.5 font-semibold">4s</th>
                <th className="text-right py-2.5 px-2.5 font-semibold">6s</th>
                <th className="text-right py-2.5 px-4 font-semibold">SR</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#263754]">
              {(activeBatters.length ? fullBatters : []).map((b) => (
                <tr
                  key={b.name}
                  className={b.on_strike ? 'bg-[#1769FF]/15' : b.at_crease ? 'bg-[#080F20]/40' : ''}
                >
                  <td className="py-2.5 px-4">
                    <div className="flex items-center gap-2">
                      <span className={`font-semibold ${b.on_strike ? 'text-[#60A5FA]' : b.is_out ? 'text-gray-400' : 'text-white'}`}>
                        {b.name}
                        {b.on_strike ? '*' : ''}
                      </span>
                      {b.on_strike && (
                        <span className="text-[10px] px-1.5 py-0.5 rounded bg-[#1769FF]/25 text-[#60A5FA] font-bold">
                          STR
                        </span>
                      )}
                    </div>
                    <p className="text-[11px] text-[#A8B5CC]">
                      {b.is_out ? `${b.wicket_type || 'out'}${b.bowler ? ` b ${b.bowler}` : ''}` : b.at_crease ? 'not out' : ''}
                    </p>
                  </td>
                  <td className="text-right py-2.5 px-2.5 font-bold text-white">{b.runs}</td>
                  <td className="text-right py-2.5 px-2.5 text-[#A8B5CC]">{b.balls}</td>
                  <td className="text-right py-2.5 px-2.5 text-[#A8B5CC]">{b.fours}</td>
                  <td className="text-right py-2.5 px-2.5 text-[#A8B5CC]">{b.sixes}</td>
                  <td className="text-right py-2.5 px-4 text-gray-300 font-medium">
                    {Number(b.strike_rate || 0).toFixed(1)}
                  </td>
                </tr>
              ))}
              {fullBatters.length === 0 && (
                <tr>
                  <td colSpan={6} className="py-6 text-center text-xs text-[#A8B5CC]">
                    Waiting for opening batters...
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Bowling Card */}
      <div className="ott-card rounded-2xl overflow-hidden">
        <div className="px-5 py-3.5 border-b border-[#263754] flex items-center justify-between">
          <h3 className="text-xs font-extrabold uppercase tracking-wider text-white">Bowling · {match.bowling_team}</h3>
          {currentBowler && (
            <span className="text-[11px] text-[#FACC15] font-bold">
              Attack: {currentBowler.name}
            </span>
          )}
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="text-[10px] uppercase tracking-wider text-[#A8B5CC] bg-[#050914]">
                <th className="text-left py-2.5 px-4 font-semibold">Bowler</th>
                <th className="text-right py-2.5 px-2.5 font-semibold">O</th>
                <th className="text-right py-2.5 px-2.5 font-semibold">R</th>
                <th className="text-right py-2.5 px-2.5 font-semibold">W</th>
                <th className="text-right py-2.5 px-4 font-semibold">Econ</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#263754]">
              {fullBowlers.map((bw) => (
                <tr key={bw.name} className={bw.is_current ? 'bg-[#FACC15]/10' : ''}>
                  <td className="py-2.5 px-4">
                    <div className="flex items-center gap-2">
                      <span className={`font-semibold ${bw.is_current ? 'text-[#FACC15]' : 'text-white'}`}>
                        {bw.name}
                      </span>
                      {bw.is_current && (
                        <span className="text-[10px] px-1.5 py-0.5 rounded bg-[#FACC15]/20 text-[#FACC15] font-bold">
                          BOWL
                        </span>
                      )}
                    </div>
                  </td>
                  <td className="text-right py-2.5 px-2.5 text-gray-300">{bw.overs}</td>
                  <td className="text-right py-2.5 px-2.5 text-[#A8B5CC]">{bw.runs}</td>
                  <td className="text-right py-2.5 px-2.5 font-bold text-white">{bw.wickets}</td>
                  <td className="text-right py-2.5 px-4 text-gray-300 font-medium">
                    {Number(bw.economy || 0).toFixed(2)}
                  </td>
                </tr>
              ))}
              {fullBowlers.length === 0 && (
                <tr>
                  <td colSpan={5} className="py-6 text-center text-xs text-[#A8B5CC]">
                    Waiting for first over...
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
