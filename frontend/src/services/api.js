// One shared Axios instance for every backend call.
// baseURL "/api" works because vite.config.js proxies /api to FastAPI (port 8000).
import axios from 'axios'

export const api = axios.create({ baseURL: '/api', timeout: 20000 })

export async function getHealth() {
  return (await api.get('/health')).data
}
export async function getDbHealth() {
  return (await api.get('/health/db')).data
}
export async function createScan(payload) {
  return (await api.post('/scans', payload)).data
}
export async function listScans(limit = 8) {
  return (await api.get('/scans', { params: { limit } })).data
}
export async function getScan(id) {
  return (await api.get(`/scans/${id}`)).data
}
export async function getSummary(id) {
  return (await api.get(`/scans/${id}/summary`)).data
}
export async function getDependencies(id, params) {
  return (await api.get(`/scans/${id}/dependencies`, { params })).data
}
export async function getDependency(scanId, packageId) {
  return (await api.get(`/scans/${scanId}/dependencies/${packageId}`)).data
}

// Turns any Axios error into a sentence that is safe to show the user.
export function errorMessage(err) {
  if (err?.response) {
    const detail = err.response.data?.detail
    if (typeof detail === 'string') return detail
    if (Array.isArray(detail) && detail.length) return detail[0].msg || 'The request was not valid.'
    return `The server returned an error (HTTP ${err.response.status}).`
  }
  if (err?.code === 'ECONNABORTED') return 'The request timed out. Try again.'
  return 'Cannot reach the backend. Is uvicorn running on port 8000?'
}

// ---- Phase 3: graph and algorithms ----
export async function getGraph(id, maxNodes = 1500) {
  return (await api.get(`/scans/${id}/graph`, { params: { max_nodes: maxNodes } })).data
}
export async function getBfs(id, target) {
  return (await api.get(`/scans/${id}/algorithms/bfs`, { params: target ? { target } : {} })).data
}
export async function getDfs(id) {
  return (await api.get(`/scans/${id}/algorithms/dfs`)).data
}
export async function getTopo(id) {
  return (await api.get(`/scans/${id}/algorithms/topological-sort`)).data
}
export async function getHeap(id, count) {
  return (await api.get(`/scans/${id}/algorithms/priority-queue`, { params: { count } })).data
}
export async function getMergeSort(id, count, reverse) {
  return (await api.get(`/scans/${id}/algorithms/merge-sort`, { params: { count, reverse } })).data
}
export async function getBinarySearch(id, target) {
  return (await api.get(`/scans/${id}/algorithms/binary-search`, { params: target ? { target } : {} })).data
}
export async function getPaths(id, packageId) {
  return (await api.get(`/scans/${id}/dependencies/${packageId}/paths`)).data
}

// ---- Phase 4: security ----
export async function getDashboard(id) {
  return (await api.get(`/scans/${id}/dashboard`)).data
}
export async function getFindings(id, params) {
  return (await api.get(`/scans/${id}/findings`, { params })).data
}
export async function getVulnerabilities(id, params) {
  return (await api.get(`/scans/${id}/vulnerabilities`, { params })).data
}
