import { cleanup, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { RBAC_PERMISSIONS as P } from '../../auth/permissions'
import { PurchasesPage } from './PurchasesPage'

const { mockGet, mockHasPermission } = vi.hoisted(() => ({
  mockGet: vi.fn(),
  mockHasPermission: vi.fn(),
}))

vi.mock('../../lib/api', () => ({
  api: { compras: { get: mockGet } },
  errorMessage: () => 'Error',
}))

vi.mock('../../auth/AuthProvider', () => ({
  useAuth: () => ({ hasPermission: mockHasPermission }),
}))

afterEach(cleanup)

beforeEach(() => {
  mockGet.mockReset()
  mockGet.mockResolvedValue({
    data: [{
      id_orden_compra: 15,
      id_proveedor: 3,
      id_almacen_destino: 4,
      fecha_orden: '2026-01-02',
      fecha_estimada: '2026-01-10',
      estado: 'pendiente',
    }],
  })
  mockHasPermission.mockImplementation((permission: string) =>
    permission === P.purchasesRead,
  )
})

describe('PurchasesPage permissions', () => {
  it('keeps order details but hides order creation, receipt, and cancellation actions for read-only access', async () => {
    render(
      <MemoryRouter>
        <PurchasesPage />
      </MemoryRouter>,
    )

    expect(await screen.findByRole('button', { name: 'Ver detalle' })).toBeTruthy()
    expect(screen.queryByRole('button', { name: 'Nueva orden' })).toBeNull()
    expect(screen.queryByRole('button', { name: 'Registrar recepción' })).toBeNull()
    expect(screen.queryByRole('button', { name: 'Cancelar orden' })).toBeNull()
  })
})
