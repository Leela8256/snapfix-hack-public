import { create } from 'zustand';
import type {
  SSEEvent,
  Finding,
  InputType,
  GateName,
  GateStatus,
  Stage,
  StageState,
  RunHistoryItem,
  AuthUser,
} from './types';

export type Screen = 'auth' | 'input' | 'run' | 'results' | 'history';

/**
 * Canonical pipeline rail. Each stage lists the backend `tag`s that activate it.
 * XTRACE_RECONCILE is folded into the XTrace-search stage (it's surfaced separately
 * in the Prior-Knowledge panel). ROCKETRIDE is optional and shares the CoD stage.
 */
export const STAGE_DEFS: Omit<Stage, 'state'>[] = [
  { id: 'parse', label: 'Parse Input', tags: ['INPUT_PARSER'] },
  { id: 'repo', label: 'Fetch Repo', tags: ['REPO_FETCHER'] },
  { id: 'xtrace_search', label: 'XTrace Search', tags: ['XTRACE_SEARCH', 'XTRACE_RECONCILE'] },
  { id: 'bandit', label: 'Bandit Scan', tags: ['BANDIT'] },
  {
    id: 'debate',
    label: 'Chain of Debate',
    tags: ['ROCKETRIDE', 'COD_FINDER', 'COD_CHALLENGER', 'COD_REVISER'],
  },
  { id: 'gate1', label: 'Gate 1', tags: ['GATE_1'] },
  { id: 'fix', label: 'Generate Fix', tags: ['FIX_GENERATOR'] },
  { id: 'gate2', label: 'Gate 2', tags: ['GATE_2'] },
  { id: 'daytona', label: 'Daytona Verify', tags: ['DAYTONA'] },
  { id: 'gate3', label: 'Gate 3', tags: ['GATE_3'] },
  { id: 'xtrace_write', label: 'XTrace Write', tags: ['XTRACE_WRITE'] },
  { id: 'report', label: 'Report', tags: ['REPORT', 'DONE'] },
];

function freshStages(): Stage[] {
  return STAGE_DEFS.map((s) => ({ ...s, state: 'pending' as StageState }));
}

const GATE_TAG: Record<GateName, string> = {
  gate1: 'GATE_1',
  gate2: 'GATE_2',
  gate3: 'GATE_3',
};

interface SnapFixStore {
  // ── Auth (skippable / guest) ──
  user: AuthUser | null;
  authToken: string | null;
  setAuth: (user: AuthUser | null, token: string | null) => void;
  clearAuth: () => void;

  // ── Navigation ──
  screen: Screen;
  setScreen: (s: Screen) => void;

  // ── Input form ──
  inputType: InputType;
  inputFile: File | null;
  inputText: string;
  repoUrl: string;
  setInputType: (t: InputType) => void;
  setInputFile: (f: File | null) => void;
  setInputText: (t: string) => void;
  setRepoUrl: (u: string) => void;

  // ── Live run state ──
  runId: string | null;
  status: 'idle' | 'running' | 'done' | 'error';
  events: SSEEvent[];
  stages: Stage[];
  gates: Record<GateName, { status: GateStatus | null; approvedBy?: string }>;
  findings: Finding[];
  reportUrl: string | null;
  /** Number of prior XTrace memory items, parsed from XTRACE_SEARCH. null = unknown. */
  priorKnowledgeCount: number | null;
  /** Reconciliation banner text (REGRESSION / RECURRENCE), if emitted. */
  reconcile: { status: string; text: string } | null;
  errorMsg: string | null;

  setRunId: (id: string) => void;
  setStatus: (s: SnapFixStore['status']) => void;
  addEvent: (e: SSEEvent) => void;
  setGate: (gate: GateName, status: GateStatus, approvedBy?: string) => void;
  setFindings: (f: Finding[]) => void;
  setReportUrl: (u: string | null) => void;
  setPriorKnowledge: (count: number) => void;
  setReconcile: (status: string, text: string) => void;
  setError: (msg: string) => void;
  startRun: () => void;
  /** Live-mirror mode: bind to an existing run_id (e.g. from a Slack deep link). */
  startWatch: (runId: string) => void;
  reset: () => void;

  // ── History (Screen 4) ──
  history: RunHistoryItem[];
  setHistory: (runs: RunHistoryItem[]) => void;
}

