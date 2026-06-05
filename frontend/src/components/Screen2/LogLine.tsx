import type { LogEvent } from '../../types';
import { tagMeta } from '../../lib/tags';

interface Props { event: LogEvent; index: number }

/** A single timeline entry: colored stage badge + text + dim sub. */
export function LogLine({ event, index }: Props) {
  const meta = tagMeta(event.tag);
  const codClass = meta.cod ? ` log-cod log-cod-${meta.cod}` : '';
  return (
    <div
      className={`log-line${codClass}`}
      style={{ animationDelay: `${Math.min(index, 1) * 0.02}s` }}
    >
      <span className={`log-tag tag-${meta.cls}`}>{meta.label}</span>
      <div className="log-body">
        <span className="log-text">{event.text}</span>
        {event.sub ? <span className="log-sub">{event.sub}</span> : null}
      </div>
    </div>
  );
}
