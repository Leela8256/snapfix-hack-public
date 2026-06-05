import { useEffect, useRef } from 'react';
import { useStore } from '../../store';
import type { GateName } from '../../types';
import { LogLine } from './LogLine';
import { GateIndicator } from './GateIndicator';

const COD_HEADER_FOR: Record<string, string> = {
  COD_FINDER: 'Chain of Debate',
};

/** Maps a raw gate event tag/sub to its gate key. */
function gateKeyFromEvent(gate: string): GateName | null {
  const g = gate.toLowerCase().replace(/\s+/g, '');
  return g === 'gate1' || g === 'gate2' || g === 'gate3' ? (g as GateName) : null;
}

export function AgentLog() {
  const events = useStore((s) => s.events);
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' });
  }, [events.length]);

  // Track which gates we've already rendered an indicator for (first occurrence only).
  const renderedGates = new Set<GateName>();
  let prevTag = '';

  return (
    <div className="agent-log" aria-live="polite">
      {events.map((ev, i) => {
        if (ev.type === 'done') return null;

        if (ev.type === 'gate') {
          const g = gateKeyFromEvent(ev.gate);
          if (!g || renderedGates.has(g)) return null;
          renderedGates.add(g);
          return <GateIndicator key={`g-${i}`} gate={g} />;
        }

        // Suppress the raw GATE / GATE_UPDATE log lines — the GateIndicator owns them.
        if (ev.tag === 'GATE' || ev.tag === 'GATE_UPDATE') {
          // If a gate's typed event never arrived, still surface it from the log tag.
          return null;
        }

        const header = COD_HEADER_FOR[ev.tag] && prevTag !== ev.tag.slice(0, 4)
          ? COD_HEADER_FOR[ev.tag]
          : null;
        const showCodHeader = ev.tag === 'COD_FINDER' && !prevTag.startsWith('COD');
        prevTag = ev.tag;

        return (
          <div key={`l-${i}`}>
            {showCodHeader && header && <div className="log-group-header">{header}</div>}
            <LogLine event={ev} index={i} />
          </div>
        );
      })}
      <div ref={bottomRef} />
    </div>
  );
}
