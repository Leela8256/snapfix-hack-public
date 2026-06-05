import { useEffect, useRef } from 'react';
import './styles.css';
import { useStore } from './store';
import { runAnalysis, watchRun } from './sse';

// Screens
import { AuthScreen } from './components/AuthScreen';
import { HistoryScreen } from './components/HistoryScreen';

// Screen 1 — Input
import { DropZone } from './components/Screen1/DropZone';
import { AudioRecorder } from './components/Screen1/AudioRecorder';
import { InputTypeSelector } from './components/Screen1/InputTypeSelector';
import { RepoInput } from './components/Screen1/RepoInput';
import { ScenarioChips } from './components/Screen1/ScenarioChips';

// Screen 2 — Live Run
import { PipelineRail } from './components/Screen2/PipelineRail';
import { AgentLog } from './components/Screen2/AgentLog';
import { PriorKnowledgePanel } from './components/Screen2/PriorKnowledgePanel';
import { GateIndicator } from './components/Screen2/GateIndicator';
import { SponsorChips } from './components/Screen2/SponsorChips';
import { FindingsPanel } from './components/Screen2/FindingsPanel';

// Screen 3 — Results
import { DiffViewer } from './components/Screen3/DiffViewer';
import { DaytonaResults } from './components/Screen3/DaytonaResults';
import { ReportPanel } from './components/Screen3/ReportPanel';

function Topbar() {
  const screen = useStore((s) => s.screen);
  const status = useStore((s) => s.status);
  const user = useStore((s) => s.user);
  const setScreen = useStore((s) => s.setScreen);
  const reset = useStore((s) => s.reset);

  if (screen === 'auth') return null;

  return (
    <header className="topbar">
      <div className="topbar-logo" onClick={() => reset()}>
        Snap<span>Fix</span>
      </div>
      <span className="topbar-badge">RocketRide × Butterbase × XTrace</span>

      <div className="topbar-right">
        {status === 'running' && (
          <span className="run-status running">
            <span className="run-status-dot" /> Live
          </span>
        )}
        {status === 'done' && screen !== 'results' && (
          <span className="run-status done">Run complete</span>
        )}
        {(screen === 'run' || screen === 'results') && status !== 'running' && (
          <button className="btn btn-sm" onClick={() => reset()}>
            ← New run
          </button>
        )}
        {screen === 'run' && status === 'done' && (
          <button className="btn btn-sm btn-primary" onClick={() => setScreen('results')}>
            View results →
          </button>
        )}
        {screen !== 'history' && (
          <button className="btn btn-sm" onClick={() => setScreen('history')}>
            History
          </button>
        )}
        {screen === 'history' && (
          <button className="btn btn-sm" onClick={() => setScreen('input')}>
            ← Back
          </button>
        )}
        <span className="topbar-user">{user ? user.email : 'guest'}</span>
      </div>
    </header>
  );
}

