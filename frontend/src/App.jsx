import { BrowserRouter, Route, Routes } from 'react-router-dom'
import AppLayout from './layouts/AppLayout'
import AlgorithmLabPage from './pages/AlgorithmLabPage'
import DashboardPage from './pages/DashboardPage'
import FindingsPage from './pages/FindingsPage'
import GraphPage from './pages/GraphPage'
import HistoryPage from './pages/HistoryPage'
import HomePage from './pages/HomePage'
import InventoryPage from './pages/InventoryPage'
import LastScanRedirect from './pages/LastScanRedirect'
import ReportsPage from './pages/ReportsPage'
import ScanProgressPage from './pages/ScanProgressPage'
import SystemPage from './pages/SystemPage'

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<AppLayout />}>
          <Route index element={<HomePage />} />
          <Route path="history" element={<HistoryPage />} />
          <Route path="system" element={<SystemPage />} />
          <Route path="scans/:id" element={<ScanProgressPage />} />
          <Route path="scans/:id/dashboard" element={<DashboardPage />} />
          <Route path="scans/:id/findings" element={<FindingsPage />} />
          <Route path="scans/:id/inventory" element={<InventoryPage />} />
          <Route path="scans/:id/graph" element={<GraphPage />} />
          <Route path="scans/:id/algorithms" element={<AlgorithmLabPage />} />
          <Route path="scans/:id/reports" element={<ReportsPage />} />
          <Route path="dashboard" element={<LastScanRedirect page="dashboard" title="Security Dashboard" />} />
          <Route path="findings" element={<LastScanRedirect page="findings" title="Findings" />} />
          <Route path="inventory" element={<LastScanRedirect page="inventory" title="Dependency Inventory" />} />
          <Route path="graph" element={<LastScanRedirect page="graph" title="Dependency Graph" />} />
          <Route path="algorithms" element={<LastScanRedirect page="algorithms" title="Algorithm Lab" />} />
          <Route path="reports" element={<LastScanRedirect page="reports" title="Reports" />} />
        </Route>
      </Routes>
    </BrowserRouter>
  )
}
