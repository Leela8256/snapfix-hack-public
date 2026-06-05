import { useMemo } from 'react';
import type { CSSProperties } from 'react';
import { useStore } from '../../store';
import { SPONSOR_FOR_TAG } from '../../lib/tags';

interface Sponsor {
  id: string;
  name: string;
  role: string;
  color: string;
}

const SPONSORS: Sponsor[] = [
  { id: 'rocketride', name: 'RocketRide', role: 'Multi-agent pipeline', color: 'var(--indigo)' },
  { id: 'butterbase', name: 'Butterbase', role: 'Gateway · DB · Storage', color: 'var(--orange)' },
  { id: 'xtrace', name: 'XTrace', role: 'Persistent team memory', color: 'var(--cyan)' },
];

/** Sponsor chips that light up as their pipeline stages fire. */
export function SponsorChips() {
  const events = useStore((s) => s.events);

  const lit = useMemo(() => {
    const set = new Set<string>();
    for (const ev of events) {
      if (ev.type === 'log') {
        const sp = SPONSOR_FOR_TAG[ev.tag];
        if (sp) set.add(sp);
      }
    }
    return set;
  }, [events]);

  return (
    <div className="sponsor-chips">
      {SPONSORS.map((s) => {
        const on = lit.has(s.id);
        return (
          <div
            key={s.id}
            className={`sponsor-chip${on ? ' on' : ''}`}
            style={{ '--chip': s.color } as CSSProperties}
          >
            <span className="sponsor-chip-dot" />
            <span className="sponsor-chip-name">{s.name}</span>
            <span className="sponsor-chip-role">{s.role}</span>
          </div>
        );
      })}
    </div>
  );
}
