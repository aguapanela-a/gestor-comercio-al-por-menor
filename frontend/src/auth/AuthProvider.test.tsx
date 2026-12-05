import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { StrictMode } from 'react'
import { MemoryRouter, useLocation, useNavigate } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { AuthProvider, useAuth } from './AuthProvider'
import { permissionsFromToken, RBAC_PERMISSIONS as P } from './permissions'

const { mockGet, mockPost } = vi.hoisted(() => ({
  mockGet: vi.fn(),
  mockPost: vi.fn(),
}))

vi.mock('../lib/api', () => ({
  api: { identidad: { get: mockGet, post: mockPost } },
  errorMessage: (error: unknown) => error instanceof Error ? error.message : 'Error',
  TOKEN_KEY: 'retail.access-token',
  USER_KEY: 'retail.user',
}))

function makeToken(permissions?: string[], roles: string[] = []) {
  const claims: { permissions?: string[]; roles: string[] } = { roles }
  if (permissions !== undefined) claims.permissions = permissions
  const payload = btoa(JSON.stringify(claims))
    .replace(/=/g, '')
    .replace(/\+/g, '-')
    .replace(/\//g, '_')
  return `header.${payload}.signature`
}

function PermissionProbe() {
  const { hasPermission, login, logout } = useAuth()
  return (
    <div>
      <span>{hasPermission(P.catalogManage) ? 'Catálogo permitido' : 'Catálogo oculto'}</span>
      <span>{hasPermission(P.salesRead) ? 'Ventas permitidas' : 'Ventas ocultas'}</span>
      <button onClick={() => void login('admin', 'password')}>Entrar como administrador</button>
      <button onClick={() => void login('ventas', 'password')}>Cambiar a ventas</button>
      <button onClick={logout}>Cerrar sesión</button>
    </div>
  )
}

function SessionProbe() {
  const { ready, token, hasPermission } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  return (
    <div>
      <span>{ready ? 'Sesión lista' : 'Verificando sesión'}</span>
      <span>{token ? 'Sesión activa' : 'Sesión cerrada'}</span>
      <span>{hasPermission(P.salesRead) ? 'Ventas permitidas' : 'Ventas ocultas'}</span>
      <span>{location.pathname}</span>
      <button onClick={() => navigate('/otra-seccion')}>Cambiar sección</button>
    </div>
  )
}

describe('AuthProvider permission state', () => {
  afterEach(cleanup)

  beforeEach(() => {
    sessionStorage.clear()
    mockGet.mockReset()
    mockPost.mockReset()
    mockGet.mockResolvedValue({
      data: {
        id_usuario: 1,
        id_empleado: 1,
        nombre_usuario: 'sesion-verificada',
        nombre_completo: 'Usuario de prueba',
        cargo: 'Prueba',
        id_sede: 1,
        correo: null,
      },
    })
    mockPost.mockImplementation((_path: string, body: { nombre_usuario: string }) => ({
      data: {
        access_token: makeToken(body.nombre_usuario === 'admin' ? [P.catalogManage] : [P.salesRead]),
        user: {
          id_usuario: 1,
          id_empleado: 1,
          nombre_usuario: body.nombre_usuario,
          nombre_completo: 'Usuario de prueba',
          cargo: 'Prueba',
          id_sede: 1,
        },
      },
    }))
  })

  it('updates permissions on account change and clears them on logout', async () => {
    render(
      <MemoryRouter>
        <AuthProvider>
          <PermissionProbe />
        </AuthProvider>
      </MemoryRouter>,
    )

    await waitFor(() => expect(screen.getByText('Catálogo oculto')).toBeTruthy())
    fireEvent.click(screen.getByRole('button', { name: 'Entrar como administrador' }))
    await waitFor(() => expect(screen.getByText('Catálogo permitido')).toBeTruthy())
    expect(screen.getByText('Ventas ocultas')).toBeTruthy()
    expect(mockGet).not.toHaveBeenCalled()

    fireEvent.click(screen.getByRole('button', { name: 'Cambiar a ventas' }))
    await waitFor(() => expect(screen.getByText('Ventas permitidas')).toBeTruthy())
    expect(screen.getByText('Catálogo oculto')).toBeTruthy()
    expect(mockGet).not.toHaveBeenCalled()

    fireEvent.click(screen.getByRole('button', { name: 'Cerrar sesión' }))
    await waitFor(() => expect(screen.getByText('Ventas ocultas')).toBeTruthy())
    expect(screen.getByText('Catálogo oculto')).toBeTruthy()
    expect(sessionStorage.getItem('retail.access-token')).toBeNull()
    expect(sessionStorage.getItem('retail.user')).toBeNull()
  })

  it('denies access when a token has no usable permissions claim', () => {
    expect(permissionsFromToken(null)).toEqual([])
    expect(permissionsFromToken('invalid.token.value')).toEqual([])
    expect(permissionsFromToken(makeToken([]))).toEqual([])
  })

  it('honors the backend general-administrator role when permissions are empty', async () => {
    sessionStorage.setItem('retail.access-token', makeToken([], ['administrador_general']))
    sessionStorage.setItem('retail.user', JSON.stringify({
      id_usuario: 1,
      id_empleado: 1,
      nombre_usuario: 'administrador',
      nombre_completo: 'Administradora',
      cargo: 'Gerente general',
      id_sede: 1,
    }))

    render(
      <MemoryRouter>
        <AuthProvider>
          <SessionProbe />
        </AuthProvider>
      </MemoryRouter>,
    )

    await screen.findByText('Sesión lista')
    expect(screen.getByText('Ventas permitidas')).toBeTruthy()
    expect(permissionsFromToken(makeToken([], ['administrador_general']))).toEqual(['*'])
  })

  it('hydrates a stored legacy session from the effective permissions returned by the backend', async () => {
    sessionStorage.setItem('retail.access-token', makeToken(undefined, ['empleado_ventas']))
    sessionStorage.setItem('retail.user', JSON.stringify({
      id_usuario: 2,
      id_empleado: 2,
      nombre_usuario: 'maria.cardenas',
      nombre_completo: 'María Fernanda Cárdenas Ruiz',
      cargo: 'Gerente General',
      id_sede: 3,
    }))
    mockGet.mockResolvedValue({
      data: {
        id_usuario: 2,
        id_empleado: 2,
        nombre_usuario: 'maria.cardenas',
        nombre_completo: 'María Fernanda Cárdenas Ruiz',
        cargo: 'Gerente General',
        id_sede: 3,
        correo: 'maria.cardenas@example.test',
        roles: ['empleado_ventas'],
        permissions: [P.salesRead],
      },
    })

    render(
      <MemoryRouter>
        <AuthProvider>
          <SessionProbe />
        </AuthProvider>
      </MemoryRouter>,
    )

    await screen.findByText('Sesión lista')
    expect(screen.getByText('Ventas permitidas')).toBeTruthy()
  })

  it('does not grant access when the backend reports an empty permission list', async () => {
    sessionStorage.setItem('retail.access-token', makeToken(undefined, ['empleado_ventas']))
    sessionStorage.setItem('retail.user', JSON.stringify({
      id_usuario: 1,
      id_empleado: 1,
      nombre_usuario: 'sin-permisos',
      nombre_completo: 'Usuario sin permisos',
      cargo: 'Prueba',
      id_sede: 1,
    }))
    mockGet.mockResolvedValue({
      data: {
        id_usuario: 1,
        id_empleado: 1,
        nombre_usuario: 'sin-permisos',
        nombre_completo: 'Usuario sin permisos',
        cargo: 'Prueba',
        id_sede: 1,
        correo: null,
        roles: ['empleado_ventas'],
        permissions: [],
      },
    })

    render(
      <MemoryRouter>
        <AuthProvider>
          <SessionProbe />
        </AuthProvider>
      </MemoryRouter>,
    )

    await screen.findByText('Sesión lista')
    expect(screen.getByText('Ventas ocultas')).toBeTruthy()
  })

  it('verifies a stored session once, reuses it across navigation, and verifies again after remount', async () => {
    sessionStorage.setItem('retail.access-token', makeToken([P.salesRead]))
    sessionStorage.setItem('retail.user', JSON.stringify({
      id_usuario: 1,
      id_empleado: 1,
      nombre_usuario: 'usuario',
      nombre_completo: 'Usuario de prueba',
      cargo: 'Prueba',
      id_sede: 1,
    }))

    const renderSession = () => render(
      <StrictMode>
        <MemoryRouter>
          <AuthProvider>
            <SessionProbe />
          </AuthProvider>
        </MemoryRouter>
      </StrictMode>,
    )

    const firstMount = renderSession()
    await screen.findByText('Sesión lista')
    expect(mockGet).toHaveBeenCalledTimes(1)
    expect(screen.getByText('Ventas permitidas')).toBeTruthy()

    fireEvent.click(screen.getByRole('button', { name: 'Cambiar sección' }))
    expect(screen.getByText('/otra-seccion')).toBeTruthy()
    expect(screen.queryByText('Verificando sesión')).toBeNull()
    expect(mockGet).toHaveBeenCalledTimes(1)

    firstMount.unmount()
    renderSession()
    await waitFor(() => expect(mockGet).toHaveBeenCalledTimes(2))
    await screen.findByText('Sesión lista')
  })

  it('clears an invalid stored session and its permissions', async () => {
    sessionStorage.setItem('retail.access-token', 'invalid.token')
    sessionStorage.setItem('retail.user', JSON.stringify({ nombre_usuario: 'usuario' }))
    mockGet.mockRejectedValue(new Error('Sesión inválida'))

    render(
      <MemoryRouter>
        <AuthProvider>
          <SessionProbe />
        </AuthProvider>
      </MemoryRouter>,
    )

    await screen.findByText('Sesión cerrada')
    expect(screen.getByText('Ventas ocultas')).toBeTruthy()
    expect(sessionStorage.getItem('retail.access-token')).toBeNull()
    expect(sessionStorage.getItem('retail.user')).toBeNull()
    expect(mockGet).toHaveBeenCalledTimes(1)
  })
})
