import { cleanup, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { RBAC_PERMISSIONS as P } from '../../auth/permissions'
import { InventoryPage } from './InventoryPage'

const { mockGet, mockHasPermission } = vi.hoisted(() => ({
  mockGet: vi.fn(),
  mockHasPermission: vi.fn(),
}))

vi.mock('../../lib/api', () => ({
  api: { inventarios: { get: mockGet } },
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
      id_transferencia: 21,
      id_almacen_origen: 4,
      id_almacen_destino: 6,
      fecha_solicitud: '2026-01-02',
      fecha_despacho: null,
      estado: 'solicitada',
    }],
  })
  mockHasPermission.mockImplementation((permission: string) =>
    permission === P.inventoryRead,
  )
})

describe('InventoryPage permissions', () => {
  it('keeps transfer details but hides transfer mutation actions for read-only access', async () => {
    render(
      <MemoryRouter>
        <InventoryPage view="transfers" />
      </MemoryRouter>,
    )

    expect(await screen.findByRole('button', { name: 'Ver detalle' })).toBeTruthy()
    expect(screen.queryByRole('button', { name: 'Nueva transferencia' })).toBeNull()
    expect(screen.queryByRole('button', { name: 'Despachar' })).toBeNull()
    expect(screen.queryByRole('button', { name: 'Cancelar' })).toBeNull()
    expect(mockHasPermission).toHaveBeenCalledWith(P.inventoryOperate)
  })
})