function InputScreen() {
  const inputType = useStore((s) => s.inputType);
  const inputFile = useStore((s) => s.inputFile);
  const inputText = useStore((s) => s.inputText);
  const setInputText = useStore((s) => s.setInputText);

  const canRun = !!inputFile || inputText.trim().length > 0;

  return (
    <div className="input-screen">
      <section className="hero">
        <h1 className="hero-title">
          Your screenshot is your <span className="hero-accent">bug report.</span>
        </h1>
        <p className="hero-sub">
          Fixed, verified, and reported before you leave Slack. Drop a screenshot, photo,
          handwritten note, voice memo, or paste an error — SnapFix runs a full multi-agent
          pipeline and shows every step live.
        </p>
      </section>

      <div className="input-grid">
        <div className="panel">
          <div className="panel-header">
            <span className="panel-title">New analysis</span>
            <span className="panel-sub">{inputType}</span>
          </div>
          <div className="panel-body stack">
            <InputTypeSelector />
            <DropZone />
            <div className="divider">and / or</div>
            <AudioRecorder />
            <div>
              <label className="field-label" htmlFor="bug-text">
                Describe the bug or paste an error / CI log
              </label>
              <textarea
                id="bug-text"
                className="text-input"
                placeholder="e.g. TypeError: Cannot read properties of undefined (reading 'map') at UserList.jsx:42"
                value={inputText}
                onChange={(e) => setInputText(e.target.value)}
              />
            </div>
            <RepoInput />
            <button className="btn btn-primary btn-run" disabled={!canRun} onClick={() => runAnalysis()}>
              ⚡ Analyze
            </button>
            {!canRun && <span className="run-hint">Add an upload or some text to begin.</span>}
            <span className="run-hint">
              The primary way to start SnapFix is by posting in Slack — it triggers a run and
              replies with a live link. This form is here for demos.
            </span>
          </div>
        </div>

        <div className="panel">
          <div className="panel-header">
            <span className="panel-title">Try a demo scenario</span>
          </div>
          <div className="panel-body stack">
            <ScenarioChips />
            <div className="hairline" />
            <div>
              <span className="field-label">Powered by</span>
              <SponsorChips />
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

function RunScreen() {
  const findings = useStore((s) => s.findings);
  const errorMsg = useStore((s) => s.errorMsg);

  return (
    <div className="run-screen">
      <div className="panel rail-panel">
        <div className="panel-header">
          <span className="panel-title">Pipeline</span>
          <span className="panel-sub">RocketRide orchestration</span>
        </div>
        <div className="panel-body">
          <PipelineRail />
        </div>
      </div>

      {errorMsg && <div className="run-error">Run error: {errorMsg}</div>}

      <div className="run-grid">
        <div className="panel run-log-panel">
          <div className="panel-header">
            <span className="panel-title">Agent Log</span>
            <span className="panel-sub">live</span>
          </div>
          <AgentLog />
        </div>

        <div className="run-side">
          <PriorKnowledgePanel />

          <div className="panel">
            <div className="panel-header">
              <span className="panel-title">Gates</span>
              <span className="panel-sub">human-in-the-loop</span>
            </div>
            <div className="panel-body stack-sm">
              <GateIndicator gate="gate1" />
              <GateIndicator gate="gate2" />
              <GateIndicator gate="gate3" />
            </div>
          </div>

          <div className="panel">
            <div className="panel-header">
              <span className="panel-title">Live Findings</span>
            </div>
            <div className="panel-body">
              <FindingsPanel findings={findings} />
            </div>
          </div>

          <div className="panel">
            <div className="panel-header">
              <span className="panel-title">Sponsors</span>
            </div>
            <div className="panel-body">
              <SponsorChips />
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

function ResultsScreen() {
  const findings = useStore((s) => s.findings);
  const reportUrl = useStore((s) => s.reportUrl);
  const reconcile = useStore((s) => s.reconcile);

  return (
    <div className="results-screen">
      {reconcile && (
        <div
          className={`results-recon${
            /regress|recur/i.test(reconcile.status) ? ' results-recon-alert' : ''
          }`}
        >
          <span className="recon-badge recon-regression">{reconcile.status.toUpperCase()}</span>
          <span>{reconcile.text || 'Prior belief superseded by this run.'}</span>
        </div>
      )}

      <div className="results-grid">
        <div className="panel">
          <div className="panel-header">
            <span className="panel-title">Fix diff</span>
            <span className="panel-sub">{findings.length} finding{findings.length === 1 ? '' : 's'}</span>
          </div>
          <div className="panel-body stack">
            {findings.length === 0 ? (
              <div className="empty-state">No findings were produced for this run.</div>
            ) : (
              findings.map((f, i) => <DiffViewer key={i} finding={f} index={i} />)
            )}
          </div>
        </div>

        <div className="results-side">
          <div className="panel">
            <div className="panel-header">
              <span className="panel-title">Daytona verification</span>
            </div>
            <div className="panel-body">
              <DaytonaResults findings={findings} />
            </div>
          </div>

          <div className="panel">
            <div className="panel-header">
              <span className="panel-title">Security report</span>
            </div>
            <div className="panel-body">
              <ReportPanel reportUrl={reportUrl} findings={findings} />
            </div>
          </div>

          <div className="panel">
            <div className="panel-header">
              <span className="panel-title">All findings</span>
            </div>
            <div className="panel-body">
              <FindingsPanel findings={findings} />
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

/** Match a Slack deep link like `/runs/<run_id>` and return the run_id (or null). */
function runIdFromPath(): string | null {
  const m = window.location.pathname.match(/^\/runs\/([^/]+)/);
  return m ? decodeURIComponent(m[1]) : null;
}

export default function App() {
  const screen = useStore((s) => s.screen);
  // Guard so the stream opens exactly once (StrictMode double-invokes effects in dev).
  const watchStarted = useRef(false);

  // On load: if the URL is a Slack deep link `/runs/<run_id>`, skip the input screen
  // and connect to the read-only live mirror for that run.
  useEffect(() => {
    if (watchStarted.current) return;
    const id = runIdFromPath();
    if (!id) return;
    watchStarted.current = true;
    void watchRun(id);
  }, []);

  return (
    <div className="app">
      <Topbar />
      <main className="main">
        {screen === 'auth' && <AuthScreen />}
        {screen === 'input' && <InputScreen />}
        {screen === 'run' && <RunScreen />}
        {screen === 'results' && <ResultsScreen />}
        {screen === 'history' && <HistoryScreen />}
      </main>
    </div>
  );
}
