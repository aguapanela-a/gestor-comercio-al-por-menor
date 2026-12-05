import { cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { RBAC_PERMISSIONS as P } from '../../auth/permissions'
import { InventoryPage } from './InventoryPage'

const { mockGet, mockCatalogGet, mockOrganizationGet, mockHasPermission } = vi.hoisted(() => ({
  mockGet: vi.fn(),
  mockCatalogGet: vi.fn(),
  mockOrganizationGet: vi.fn(),
  mockHasPermission: vi.fn(),
}))

vi.mock('../../lib/api', () => ({
  api: {
    inventarios: { get: mockGet },
    catalogo: { get: mockCatalogGet },
    organizacion: { get: mockOrganizationGet },
  },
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
  mockCatalogGet.mockReset()
  mockCatalogGet.mockResolvedValue({ data: [] })
  mockOrganizationGet.mockReset()
  mockOrganizationGet.mockResolvedValue({ data: [] })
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

  it.each(['stock', 'alerts'] as const)(
    'shows the catalog name and matching ID in %s',
    async (view) => {
      mockGet.mockResolvedValue({
        data: [{
          id_producto: 42,
          id_sede: 1,
          id_almacen: 3,
          existencia_actual: 8,
          stock_minimo: 2,
        }],
      })
      mockCatalogGet.mockResolvedValue({
        data: [{ id_producto: 42, nombre: 'Café molido', sku: 'CAF-42', estado: 'activo' }],
      })

      render(
        <MemoryRouter>
          <InventoryPage view={view} />
        </MemoryRouter>,
      )

      const productId = await screen.findByText('ID: 42')
      const row = productId.closest('tr')
      expect(row).not.toBeNull()
      expect(within(row as HTMLElement).getByText('Café molido')).toBeTruthy()
    },
  )

  it('resolves transfer detail and receipt products by their catalog IDs', async () => {
    mockHasPermission.mockReturnValue(true)
    mockGet.mockImplementation((path: string) => Promise.resolve({
      data: path === '/transfers'
        ? [{
            id_transferencia: 21,
            id_almacen_origen: 4,
            id_almacen_destino: 6,
            fecha_solicitud: '2026-01-02',
            fecha_despacho: null,
            estado: 'despachada',
          }]
        : [
              { id_transferencia: 21, id_producto: '110', cantidad_enviada: 5, cantidad_recibida: 2 },
              { id_transferencia: 21, id_producto: 111, cantidad_enviada: 3, cantidad_recibida: 0 },
          ],
    }))
    mockCatalogGet.mockResolvedValue({
      data: [
          { id_producto: '111', nombre: 'Café molido', sku: 'CAF-111', estado: 'activo' },
          { id_producto: 110, nombre: 'Arroz Diana 500 g', sku: 'ARR-110', estado: 'activo' },
      ],
    })

    render(
      <MemoryRouter>
        <InventoryPage view="transfers" />
      </MemoryRouter>,
    )

    fireEvent.click(await screen.findByRole('button', { name: 'Ver detalle' }))
    const riceName = await screen.findByText('Arroz Diana 500 g')
    const riceRow = riceName.closest('tr')
    expect(riceRow).not.toBeNull()
    expect(within(riceRow as HTMLElement).getByText('ID: 110')).toBeTruthy()
    const coffeeName = screen.getByText('Café molido')
    const coffeeRow = coffeeName.closest('tr')
    expect(coffeeRow).not.toBeNull()
    expect(within(coffeeRow as HTMLElement).getByText('ID: 111')).toBeTruthy()

    fireEvent.click(screen.getByRole('button', { name: 'Registrar recepción' }))
    const riceReceiptName = await screen.findByText('Arroz Diana 500 g')
    expect(riceReceiptName.parentElement?.parentElement?.textContent).toContain('ID: 110')
    expect(riceReceiptName.parentElement?.parentElement?.textContent).toContain('Enviado 5')
  })

  it.each(['stock', 'alerts'] as const)(
    'paginates the catalog and matches string IDs for products 110–112 in %s',
    async (view) => {
      mockGet.mockResolvedValue({
        data: [110, 111, 112].map((id) => ({
          id_producto: String(id),
          id_sede: 1,
          id_almacen: 3,
          existencia_actual: 8,
          stock_minimo: 2,
        })),
      })
      mockCatalogGet.mockImplementation((_path: string, options?: {
        params?: { estado?: string; offset?: number }
      }) => {
        const params = options?.params
        if (params?.offset === undefined) return Promise.resolve({ data: [] })
        if (params.estado === 'inactivo') return Promise.resolve({ data: [] })
        if (params.offset === 0) {
          return Promise.resolve({
            data: Array.from({ length: 100 }, (_, index) => ({
              id_producto: index + 1,
              nombre: `Producto ${index + 1}`,
              sku: `SKU-${index + 1}`,
              estado: 'activo',
            })),
          })
        }
        return Promise.resolve({
          data: [
            { id_producto: '110', nombre: 'Arroz Diana 500 g', sku: 'ARR-110', estado: 'activo' },
            { id_producto: 111, nombre: 'Café molido', sku: 'CAF-111', estado: 'activo' },
            { id_producto: '112', nombre: 'Lenteja roja', sku: 'LEN-112', estado: 'activo' },
          ],
        })
      })

      render(
        <MemoryRouter>
          <InventoryPage view={view} />
        </MemoryRouter>,
      )

      for (const [id, name] of [
        [110, 'Arroz Diana 500 g'],
        [111, 'Café molido'],
        [112, 'Lenteja roja'],
      ] as const) {
        const idNode = await screen.findByText(`ID: ${id}`)
        const row = idNode.closest('tr')
        expect(row).not.toBeNull()
        expect(within(row as HTMLElement).getByText(name)).toBeTruthy()
      }

      expect(mockCatalogGet).toHaveBeenCalledWith('/products', {
        params: { estado: 'activo', limit: 100, offset: 100 },
      })
      expect(mockCatalogGet).not.toHaveBeenCalledWith('/products/110')
    },
  )

  it('keeps the product ID visible when catalog lookup cannot find a product', async () => {
    mockGet.mockResolvedValue({
      data: [{
        id_producto: 999,
        id_sede: 1,
        id_almacen: 3,
        existencia_actual: 0,
        stock_minimo: 2,
      }],
    })
    mockCatalogGet.mockImplementation((path: string) => {
      if (path === '/products') return Promise.resolve({ data: [] })
      return Promise.reject(new Error('Product not found'))
    })

    render(
      <MemoryRouter>
        <InventoryPage view="stock" />
      </MemoryRouter>,
    )

    const fallbackName = await screen.findByText('Nombre no disponible')
    const row = fallbackName.closest('tr')
    expect(row).not.toBeNull()
    expect(within(row as HTMLElement).getByText('ID: 999')).toBeTruthy()
    expect(mockCatalogGet).not.toHaveBeenCalledWith('/products/999')
  })

  it('resolves inactive products in one catalog list request before detail lookups', async () => {
    mockGet.mockResolvedValue({
      data: [{
        id_producto: 7,
        id_sede: 1,
        id_almacen: 3,
        existencia_actual: 1,
        stock_minimo: 2,
      }],
    })
    mockCatalogGet.mockImplementation((_path: string, options?: { params?: { estado?: string } }) =>
      Promise.resolve({
        data: options?.params?.estado === 'inactivo'
          ? [{ id_producto: 7, nombre: 'Producto descontinuado', sku: 'OLD-7', estado: 'inactivo' }]
          : [],
      }),
    )

    render(
      <MemoryRouter>
        <InventoryPage view="alerts" />
      </MemoryRouter>,
    )

    const productId = await screen.findByText('ID: 7')
    const row = productId.closest('tr')
    expect(row).not.toBeNull()
    expect(within(row as HTMLElement).getByText('Producto descontinuado')).toBeTruthy()
    expect(mockCatalogGet).toHaveBeenCalledTimes(2)
    expect(mockCatalogGet).not.toHaveBeenCalledWith('/products/7')
  })

  it('normalizes IDs returned by the exact lookup when catalog listing is unavailable', async () => {
    mockGet.mockResolvedValue({
      data: [{
        id_producto: 250,
        id_sede: 1,
        id_almacen: 3,
        existencia_actual: 1,
        stock_minimo: 2,
      }],
    })
    mockCatalogGet.mockImplementation((path: string, options?: { params?: { offset?: number } }) => {
      if (path === '/products' && options?.params?.offset === undefined) {
        return Promise.resolve({ data: [] })
      }
      if (path === '/products') return Promise.reject(new Error('Catalog listing unavailable'))
      if (path === '/products/250') {
        return Promise.resolve({
          data: { id_producto: '250', nombre: 'Producto detallado', sku: 'DET-250', estado: 'inactivo' },
        })
      }
      return Promise.reject(new Error('Product not found'))
    })

    render(
      <MemoryRouter>
        <InventoryPage view="stock" />
      </MemoryRouter>,
    )

    const idNode = await screen.findByText('ID: 250')
    const row = idNode.closest('tr')
    expect(row).not.toBeNull()
    expect(within(row as HTMLElement).getByText('Producto detallado')).toBeTruthy()
  })
})
