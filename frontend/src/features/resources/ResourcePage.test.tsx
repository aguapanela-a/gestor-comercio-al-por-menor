import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { RBAC_PERMISSIONS as P } from '../../auth/permissions'
import { ResourcePage } from './ResourcePage'

const { mockGet, mockPost, mockPatch, mockPut, mockHasPermission } = vi.hoisted(() => ({
  mockGet: vi.fn(),
  mockPost: vi.fn(),
  mockPatch: vi.fn(),
  mockPut: vi.fn(),
  mockHasPermission: vi.fn(),
}))

vi.mock('../../lib/api', () => ({
  api: {
    catalogo: { get: mockGet },
    identidad: { get: mockGet, post: mockPost, patch: mockPatch, put: mockPut },
    organizacion: { get: mockGet },
  },
  errorMessage: () => 'Error',
}))

vi.mock('../../auth/AuthProvider', () => ({
  useAuth: () => ({ hasPermission: mockHasPermission }),
}))

afterEach(cleanup)

beforeEach(() => {
  mockGet.mockReset()
  mockPost.mockReset()
  mockPatch.mockReset()
  mockPut.mockReset()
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

  it('loads job titles for create and edit and preselects the current title', async () => {
    const employee = {
      id_empleado: 4,
      id_sede: 1,
      num_documento: '10293847',
      nombre_completo: 'María Fernanda Torres',
      cargo: 'Jefa de tienda',
      correo: null,
      estado: 'activo',
    }
    mockGet.mockImplementation((path: string) => {
      if (path === '/employees') return Promise.resolve({ data: [employee] })
      if (path === '/employees/job-titles') {
        return Promise.resolve({ data: [{ cargo: 'Jefa de tienda' }, { cargo: 'Asesora de ventas' }] })
      }
      if (path === '/sedes') return Promise.resolve({ data: [{ id_sede: 1, nombre: 'Bogotá' }] })
      return Promise.resolve({ data: [] })
    })
    mockHasPermission.mockImplementation((permission: string) =>
      permission === P.employeesRead || permission === P.employeesManage,
    )

    render(
      <MemoryRouter>
        <ResourcePage resourceKey="employees" />
      </MemoryRouter>,
    )

    expect(await screen.findByText('María Fernanda Torres')).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: 'Nuevo empleado' }))
    const createCargo = await screen.findByRole('combobox', { name: /Cargo/ })
    expect(createCargo.querySelector('option')?.textContent).toBe('Seleccione un cargo')
    expect(Array.from(createCargo.querySelectorAll('option')).map((option) => option.textContent)).toEqual([
      'Seleccione un cargo',
      'Jefa de tienda',
      'Asesora de ventas',
    ])
    const document = screen.getByLabelText(/Número de documento/)
    expect(document.getAttribute('pattern')).toBe('[0-9]{8,10}')
    fireEvent.click(screen.getByRole('button', { name: 'Cancelar' }))

    fireEvent.click(screen.getByRole('button', { name: 'Editar empleado' }))
    const editCargo = await screen.findByRole('combobox', { name: /Cargo/ })
    expect((editCargo as HTMLSelectElement).value).toBe('Jefa de tienda')
    expect(Array.from(editCargo.querySelectorAll('option')).map((option) => option.textContent)).toContain('Asesora de ventas')
  })

  it('omits user state on create and allows changing it on edit', async () => {
    const user = {
      id_usuario: 9,
      id_empleado: 4,
      nombre_usuario: 'maria.torres',
      estado: 'activo',
      roles: ['empleado_consulta'],
    }
    mockGet.mockImplementation((path: string) => {
      if (path === '/users') return Promise.resolve({ data: [user] })
      if (path === '/employees') {
        return Promise.resolve({ data: [{ id_empleado: 4, nombre_completo: 'María Fernanda Torres' }] })
      }
      return Promise.resolve({ data: [] })
    })
    mockPost.mockResolvedValue({})
    mockPatch.mockResolvedValue({})
    mockHasPermission.mockImplementation((permission: string) =>
      permission === P.usersRead || permission === P.usersManage,
    )

    render(
      <MemoryRouter>
        <ResourcePage resourceKey="users" />
      </MemoryRouter>,
    )

    expect(await screen.findByText('maria.torres')).toBeTruthy()
    expect(screen.getByText('Empleado Consulta')).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: 'Nuevo usuario' }))
    let dialog = screen.getByRole('dialog')
    expect(dialog.querySelector('select[name="estado"]')).toBeNull()
    await within(dialog).findByRole('option', { name: 'María Fernanda Torres' })
    fireEvent.change(dialog.querySelector('select[name="id_empleado"]')!, { target: { value: '4' } })
    fireEvent.change(dialog.querySelector('input[name="nombre_usuario"]')!, { target: { value: 'nuevo.usuario' } })
    fireEvent.change(dialog.querySelector('input[name="password"]')!, { target: { value: 'password123' } })
    fireEvent.click(within(dialog).getByRole('button', { name: 'Crear' }))

    await waitFor(() => expect(mockPost).toHaveBeenCalledWith('/users', {
      id_empleado: 4,
      nombre_usuario: 'nuevo.usuario',
      password: 'password123',
    }))

    fireEvent.click(screen.getByRole('button', { name: 'Editar usuario' }))
    dialog = screen.getByRole('dialog')
    const state = dialog.querySelector('select[name="estado"]')!
    fireEvent.change(state, { target: { value: 'inactivo' } })
    fireEvent.click(within(dialog).getByRole('button', { name: 'Guardar cambios' }))

    await waitFor(() => expect(mockPatch).toHaveBeenCalledWith('/users/9', {
      nombre_usuario: 'maria.torres',
      estado: 'inactivo',
    }))
  })

  it('assigns a selected role when creating a user and supports changing it', async () => {
    const user = {
      id_usuario: 9,
      id_empleado: 4,
      nombre_usuario: 'maria.torres',
      estado: 'activo',
      roles: ['empleado_ventas'],
    }
    mockGet.mockImplementation((path: string) => {
      if (path === '/users') return Promise.resolve({ data: [user] })
      if (path === '/users/roles') {
        return Promise.resolve({ data: [
          { role_code: 'empleado_ventas' },
          { role_code: 'empleado_consulta' },
        ] })
      }
      if (path === '/employees') {
        return Promise.resolve({ data: [{ id_empleado: 4, nombre_completo: 'María Fernanda Torres' }] })
      }
      return Promise.resolve({ data: [] })
    })
    mockPost.mockResolvedValue({})
    mockPut.mockResolvedValue({})
    mockHasPermission.mockImplementation((permission: string) =>
      permission === P.usersRead || permission === P.usersManage || permission === P.rolesManage,
    )

    render(
      <MemoryRouter>
        <ResourcePage resourceKey="users" />
      </MemoryRouter>,
    )

    expect(await screen.findByText('Empleado Ventas')).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: 'Nuevo usuario' }))
    let dialog = screen.getByRole('dialog')
    await within(dialog).findByRole('option', { name: 'empleado_ventas' })
    fireEvent.change(dialog.querySelector('select[name="id_empleado"]')!, { target: { value: '4' } })
    fireEvent.change(dialog.querySelector('input[name="nombre_usuario"]')!, { target: { value: 'nuevo.usuario' } })
    fireEvent.change(dialog.querySelector('input[name="password"]')!, { target: { value: 'password123' } })
    fireEvent.change(dialog.querySelector('select[name="role_code"]')!, { target: { value: 'empleado_ventas' } })
    fireEvent.click(within(dialog).getByRole('button', { name: 'Crear' }))

    await waitFor(() => expect(mockPost).toHaveBeenCalledWith('/users', {
      id_empleado: 4,
      nombre_usuario: 'nuevo.usuario',
      password: 'password123',
      role_code: 'empleado_ventas',
    }))

    fireEvent.click(screen.getByRole('button', { name: 'Cambiar rol de usuario' }))
    dialog = screen.getByRole('dialog')
    await within(dialog).findByRole('option', { name: 'empleado_consulta' })
    fireEvent.change(dialog.querySelector('select[name="role_code"]')!, { target: { value: 'empleado_consulta' } })
    fireEvent.click(within(dialog).getByRole('button', { name: 'Guardar rol' }))

    await waitFor(() => expect(mockPut).toHaveBeenCalledWith('/users/9/role', {
      role_code: 'empleado_consulta',
    }))
  })
})
