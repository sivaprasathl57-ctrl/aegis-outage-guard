const API_BASE = (import.meta.env.VITE_API_BASE_URL as string) || 'http://localhost:8000'
export const STATUS_PAGE_URL =
  (import.meta.env.VITE_STATUS_PAGE_URL as string) || 'http://localhost:8081'

async function req<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { 'Content-Type': 'application/json' },
    ...options,
  })
  const data = await res.json().catch(() => ({}))
  if (!res.ok) {
    const err = new Error(
      (data && (data.detail?.message || data.detail || data.message || data.error)) ||
        `HTTP ${res.status}`,
    ) as Error & { status?: number; payload?: unknown }
    err.status = res.status
    err.payload = data
    throw err
  }
  return data as T
}

export const api = {
  baseUrl: API_BASE,
  health: () => req<any>('/api/v1/core/health'),
  servicesStatus: () => req<any>('/api/v1/services/status'),
  serviceChaos: (name: string, action: 'fail' | 'recover') =>
    req<any>(`/api/v1/services/${name}/chaos/${action}`, { method: 'POST' }),
  login: (username: string) =>
    req<any>('/api/v1/auth/login', { method: 'POST', body: JSON.stringify({ username, password: 'aegis-demo' }) }),
  search: (q: string) => req<any>(`/api/v1/search?q=${encodeURIComponent(q)}`),

  topology: () => req<any>('/api/v1/sim/topology'),
  simState: () => req<any>('/api/v1/sim/state'),
  scenarios: () => req<any>('/api/v1/sim/scenarios'),
  loadScenario: (scenario_id: string, guard_enabled: boolean, auto_advance_ticks = 8) =>
    req<any>('/api/v1/sim/scenario/load', {
      method: 'POST',
      body: JSON.stringify({ scenario_id, guard_enabled, auto_advance_ticks }),
    }),
  clock: (action: string, steps = 1) =>
    req<any>('/api/v1/sim/clock', { method: 'POST', body: JSON.stringify({ action, steps }) }),
  injectFault: (node_id: string, fault_type: string, severity = 0.9, description = 'Live judge injection') =>
    req<any>('/api/v1/sim/inject', {
      method: 'POST',
      body: JSON.stringify({ node_id, fault_type, severity, description }),
    }),
  resetSim: () => req<any>('/api/v1/sim/reset', { method: 'POST' }),

  guardState: () => req<any>('/api/v1/guard/state'),
  createChange: (payload: any) =>
    req<any>('/api/v1/guard/changes', { method: 'POST', body: JSON.stringify(payload) }),
  advanceChange: (id: string) =>
    req<any>(`/api/v1/guard/changes/${id}/advance`, { method: 'POST' }),
  bypassAttempt: () =>
    req<any>('/api/v1/guard/bypass-attempt', {
      method: 'POST',
      body: JSON.stringify({ title: 'Urgent Global Hotfix (Skip Canary)', target_node: 'sto-primary-west', actor: 'ci-bot' }),
    }),
  killSwitch: (engaged: boolean) =>
    req<any>('/api/v1/guard/kill-switch', { method: 'POST', body: JSON.stringify({ engaged, reason: 'Operator safety action' }) }),
  freeze: (active: boolean) =>
    req<any>('/api/v1/guard/freeze', { method: 'POST', body: JSON.stringify({ active, label: 'Peak Traffic Freeze Window' }) }),

  analyze: () => req<any>('/api/v1/investigator/analyze', { method: 'POST' }),
  incidents: () => req<any>('/api/v1/investigator/incidents'),
  ask: (question: string, incident_id?: string) =>
    req<any>('/api/v1/investigator/ask', { method: 'POST', body: JSON.stringify({ question, incident_id }) }),
  benchmark: () => req<any>('/api/v1/investigator/benchmark'),
  runBenchmark: () => req<any>('/api/v1/investigator/benchmark/run?count=36', { method: 'POST' }),

  microgridOptimize: (payload: any) =>
    req<any>('/api/v1/microgrid/optimize', { method: 'POST', body: JSON.stringify(payload) }),
  sessionState: () => req<any>('/api/v1/session/state'),
  simulateHijack: () => req<any>('/api/v1/session/simulate-hijack', { method: 'POST' }),
  resetSession: () => req<any>('/api/v1/session/reset', { method: 'POST' }),
  breakGlass: (reason: string) =>
    req<any>('/api/v1/session/break-glass', { method: 'POST', body: JSON.stringify({ session_id: 'sess-ops-001', actor: 'admin', reason, ticket_id: 'INC-EMERG-404' }) }),
  vcRegistry: () => req<any>('/api/v1/vc/registry'),
  vcPresent: (vc_id: string, disclosed_claims: string[]) =>
    req<any>('/api/v1/vc/present', { method: 'POST', body: JSON.stringify({ vc_id, disclosed_claims }) }),
  vcVerify: (presentation_sd_jwt: string, required_claim: string, required_value: string | null) =>
    req<any>('/api/v1/vc/verify', { method: 'POST', body: JSON.stringify({ presentation_sd_jwt, required_claim, required_value }) }),
  deepfakeCases: () => req<any>('/api/v1/deepfake/cases'),
  deepfakeAnalyze: (payload: any) =>
    req<any>('/api/v1/deepfake/analyze', { method: 'POST', body: JSON.stringify(payload) }),

  demoStep: (beat: number) => req<any>(`/api/v1/demo/step?beat=${beat}`, { method: 'POST' }),
  scoreboard: () => req<any>('/api/v1/core/scoreboard'),
  audit: () => req<any>('/api/v1/core/audit'),

  autosreState: () => req<any>('/api/v1/autosre/state'),
  autosreTrigger: (pattern_id: string) =>
    req<any>('/api/v1/autosre/pattern/trigger', { method: 'POST', body: JSON.stringify({ pattern_id }) }),
  autosreRemediate: (action: string, target = 'fd-west-1') =>
    req<any>('/api/v1/autosre/remediate', { method: 'POST', body: JSON.stringify({ action, target }) }),
  autosreShuffleShard: (poisoned_tenant?: string) =>
    req<any>(`/api/v1/autosre/shuffle-shard${poisoned_tenant ? `?poisoned_tenant=${encodeURIComponent(poisoned_tenant)}` : ''}`),
  autosreReset: () => req<any>('/api/v1/autosre/reset', { method: 'POST' }),
}
