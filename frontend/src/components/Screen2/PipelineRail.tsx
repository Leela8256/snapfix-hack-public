import { useStore } from '../../store';
import type { StageState } from '../../types';

function Icon({ state }: { state: StageState }) {
  if (state === 'done') return <span className="rail-icon rail-check">✓</span>;
  if (state === 'error') return <span className="rail-icon rail-x">✕</span>;
  if (state === 'active') return <span className="rail-icon rail-spinner" aria-hidden />;
  return <span className="rail-icon rail-dot" aria-hidden />;
}

/**
 * Horizontal (wraps to vertical on narrow) rail of every pipeline stage.
 * Each node shows pending / active / done / error.
 */
export function PipelineRail() {
  const stages = useStore((s) => s.stages);

  return (
    <div className="rail" role="list" aria-label="Pipeline stages">
      {stages.map((st, i) => (
        <div key={st.id} className={`rail-node rail-${st.state}`} role="listitem">
          <div className="rail-node-top">
            <Icon state={st.state} />
            {i < stages.length - 1 && <span className="rail-connector" aria-hidden />}
          </div>
          <span className="rail-label">{st.label}</span>
        </div>
      ))}
    </div>
  );
}
