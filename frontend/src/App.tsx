import React from 'react'
import { BrowserRouter, Route, Routes } from 'react-router-dom'
import { Layout } from './components/Layout'
import { AlertsPage } from './pages/AlertsPage'
import { AuditDetailsPage } from './pages/AuditDetailsPage'
import { CallExplorerPage } from './pages/CallExplorerPage'
import { DashboardPage } from './pages/DashboardPage'
import { PerformancePage } from './pages/PerformancePage'
import { PolicyManagementPage } from './pages/PolicyManagementPage'

export const App: React.FC = () => {
  return (
    <BrowserRouter>
      <Layout>
        <Routes>
          <Route path="/" element={<DashboardPage />} />
          <Route path="/calls" element={<CallExplorerPage />} />
          <Route path="/audits/:auditId" element={<AuditDetailsPage />} />
          <Route path="/policies" element={<PolicyManagementPage />} />
          <Route path="/alerts" element={<AlertsPage />} />
          <Route path="/performance" element={<PerformancePage />} />
        </Routes>
      </Layout>
    </BrowserRouter>
  )
}

export default App
