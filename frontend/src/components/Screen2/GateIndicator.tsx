import { useStore } from '../../store';
import type { GateName } from '../../types';

interface Props { gate: GateName }

const LABELS: Record<GateName, Record<string, string>> = {
  gate1: {
    pending: 'Findings confirmed. Awaiting approval to proceed with fix generation.',
    approved: 'Approved — generating fix.',
    rejected: 'Run stopped at Gate 1.',
  },
  gate2: {
    pending: 'Fix ready. Awaiting approval of the diff to run sandbox verification.',
    approved: 'Approved — running Daytona verification.',
    rejected: 'Run stopped at Gate 2.',
  },
  gate3: {
    pending: 'Verification passed. Awaiting approval to finalize the report.',
    approved: 'Approved — report finalized.',
    rejected: 'Run discarded.',
  },
};

const ICON: Record<string, string> = { pending: '⏸', approved: '✓', rejected: '✕' };

export function GateIndicator({ gate }: Props) {
  const { status, approvedBy } = useStore((s) => s.gates[gate]);
  const effective = status ?? 'pending';
  const num = gate.replace('gate', '');

  return (
    <div className={`gate-indicator gate-${effective}`}>
      <div className="gate-indicator-main">
        <span className="gate-indicator-icon">{ICON[effective]}</span>
        <span className="gate-indicator-title">GATE {num}</span>
        <span className="gate-indicator-text">{LABELS[gate][effective]}</span>
        {effective === 'approved' && approvedBy && (
          <span className="gate-indicator-by">by {approvedBy}</span>
        )}
      </div>
      {effective === 'pending' && (
        <div className="gate-indicator-actions">
          <span className="gate-slack-hint">Approvals happen in Slack.</span>
        </div>
      )}
    </div>
  );
}
