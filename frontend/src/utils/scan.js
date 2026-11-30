// The stages below match the statuses the backend really sets (services/statuses.py).
export const STAGES = [
  { key: 'pending', label: 'Queued' },
  { key: 'retrieving_repository', label: 'Retrieving repository files' },
  { key: 'parsing_dependencies', label: 'Parsing dependencies' },
  { key: 'building_graph', label: 'Building dependency graph' },
  { key: 'checking_vulnerabilities', label: 'Checking vulnerabilities (OSV.dev)' },
  { key: 'analyzing_supply_chain', label: 'Analyzing supply-chain risks' },
  { key: 'calculating_risk', label: 'Calculating risk' },
  { key: 'completed', label: 'Completed' },
]

export const FINISHED = ['completed', 'failed']

const KEY = 'depguard-last-scan'

export function rememberScan(id) {
  try { localStorage.setItem(KEY, String(id)) } catch { /* storage may be blocked */ }
}

export function lastScanId() {
  try { return localStorage.getItem(KEY) } catch { return null }
}

export function formatDate(value) {
  if (!value) return '-'
  return new Date(value).toLocaleString()
}
