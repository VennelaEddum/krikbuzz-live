import React, { useState } from 'react';
import { X, Loader2 } from 'lucide-react';
import { useAuth } from '../context/AuthContext';

export function AuthModal() {
  const {
    authModalOpen,
    setAuthModalOpen,
    authModalMode,
    setAuthModalMode,
    login,
    signup,
  } = useAuth();

  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  if (!authModalOpen) return null;

  const isSignup = authModalMode === 'signup';

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setSubmitting(true);
    const res = isSignup ? await signup(name, email, password) : await login(email, password);
    setSubmitting(false);
    if (!res.ok) {
      setError(res.error);
    } else {
      setName('');
      setEmail('');
      setPassword('');
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/80 backdrop-blur-sm">
      <div className="w-full max-w-md bg-[#080F20] border border-[#263754] rounded-3xl p-6 shadow-2xl shadow-black/80 relative">
        <button
          onClick={() => setAuthModalOpen(false)}
          className="absolute right-4 top-4 p-1.5 rounded-lg text-[#A8B5CC] hover:text-white hover:bg-[#050914]/60"
        >
          <X className="w-5 h-5" />
        </button>

        <h2 className="text-xl font-bold">{isSignup ? 'Join Krikbuzz Live' : 'Welcome Back'}</h2>
        <p className="text-sm text-[#A8B5CC] mt-1">
          {isSignup ? 'Create a fan account to predict overs, chat live, and ask AI.' : 'Sign in to continue predicting and chatting live.'}
        </p>

        <div className="grid grid-cols-2 gap-1 p-1 bg-[#050914] rounded-xl mt-5">
          <button
            type="button"
            onClick={() => {
              setAuthModalMode('login');
              setError('');
            }}
            className={`py-2 rounded-lg text-sm font-semibold transition ${
              !isSignup ? 'bg-[#101D35] text-[#60A5FA]' : 'text-[#A8B5CC] hover:text-white'
            }`}
          >
            Login
          </button>
          <button
            type="button"
            onClick={() => {
              setAuthModalMode('signup');
              setError('');
            }}
            className={`py-2 rounded-lg text-sm font-semibold transition ${
              isSignup ? 'bg-[#101D35] text-[#60A5FA]' : 'text-[#A8B5CC] hover:text-white'
            }`}
          >
            Sign Up
          </button>
        </div>

        <form onSubmit={handleSubmit} className="mt-5 space-y-4">
          {isSignup && (
            <div>
              <label className="block text-xs font-medium text-[#A8B5CC] mb-1.5">Display Name</label>
              <input
                type="text"
                required
                minLength={2}
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="CricketFan"
                className="w-full px-3.5 py-2.5 rounded-xl bg-[#050914] border border-[#263754] focus:border-[#60A5FA] focus:outline-none text-sm"
              />
            </div>
          )}
          <div>
            <label className="block text-xs font-medium text-[#A8B5CC] mb-1.5">Email</label>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="fan@example.com"
              className="w-full px-3.5 py-2.5 rounded-xl bg-[#050914] border border-[#263754] focus:border-[#60A5FA] focus:outline-none text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-[#A8B5CC] mb-1.5">Password</label>
            <input
              type="password"
              required
              minLength={isSignup ? 6 : 1}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••••"
              className="w-full px-3.5 py-2.5 rounded-xl bg-[#050914] border border-[#263754] focus:border-[#60A5FA] focus:outline-none text-sm"
            />
          </div>

          {error && (
            <div className="px-3 py-2 rounded-xl bg-[#EF4444]/15 border border-[#EF4444]/40 text-xs text-[#FCA5A5]">
              {error}
            </div>
          )}

          <button
            type="submit"
            disabled={submitting}
            className="w-full flex items-center justify-center gap-2 py-2.5 rounded-xl bg-[#1769FF] hover:bg-[#3B82F6] text-white font-bold text-sm transition disabled:opacity-60"
          >
            {submitting && <Loader2 className="w-4 h-4 animate-spin" />}
            {isSignup ? 'Create Fan Account' : 'Sign In'}
          </button>
        </form>
      </div>
    </div>
  );
}
