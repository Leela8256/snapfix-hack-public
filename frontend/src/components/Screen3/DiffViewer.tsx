import { useState } from 'react';
import type { Finding, FixData } from '../../types';

interface Props { finding: Finding; index: number }

function ReconBadge({ value }: { value?: string | null }) {
  if (!value || value === 'new') return null;
  const v = value.toLowerCase();
  const cls = v.includes('regress') ? 'recon-regression' : 'recon-recurrence';
  return <span className={`recon-badge ${cls}`}>{value.toUpperCase()}</span>;
}

export function DiffViewer({ finding, index }: Props) {
  const [copied, setCopied] = useState(false);

  let fix: FixData | null = null;
  if (finding.fix) {
    try {
      fix = JSON.parse(finding.fix) as FixData;
    } catch {
      fix = null;
    }
  }

  const fileName = fix?.file || finding.file;
  const conf = (finding.confidence || 'MEDIUM').toUpperCase();

  const copy = () => {
    if (!fix) return;
    const patch = `--- a/${fileName}\n+++ b/${fileName}\n${fix.original
      .split('\n')
      .map((l) => `-${l}`)
      .join('\n')}\n${fix.fixed
      .split('\n')
      .map((l) => `+${l}`)
      .join('\n')}`;
    navigator.clipboard.writeText(patch);
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  };

  return (
    <div className="diff-viewer">
      <div className="diff-header">
        <div className="diff-file-row">
          <span className="diff-filename">{fileName}</span>
          {finding.line ? <span className="diff-line-no">: {finding.line}</span> : null}
          <span className={`confidence-badge conf-${conf}`}>{conf}</span>
          <ReconBadge value={finding.reconciliation} />
        </div>
        {fix && (
          <button className="btn btn-xs" onClick={copy}>
            {copied ? '✓ Copied' : 'Copy patch'}
          </button>
        )}
      </div>

      <div className="diff-issue">{finding.issue}</div>

      {fix ? (
        <div className="diff-lines">
          {fix.original.split('\n').map((line, i) => (
            <div key={`r${i}`} className="diff-line diff-removed">
              <span className="diff-gutter">-</span>
              <span className="diff-code">{line || ' '}</span>
            </div>
          ))}
          {fix.fixed.split('\n').map((line, i) => (
            <div key={`a${i}`} className="diff-line diff-added">
              <span className="diff-gutter">+</span>
              <span className="diff-code">{line || ' '}</span>
            </div>
          ))}
        </div>
      ) : (
        <div className="empty-state-sm">No fix diff available for this finding.</div>
      )}

      <div className="diff-foot">
        {finding.standard && <span className="diff-standard">{finding.standard}</span>}
        {fix?.citation && <span className="diff-citation">{fix.citation}</span>}
      </div>

      {fix?.explanation && <p className="diff-explanation">{fix.explanation}</p>}

      {finding.xtrace_citation && (
        <div className="diff-xtrace">◇ XTrace prior memory: {finding.xtrace_citation}</div>
      )}

      <div className="diff-verify-row">
        <span className={`verify-badge ${finding.verified ? 'verify-ok' : 'verify-no'}`}>
          {finding.verified ? '✓ Verified in Daytona' : '○ Not verified'}
        </span>
        <span className="diff-index">Finding #{index + 1}</span>
      </div>
    </div>
  );
}
