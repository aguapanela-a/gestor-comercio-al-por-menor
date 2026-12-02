BEGIN;

CREATE TABLE IF NOT EXISTS identidad.permisos_aplicacion (
    id_permiso SMALLINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    codigo VARCHAR(80) NOT NULL UNIQUE,
    descripcion VARCHAR(200)
);

CREATE TABLE IF NOT EXISTS identidad.roles_permisos (
    id_rol SMALLINT NOT NULL,
    id_permiso SMALLINT NOT NULL,
    asignado_en TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT roles_permisos_pk PRIMARY KEY (id_rol, id_permiso),
    CONSTRAINT roles_permisos_rol_fk
        FOREIGN KEY (id_rol)
        REFERENCES identidad.roles_aplicacion (id_rol)
        ON DELETE RESTRICT,
    CONSTRAINT roles_permisos_permiso_fk
        FOREIGN KEY (id_permiso)
        REFERENCES identidad.permisos_aplicacion (id_permiso)
        ON DELETE RESTRICT
);

INSERT INTO identidad.roles_aplicacion (codigo)
VALUES
    ('administrador_general'),
    ('administrador_sede'),
    ('encargado_almacen'),
    ('empleado_compras'),
    ('empleado_ventas'),
    ('empleado_consulta')
ON CONFLICT (codigo) DO NOTHING;

INSERT INTO identidad.permisos_aplicacion (codigo, descripcion)
VALUES
    ('catalogo.consultar', 'Consultar categorías y productos'),
    ('catalogo.administrar', 'Administrar categorías y productos'),
    ('organizacion.consultar', 'Consultar sedes y almacenes autorizados'),
    ('usuarios.administrar', 'Crear, modificar y desactivar usuarios'),
    ('usuarios.consultar_sede', 'Consultar usuarios de la sede asignada'),
    ('empleados.consultar_sede', 'Consultar empleados de la sede asignada'),
    ('empleados.administrar_sede', 'Administrar empleados de la sede asignada'),
    ('roles.modificar', 'Modificar roles y permisos'),
    ('organizacion.administrar', 'Administrar sedes y almacenes'),
    ('almacenes.administrar_sede', 'Administrar almacenes de la sede asignada'),
    ('inventarios.consultar_sede', 'Consultar inventario autorizado por sede'),
    ('inventarios.operar_almacen', 'Registrar operaciones de inventario autorizadas'),
    ('compras.consultar_sede', 'Consultar compras de la sede asignada'),
    ('compras.gestionar_sede', 'Gestionar compras autorizadas de la sede'),
    ('ventas.consultar_sede', 'Consultar ventas de la sede asignada'),
    ('ventas.gestionar_sede', 'Gestionar ventas autorizadas de la sede'),
    ('auditoria.consultar', 'Consultar eventos de auditoría autorizados'),
    ('reportes.global', 'Consultar reportes globales'),
    ('reportes.sede', 'Consultar reportes de la sede asignada')
ON CONFLICT (codigo) DO NOTHING;

INSERT INTO identidad.roles_permisos (id_rol, id_permiso)
SELECT role.id_rol, permission.id_permiso
FROM identidad.roles_aplicacion AS role
JOIN identidad.permisos_aplicacion AS permission
  ON (
      (role.codigo = 'administrador_general')
      OR (role.codigo = 'administrador_sede' AND permission.codigo IN (
          'catalogo.consultar',
          'organizacion.consultar',
          'usuarios.consultar_sede',
          'usuarios.administrar',
          'empleados.consultar_sede',
          'empleados.administrar_sede',
          'almacenes.administrar_sede',
          'inventarios.consultar_sede',
          'compras.gestionar_sede',
          'compras.consultar_sede',
          'ventas.gestionar_sede',
          'ventas.consultar_sede',
          'reportes.sede'
      ))
      OR (role.codigo = 'administrador' AND permission.codigo IN (
          'catalogo.consultar',
          'organizacion.consultar',
          'usuarios.consultar_sede',
          'usuarios.administrar',
          'empleados.consultar_sede',
          'empleados.administrar_sede',
          'almacenes.administrar_sede',
          'inventarios.consultar_sede',
          'compras.gestionar_sede',
          'compras.consultar_sede',
          'ventas.gestionar_sede',
          'ventas.consultar_sede',
          'reportes.sede'
      ))
      OR (role.codigo = 'encargado_almacen' AND permission.codigo IN (
          'catalogo.consultar',
          'organizacion.consultar',
          'inventarios.consultar_sede',
          'inventarios.operar_almacen',
          'reportes.sede'
      ))
      OR (role.codigo = 'empleado_compras' AND permission.codigo IN (
          'catalogo.consultar',
          'organizacion.consultar',
          'empleados.consultar_sede',
          'compras.consultar_sede',
          'compras.gestionar_sede',
          'reportes.sede'
      ))
      OR (role.codigo = 'empleado_ventas' AND permission.codigo IN (
          'catalogo.consultar',
          'organizacion.consultar',
          'empleados.consultar_sede',
          'ventas.consultar_sede',
          'ventas.gestionar_sede',
          'inventarios.consultar_sede',
          'reportes.sede'
      ))
      OR (role.codigo = 'empleado_consulta' AND permission.codigo IN (
          'catalogo.consultar',
          'organizacion.consultar',
          'usuarios.consultar_sede',
          'empleados.consultar_sede',
          'inventarios.consultar_sede',
          'compras.consultar_sede',
          'ventas.consultar_sede',
          'reportes.sede'
      ))
      OR (role.codigo = 'auditor' AND permission.codigo IN (
          'catalogo.consultar',
          'organizacion.consultar',
          'usuarios.consultar_sede',
          'empleados.consultar_sede',
          'inventarios.consultar_sede',
          'compras.consultar_sede',
          'ventas.consultar_sede',
          'auditoria.consultar',
          'reportes.sede'
      ))
  )
ON CONFLICT (id_rol, id_permiso) DO NOTHING;

COMMIT;
