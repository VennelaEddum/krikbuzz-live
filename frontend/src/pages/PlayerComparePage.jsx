import React, { useEffect, useState } from 'react';
import { GitCompare, Search, ShieldAlert } from 'lucide-react';
import { matchApi, playerApi } from '../api/client';
import { useMatch } from '../context/MatchContext';
import { LoadingState } from '../components/LoadingState';

function CompareRow({ label, v1, v2 }) {
  const n1 = Number(v1 ?? 0);
  const n2 = Number(v2 ?? 0);
  const max = Math.max(1, n1, n2);
  return (
    <div className="space-y-1.5">
      <div className="flex items-center justify-between text-xs">
        <span className="font-bold text-[#60A5FA]">{v1 ?? '—'}</span>
        <span className="text-[#A8B5CC] font-medium">{label}</span>
        <span className="font-bold text-sky-400">{v2 ?? '—'}</span>
      </div>
      <div className="grid grid-cols-2 gap-1.5 h-2">
        <div className="bg-[#050914] rounded-full overflow-hidden flex justify-end">
          <div className="bg-[#60A5FA] h-full rounded-full transition-all duration-300" style={{ width: `${(n1 / max) * 100}%` }} />
        </div>
        <div className="bg-[#050914] rounded-full overflow-hidden">
          <div className="bg-sky-400 h-full rounded-full transition-all duration-300" style={{ width: `${(n2 / max) * 100}%` }} />
        </div>
      </div>
    </div>
  );
}

