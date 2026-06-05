import { useState } from 'react';
import { useStore } from '../store';

const BUTTERBASE_URL = import.meta.env.VITE_BUTTERBASE_URL as string | undefined;

export function AuthScreen() {
  const setAuth = useStore((s) => s.setAuth);
  const setScreen = useStore((s) => s.setScreen);
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  // Mode is passed in explicitly so we never act on stale state.
  const submit = async (mode: 'login' | 'signup') => {
    setError('');
    // Butterbase is optional / unconfigured → fall back to guest immediately.
    if (!BUTTERBASE_URL) {
      guest();
      return;
    }
    setBusy(true);
    try {
      const resp = await fetch(`${BUTTERBASE_URL}/auth/${mode}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email, password }),
      });
      if (!resp.ok) throw new Error(await resp.text());
      const data = await resp.json();
      setAuth(data.user ?? { id: email, email }, data.token ?? null);
      setScreen('input');
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Authentication failed');
    } finally {
      setBusy(false);
    }
  };

  const guest = () => {
    setAuth(null, null);
    setScreen('input');
  };

  return (
    <div className="auth-screen">
      <div className="auth-bg-grid" aria-hidden />
      <div className="auth-card">
        <div className="auth-logo">
          Snap<span>Fix</span>
        </div>
        <p className="auth-tagline">
          Your screenshot is your bug report — fixed, verified, and reported before you leave Slack.
        </p>

        <div className="auth-form">
          <input
            type="email"
            className="auth-input"
            placeholder="Email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            autoComplete="email"
          />
          <input
            type="password"
            className="auth-input"
            placeholder="Password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            autoComplete="current-password"
          />
          {error && <p className="auth-error">{error}</p>}
          <div className="auth-buttons">
            <button className="btn btn-primary" disabled={busy} onClick={() => submit('login')}>
              Log in
            </button>
            <button className="btn" disabled={busy} onClick={() => submit('signup')}>
              Sign up
            </button>
          </div>
        </div>

        <button className="auth-guest" onClick={guest}>
          Continue as guest →
        </button>

        <p className="auth-footer">
          {BUTTERBASE_URL ? 'Powered by Butterbase Auth' : 'Auth not configured — running in guest mode'}
        </p>
      </div>
    </div>
  );
}
