import React, { useEffect, useState } from 'react';
import { Activity, Database, Radio, Server, ShieldCheck } from 'lucide-react';
import { matchApi } from '../api/client';
import { useMatch } from '../context/MatchContext';

export function SettingsPage() {
  const { wsStatus, latestBallSeq } = useMatch();
  const [sysStatus, setSysStatus] = useState(null);

  useEffect(() => {
    matchApi
      .status()
      .then(setSysStatus)
      .catch(() => {});
  }, []);

  return (
    <div className="space-y-6 max-w-3xl">
      <div>
        <h2 className="text-2xl font-extrabold tracking-tight">Settings & System Status</h2>
        <p className="text-sm text-[#9CA3AF] mt-1">
          Inspect live backend connectivity, database engine, AI provider status, and simulator cadence.
        </p>
      </div>

      <div className="bg-[#182438] border border-[#24344F] rounded-2xl divide-y divide-[#1F2F49]">
        <StatusRow
          icon={Radio}
          label="WebSocket Stream"
          value={wsStatus === 'live' ? `Connected (seq #${latestBallSeq})` : wsStatus}
          ok={wsStatus === 'live'}
        />
        <StatusRow
          icon={Database}
          label="Database Engine"
          value={sysStatus ? sysStatus.database.toUpperCase() : 'Checking...'}
          ok={Boolean(sysStatus)}
        />
        <StatusRow
          icon={ShieldCheck}
          label="AI Provider"
          value={
            sysStatus
              ? sysStatus.ai_provider === 'gemini'
                ? 'Google Gemini API (server-side)'
                : 'Deterministic Grounded Fallback (no API key set)'
              : 'Checking...'
          }
          ok={Boolean(sysStatus)}
        />
        <StatusRow
          icon={Activity}
          label="Demo Ball Simulator"
          value={
            sysStatus
              ? sysStatus.simulator_enabled
                ? `Active (${sysStatus.simulator_interval_seconds}s interval)`
                : 'Disabled'
              : 'Checking...'
          }
          ok={Boolean(sysStatus?.simulator_enabled)}
        />
        <StatusRow
          icon={Server}
          label="Redis Pub/Sub"
          value={
            sysStatus
              ? sysStatus.redis_pubsub
                ? 'Enabled (multi-instance)'
                : 'In-memory single instance'
              : 'Checking...'
          }
          ok={Boolean(sysStatus)}
        />
      </div>

      <div className="bg-[#121C2D] border border-[#1F2F49] rounded-2xl p-5 text-xs text-[#9CA3AF] space-y-1.5">
        <p className="font-bold text-white">Security Notice</p>
        <p>API keys such as GEMINI_API_KEY are strictly stored on the FastAPI backend and never sent to the browser.</p>
      </div>
    </div>
  );
}

function StatusRow({ icon: Icon, label, value, ok }) {
  return (
    <div className="px-5 py-4 flex items-center justify-between gap-4">
      <div className="flex items-center gap-3">
        <Icon className="w-4 h-4 text-[#00D084]" />
        <span className="text-sm font-medium text-gray-200">{label}</span>
      </div>
      <span
        className={`text-xs font-bold px-2.5 py-1 rounded-full border ${
          ok
            ? 'bg-[#00D084]/15 text-[#00D084] border-[#00D084]/30'
            : 'bg-[#FACC15]/15 text-[#FACC15] border-[#FACC15]/30'
        }`}
      >
        {value}
      </span>
    </div>
  );
}