/** Advance stage states given the latest tag. Earlier stages auto-complete. */
function applyTagToStages(stages: Stage[], tag: string): Stage[] {
  const idx = stages.findIndex((s) => s.tags.includes(tag));
  if (idx === -1) return stages;
  return stages.map((s, i) => {
    if (i < idx) return s.state === 'done' || s.state === 'error' ? s : { ...s, state: 'done' };
    if (i === idx) return { ...s, state: 'active' };
    return s;
  });
}

export const useStore = create<SnapFixStore>((set) => ({
  // Auth
  user: null,
  authToken: null,
  setAuth: (user, authToken) => set({ user, authToken }),
  clearAuth: () => set({ user: null, authToken: null }),

  // Navigation
  screen: 'auth',
  setScreen: (screen) => set({ screen }),

  // Input
  inputType: 'screenshot',
  inputFile: null,
  inputText: '',
  repoUrl: '',
  setInputType: (inputType) => set({ inputType }),
  setInputFile: (inputFile) => set({ inputFile }),
  setInputText: (inputText) => set({ inputText }),
  setRepoUrl: (repoUrl) => set({ repoUrl }),

  // Live run
  runId: null,
  status: 'idle',
  events: [],
  stages: freshStages(),
  gates: { gate1: { status: null }, gate2: { status: null }, gate3: { status: null } },
  findings: [],
  reportUrl: null,
  priorKnowledgeCount: null,
  reconcile: null,
  errorMsg: null,

  setRunId: (runId) => set({ runId }),
  setStatus: (status) => set({ status }),

  addEvent: (e) =>
    set((s) => {
      const next: Partial<SnapFixStore> = { events: [...s.events, e] };
      if (e.type === 'log') {
        if (e.run_id && !s.runId) next.runId = e.run_id;
        next.stages = applyTagToStages(s.stages, e.tag);
      }
      return next;
    }),

  setGate: (gate, status, approvedBy) =>
    set((s) => {
      const gates = { ...s.gates, [gate]: { status, approvedBy } };
      // Reflect gate resolution on the rail stage too.
      const gateTag = GATE_TAG[gate];
      const stages = s.stages.map((st) =>
        st.tags.includes(gateTag)
          ? {
              ...st,
              state: (status === 'rejected'
                ? 'error'
                : status === 'approved'
                  ? 'done'
                  : 'active') as StageState,
            }
          : st,
      );
      return { gates, stages };
    }),

  setFindings: (findings) => set({ findings }),
  setReportUrl: (reportUrl) => set({ reportUrl }),
  setPriorKnowledge: (count) => set({ priorKnowledgeCount: count }),
  setReconcile: (status, text) => set({ reconcile: { status, text } }),
  setError: (errorMsg) => set({ errorMsg, status: 'error' }),

  startRun: () =>
    set({
      screen: 'run',
      status: 'running',
      runId: null,
      events: [],
      stages: freshStages(),
      gates: { gate1: { status: null }, gate2: { status: null }, gate3: { status: null } },
      findings: [],
      reportUrl: null,
      priorKnowledgeCount: null,
      reconcile: null,
      errorMsg: null,
    }),

  startWatch: (runId) =>
    set({
      screen: 'run',
      status: 'running',
      runId,
      events: [],
      stages: freshStages(),
      gates: { gate1: { status: null }, gate2: { status: null }, gate3: { status: null } },
      findings: [],
      reportUrl: null,
      priorKnowledgeCount: null,
      reconcile: null,
      errorMsg: null,
    }),

  reset: () =>
    set({
      screen: 'input',
      status: 'idle',
      runId: null,
      events: [],
      stages: freshStages(),
      gates: { gate1: { status: null }, gate2: { status: null }, gate3: { status: null } },
      findings: [],
      reportUrl: null,
      priorKnowledgeCount: null,
      reconcile: null,
      errorMsg: null,
      inputFile: null,
      inputText: '',
    }),

  // History
  history: [],
  setHistory: (history) => set({ history }),
}));

/** Mark all remaining non-error stages done (used on `done`). */
export function finalizeStages() {
  useStore.setState((s) => ({
    stages: s.stages.map((st) => (st.state === 'error' ? st : { ...st, state: 'done' })),
  }));
}

export { GATE_TAG };
export const getState = useStore.getState;
