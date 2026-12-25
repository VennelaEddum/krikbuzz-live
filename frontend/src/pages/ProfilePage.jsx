import React, { useEffect, useState } from 'react';
import { LogOut, Shield, Target, Trophy, User } from 'lucide-react';
import { predictionApi } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { useMatch } from '../context/MatchContext';

export function ProfilePage() {
  const { user, isAuthenticated, logout, openAuthModal } = useAuth();
  const { matchId, leaderboard } = useMatch();
  const [preds, setPreds] = useState([]);

  useEffect(() => {
    if (!isAuthenticated) return;
    predictionApi
      .mine(matchId)
      .then((d) => setPreds(d.predictions || []))
      .catch(() => {});
  }, [isAuthenticated, matchId]);

  if (!isAuthenticated) {
    return (
      <div className="max-w-lg mx-auto py-16 text-center space-y-4">
        <div className="w-16 h-16 mx-auto rounded-2xl bg-[#101D35] border border-[#263754] flex items-center justify-center text-[#60A5FA]">
          <User className="w-8 h-8" />
        </div>
        <h2 className="text-2xl font-extrabold">Your Cricket Profile</h2>
        <p className="text-sm text-[#A8B5CC]">
          Sign in or create a free fan account to save predictions, earn leaderboard points, chat live, and ask AI.
        </p>
        <div className="flex items-center justify-center gap-3 pt-2">
          <button
            onClick={() => openAuthModal('login')}
            className="px-5 py-2.5 rounded-xl bg-[#1769FF] hover:bg-[#3B82F6] text-white font-bold text-sm"
          >
            Sign In
          </button>
          <button
            onClick={() => openAuthModal('signup')}
            className="px-5 py-2.5 rounded-xl bg-[#101D35] border border-[#263754] hover:border-[#60A5FA]/40 text-white font-semibold text-sm"
          >
            Create Account
          </button>
        </div>
      </div>
    );
  }

  const myRank = leaderboard.find((e) => e.user_id === user.id);
  const settled = preds.filter((p) => p.status === 'settled');
  const exact = settled.filter((p) => p.points === 10).length;
  const totalPts = settled.reduce((acc, p) => acc + (p.points || 0), 0);

  return (
    <div className="space-y-6 max-w-3xl">
      <div className="bg-[#101D35] border border-[#263754] rounded-2xl p-6 flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-4">
          <div className="w-16 h-16 rounded-2xl bg-gradient-to-br from-[#60A5FA] to-[#1769FF] text-[#050914] font-extrabold text-2xl flex items-center justify-center">
            {user.name.slice(0, 1).toUpperCase()}
          </div>
          <div>
            <h2 className="text-xl font-extrabold">{user.name}</h2>
            <p className="text-sm text-[#A8B5CC]">{user.email}</p>
            <span className="inline-flex items-center gap-1 mt-1.5 px-2.5 py-0.5 rounded-full bg-[#1769FF]/20 text-[#60A5FA] text-[11px] font-bold capitalize">
              <Shield className="w-3 h-3" /> {user.role}
            </span>
          </div>
        </div>
        <button
          onClick={logout}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-[#EF4444]/15 hover:bg-[#EF4444]/25 border border-[#EF4444]/40 text-[#FCA5A5] text-xs font-bold transition"
        >
          <LogOut className="w-4 h-4" /> Sign Out
        </button>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <div className="bg-[#101D35] border border-[#263754] rounded-2xl p-5">
          <p className="text-xs text-[#A8B5CC] flex items-center gap-1.5">
            <Trophy className="w-4 h-4 text-[#FACC15]" /> Total Points
          </p>
          <p className="text-3xl font-extrabold text-[#60A5FA] mt-2">{myRank?.total_points ?? totalPts}</p>
        </div>
        <div className="bg-[#101D35] border border-[#263754] rounded-2xl p-5">
          <p className="text-xs text-[#A8B5CC] flex items-center gap-1.5">
            <Target className="w-4 h-4 text-[#60A5FA]" /> Predictions
          </p>
          <p className="text-3xl font-extrabold text-white mt-2">{preds.length}</p>
        </div>
        <div className="bg-[#101D35] border border-[#263754] rounded-2xl p-5">
          <p className="text-xs text-[#A8B5CC]">Exact Calls</p>
          <p className="text-3xl font-extrabold text-white mt-2">{exact}</p>
        </div>
      </div>
    </div>
  );
}
