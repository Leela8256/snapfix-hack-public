import { useStore } from '../../store';
import type { InputType } from '../../types';

const TYPES: { id: InputType; label: string; glyph: string }[] = [
  { id: 'screenshot', label: 'Screenshot', glyph: '🖥' },
  { id: 'photo', label: 'Photo', glyph: '📷' },
  { id: 'handwriting', label: 'Handwriting', glyph: '✍' },
  { id: 'audio', label: 'Voice', glyph: '🎙' },
  { id: 'text', label: 'Text', glyph: '✎' },
  { id: 'ci_webhook', label: 'CI Log', glyph: '⚙' },
];

export function InputTypeSelector() {
  const inputType = useStore((s) => s.inputType);
  const setInputType = useStore((s) => s.setInputType);

  return (
    <div className="seg-control" role="radiogroup" aria-label="Input type">
      {TYPES.map((t) => (
        <button
          key={t.id}
          role="radio"
          aria-checked={inputType === t.id}
          className={`seg-btn${inputType === t.id ? ' active' : ''}`}
          onClick={() => setInputType(t.id)}
        >
          <span className="seg-glyph">{t.glyph}</span>
          {t.label}
        </button>
      ))}
    </div>
  );
}
