import { cleanup, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { RBAC_PERMISSIONS as P } from '../../auth/permissions'
import { ResourcePage } from './ResourcePage'

const { mockGet, mockHasPermission } = vi.hoisted(() => ({
  mockGet: vi.fn(),
  mockHasPermission: vi.fn(),
}))

vi.mock('../../lib/api', () => ({
  api: { catalogo: { get: mockGet } },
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
      id_producto: 10,
      sku: 'SKU-10',
      nombre: 'Producto de prueba',
      id_categoria: 2,
      precio_lista: 100,
      unidad_medida: 'unidad',
      estado: 'activo',
    }],
  })
  mockHasPermission.mockImplementation((permission: string) =>
    permission === P.catalogRead,
  )
})

describe('ResourcePage permission actions', () => {
  it('keeps read access but hides create, edit, and deactivate controls without write permission', async () => {
    render(
      <MemoryRouter>
        <ResourcePage resourceKey="products" />
      </MemoryRouter>,
    )

    expect(await screen.findByText('SKU-10')).toBeTruthy()
    expect(screen.queryByRole('button', { name: 'Nuevo producto' })).toBeNull()
    expect(screen.queryByRole('button', { name: 'Editar producto' })).toBeNull()
    expect(screen.queryByRole('button', { name: 'Inactivar producto' })).toBeNull()
    expect(mockHasPermission).toHaveBeenCalledWith(P.catalogManage)
  })
})
