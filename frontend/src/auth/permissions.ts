export const RBAC_PERMISSIONS = {
  employeesRead: 'empleados.consultar_sede',
  employeesManage: 'empleados.administrar_sede',
  usersRead: 'usuarios.consultar_sede',
  usersManage: 'usuarios.administrar',
  rolesManage: 'roles.modificar',
  auditRead: 'auditoria.consultar',
  catalogRead: 'catalogo.consultar',
  catalogManage: 'catalogo.administrar',
  organizationRead: 'organizacion.consultar',
  organizationManage: 'organizacion.administrar',
  warehousesManage: 'almacenes.administrar_sede',
  purchasesRead: 'compras.consultar_sede',
  purchasesManage: 'compras.gestionar_sede',
  inventoryRead: 'inventarios.consultar_sede',
  inventoryOperate: 'inventarios.operar_almacen',
  salesRead: 'ventas.consultar_sede',
  salesManage: 'ventas.gestionar_sede',
  reportsRead: 'reportes.sede',
} as const

export type RbacPermission = typeof RBAC_PERMISSIONS[keyof typeof RBAC_PERMISSIONS]

export function permissionsFromToken(token: string | null): string[] {
  if (!token) return []

  try {
    const encodedPayload = token.split('.')[1]
    if (!encodedPayload) return []
    const base64 = encodedPayload.replace(/-/g, '+').replace(/_/g, '/')
    const padded = base64.padEnd(Math.ceil(base64.length / 4) * 4, '=')
    const binary = atob(padded)
    const bytes = Uint8Array.from(binary, (character) => character.charCodeAt(0))
    const payload: unknown = JSON.parse(new TextDecoder().decode(bytes))
    if (payload === null || typeof payload !== 'object') return []
    if (
      'roles' in payload
      && Array.isArray(payload.roles)
      && payload.roles.includes('administrador_general')
    ) return ['*']
    if (!('permissions' in payload)) return []
    const permissions = payload.permissions
    return Array.isArray(permissions)
      ? [...new Set(permissions.filter((permission): permission is string =>
        typeof permission === 'string' && permission.length > 0,
      ))]
      : []
  } catch {
    return []
  }
}
