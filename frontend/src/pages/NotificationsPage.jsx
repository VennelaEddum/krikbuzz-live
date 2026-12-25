import React, { useEffect, useState } from 'react';
import { Bell, CheckCheck, ShieldCheck } from 'lucide-react';
import { notificationApi } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { useMatch } from '../context/MatchContext';

const PREF_LABELS = [
  ['wickets', 'Wickets'],
  ['milestones', 'Fifties & Centuries'],
  ['boundaries', 'Fours & Sixes'],
  ['over_summaries', 'End-of-Over Summaries'],
  ['innings_complete', 'Innings Break'],
  ['match_complete', 'Match Complete'],
];

export function NotificationsPage() {
  const { isAuthenticated, openAuthModal } = useAuth();
  const { matchId, notifications, unreadCount, refreshNotifications } = useMatch();
  const [prefs, setPrefs] = useState(null);
  const [browserPerm, setBrowserPerm] = useState(
    typeof window !== 'undefined' && 'Notification' in window ? window.Notification.permission : 'unsupported'
  );

  useEffect(() => {
    refreshNotifications(matchId);
    if (isAuthenticated) {
      notificationApi.getPreferences().then(setPrefs).catch(() => {});
    }
  }, [matchId, isAuthenticated, refreshNotifications]);

  const handleMarkRead = async (id) => {
    if (!isAuthenticated) {
      openAuthModal('login');
      return;
    }
    await notificationApi.markRead(id);
    await refreshNotifications(matchId);
  };

  const handleMarkAll = async () => {
    if (!isAuthenticated) {
      openAuthModal('login');
      return;
    }
    await notificationApi.markAllRead(matchId);
    await refreshNotifications(matchId);
  };

  const togglePref = async (key) => {
    if (!isAuthenticated || !prefs) return;
    const updated = await notificationApi.updatePreferences({ [key]: !prefs[key] });
    setPrefs(updated);
    await refreshNotifications(matchId);
  };

  const requestBrowserNotifications = async () => {
    if (typeof window === 'undefined' || !('Notification' in window)) return;
    const perm = await window.Notification.requestPermission();
    setBrowserPerm(perm);
    if (isAuthenticated) {
      const updated = await notificationApi.updatePreferences({ browser_enabled: perm === 'granted' });
      setPrefs(updated);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-2xl font-extrabold tracking-tight flex items-center gap-2">
            <Bell className="w-6 h-6 text-[#60A5FA]" /> Smart Notifications
          </h2>
          <p className="text-sm text-[#A8B5CC] mt-1">
            {unreadCount} unread alert{unreadCount === 1 ? '' : 's'} • Deduplicated live match events.
          </p>
        </div>
        <button
          onClick={handleMarkAll}
          className="inline-flex items-center gap-2 px-3.5 py-2 rounded-xl bg-[#101D35] hover:bg-[#17294A] border border-[#263754] text-xs font-bold transition"
        >
          <CheckCheck className="w-4 h-4 text-[#60A5FA]" /> Mark All Read
        </button>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-8 bg-[#101D35] border border-[#263754] rounded-2xl overflow-hidden divide-y divide-[#263754]">
          {notifications.length === 0 ? (
            <div className="p-10 text-center text-sm text-[#A8B5CC]">
              No match notifications yet. Alerts appear automatically on wickets, boundaries, milestones, and overs.
            </div>
          ) : (
            notifications.map((n) => (
              <div
                key={n.id}
                className={`p-4 flex items-start justify-between gap-3 ${
                  n.is_read ? 'opacity-70' : 'bg-[#1769FF]/[0.07]'
                }`}
              >
                <div className="space-y-1 min-w-0">
                  <div className="flex items-center gap-2 flex-wrap">
                    <span className="text-[10px] font-bold uppercase px-2 py-0.5 rounded-full bg-[#050914] border border-[#263754] text-[#60A5FA]">
                      {n.category.replace('_', ' ')}
                    </span>
                    <p className="text-sm font-bold text-[#F8FAFC]">{n.title}</p>
                  </div>
                  <p className="text-xs text-[#A8B5CC]">{n.message}</p>
                </div>
                {!n.is_read && isAuthenticated && (
                  <button
                    onClick={() => handleMarkRead(n.id)}
                    className="text-[11px] font-semibold text-[#60A5FA] hover:underline shrink-0"
                  >
                    Mark read
                  </button>
                )}
              </div>
            ))
          )}
        </div>

        <div className="lg:col-span-4 space-y-4">
          <div className="bg-[#101D35] border border-[#263754] rounded-2xl p-5 space-y-3">
            <h3 className="text-sm font-bold flex items-center gap-2">
              <ShieldCheck className="w-4 h-4 text-[#60A5FA]" /> Preferences
            </h3>
            {!isAuthenticated ? (
              <p className="text-xs text-[#A8B5CC]">Sign in to customize alert preferences.</p>
            ) : (
              <div className="space-y-2.5">
                {PREF_LABELS.map(([key, label]) => (
                  <label key={key} className="flex items-center justify-between text-xs cursor-pointer">
                    <span className="text-gray-200">{label}</span>
                    <input
                      type="checkbox"
                      checked={Boolean(prefs?.[key] ?? true)}
                      onChange={() => togglePref(key)}
                      className="accent-[#1769FF] w-4 h-4"
                    />
                  </label>
                ))}
              </div>
            )}
          </div>

          <div className="bg-[#101D35] border border-[#263754] rounded-2xl p-5 space-y-3 text-xs">
            <h3 className="text-sm font-bold">Browser Notifications</h3>
            <p className="text-[#A8B5CC]">
              Status: <strong className="text-[#F8FAFC] capitalize">{browserPerm}</strong>. Permission is never requested automatically.
            </p>
            {browserPerm === 'default' && (
              <button
                onClick={requestBrowserNotifications}
                className="w-full py-2 rounded-xl bg-[#1769FF] text-white font-bold"
              >
                Enable Browser Alerts
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
