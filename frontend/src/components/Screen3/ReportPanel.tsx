import type { Finding, FixData } from '../../types';

interface Props {
  reportUrl: string | null;
  findings: Finding[];
}

/** Whether a URL is openable in a new browser tab (http/https) vs. just a local path. */
function isOpenable(url: string): boolean {
  return /^https?:\/\//i.test(url);
}

export function ReportPanel({ reportUrl, findings }: Props) {
  const downloadPatch = () => {
    const lines: string[] = [];
    for (const f of findings) {
      if (!f.fix) continue;
      try {
        const fix = JSON.parse(f.fix) as FixData;
        const file = fix.file || f.file;
        lines.push(`--- a/${file}`, `+++ b/${file}`);
        fix.original.split('\n').forEach((l) => lines.push(`-${l}`));
        fix.fixed.split('\n').forEach((l) => lines.push(`+${l}`));
        lines.push('');
      } catch {
        /* skip unparseable fix */
      }
    }
    const blob = new Blob([lines.join('\n')], { type: 'text/plain' });
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = 'snapfix.patch';
    a.click();
    URL.revokeObjectURL(a.href);
  };

  const hasPatch = findings.some((f) => f.fix);

  return (
    <div className="report-panel">
      <div className="report-status">
        <span className="report-check">✓</span>
        <span>Security report generated and stored.</span>
      </div>

      {reportUrl ? (
        isOpenable(reportUrl) ? (
          <a className="btn btn-primary report-btn" href={reportUrl} target="_blank" rel="noreferrer">
            Download security report ↗
          </a>
        ) : (
          <div className="report-path">
            <span className="field-label">Report location</span>
            <code className="report-path-code">{reportUrl}</code>
          </div>
        )
      ) : (
        <div className="empty-state-sm">Report URL not provided by the backend.</div>
      )}

      {hasPatch && (
        <button className="btn report-btn-secondary" onClick={downloadPatch}>
          ⤓ Download combined .patch
        </button>
      )}

      <p className="report-note">
        In production this same report link is posted to the Slack thread, where Gate 3 is
        approved.
      </p>
    </div>
  );
}
