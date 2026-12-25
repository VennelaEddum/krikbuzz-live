import React, { useEffect, useState } from 'react';
import { Check, Crown, Loader2, Lock, Shield, ShieldAlert, Trophy } from 'lucide-react';
import { fantasyApi, getApiError, matchApi } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { useMatch } from '../context/MatchContext';

export function FantasyPage() {
  const { isAuthenticated, openAuthModal } = useAuth();
  const { matchId, fantasyTick } = useMatch();

  const [players, setPlayers] = useState([]);
  const [rules, setRules] = useState(null);
  const [myTeam, setMyTeam] = useState(null);
  const [leaderboard, setLeaderboard] = useState([]);
  const [teamName, setTeamName] = useState('My Super XI');
  const [selected, setSelected] = useState([]);
  const [captain, setCaptain] = useState('');
  const [viceCaptain, setViceCaptain] = useState('');
  const [saving, setSaving] = useState(false);
  const [feedback, setFeedback] = useState(null);

  const loadAll = async () => {
    const [pData, rData, lbData] = await Promise.all([
      matchApi.players(matchId),
      fantasyApi.rules(matchId),
      fantasyApi.leaderboard(matchId),
    ]);
    setPlayers(pData.players || []);
    setRules(rData);
    setLeaderboard(lbData.leaderboard || []);

    if (isAuthenticated) {
      const mt = await fantasyApi.myTeam(matchId).catch(() => ({ team: null }));
      if (mt.team) {
        setMyTeam(mt.team);
        setTeamName(mt.team.team_name);
        setSelected(mt.team.players.map((x) => x.name));
        setCaptain(mt.team.captain_name);
        setViceCaptain(mt.team.vice_captain_name);
      }
    }
  };

  useEffect(() => {
    loadAll();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [matchId, isAuthenticated, fantasyTick]);

  const togglePlayer = (name) => {
    if (rules?.locked) return;
    setSelected((prev) => {
      if (prev.includes(name)) {
        if (captain === name) setCaptain('');
        if (viceCaptain === name) setViceCaptain('');
        return prev.filter((x) => x !== name);
      }
      if (prev.length >= 11) return prev;
      return [...prev, name];
    });
  };

  const handleSave = async (e) => {
    e.preventDefault();
    if (!isAuthenticated) {
      openAuthModal('login');
      return;
    }
    setSaving(true);
    setFeedback(null);
    try {
      const res = await fantasyApi.saveTeam(matchId, {
        team_name: teamName,
        players: selected,
        captain_name: captain,
        vice_captain_name: viceCaptain,
      });
      setMyTeam(res.team);
      setFeedback({ type: 'success', text: 'Fantasy XI saved! Live points update automatically after every delivery.' });
      const lbData = await fantasyApi.leaderboard(matchId);
      setLeaderboard(lbData.leaderboard || []);
    } catch (err) {
      setFeedback({ type: 'error', text: getApiError(err, 'Could not save fantasy team.') });
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-2xl font-extrabold tracking-tight flex items-center gap-2">
            <Shield className="w-6 h-6 text-[#60A5FA]" /> Fantasy Cricket
          </h2>
          <p className="text-sm text-[#A8B5CC] mt-1">
            Pick 11 players, assign Captain (2x) &amp; Vice-Captain (1.5x), and earn live points from match events.
          </p>
        </div>
        <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-[#FACC15]/15 border border-[#FACC15]/40 text-[#FACC15] text-xs font-bold">
          <ShieldAlert className="w-3.5 h-3.5" /> {rules?.scoring_label || 'Demo Match Fantasy Scoring'}
        </span>
      </div>

      {rules?.locked && (
        <div className="px-4 py-3 rounded-xl bg-[#EF4444]/15 border border-[#EF4444]/40 text-xs text-[#FCA5A5] flex items-center gap-2">
          <Lock className="w-4 h-4" /> Team selection is locked (locks after over {rules.rules?.lock_after_overs} of innings 1).
        </div>
      )}

      <div className="grid grid-cols-1 xl:grid-cols-12 gap-6">
        <div className="xl:col-span-7 space-y-5">
          <form onSubmit={handleSave} className="bg-[#101D35] border border-[#263754] rounded-2xl p-5 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <input
                type="text"
                value={teamName}
                onChange={(e) => setTeamName(e.target.value)}
                disabled={rules?.locked}
                placeholder="Fantasy Team Name"
                className="flex-1 min-w-[200px] px-3.5 py-2 rounded-xl bg-[#050914] border border-[#263754] text-sm font-bold focus:border-[#60A5FA] focus:outline-none"
              />
              <span className="text-xs font-bold px-3 py-1.5 rounded-full bg-[#050914] border border-[#263754] text-[#60A5FA]">
                {selected.length} / 11 Selected
              </span>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5 max-h-[380px] overflow-y-auto pr-1">
              {players.map((pl) => {
                const picked = selected.includes(pl.name);
                const isC = captain === pl.name;
                const isVC = viceCaptain === pl.name;
                return (
                  <div
                    key={pl.id}
                    className={`p-3 rounded-xl border transition flex items-center justify-between gap-2 ${
                      picked
                        ? 'bg-[#1769FF]/15 border-[#60A5FA]/50'
                        : 'bg-[#050914]/70 border-[#263754]'
                    }`}
                  >
                    <button
                      type="button"
                      onClick={() => togglePlayer(pl.name)}
                      disabled={rules?.locked}
                      className="flex items-center gap-2 text-left min-w-0 flex-1"
                    >
                      <span
                        className={`w-5 h-5 rounded-md border flex items-center justify-center shrink-0 ${
                          picked ? 'bg-[#1769FF] border-[#1769FF] text-white' : 'border-[#334155]'
                        }`}
                      >
                        {picked && <Check className="w-3.5 h-3.5" />}
                      </span>
                      <div className="min-w-0">
                        <p className="text-xs font-bold truncate">{pl.name}</p>
                        <p className="text-[10px] text-[#A8B5CC] truncate capitalize">{pl.team} • {pl.role.replace('_', ' ')}</p>
                      </div>
                    </button>
                    {picked && (
                      <div className="flex items-center gap-1 shrink-0">
                        <button
                          type="button"
                          disabled={rules?.locked}
                          onClick={() => {
                            setCaptain(pl.name);
                            if (viceCaptain === pl.name) setViceCaptain('');
                          }}
                          className={`px-2 py-0.5 rounded text-[10px] font-extrabold border ${
                            isC ? 'bg-[#FACC15] text-[#050914] border-[#FACC15]' : 'border-[#334155] text-[#A8B5CC]'
                          }`}
                        >
                          C
                        </button>
                        <button
                          type="button"
                          disabled={rules?.locked}
                          onClick={() => {
                            setViceCaptain(pl.name);
                            if (captain === pl.name) setCaptain('');
                          }}
                          className={`px-2 py-0.5 rounded text-[10px] font-extrabold border ${
                            isVC ? 'bg-sky-400 text-[#050914] border-sky-400' : 'border-[#334155] text-[#A8B5CC]'
                          }`}
                        >
                          VC
                        </button>
                      </div>
                    )}
                  </div>
                );
              })}
            </div>

            {feedback && (
              <div
                className={`px-3.5 py-2 rounded-xl text-xs border ${
                  feedback.type === 'success'
                    ? 'bg-[#1769FF]/20 border-[#60A5FA]/40 text-[#60A5FA]'
                    : 'bg-[#EF4444]/15 border-[#EF4444]/40 text-[#FCA5A5]'
                }`}
              >
                {feedback.text}
              </div>
            )}

            <button
              type="submit"
              disabled={saving || rules?.locked}
              className="w-full py-2.5 rounded-xl bg-[#1769FF] hover:bg-[#3B82F6] text-white font-bold text-sm flex items-center justify-center gap-2 transition disabled:opacity-60"
            >
              {saving && <Loader2 className="w-4 h-4 animate-spin" />}
              {isAuthenticated ? (myTeam ? 'Update Fantasy XI' : 'Save Fantasy XI') : 'Sign In to Create Fantasy XI'}
            </button>
          </form>

          {myTeam && (
            <div className="bg-[#101D35] border border-[#263754] rounded-2xl p-5 space-y-3">
              <div className="flex items-center justify-between">
                <h3 className="text-sm font-bold flex items-center gap-2">
                  <Crown className="w-4 h-4 text-[#FACC15]" /> {myTeam.team_name}
                </h3>
                <span className="text-lg font-extrabold text-[#60A5FA]">{myTeam.total_points} pts</span>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                {myTeam.players.map((p) => (
                  <div key={p.name} className="flex items-center justify-between px-3 py-2 rounded-lg bg-[#050914] text-xs">
                    <span>
                      {p.name} {p.is_captain ? '(C 2x)' : p.is_vice_captain ? '(VC 1.5x)' : ''}
                    </span>
                    <span className="font-bold text-[#60A5FA]">{p.effective_points}</span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>

        <div className="xl:col-span-5 space-y-5">
          <div className="bg-[#101D35] border border-[#263754] rounded-2xl overflow-hidden">
            <div className="px-5 py-3.5 border-b border-[#263754] flex items-center gap-2">
              <Trophy className="w-4 h-4 text-[#FACC15]" />
              <h3 className="text-sm font-bold">Fantasy Leaderboard</h3>
            </div>
            {leaderboard.length === 0 ? (
              <div className="p-8 text-center text-xs text-[#A8B5CC]">
                No fantasy teams entered yet. Create your XI to lead!
              </div>
            ) : (
              <table className="w-full text-sm">
                <thead>
                  <tr className="text-[11px] uppercase text-[#A8B5CC] bg-[#050914]">
                    <th className="text-left py-2.5 px-4">#</th>
                    <th className="text-left py-2.5 px-3">Team</th>
                    <th className="text-right py-2.5 px-4">Points</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#263754]">
                  {leaderboard.map((e) => (
                    <tr key={e.team_id}>
                      <td className="py-2.5 px-4 font-bold text-[#FACC15]">{e.rank}</td>
                      <td className="py-2.5 px-3">
                        <p className="font-semibold text-[#F8FAFC]">{e.team_name}</p>
                        <p className="text-[11px] text-[#A8B5CC]">{e.username}</p>
                      </td>
                      <td className="py-2.5 px-4 text-right font-extrabold text-[#60A5FA]">{e.total_points}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>

          {rules?.rules && (
            <div className="bg-[#101D35] border border-[#263754] rounded-2xl p-5 space-y-2 text-xs">
              <h3 className="text-sm font-bold text-[#F8FAFC]">Scoring Rules</h3>
              <ul className="space-y-1 text-[#A8B5CC]">
                <li>Run scored: <strong className="text-[#F8FAFC]">+{rules.rules.run}</strong></li>
                <li>Four bonus: <strong className="text-[#F8FAFC]">+{rules.rules.four_bonus}</strong> • Six bonus: <strong className="text-[#F8FAFC]">+{rules.rules.six_bonus}</strong></li>
                <li>Wicket: <strong className="text-[#F8FAFC]">+{rules.rules.wicket}</strong> (Bowled/LBW +{rules.rules.bowled_lbw_bonus}, Caught +{rules.rules.caught_bonus})</li>
                <li>Dot ball (bowler): <strong className="text-[#F8FAFC]">+{rules.rules.dot_ball_bowler}</strong></li>
                <li>Captain: <strong className="text-[#FACC15]">{rules.rules.captain_multiplier}x</strong> • Vice-Captain: <strong className="text-sky-400">{rules.rules.vice_captain_multiplier}x</strong></li>
              </ul>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
