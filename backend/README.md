# Backend

Backend compuesto por siete aplicaciones FastAPI independientes. Cada servicio
usa únicamente la conexión configurada para su propia base de datos. No se crean
bases de datos, extensiones ni objetos de PostgreSQL desde este backend.

## Requisitos y configuración

- Python 3.13.
- PostgreSQL Azure Flexible Server accesible desde el entorno de ejecución.
- Variables de entorno definidas en `.env` a partir de `.env.example`.

Desde PowerShell, en la carpeta `backend`:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Completa `.env` localmente con las credenciales de las bases existentes. No
compartas ni confirmes ese archivo. Configura `DATABASE_SSLMODE=require` para
mantener SSL con Azure. La aplicación no conecta a la base durante la
importación; las conexiones se abren cuando se consulta `/health/database` o se
usa una dependencia de base de datos.

## Servicios y puertos

Ejecuta cada comando desde `backend` en una terminal independiente:

| Servicio | Base de datos | Puerto | Comando |
| --- | --- | ---: | --- |
| Identidad | `identidad_db` | 8001 | `python -m uvicorn app.services.identidad.main:app --host 127.0.0.1 --port 8001` |
| Catálogo | `catalogo_db` | 8002 | `python -m uvicorn app.services.catalogo.main:app --host 127.0.0.1 --port 8002` |
| Organización | `organizacion_db` | 8003 | `python -m uvicorn app.services.organizacion.main:app --host 127.0.0.1 --port 8003` |
| Compras | `compras_db` | 8004 | `python -m uvicorn app.services.compras.main:app --host 127.0.0.1 --port 8004` |
| Inventarios | `inventarios_db` | 8005 | `python -m uvicorn app.services.inventarios.main:app --host 127.0.0.1 --port 8005` |
| Ventas | `ventas_db` | 8006 | `python -m uvicorn app.services.ventas.main:app --host 127.0.0.1 --port 8006` |
| Reportes | `reportes_db` | 8007 | `python -m uvicorn app.services.reportes.main:app --host 127.0.0.1 --port 8007` |

Cada aplicación publica `GET /health`, `GET /health/database` y Swagger en
`/docs`. La base `reportes_db` sigue apuntando al servidor PostgreSQL de
Organización según la configuración existente.

## Pruebas

Desde `backend`, ejecuta:

```powershell
python -m pytest
```

Las pruebas usan mocks/dependencias sustituidas para no conectarse a Azure ni
escribir en bases reales.

## APIs de negocio implementadas

Todas las rutas de negocio requieren `Authorization: Bearer <token>`. Las únicas
rutas públicas son las de salud y `POST /auth/login`.

| API | Rutas disponibles |
| --- | --- |
| Identidad | `POST /auth/login`, `GET /auth/me`, `POST /auth/password`, `GET /auth/audit`; `GET /employees/job-titles` y CRUD protegido de `/employees` y `/users` (DELETE inactiva, no elimina físicamente). |
| Catálogo | CRUD protegido de `/categories` y `/products` (DELETE inactiva). Los listados aceptan filtros y paginación. |
| Organización | CRUD protegido de `/sedes` y `/warehouses` (DELETE inactiva). Los listados aceptan filtros y paginación. |
| Compras | CRUD protegido de `/suppliers`; lectura de `/product-suppliers`, `/purchase-orders` y `/receipts`; `POST /purchase-orders`, recepción acumulada en `POST /receipts/purchase-orders/{id_orden_compra}` y cancelación de órdenes pendientes. |
| Inventarios | Lectura de `/stock`, alertas en `/stock/alerts`, actualización de mínimos, ajuste absoluto en `POST /stock/adjustments`, creación/consulta de `/transfers`, despacho, recepción acumulada y cancelación de transferencias solicitadas. |
| Ventas | CRUD protegido de `/customers` (DELETE inactiva); creación y consulta de `/orders` y sus detalles; registro de pagos, consulta de `/orders/{id_pedido}/balance`, y solicitud, consulta, aprobación y rechazo de devoluciones. El ruteo distribuye los pedidos por sede y las consultas globales recorren los fragmentos configurados. |

