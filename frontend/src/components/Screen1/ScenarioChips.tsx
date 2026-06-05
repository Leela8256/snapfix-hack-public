import { useStore } from '../../store';
import type { InputType } from '../../types';

interface Scenario {
  glyph: string;
  label: string;
  desc: string;
  type: InputType;
  text?: string;
  repo?: string;
}

const DEMO_REPO = 'https://github.com/utkarsh9630/snapfix-demo';

const DEMO_SCENARIOS: Scenario[] = [
  {
    glyph: '🖥',
    label: 'Browser Error',
    desc: 'Paste a TypeError stack trace from UserList.jsx',
    type: 'screenshot',
    text: "TypeError: Cannot read properties of undefined (reading 'map')\n  at UserList (UserList.jsx:42)",
    repo: DEMO_REPO,
  },
  {
    glyph: '✍',
    label: 'Sticky Note',
    desc: 'Handwritten: "login crashes when the user logs out"',
    type: 'handwriting',
    text: 'login crashes when the user logs out',
    repo: DEMO_REPO,
  },
  {
    glyph: '🎙',
    label: 'Voice Report',
    desc: 'Say: "payment service 500s after the deploy"',
    type: 'audio',
  },
];

export function ScenarioChips() {
  const setInputType = useStore((s) => s.setInputType);
  const setInputText = useStore((s) => s.setInputText);
  const setRepoUrl = useStore((s) => s.setRepoUrl);

  const select = (s: Scenario) => {
    setInputType(s.type);
    if (s.text) setInputText(s.text);
    if (s.repo) setRepoUrl(s.repo);
  };

  return (
    <div className="scenario-chips">
      {DEMO_SCENARIOS.map((s) => (
        <button key={s.label} className="scenario-chip" onClick={() => select(s)}>
          <span className="scenario-chip-glyph">{s.glyph}</span>
          <span className="scenario-chip-body">
            <span className="scenario-chip-label">{s.label}</span>
            <span className="scenario-chip-desc">{s.desc}</span>
          </span>
        </button>
      ))}
    </div>
  );
}
