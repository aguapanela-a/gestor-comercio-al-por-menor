import type { ReactNode } from 'react'
import { LoaderCircle } from 'lucide-react'
import { Navigate, Route, Routes } from 'react-router-dom'
import { useAuth } from '../auth/AuthProvider'
import { LoginPage } from '../features/auth/LoginPage'
import { AuditPage } from '../features/audit/AuditPage'
import { HomePage } from '../features/home/HomePage'
import { ResourcePage } from '../features/resources/ResourcePage'
import { InventoryPage } from '../features/operations/InventoryPage'
import { PurchasesPage } from '../features/operations/PurchasesPage'
import { SalesPage } from '../features/operations/SalesPage'
import { PrivateLayout } from '../layouts/PrivateLayout'
import { ReportsPage } from '../features/reports/ReportsPage'
import { permissionForPath } from './navigation'

function PrivateRoutes() {
  const { token, ready } = useAuth()
  if (!ready) {
    return <div className="app-loading"><LoaderCircle size={24} className="spin" /><span>Verificando sesión…</span></div>
  }
  if (!token) return <Navigate to="/login" replace />
  return <PrivateLayout />
}

function PermissionRoute({ path, children }: { path: string; children: ReactNode }) {
  const { hasPermission, ready } = useAuth()
  const permission = permissionForPath(path)
  if (!ready || !permission || !hasPermission(permission)) {
    return <Navigate to="/" replace />
  }
  return children
}

export function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route element={<PrivateRoutes />}>
        <Route index element={<HomePage />} />
        <Route path="/identity/employees" element={<PermissionRoute path="/identity/employees"><ResourcePage resourceKey="employees" /></PermissionRoute>} />
        <Route path="/identity/users" element={<PermissionRoute path="/identity/users"><ResourcePage resourceKey="users" /></PermissionRoute>} />
        <Route path="/identity/audit" element={<PermissionRoute path="/identity/audit"><AuditPage /></PermissionRoute>} />
        <Route path="/catalog/products" element={<PermissionRoute path="/catalog/products"><ResourcePage resourceKey="products" /></PermissionRoute>} />
        <Route path="/catalog/categories" element={<PermissionRoute path="/catalog/categories"><ResourcePage resourceKey="categories" /></PermissionRoute>} />
        <Route path="/organization/sites" element={<PermissionRoute path="/organization/sites"><ResourcePage resourceKey="sites" /></PermissionRoute>} />
        <Route path="/organization/warehouses" element={<PermissionRoute path="/organization/warehouses"><ResourcePage resourceKey="warehouses" /></PermissionRoute>} />
        <Route path="/purchases/suppliers" element={<PermissionRoute path="/purchases/suppliers"><ResourcePage resourceKey="suppliers" /></PermissionRoute>} />
        <Route path="/purchases/product-suppliers" element={<PermissionRoute path="/purchases/product-suppliers"><ResourcePage resourceKey="productSuppliers" /></PermissionRoute>} />
        <Route path="/purchases/orders" element={<PermissionRoute path="/purchases/orders"><PurchasesPage view="orders" /></PermissionRoute>} />
        <Route path="/purchases/receipts" element={<PermissionRoute path="/purchases/receipts"><PurchasesPage view="receipts" /></PermissionRoute>} />
        <Route path="/inventory/stock" element={<PermissionRoute path="/inventory/stock"><InventoryPage view="stock" /></PermissionRoute>} />
        <Route path="/inventory/alerts" element={<PermissionRoute path="/inventory/alerts"><InventoryPage view="alerts" /></PermissionRoute>} />
        <Route path="/inventory/transfers" element={<PermissionRoute path="/inventory/transfers"><InventoryPage view="transfers" /></PermissionRoute>} />
        <Route path="/sales/customers" element={<PermissionRoute path="/sales/customers"><ResourcePage resourceKey="customers" /></PermissionRoute>} />
        <Route path="/sales/orders" element={<PermissionRoute path="/sales/orders"><SalesPage view="orders" /></PermissionRoute>} />
        <Route path="/sales/returns" element={<PermissionRoute path="/sales/returns"><SalesPage view="returns" /></PermissionRoute>} />
        <Route path="/reports" element={<PermissionRoute path="/reports"><ReportsPage /></PermissionRoute>} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  )
}