Los filtros de listados admiten paginación con `limit` entre 1 y 100 y `offset`
entre 0 y 100000. Los detalles individuales responden 404 cuando el recurso no
existe. Los endpoints de escritura solo aceptan campos definidos en sus schemas;
las contraseñas se cambian por una ruta separada y se almacenan con Argon2.

### Ejemplos

Inicio de sesión:

```http
POST /auth/login
Content-Type: application/json

{"nombre_usuario":"usuario","password":"contraseña"}
```

Consulta autenticada de productos:

```http
GET /products?estado=activo&id_categoria=2&q=cafe&limit=20&offset=0
Authorization: Bearer <token>
```

Creación de categoría:

```http
POST /categories
Authorization: Bearer <token>
Content-Type: application/json

{"nombre":"Bebidas","descripcion":"Bebidas envasadas","estado":"activo"}
```

Consulta de inventario bajo el mínimo:

```http
GET /stock/alerts?id_sede=1&limit=50
Authorization: Bearer <token>
```

Las referencias entre servicios se validan mediante HTTP, reenviando el JWT del
usuario. Las URLs se configuran con `IDENTIDAD_SERVICE_URL`,
`CATALOGO_SERVICE_URL`, `ORGANIZACION_SERVICE_URL`, `COMPRAS_SERVICE_URL`,
`INVENTARIOS_SERVICE_URL` y `VENTAS_SERVICE_URL`; el timeout se controla con
`SERVICE_HTTP_TIMEOUT_SECONDS`.

Las migraciones `012_identity_job_titles.sql` y
`013_employee_numeric_documents.sql` centralizan los cargos laborales sin
cambiar el campo `empleados.cargo` ni los roles RBAC, y validan que los
documentos de empleados tengan entre 8 y 10 dígitos. La migración de documentos
se aplica después de corregir los documentos de demostración que no cumplan el
formato.

### Límites de consistencia e idempotencia

Las escrituras dentro de cada servicio son transaccionales. El despacho bloquea
la transferencia y las existencias antes de descontar; la recepción de una
transferencia y la recepción de una orden aceptan cantidades acumuladas. Los
ajustes de stock fijan una existencia objetivo, no aplican un delta. Las
operaciones de escritura limitan el bloqueo de filas a 3 segundos y cada
sentencia a 15 segundos; las llamadas HTTP usan
`SERVICE_HTTP_TIMEOUT_SECONDS`.

El pago que completa un pedido solicita el despacho a Inventarios; aprobar una
devolución reintegra los productos en buen estado. Crear un pedido verifica el
stock, pero no lo reserva: el descuento ocurre al completar el pago. Compras
registra la recepción y sus detalles, pero no actualiza automáticamente
Inventarios. En la demostración, el stock recibido se ajustó después mediante
`POST /stock/adjustments`; esta reconciliación manual no es una transacción
atómica con la recepción de Compras.

No hay transacción distribuida entre servicios ni una clave idempotente durable
para todas las escrituras. Un fallo entre servicios puede requerir reconciliar
los registros; los clientes no deben reintentar a ciegas una escritura cuyo
resultado sea ambiguo. Inventarios no tiene un diario de movimientos: los
ajustes fijan la existencia actual, mientras que las transferencias, despachos
de ventas y devoluciones conservan sus propios registros. Los reportes globales
y por sede usan las vistas distribuidas configuradas en `reportes_db`.

## RBAC por sede

El backend incorpora autorización basada en los roles y el `id_sede` incluidos
por el servicio de Identidad en el JWT. Los endpoints validan la sede autenticada
antes de consultar o modificar empleados, usuarios, almacenes, inventarios,
pedidos y vistas de reportes. Los parámetros `id_sede` enviados por el cliente
no sustituyen la sede de la identidad.

Roles preparados en `006_rbac_sede_permissions.sql`:

