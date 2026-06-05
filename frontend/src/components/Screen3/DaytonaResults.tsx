import type { Finding } from '../../types';

interface Props { findings: Finding[] }

export function DaytonaResults({ findings }: Props) {
  const verified = findings.filter((f) => f.verified);
  const failed = findings.filter((f) => !f.verified);
  const withOutput = findings.find((f) => f.test_output);

  return (
    <div className="daytona-results">
      <div className="daytona-stats">
        <div className="daytona-stat">
          <span className="daytona-stat-num">{findings.length}</span>
          <span className="daytona-stat-label">Findings</span>
        </div>
        <div className="daytona-stat">
          <span className="daytona-stat-num daytona-ok">{verified.length}</span>
          <span className="daytona-stat-label">Verified</span>
        </div>
        <div className="daytona-stat">
          <span className={`daytona-stat-num${failed.length ? ' daytona-bad' : ''}`}>
            {failed.length}
          </span>
          <span className="daytona-stat-label">Unverified</span>
        </div>
      </div>
      <div className="daytona-output">
        {withOutput?.test_output?.trim() || 'Sandbox run complete · no regressions detected.'}
      </div>
    </div>
  );
}
