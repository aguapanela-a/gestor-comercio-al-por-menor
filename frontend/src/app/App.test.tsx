import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { App } from './App'

const authState = vi.hoisted(() => ({ value: {} as Record<string, unknown> }))

vi.mock('../auth/AuthProvider', () => ({
  useAuth: () => authState.value,
}))

vi.mock('../features/home/HomePage', () => ({
  HomePage: () => <div>Inicio permitido</div>,
}))

vi.mock('../features/resources/ResourcePage', () => ({
  ResourcePage: ({ resourceKey }: { resourceKey: string }) => <div>Recurso: {resourceKey}</div>,
}))

vi.mock('../features/audit/AuditPage', () => ({
  AuditPage: () => <div>Contenido de auditoría</div>,
}))

vi.mock('../features/auth/LoginPage', () => ({
  LoginPage: () => <div>Inicio de sesión</div>,
}))

vi.mock('../features/operations/InventoryPage', () => ({
  InventoryPage: () => <div>Inventario</div>,
}))

vi.mock('../features/operations/PurchasesPage', () => ({
  PurchasesPage: () => <div>Compras</div>,
}))

vi.mock('../features/operations/SalesPage', () => ({
  SalesPage: () => <div>Ventas</div>,
}))

vi.mock('../features/reports/ReportsPage', () => ({
  ReportsPage: () => <div>Reportes</div>,
}))

function renderAt(path: string) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <App />
    </MemoryRouter>,
  )
}

describe('permission-protected routes', () => {
  beforeEach(() => {
    authState.value = {
      ready: true,
      token: 'valid-session',
      user: { nombre_completo: 'Usuario de prueba', nombre_usuario: 'usuario' },
      logout: vi.fn(),
      hasPermission: () => false,
    }
  })

  it('does not render protected routes while permissions are loading', () => {
    authState.value = {
      ...authState.value,
      ready: false,
      token: 'valid-session',
    }

    renderAt('/identity/audit')

    expect(screen.getByText('Verificando sesión…')).toBeTruthy()
    expect(screen.queryByText('Contenido de auditoría')).toBeNull()
    expect(screen.queryByRole('navigation')).toBeNull()
  })

  it('redirects an unauthorized direct URL to the permitted home page', () => {
    renderAt('/identity/audit')

    expect(screen.getByText('Inicio permitido')).toBeTruthy()
    expect(screen.queryByText('Contenido de auditoría')).toBeNull()
    expect(screen.queryByRole('link', { name: 'Auditorías' })).toBeNull()
  })

  it('redirects protected direct URLs to login after the session is cleared', () => {
    authState.value = {
      ...authState.value,
      token: null,
    }

    renderAt('/identity/audit')

    expect(screen.getByText('Inicio de sesión')).toBeTruthy()
    expect(screen.queryByText('Contenido de auditoría')).toBeNull()
  })

  it('renders a route when its exact Identity permission is present', () => {
    authState.value = {
      ...authState.value,
      hasPermission: (permission: string) => permission === 'auditoria.consultar',
    }

    renderAt('/identity/audit')

    expect(screen.getByText('Contenido de auditoría')).toBeTruthy()
    expect(screen.getByRole('link', { name: 'Auditorías' })).toBeTruthy()
  })
})
