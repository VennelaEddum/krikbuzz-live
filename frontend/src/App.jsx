import React from 'react';
import { BrowserRouter, Route, Routes } from 'react-router-dom';
import { AuthProvider } from './context/AuthContext';
import { MatchProvider } from './context/MatchContext';
import { Layout } from './components/Layout';
import { HomePage } from './pages/HomePage';
import { LiveMatchPage } from './pages/LiveMatchPage';
import { ScorecardPage } from './pages/ScorecardPage';
import { AnalyticsPage } from './pages/AnalyticsPage';
import { PlayerComparePage } from './pages/PlayerComparePage';
import { PredictionsPage } from './pages/PredictionsPage';
import { FantasyPage } from './pages/FantasyPage';
import { LeaderboardPage } from './pages/LeaderboardPage';
import { NotificationsPage } from './pages/NotificationsPage';
import { FanZonePage } from './pages/FanZonePage';
import { AskAIPage } from './pages/AskAIPage';
import { ProfilePage } from './pages/ProfilePage';
import { SettingsPage } from './pages/SettingsPage';

function PageShell({ children }) {
  return <div className="max-w-[1440px] mx-auto px-4 sm:px-6 lg:px-8 pt-6">{children}</div>;
}

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <MatchProvider>
          <Layout>
            <Routes>
              <Route path="/" element={<HomePage />} />
              <Route path="/live" element={<LiveMatchPage />} />
              <Route path="/scorecard" element={<PageShell><ScorecardPage /></PageShell>} />
              <Route path="/analytics" element={<PageShell><AnalyticsPage /></PageShell>} />
              <Route path="/compare" element={<PageShell><PlayerComparePage /></PageShell>} />
              <Route path="/predictions" element={<PageShell><PredictionsPage /></PageShell>} />
              <Route path="/fantasy" element={<PageShell><FantasyPage /></PageShell>} />
              <Route path="/leaderboard" element={<PageShell><LeaderboardPage /></PageShell>} />
              <Route path="/notifications" element={<PageShell><NotificationsPage /></PageShell>} />
              <Route path="/fan-zone" element={<PageShell><FanZonePage /></PageShell>} />
              <Route path="/ask-ai" element={<PageShell><AskAIPage /></PageShell>} />
              <Route path="/profile" element={<PageShell><ProfilePage /></PageShell>} />
              <Route path="/settings" element={<PageShell><SettingsPage /></PageShell>} />
              <Route path="*" element={<HomePage />} />
            </Routes>
          </Layout>
        </MatchProvider>
      </AuthProvider>
    </BrowserRouter>
  );
}
