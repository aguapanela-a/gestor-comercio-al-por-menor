import { cleanup, render, screen, waitFor, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { HomePage } from './HomePage'

const { mockGet, mockHasPermission } = vi.hoisted(() => ({
  mockGet: vi.fn(),
  mockHasPermission: vi.fn(),
}))

vi.mock('../../lib/api', () => {
  const serviceNames = ['identidad', 'catalogo', 'organizacion', 'compras', 'inventarios', 'ventas', 'reportes']
  const clients = Object.fromEntries(serviceNames.map((service) => [
    service,
    { get: (path: string, options: unknown) => mockGet(service, path, options) },
  ]))
  return {
    api: clients,
    serviceUrl: (service: string) => service === 'reportes'
      ? 'https://reportes-api.gentlepebble-7ee5dbfb.mexicocentral.azurecontainerapps.io'
      : `http://127.0.0.1/${service}`,
  }
})

vi.mock('../../auth/AuthProvider', () => ({
  useAuth: () => ({
    user: { nombre_completo: 'Auditor de prueba' },
    hasPermission: mockHasPermission,
  }),
}))

afterEach(cleanup)

beforeEach(() => {
  mockGet.mockReset()
  mockGet.mockResolvedValue({ data: { status: 'running' } })
  mockHasPermission.mockReset()
  mockHasPermission.mockReturnValue(true)
})

function renderHome() {
  return render(
    <MemoryRouter>
      <HomePage />
    </MemoryRouter>,
  )
}

describe('HomePage service health', () => {
  it('checks report service health without requesting its permission-protected catalog', async () => {
    renderHome()

    const reportRow = screen.getByText('Reportes').closest('.service-row') as HTMLElement
    await waitFor(() => expect(within(reportRow).getByText('Conectado')).toBeTruthy())
    expect(within(reportRow).getByText(/reportes-api\.gentlepebble/)).toBeTruthy()
    expect(mockGet).toHaveBeenCalledWith('reportes', '/health', { timeout: 3500 })
  })

  it('shows not available when the Reports endpoint actually fails', async () => {
    mockGet.mockImplementation((service: string) => (
      service === 'reportes'
        ? Promise.reject(new Error('API no disponible'))
        : Promise.resolve({ data: { status: 'running' } })
    ))

    renderHome()

    const reportRow = screen.getByText('Reportes').closest('.service-row') as HTMLElement
    await waitFor(() => {
      expect(within(reportRow).getByText('No disponible')).toBeTruthy()
    })
  })

  it('shows only quick links allowed by the identity permission claims', () => {
    mockHasPermission.mockImplementation((permission: string) => permission === 'catalogo.consultar')

    renderHome()

    expect(screen.getByRole('link', { name: /Consultar productos/ })).toBeTruthy()
    expect(screen.queryByRole('link', { name: /Revisar existencias/ })).toBeNull()
    expect(screen.queryByRole('link', { name: /Crear pedido/ })).toBeNull()
    expect(screen.queryByRole('link', { name: /Directorio de equipo/ })).toBeNull()
  })
})
