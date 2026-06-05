import type { Finding } from '../../types';

interface Props { findings: Finding[] }

const CONF_DOT: Record<string, string> = { HIGH: '●', MEDIUM: '●', LOW: '○' };

function ReconBadge({ value }: { value?: string | null }) {
  if (!value || value === 'new') return null;
  const v = value.toLowerCase();
  const cls = v.includes('regress') ? 'recon-regression' : 'recon-recurrence';
  return <span className={`recon-badge ${cls}`}>{value.toUpperCase()}</span>;
}

export function FindingsPanel({ findings }: Props) {
  if (!findings.length) {
    return (
      <div className="empty-state">
        Findings appear here as the debate agents reach consensus…
      </div>
    );
  }
  return (
    <div className="findings-list">
      {findings.map((f, i) => {
        const conf = (f.confidence || 'MEDIUM').toUpperCase();
        return (
          <div key={i} className="finding-card">
            <div className="finding-header">
              <span className="finding-num">Finding #{i + 1}</span>
              <div className="finding-badges">
                <ReconBadge value={f.reconciliation} />
                <span className={`confidence-badge conf-${conf}`}>
                  {CONF_DOT[conf] ?? '●'} {conf}
                </span>
              </div>
            </div>
            <div className="finding-divider" />
            <div className="finding-location">
              {f.file}
              {f.line ? <span className="finding-line"> : {f.line}</span> : null}
            </div>
            <div className="finding-issue">{f.issue}</div>
            <div className="finding-meta">
              {f.standard && (
                <span className="finding-standard">{f.standard}</span>
              )}
              {f.xtrace_citation && (
                <span className="finding-xtrace">◇ XTrace: {f.xtrace_citation}</span>
              )}
              {f.verified && <span className="finding-verified">✓ Verified in Daytona</span>}
            </div>
          </div>
        );
      })}
    </div>
  );
}
