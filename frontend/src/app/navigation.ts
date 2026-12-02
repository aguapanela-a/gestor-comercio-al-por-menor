import {
  ArrowLeftRight,
  Boxes,
  Building2,
  ClipboardList,
  CircleAlert,
  FileBarChart,
  LayoutDashboard,
  Package,
  ShoppingCart,
  Tags,
  Truck,
  Users,
  Warehouse,
  type LucideIcon,
} from 'lucide-react'
import { RBAC_PERMISSIONS } from '../auth/permissions'

export interface NavigationItem {
  label: string
  path: string
  icon: LucideIcon
  permission: string | null
}

export interface NavigationGroup {
  label: string
  items: NavigationItem[]
}

export const navigationGroups: NavigationGroup[] = [
  { label: 'General', items: [{ label: 'Inicio', path: '/', icon: LayoutDashboard, permission: null }] },
  {
    label: 'Identidad',
    items: [
      { label: 'Empleados', path: '/identity/employees', icon: Users, permission: RBAC_PERMISSIONS.employeesRead },
      { label: 'Usuarios', path: '/identity/users', icon: Users, permission: RBAC_PERMISSIONS.usersRead },
      { label: 'Auditorías', path: '/identity/audit', icon: ClipboardList, permission: RBAC_PERMISSIONS.auditRead },
    ],
  },
  {
    label: 'Catálogo',
    items: [
      { label: 'Productos', path: '/catalog/products', icon: Package, permission: RBAC_PERMISSIONS.catalogRead },
      { label: 'Categorías', path: '/catalog/categories', icon: Tags, permission: RBAC_PERMISSIONS.catalogRead },
    ],
  },
  {
    label: 'Organización',
    items: [
      { label: 'Sedes', path: '/organization/sites', icon: Building2, permission: RBAC_PERMISSIONS.organizationRead },
      { label: 'Almacenes', path: '/organization/warehouses', icon: Warehouse, permission: RBAC_PERMISSIONS.organizationRead },
    ],
  },
  {
    label: 'Compras',
    items: [
      { label: 'Proveedores', path: '/purchases/suppliers', icon: Truck, permission: RBAC_PERMISSIONS.purchasesRead },
      { label: 'Productos por proveedor', path: '/purchases/product-suppliers', icon: ClipboardList, permission: RBAC_PERMISSIONS.purchasesRead },
      { label: 'Órdenes de compra', path: '/purchases/orders', icon: ShoppingCart, permission: RBAC_PERMISSIONS.purchasesRead },
      { label: 'Recepciones', path: '/purchases/receipts', icon: ClipboardList, permission: RBAC_PERMISSIONS.purchasesRead },
    ],
  },
  {
    label: 'Inventarios',
    items: [
      { label: 'Existencias', path: '/inventory/stock', icon: Boxes, permission: RBAC_PERMISSIONS.inventoryRead },
      { label: 'Alertas de stock', path: '/inventory/alerts', icon: CircleAlert, permission: RBAC_PERMISSIONS.inventoryRead },
      { label: 'Transferencias', path: '/inventory/transfers', icon: ArrowLeftRight, permission: RBAC_PERMISSIONS.inventoryRead },
    ],
  },
  {
    label: 'Ventas',
    items: [
      { label: 'Clientes', path: '/sales/customers', icon: Users, permission: RBAC_PERMISSIONS.salesRead },
      { label: 'Pedidos', path: '/sales/orders', icon: ShoppingCart, permission: RBAC_PERMISSIONS.salesRead },
      { label: 'Pagos y devoluciones', path: '/sales/returns', icon: ClipboardList, permission: RBAC_PERMISSIONS.salesRead },
    ],
  },
  { label: 'Análisis', items: [{ label: 'Reportes', path: '/reports', icon: FileBarChart, permission: RBAC_PERMISSIONS.reportsRead }] },
]

export function navigationFor(hasPermission: (permission: string) => boolean): NavigationGroup[] {
  return navigationGroups
    .map((group) => ({
      ...group,
      items: group.items.filter((item) =>
        item.permission === null || hasPermission(item.permission),
      ),
    }))
    .filter((group) => group.items.length > 0)
}

export function permissionForPath(path: string): string | null | undefined {
  return navigationGroups
    .flatMap((group) => group.items)
    .find((item) => item.path === path)?.permission
}

export const routeTitles = new Map(
  navigationGroups.flatMap((group) => group.items.map((item) => [item.path, item.label] as const)),
)