export function PlayerComparePage() {
  const { matchId, analyticsTick } = useMatch();
  const [players, setPlayers] = useState([]);
  const [search, setSearch] = useState('');
  const [p1, setP1] = useState('');
  const [p2, setP2] = useState('');
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    matchApi
      .players(matchId)
      .then((res) => {
        const list = res.players || [];
        setPlayers(list);
        if (list.length >= 2) {
          setP1((cur) => cur || list[0].id);
          setP2((cur) => cur || list[11]?.id || list[1].id);
        }
      })
      .finally(() => setLoading(false));
  }, [matchId]);

  useEffect(() => {
    if (!p1 || !p2) return;
    playerApi
      .compare(p1, p2, matchId)
      .then(setResult)
      .catch(() => setResult(null));
  }, [p1, p2, matchId, analyticsTick]);

  const filtered = players.filter(
    (p) =>
      p.name.toLowerCase().includes(search.toLowerCase()) ||
      p.team.toLowerCase().includes(search.toLowerCase())
  );

  if (loading) return <LoadingState label="Loading player roster..." />;

  const a = result?.player1;
  const b = result?.player2;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-2xl font-extrabold tracking-tight flex items-center gap-2">
            <GitCompare className="w-6 h-6 text-[#60A5FA]" /> Player vs Player Comparison
          </h2>
          <p className="text-sm text-[#A8B5CC] mt-1">
            Compare live batting, bowling, and head-to-head matchups from recorded match deliveries.
          </p>
        </div>
        <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-[#FACC15]/15 border border-[#FACC15]/40 text-[#FACC15] text-xs font-bold">
          <ShieldAlert className="w-3.5 h-3.5" /> Demo Match Data
        </span>
      </div>

      {/* Search & Selector */}
      <div className="bg-[#101D35] border border-[#263754] rounded-2xl p-5 space-y-4">
        <div className="relative">
          <Search className="w-4 h-4 text-[#A8B5CC] absolute left-3.5 top-3" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search player or team..."
            className="w-full pl-10 pr-4 py-2.5 rounded-xl bg-[#050914] border border-[#263754] text-sm focus:border-[#60A5FA] focus:outline-none"
          />
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-semibold text-[#60A5FA] mb-1.5">Player 1</label>
            <select
              value={p1}
              onChange={(e) => setP1(e.target.value)}
              className="w-full px-3.5 py-2.5 rounded-xl bg-[#050914] border border-[#263754] text-sm focus:border-[#60A5FA] focus:outline-none"
            >
              {filtered.map((pl) => (
                <option key={pl.id} value={pl.id}>
                  {pl.name} ({pl.team})
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold text-sky-400 mb-1.5">Player 2</label>
            <select
              value={p2}
              onChange={(e) => setP2(e.target.value)}
              className="w-full px-3.5 py-2.5 rounded-xl bg-[#050914] border border-[#263754] text-sm focus:border-sky-400 focus:outline-none"
            >
              {filtered.map((pl) => (
                <option key={pl.id} value={pl.id}>
                  {pl.name} ({pl.team})
                </option>
              ))}
            </select>
          </div>
        </div>
      </div>

      {a && b && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          <div className="lg:col-span-7 bg-[#101D35] border border-[#263754] rounded-2xl p-5 space-y-4">
            <div className="flex items-center justify-between border-b border-[#263754] pb-3">
              <div>
                <p className="font-extrabold text-[#60A5FA]">{a.name}</p>
                <p className="text-[11px] text-[#A8B5CC]">{a.team} • {a.role}</p>
              </div>
              <span className="text-xs font-bold text-[#A8B5CC]">VS</span>
              <div className="text-right">
                <p className="font-extrabold text-sky-400">{b.name}</p>
                <p className="text-[11px] text-[#A8B5CC]">{b.team} • {b.role}</p>
              </div>
            </div>

            {!a.has_data && !b.has_data ? (
              <div className="py-10 text-center text-xs text-[#A8B5CC]">
                Neither player has recorded deliveries in this match cycle yet.
              </div>
            ) : (
              <div className="space-y-4">
                <p className="text-[11px] uppercase tracking-wider text-[#A8B5CC] font-bold">Batting</p>
                <CompareRow label="Runs" v1={a.batting.runs} v2={b.batting.runs} />
                <CompareRow label="Balls Faced" v1={a.batting.balls} v2={b.batting.balls} />
                <CompareRow label="Strike Rate" v1={a.batting.strike_rate ?? '—'} v2={b.batting.strike_rate ?? '—'} />
                <CompareRow label="Average" v1={a.batting.average ?? '—'} v2={b.batting.average ?? '—'} />
                <CompareRow label="Sixes" v1={a.batting.sixes} v2={b.batting.sixes} />
                <CompareRow label="Fours" v1={a.batting.fours} v2={b.batting.fours} />

                <p className="text-[11px] uppercase tracking-wider text-[#A8B5CC] font-bold pt-2">Bowling</p>
                <CompareRow label="Wickets" v1={a.bowling.wickets} v2={b.bowling.wickets} />
                <CompareRow label="Economy" v1={a.bowling.economy ?? '—'} v2={b.bowling.economy ?? '—'} />
                <CompareRow label="Maidens" v1={a.bowling.maidens} v2={b.bowling.maidens} />
              </div>
            )}
          </div>

          <div className="lg:col-span-5 bg-[#101D35] border border-[#263754] rounded-2xl p-5 space-y-4">
            <h3 className="text-sm font-bold text-[#F8FAFC]">Head-to-Head Encounters</h3>
            {result?.head_to_head?.available ? (
              <div className="space-y-3">
                {result.head_to_head.encounters.map((enc, idx) => (
                  <div key={idx} className="bg-[#050914] border border-[#263754] rounded-xl p-4 space-y-1.5 text-xs">
                    <p className="font-bold text-[#F8FAFC]">
                      {enc.batter} vs {enc.bowler}
                    </p>
                    <p className="text-[#A8B5CC]">
                      <strong className="text-[#60A5FA]">{enc.runs} runs</strong> off {enc.balls} balls
                      {enc.strike_rate != null ? ` (SR ${enc.strike_rate})` : ''}
                    </p>
                    <p className="text-[#A8B5CC]">
                      {enc.fours} fours • {enc.sixes} sixes • <span className="text-[#EF4444]">{enc.dismissals} dismissals</span>
                    </p>
                  </div>
                ))}
              </div>
            ) : (
              <div className="py-10 text-center text-xs text-[#A8B5CC] border border-dashed border-[#263754] rounded-xl">
                No direct batter-vs-bowler deliveries recorded between these two players yet.
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
