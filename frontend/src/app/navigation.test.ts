import { describe, expect, it } from 'vitest'
import { navigationFor } from './navigation'
import { RBAC_PERMISSIONS as P } from '../auth/permissions'

const allPermissions = new Set(Object.values(P))

const rolePermissions = {
  administradorGeneral: allPermissions,
  administradorSede: new Set([
    P.employeesRead,
    P.employeesManage,
    P.usersRead,
    P.usersManage,
    P.catalogRead,
    P.organizationRead,
    P.warehousesManage,
    P.inventoryRead,
    P.purchasesRead,
    P.purchasesManage,
    P.salesRead,
    P.salesManage,
    P.reportsRead,
  ]),
  encargadoAlmacen: new Set([
    P.catalogRead,
    P.organizationRead,
    P.inventoryRead,
    P.inventoryOperate,
    P.reportsRead,
  ]),
  empleadoCompras: new Set([
    P.catalogRead,
    P.organizationRead,
    P.employeesRead,
    P.purchasesRead,
    P.purchasesManage,
    P.reportsRead,
  ]),
  empleadoVentas: new Set([
    P.catalogRead,
    P.organizationRead,
    P.employeesRead,
    P.inventoryRead,
    P.salesRead,
    P.salesManage,
    P.reportsRead,
  ]),
  empleadoConsulta: new Set([
    P.catalogRead,
    P.organizationRead,
    P.usersRead,
    P.employeesRead,
    P.inventoryRead,
    P.purchasesRead,
    P.salesRead,
    P.reportsRead,
  ]),
  auditor: new Set([
    P.catalogRead,
    P.organizationRead,
    P.usersRead,
    P.employeesRead,
    P.inventoryRead,
    P.purchasesRead,
    P.salesRead,
    P.auditRead,
    P.reportsRead,
  ]),
}

function pathsFor(permissions: Set<string>): string[] {
  return navigationFor((permission) => permissions.has(permission))
    .flatMap((group) => group.items.map((item) => item.path))
    .sort()
}

describe('permission-filtered navigation', () => {
  it('shows all authorized sections for the general administrator', () => {
    expect(pathsFor(rolePermissions.administradorGeneral)).toEqual([
      '/',
      '/catalog/categories',
      '/catalog/products',
      '/identity/audit',
      '/identity/employees',
      '/identity/users',
      '/inventory/alerts',
      '/inventory/stock',
      '/inventory/transfers',
      '/organization/sites',
      '/organization/warehouses',
      '/purchases/orders',
      '/purchases/product-suppliers',
      '/purchases/receipts',
      '/purchases/suppliers',
      '/reports',
      '/sales/customers',
      '/sales/orders',
      '/sales/returns',
    ])
  })

  it.each([
    ['administradorSede', rolePermissions.administradorSede, [
      '/',
      '/catalog/categories',
      '/catalog/products',
      '/identity/employees',
      '/identity/users',
      '/inventory/alerts',
      '/inventory/stock',
      '/inventory/transfers',
      '/organization/sites',
      '/organization/warehouses',
      '/purchases/orders',
      '/purchases/product-suppliers',
      '/purchases/receipts',
      '/purchases/suppliers',
      '/reports',
      '/sales/customers',
      '/sales/orders',
      '/sales/returns',
    ]],
    ['encargadoAlmacen', rolePermissions.encargadoAlmacen, [
      '/',
      '/catalog/categories',
      '/catalog/products',
      '/inventory/alerts',
      '/inventory/stock',
      '/inventory/transfers',
      '/organization/sites',
      '/organization/warehouses',
      '/reports',
    ]],
    ['empleadoCompras', rolePermissions.empleadoCompras, [
      '/',
      '/catalog/categories',
      '/catalog/products',
      '/identity/employees',
      '/organization/sites',
      '/organization/warehouses',
      '/purchases/orders',
      '/purchases/product-suppliers',
      '/purchases/receipts',
      '/purchases/suppliers',
      '/reports',
    ]],
    ['empleadoVentas', rolePermissions.empleadoVentas, [
      '/',
      '/catalog/categories',
      '/catalog/products',
      '/identity/employees',
      '/inventory/alerts',
      '/inventory/stock',
      '/inventory/transfers',
      '/organization/sites',
      '/organization/warehouses',
      '/reports',
      '/sales/customers',
      '/sales/orders',
      '/sales/returns',
    ]],
    ['empleadoConsulta', rolePermissions.empleadoConsulta, [
      '/',
      '/catalog/categories',
      '/catalog/products',
      '/identity/employees',
      '/identity/users',
      '/inventory/alerts',
      '/inventory/stock',
      '/inventory/transfers',
      '/organization/sites',
      '/organization/warehouses',
      '/purchases/orders',
      '/purchases/product-suppliers',
      '/purchases/receipts',
      '/purchases/suppliers',
      '/reports',
      '/sales/customers',
      '/sales/orders',
      '/sales/returns',
    ]],
    ['auditor', rolePermissions.auditor, [
      '/',
      '/catalog/categories',
      '/catalog/products',
      '/identity/audit',
      '/identity/employees',
      '/identity/users',
      '/inventory/alerts',
      '/inventory/stock',
      '/inventory/transfers',
      '/organization/sites',
      '/organization/warehouses',
      '/purchases/orders',
      '/purchases/product-suppliers',
      '/purchases/receipts',
      '/purchases/suppliers',
      '/reports',
      '/sales/customers',
      '/sales/orders',
      '/sales/returns',
    ]],
  ] as const)(
    'filters sections for %s using only its supplied permission codes',
    (_role, permissions, expectedPaths) => {
      expect(pathsFor(permissions)).toEqual(expectedPaths)
    },
  )

  it('fails closed when no permission codes are supplied', () => {
    expect(pathsFor(new Set())).toEqual(['/'])
  })
})
