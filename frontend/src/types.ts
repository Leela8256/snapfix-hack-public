// ── SnapFix types — match the backend SSE contract exactly ──

export type InputType =
  | 'screenshot'
  | 'photo'
  | 'handwriting'
  | 'audio'
  | 'text'
  | 'ci_webhook';

export type GateName = 'gate1' | 'gate2' | 'gate3';
export type GateStatus = 'pending' | 'approved' | 'rejected';

/** {type:"log", tag, text, sub, run_id} */
export interface LogEvent {
  type: 'log';
  tag: string;
  text: string;
  sub?: string;
  run_id: string;
}

/** {type:"gate", gate:"gate1|gate2|gate3", text, run_id} */
export interface GateEvent {
  type: 'gate';
  gate: string;
  text: string;
  run_id: string;
}

/** {type:"done", run_id, findings:[...], report_url, meta:{...}} */
export interface DoneEvent {
  type: 'done';
  run_id: string;
  findings: Finding[];
  report_url?: string | null;
  meta?: RunMeta;
}

export type SSEEvent = LogEvent | GateEvent | DoneEvent;

export interface RunMeta {
  repo_url?: string | null;
  input_type?: string;
  gate_status?: Partial<Record<GateName, GateStatus | null>>;
  error?: string | null;
}

/**
 * findings[i] shape:
 * {file, line, issue, standard, confidence, fix (JSON string), verified,
 *  test_output, xtrace_citation, reconciliation}
 */
export interface Finding {
  file: string;
  line: number | null;
  issue: string;
  standard: string;
  confidence: 'HIGH' | 'MEDIUM' | 'LOW' | string;
  fix: string | null;
  verified: boolean;
  test_output: string | null;
  xtrace_citation?: string | null;
  reconciliation?: string | null; // new | recurrence | regression
}

/** Parsed contents of Finding.fix (a JSON string). */
export interface FixData {
  original: string;
  fixed: string;
  explanation: string;
  citation: string;
  file: string;
}

/** A single pipeline stage shown on the rail. */
export type StageState = 'pending' | 'active' | 'done' | 'error';

export interface Stage {
  id: string;
  label: string;
  /** Backend tags that map to this stage. */
  tags: string[];
  state: StageState;
}

/** Run history row from GET /runs (best-effort — backend shape is loose). */
export interface RunHistoryItem {
  run_id?: string;
  id?: string;
  repo_url?: string | null;
  input_type?: string;
  status?: string;
  created_at?: string | number | null;
  findings?: Finding[];
  [k: string]: unknown;
}

export interface AuthUser {
  id: string;
  email: string;
}
