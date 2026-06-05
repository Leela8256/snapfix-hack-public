import { useEffect, useState } from 'react';
import { useStore } from '../store';
import { fetchHistory } from '../sse';
import { relativeDate } from '../lib/tags';
import type { Finding, RunHistoryItem } from '../types';

function topSeverity(findings?: Finding[]): { label: string; cls: string } {
  if (!findings || findings.length === 0) return { label: '—', cls: 'sev-none' };
  const order = ['HIGH', 'MEDIUM', 'LOW'];
  const top =
    order.find((sev) => findings.some((f) => (f.confidence || '').toUpperCase() === sev)) || 'LOW';
  const n = findings.filter((f) => (f.confidence || '').toUpperCase() === top).length;
  return { label: `${n} ${top}`, cls: `sev-${top.toLowerCase()}` };
}

function repoShort(url?: string | null): string {
  if (!url) return 'context-only';
  return url.replace(/\/+$/, '').split('/').slice(-2).join('/') || url;
}

export function HistoryScreen() {
  const history = useStore((s) => s.history);
  const setHistory = useStore((s) => s.setHistory);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let alive = true;
    fetchHistory()
      .then((runs) => {
        if (alive) setHistory(runs);
      })
      .finally(() => {
        if (alive) setLoading(false);
      });
    return () => {
      alive = false;
    };
  }, [setHistory]);

  return (
    <div className="history-screen">
      <div className="panel">
        <div className="panel-header">
          <span className="panel-title">Run History</span>
          <span className="panel-sub">via Butterbase DB</span>
        </div>
        <div className="panel-body">
          {loading ? (
            <div className="empty-state">Loading run history…</div>
          ) : history.length === 0 ? (
            <div className="empty-state">
              No runs yet. Analyze your first bug report to populate history.
            </div>
          ) : (
            <div className="history-list">
              {history.map((run: RunHistoryItem, i) => {
                const sev = topSeverity(run.findings);
                const status = (run.status || 'complete').toLowerCase();
                return (
                  <div key={run.run_id ?? run.id ?? i} className="history-row">
                    <span className="history-date">{relativeDate(run.created_at) || '—'}</span>
                    <span className="history-repo">{repoShort(run.repo_url)}</span>
                    <span className={`history-sev ${sev.cls}`}>{sev.label}</span>
                    <span className={`history-status status-${status}`}>{status}</span>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
