BEGIN;

INSERT INTO identidad.roles_aplicacion (codigo)
VALUES ('administrador_sede')
ON CONFLICT (codigo) DO NOTHING;

INSERT INTO identidad.usuarios_roles (id_usuario, id_rol)
SELECT legacy_assignment.id_usuario, site_role.id_rol
FROM identidad.usuarios_roles AS legacy_assignment
JOIN identidad.roles_aplicacion AS legacy_role
  ON legacy_role.id_rol = legacy_assignment.id_rol
CROSS JOIN identidad.roles_aplicacion AS site_role
WHERE legacy_role.codigo = 'administrador'
  AND site_role.codigo = 'administrador_sede'
ON CONFLICT (id_usuario, id_rol) DO NOTHING;

DELETE FROM identidad.usuarios_roles AS legacy_assignment
USING identidad.roles_aplicacion AS legacy_role
WHERE legacy_role.id_rol = legacy_assignment.id_rol
  AND legacy_role.codigo = 'administrador';

DELETE FROM identidad.roles_permisos AS role_permission
USING identidad.roles_aplicacion AS legacy_role
WHERE legacy_role.id_rol = role_permission.id_rol
  AND legacy_role.codigo = 'administrador';

DELETE FROM identidad.roles_aplicacion
WHERE codigo = 'administrador';

COMMIT;
