BEGIN;

INSERT INTO identidad.roles_permisos (id_rol, id_permiso)
SELECT role.id_rol, permission.id_permiso
FROM identidad.roles_aplicacion AS role
JOIN identidad.permisos_aplicacion AS permission
  ON permission.codigo = 'empleados.consultar_sede'
WHERE role.codigo IN ('empleado_compras', 'empleado_ventas')
ON CONFLICT (id_rol, id_permiso) DO NOTHING;

COMMIT;
