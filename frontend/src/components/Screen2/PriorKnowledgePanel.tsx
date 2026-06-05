import { useStore } from '../../store';

/**
 * XTrace prior-knowledge panel. Shows the XTRACE_SEARCH result count and,
 * when an XTRACE_RECONCILE event arrives, prominently shows it with a
 * "superseded" / strikethrough motif (e.g. REGRESSION: superseding prior belief).
 */
export function PriorKnowledgePanel() {
  const count = useStore((s) => s.priorKnowledgeCount);
  const reconcile = useStore((s) => s.reconcile);

  const status = (reconcile?.status || '').toUpperCase();
  const isRegression = status.includes('REGRESS');
  const isRecurrence = status.includes('RECUR');
  const flagged = isRegression || isRecurrence;

  return (
    <div className={`pk-panel${flagged ? ' pk-flagged' : ''}`}>
      <div className="pk-header">
        <span className="pk-brand">
          <span className="pk-glyph">◇</span> XTrace · Prior Knowledge
        </span>
        <span className="pk-count">
          {count == null ? 'searching…' : `${count} prior item${count === 1 ? '' : 's'}`}
        </span>
      </div>

      {count != null && count === 0 && !reconcile && (
        <div className="pk-empty">No prior memory for this repo — this is a fresh finding.</div>
      )}

      {count != null && count > 0 && !reconcile && (
        <div className="pk-note">
          Team memory matched <strong>{count}</strong> prior issue{count === 1 ? '' : 's'} for
          this repo. The debate agents cite these below.
        </div>
      )}

      {reconcile && (
        <div className={`pk-reconcile${flagged ? ' pk-reconcile-alert' : ''}`}>
          <div className="pk-reconcile-row">
            <span className={`pk-badge${flagged ? ' pk-badge-alert' : ''}`}>
              {isRegression ? 'REGRESSION' : isRecurrence ? 'RECURRENCE' : status || 'RECONCILED'}
            </span>
            <span className="pk-reconcile-text">{reconcile.text || reconcile.status}</span>
          </div>
          {flagged && (
            <div className="pk-superseded">
              <span className="pk-superseded-old">prior belief</span>
              <span className="pk-arrow">→</span>
              <span className="pk-superseded-new">superseded by this run</span>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
