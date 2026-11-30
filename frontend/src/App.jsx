import { BrowserRouter, Route, Routes } from 'react-router-dom'
import AppLayout from './layouts/AppLayout'
import AlgorithmLabPage from './pages/AlgorithmLabPage'
import ComingSoon from './pages/ComingSoon'
import DashboardPage from './pages/DashboardPage'
import FindingsPage from './pages/FindingsPage'
import GraphPage from './pages/GraphPage'
import HomePage from './pages/HomePage'
import InventoryPage from './pages/InventoryPage'
import LastScanRedirect from './pages/LastScanRedirect'
import ScanProgressPage from './pages/ScanProgressPage'

const STUBS = [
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
          <Route path="scans/:id/dashboard" element={<DashboardPage />} />
          <Route path="scans/:id/findings" element={<FindingsPage />} />
          <Route path="scans/:id/inventory" element={<InventoryPage />} />
          <Route path="scans/:id/graph" element={<GraphPage />} />
          <Route path="scans/:id/algorithms" element={<AlgorithmLabPage />} />
          <Route path="dashboard" element={<LastScanRedirect page="dashboard" title="Security Dashboard" />} />
          <Route path="findings" element={<LastScanRedirect page="findings" title="Findings" />} />
          <Route path="inventory" element={<LastScanRedirect page="inventory" title="Dependency Inventory" />} />
          <Route path="graph" element={<LastScanRedirect page="graph" title="Dependency Graph" />} />
          <Route path="algorithms" element={<LastScanRedirect page="algorithms" title="Algorithm Lab" />} />
          {STUBS.map((s) => (
            <Route key={s.path} path={s.path} element={<ComingSoon {...s} />} />
          ))}
        </Route>
      </Routes>
    </BrowserRouter>
  )
}