| Rol | Alcance |
| --- | --- |
| administrador_general | Todas las sedes y configuración global |
| administrador_sede | Únicamente la sede asignada |
| encargado_almacen | Inventario y transferencias de almacenes autorizados |
| empleado_compras | Compras de la sede asignada |
| empleado_ventas | Ventas de la sede asignada |
| empleado_consulta | Solo lectura de información autorizada |

`empleado_compras` y `empleado_ventas` también tienen lectura de empleados de su
propia sede para que los servicios puedan validar al creador de una operación.
`011_site_employee_lookup_for_operations.sql` incorpora esa concesión en
instalaciones existentes; `006_rbac_sede_permissions.sql` la incluye en
instalaciones nuevas.

En la instancia de demostración Azure se aplicaron `006`, `007`, `008`, `010` y
`011`. `009_register_legacy_warehouses.sql` ya estaba aplicado y no se volvió a
ejecutar. Las cinco bodegas legadas 101–105 continúan registradas e inactivas;
sus cinco saldos de inventario se conservaron. Los respaldos se guardan fuera
del repositorio; el volcado actual de Identidad se verificó con `pg_restore`,
pero no se probó una restauración en otro servidor.

## Inicio de sesión para la demostración

Las cuentas de demostración conservan sus identificadores y roles RBAC, pero
sus nombres de usuario ahora corresponden a nombres ficticios de empleados.
Consulta los nombres actuales en el directorio de Usuarios; no se debe inferir
el rol RBAC a partir del cargo laboral ni del nombre de usuario. La contraseña
compartida de demostración se administra fuera del repositorio y no se debe
usar en producción.

La cuenta de administrador general para el acceso inicial al directorio es
`juan.rodriguez` (Juan Sebastián Rodríguez).

La cuenta general y las cuentas por sede mantienen las asignaciones de rol:

| Sede | Nombre | Cuentas |
| ---: | --- | --- |
| 1 | Norte / Bogotá | Administrador de sede, almacén, compras, ventas, consulta |
| 2 | Sur / Cali | Administrador de sede, almacén, compras, ventas, consulta |
| 3 | Centro / Medellín | Administrador de sede, almacén, compras, ventas, consulta |
| 4 | Distribución | Administrador de sede, almacén, compras, ventas, consulta |
| 6 | Catatumbo | Administrador de sede, almacén, compras, ventas, consulta |
| 7 | Occidente / Pereira | Administrador de sede, almacén, compras, ventas, consulta |
| 8 | Oriente / Bucaramanga | Administrador de sede, almacén, compras, ventas, consulta |

Ejemplo para obtener un JWT usando el nombre de usuario que muestra el
directorio:

```http
POST http://127.0.0.1:8001/auth/login
Content-Type: application/json

{"nombre_usuario":"<nombre.de.usuario>","password":"<contraseña-local>"}
```

Envíe el `access_token` devuelto como `Authorization: Bearer <token>` a los
servicios. Cada administrador y empleado conserva el alcance de su sede; solo
`administrador_general` puede consultar reportes globales.

## Datos y flujos verificados en la demostración

- 99 productos activos, 12 categorías activas y 11 proveedores activos (12
  proveedores registrados).
- 16 almacenes activos en las siete sedes, con 320 saldos de demostración
  distribuidos. Hay además un saldo previo en el almacén 4: en total son 321
  registros de inventario activos, con 16 agotados, 44 bajo el mínimo y 261
  suficientes en la última comprobación.
- Se crearon órdenes de compra pendientes, parcialmente recibidas y completas;
  transferencias solicitadas, despachadas y recibidas; pedidos de venta
  pendientes y completados; pagos parciales y completos; y devoluciones
  pendientes, aprobadas y rechazadas.
- El reporte corporativo devuelve las sedes 1, 2, 3, 4, 6, 7 y 8. Los reportes
  de usuarios de las sedes 1 y 8 quedaron limitados a su propia sede.
- Las pruebas funcionales confirmaron que un usuario de Norte recibe 403 al
  consultar o crear operaciones para Sur.
- No se eliminaron bodegas ni eventos de auditoría. Los registros de auditoría
  generados por las operaciones de demostración se conservaron.
