import type { SSEEvent, GateName, GateStatus, RunHistoryItem } from './types';
import { useStore, finalizeStages } from './store';

export const API = import.meta.env.VITE_API_URL || 'http://localhost:8000';

function authHeaders(): Record<string, string> {
  const token = useStore.getState().authToken;
  // ngrok-skip-browser-warning lets the Butterbase-hosted site reach the backend through an
  // ngrok tunnel without hitting ngrok's HTML interstitial.
  const h: Record<string, string> = { 'ngrok-skip-browser-warning': 'true' };
  if (token) h.Authorization = `Bearer ${token}`;
  return h;
}

const GATE_KEYS: GateName[] = ['gate1', 'gate2', 'gate3'];

function normalizeGate(raw: string | undefined): GateName | null {
  if (!raw) return null;
  const g = raw.toLowerCase().replace(/\s+/g, '');
  return GATE_KEYS.includes(g as GateName) ? (g as GateName) : null;
}

/** Pull an integer count out of free text like "2 prior memory item(s)". */
function parseCount(text: string): number | null {
  const m = text.match(/(\d+)/);
  return m ? parseInt(m[1], 10) : null;
}

/**
 * Route a single SSE event into the Zustand store. Exported so it can be unit-reasoned
 * about and reused; the main loop calls it for every parsed event.
 */
export function handleEvent(ev: SSEEvent) {
  const store = useStore.getState();

  if (ev.type === 'done') {
    store.addEvent(ev);
    if (ev.findings) store.setFindings(ev.findings);
    if (ev.report_url) store.setReportUrl(ev.report_url);
    const err = ev.meta?.error;
    finalizeStages();
    if (err) store.setError(String(err));
    else store.setStatus('done');
    return;
  }

  if (ev.type === 'gate') {
    // Typed gate event → mark that gate pending (don't clobber an already-resolved gate).
    const g = normalizeGate(ev.gate);
    if (g && store.gates[g].status == null) store.setGate(g, 'pending');
    return;
  }

  // log event
  store.addEvent(ev);

  if (ev.tag === 'XTRACE_SEARCH') {
    const c = parseCount(ev.text) ?? parseCount(ev.sub ?? '');
    if (c != null) store.setPriorKnowledge(c);
  }

  if (ev.tag === 'XTRACE_RECONCILE') {
    // text is the status (e.g. "REGRESSION"); sub may carry detail.
    store.setReconcile(ev.text || 'RECONCILE', ev.sub || ev.text || '');
  }

  if (ev.tag === 'GATE_UPDATE') {
    // Backend emits text = "{gate} {status}", sub = approver user_id.
    const [gateRaw, statusRaw] = (ev.text || '').split(/\s+/);
    const g = normalizeGate(gateRaw);
    const status = (statusRaw || '').toLowerCase() as GateStatus;
    if (g && (status === 'approved' || status === 'rejected' || status === 'pending')) {
      store.setGate(g, status, ev.sub || undefined);
    }
  }
}

/**
 * Read an SSE Response body to completion, parsing each event into the store.
 * Identical framing for /analyze and /runs/{id}/stream: fetch → getReader →
 * CRLF normalize → split on \n\n → strip `data: ` → JSON.parse → handleEvent.
 */
async function consumeStream(resp: Response): Promise<void> {
  const reader = resp.body!.getReader();
  const decoder = new TextDecoder();
  let buffer = '';

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    // CRITICAL: sse-starlette sends \r\n\r\n — normalize before splitting.
    buffer = buffer.replace(/\r\n/g, '\n');

    const parts = buffer.split('\n\n');
    buffer = parts.pop() ?? '';

    for (const part of parts) {
      const line = part.replace(/^data:\s?/, '').trim();
      if (!line) continue;
      try {
        handleEvent(JSON.parse(line) as SSEEvent);
      } catch {
        /* skip malformed chunk */
      }
    }
  }
  // Stream ended without an explicit error → ensure we leave a terminal state.
  if (useStore.getState().status === 'running') useStore.getState().setStatus('done');
}

/** POST /analyze and stream the SSE response into the store. */
export async function runAnalysis(): Promise<void> {
  const { inputFile, inputText, repoUrl, inputType, startRun, setError } = useStore.getState();
  startRun();

  const fd = new FormData();
  fd.append('input_type', inputType);
  if (inputFile) fd.append('file', inputFile);
  if (inputText) fd.append('text', inputText);
  if (repoUrl) fd.append('repo_url', repoUrl);

  try {
    const resp = await fetch(`${API}/analyze`, {
      method: 'POST',
      body: fd,
      headers: authHeaders(),
    });
    if (!resp.ok || !resp.body) {
      setError(`HTTP ${resp.status}`);
      return;
    }
    await consumeStream(resp);
  } catch (e: unknown) {
    setError(String(e));
  }
}

/**
 * GET /runs/{run_id}/stream and mirror the SSE response into the store (read-only).
 * Used by the Slack deep-link route (/runs/<run_id>) to watch a run live.
 */
export async function watchRun(runId: string): Promise<void> {
  const { startWatch, setError } = useStore.getState();
  startWatch(runId);

  try {
    const resp = await fetch(`${API}/runs/${runId}/stream`, { headers: authHeaders() });
    if (!resp.ok || !resp.body) {
      setError(`HTTP ${resp.status}`);
      return;
    }
    await consumeStream(resp);
  } catch (e: unknown) {
    setError(String(e));
  }
}

/** GET /runs — run history. */
export async function fetchHistory(): Promise<RunHistoryItem[]> {
  const resp = await fetch(`${API}/runs`, { headers: authHeaders() });
  if (!resp.ok) return [];
  const data = await resp.json();
  return Array.isArray(data) ? (data as RunHistoryItem[]) : [];
}

/** GET /health. */
export async function fetchHealth(): Promise<boolean> {
  try {
    const resp = await fetch(`${API}/health`, { headers: authHeaders() });
    return resp.ok;
  } catch {
    return false;
  }
}
