import { BrowserRouter, Route, Routes } from 'react-router-dom'
import AppLayout from './layouts/AppLayout'
import ComingSoon from './pages/ComingSoon'
import HomePage from './pages/HomePage'
import InventoryPage from './pages/InventoryPage'
import LastScanRedirect from './pages/LastScanRedirect'
import ScanProgressPage from './pages/ScanProgressPage'

const STUBS = [
  { path: 'dashboard', title: 'Security Dashboard', phase: 4, description: 'Risk score, severity charts and filters, computed from real scan results.' },
  { path: 'findings', title: 'Findings', phase: 4, description: 'Prioritized, evidence-based vulnerability and supply-chain findings.' },
  { path: 'graph', title: 'Dependency Graph', phase: 3, description: 'Interactive Cytoscape.js view of the real dependency graph.' },
  { path: 'algorithms', title: 'Algorithm Lab', phase: 3, description: 'Step-by-step visualizations of BFS, DFS, topological sort, heap, merge sort and binary search.' },
  { path: 'history', title: 'Scan History', phase: 5, description: 'Previous scans with status, dependency counts and risk scores.' },
  { path: 'reports', title: 'Reports', phase: 5, description: 'PDF and JSON report export.' },
]

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<AppLayout />}>
          <Route index element={<HomePage />} />
          <Route path="scans/:id" element={<ScanProgressPage />} />
          <Route path="scans/:id/inventory" element={<InventoryPage />} />
          <Route path="inventory" element={<LastScanRedirect page="inventory" title="Dependency Inventory" />} />
          {STUBS.map((s) => (
            <Route key={s.path} path={s.path} element={<ComingSoon {...s} />} />
          ))}
        </Route>
      </Routes>
    </BrowserRouter>
  )
}
