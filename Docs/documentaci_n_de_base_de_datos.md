# Scripts SQL DDL

**Integrantes**

- Erick Santiago Buitrago Peña - 20221020072
- Dairo Alejandro Nestiel Muñoz - 20231020025

---

## Despliegue en Azure

Cada una de las bases de datos está desplegada en un recurso **Azure Database for PostgreSQL flexible server** de Azure, y todos los recursos pertenecen a un mismo grupo de recursos. Se habilitó acceso público de forma **temporal** únicamente para ejecutar los scripts desde las máquinas locales y realizar las demostraciones. Una vez finalizada esta etapa, cada base de datos solo podrá ser accedida desde la API del microservicio correspondiente.

| Microservicio | Servidor | Base de datos |
|---|---|---|
| Catálogo | `catalogo-db-server` | `catalogo_db` |
| Organización | `organizacion-db-server` | `organizacion_db` |
| Compras | `compras-db-server` | `compras_db` |
| Inventarios | `inventarios-db-server` | `inventarios_db` |
| Ventas | `ventas-db-server` | `ventas_db` |
| Identidad | `identidad-db-server` | `identidad_db` |

Cada microservicio crea y utiliza un esquema con el mismo nombre de su base de datos sin el sufijo `_db` (`catalogo`, `organizacion`, `compras`, `inventarios`, `ventas` e `identidad`), y todos los objetos de los scripts (tablas, particiones y vistas) están calificados con su esquema. A continuación se documenta la creación de la base de datos de cada microservicio: una breve descripción, la creación del esquema y las tablas (DDL) y las vistas y consultas de verificación.

---

## 1. Catálogo (`catalogo`)

> Gestiona la metadata maestra del producto: qué vende la empresa, cómo se clasifica y en qué unidad se mide.

### 1.1 Creación de tablas (DDL)

Se crea el esquema `catalogo` con dos tablas: `categorias` y `productos`. Cada tabla usa una columna de identidad como llave primaria, y `productos` referencia a `categorias` mediante una llave foránea. Se aplican restricciones `UNIQUE` (nombre de categoría y SKU) y `CHECK` (estados válidos y precio de lista no negativo) para proteger la integridad de los datos.

```sql
--- creacion de tablas catalogo ---
CREATE SCHEMA IF NOT EXISTS catalogo;

CREATE TABLE IF NOT EXISTS catalogo.categorias (
    id_categoria INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    nombre       VARCHAR(80)  NOT NULL UNIQUE,
    descripcion  VARCHAR(200),
    estado       VARCHAR(10)  NOT NULL DEFAULT 'activo' CHECK (estado IN ('activo','inactivo'))
);

CREATE TABLE IF NOT EXISTS catalogo.productos (
    id_producto   INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sku           VARCHAR(30)  NOT NULL UNIQUE,
    nombre        VARCHAR(120) NOT NULL,
    id_categoria  INTEGER      NOT NULL REFERENCES catalogo.categorias (id_categoria),
    unidad_medida VARCHAR(20)  NOT NULL,
    precio_lista  NUMERIC(12,2) NOT NULL CHECK (precio_lista >= 0),
    estado        VARCHAR(10)  NOT NULL CHECK (estado IN ('activo','inactivo'))
);
```

### 1.2 Vistas y consultas

**Conteos.** Muestra cuántas filas hay en `categorias` y `productos`, y cuántos productos están activos e inactivos.

```sql
--- vistas catalogo ----

-- Conteos
SELECT 'categorias' AS tabla, count(*) AS filas FROM catalogo.categorias
UNION ALL SELECT 'productos', count(*) FROM catalogo.productos
UNION ALL SELECT 'productos activos', count(*) FROM catalogo.productos WHERE estado = 'activo'
UNION ALL SELECT 'productos inactivos', count(*) FROM catalogo.productos WHERE estado = 'inactivo';
```

**Productos por categoría.** Lista cada categoría con la cantidad de productos que contiene, incluidas las que aún no tienen ninguno.

```sql
-- Productos por categoría.

SELECT c.id_categoria, c.nombre, count(p.id_producto) AS productos
FROM catalogo.categorias c LEFT JOIN catalogo.productos p ON p.id_categoria = c.id_categoria
GROUP BY c.id_categoria, c.nombre ORDER BY c.id_categoria;
```

**Productos usados por compras e inventarios.** Muestra id, SKU, nombre y precio de lista de los productos 101 a 105.

```sql
-- Productos que ya usan compras e inventarios
SELECT id_producto, sku, nombre, precio_lista FROM catalogo.productos
WHERE id_producto IN (101, 102, 103, 104, 105) ORDER BY id_producto;
```

**Productos inactivos.** Lista el id, el SKU y el nombre de los productos con estado `inactivo`.

```sql
-- Productos inactivos
SELECT id_producto, sku, nombre FROM catalogo.productos WHERE estado = 'inactivo' ORDER BY id_producto;
```

---

## 2. Organización (`organizacion`)

> Administra la infraestructura física y logística: las sedes comerciales, el centro de distribución y los almacenes o bodegas de cada sede.

### 2.1 Creación de tablas (DDL)

Se crea el esquema `organizacion` dentro de una transacción (`BEGIN`/`COMMIT`) con dos tablas: `sedes`, con nombre único, ciudad, dirección y tipo (`comercial` o `distribucion`), y `almacenes`, que pertenece a una sede mediante llave foránea. Cada almacén tiene un tipo (`principal`, `venta` o `recepcion`), la pareja sede–nombre es única y los estados y tipos se controlan con restricciones `CHECK`.

```sql
---___ creacion de tablas organizacion ---
BEGIN;
CREATE SCHEMA IF NOT EXISTS organizacion;

CREATE TABLE IF NOT EXISTS organizacion.sedes (
    id_sede   INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    nombre    VARCHAR(80)  NOT NULL UNIQUE,
    ciudad    VARCHAR(60)  NOT NULL,
    direccion VARCHAR(120) NOT NULL,
    tipo_sede VARCHAR(15)  NOT NULL CHECK (tipo_sede IN ('comercial','distribucion')),
    estado    VARCHAR(10)  NOT NULL CHECK (estado IN ('activo','inactivo'))
);

CREATE TABLE IF NOT EXISTS organizacion.almacenes (
    id_almacen   INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    id_sede      INTEGER      NOT NULL REFERENCES organizacion.sedes (id_sede),
    nombre       VARCHAR(80)  NOT NULL,
    tipo_almacen VARCHAR(20)  NOT NULL CHECK (tipo_almacen IN ('principal','venta','recepcion')),
    estado       VARCHAR(10)  NOT NULL CHECK (estado IN ('activo','inactivo')),
    UNIQUE (id_sede, nombre)
);
COMMIT;
```

### 2.2 Vistas y consultas

**Conteos.** Muestra cuántas filas hay en `sedes` y en `almacenes`.

```sql
-- pruebas de consultas organziacion ---

-- Conteos
SELECT 'sedes' AS tabla, count(*) AS filas FROM organizacion.sedes
UNION ALL SELECT 'almacenes', count(*) FROM organizacion.almacenes;
```

**Almacenes por sede.** Lista cada sede con su tipo y los almacenes que le pertenecen (id, nombre y tipo de almacén).

```sql
-- Almacenes por sede
SELECT s.id_sede, s.nombre AS sede, s.tipo_sede, a.id_almacen, a.nombre AS almacen, a.tipo_almacen
FROM organizacion.sedes s JOIN organizacion.almacenes a ON a.id_sede = s.id_sede
ORDER BY s.id_sede, a.id_almacen;
```

**Almacenes usados por compras e inventarios.** Muestra id, nombre y ciudad de los almacenes 1, 2 y 3.

```sql
-- Almacenes que ya usan compras e inventarios
SELECT a.id_almacen, a.nombre, s.ciudad
FROM organizacion.almacenes a JOIN organizacion.sedes s ON s.id_sede = a.id_sede
WHERE a.id_almacen IN (1, 2, 3) ORDER BY a.id_almacen;
```

---

## 3. Compras (`compras`)

> Gobierna el ciclo de abastecimiento: proveedores, costos de referencia, órdenes de compra hacia los almacenes y registro histórico de recepciones parciales o totales.

### 3.1 Creación de tablas (DDL)

Se crea el esquema `compras` y seis tablas: `proveedores`, `ordenes_compra`, `recepciones_compra` y las tablas de rompimiento `producto_proveedor`, `detalle_orden_compra` y `detalle_recepcion`. Las relaciones internas usan llaves foráneas con nombre, mientras que `id_producto`, `id_almacen_destino` y `id_empleado_creador` son referencias lógicas a catalogo, organizacion e identidad. Se incluyen restricciones `CHECK` para estados, cantidades positivas y costos no negativos.

```sql
-- CREACIÓN DEL ESQUEMA Y DE LAS TABLAS
CREATE SCHEMA IF NOT EXISTS compras;


-- Proveedores
CREATE TABLE compras.proveedores (
    id_proveedor   INT          GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    identificacion VARCHAR(20)  NOT NULL CONSTRAINT id_unico UNIQUE,
    razon_social   VARCHAR(100) NOT NULL CONSTRAINT razon_unica UNIQUE,
    ciudad         VARCHAR(50)  NOT NULL,
    correo         VARCHAR(100) NOT NULL,
    telefono       VARCHAR(20)  NOT NULL,
    estado         VARCHAR(10)  NOT NULL DEFAULT 'activo' CHECK (estado IN ('activo', 'inactivo'))
);


-- Órdenes de compra
CREATE TABLE compras.ordenes_compra (
    id_orden_compra     INT         GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    id_proveedor        INT         NOT NULL CONSTRAINT fk_orden_proveedor REFERENCES compras.proveedores (id_proveedor),
    id_almacen_destino  INT         NOT NULL,   -- FKL a organizacion.almacenes (almacén de recepción)
    id_empleado_creador INT         NOT NULL,   -- FKL a identidad.empleados (comprador)
    fecha_orden         TIMESTAMP   NOT NULL DEFAULT CURRENT_TIMESTAMP,
    fecha_estimada      DATE        NOT NULL,
    estado              VARCHAR(20) NOT NULL DEFAULT 'pendiente'
        CHECK (estado IN (
            'pendiente',
            'recibida_parcial',
            'completada',
            'cancelada'
        ))
);


-- Recepciones de compra
CREATE TABLE compras.recepciones_compra (
    id_recepcion    INT         GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    id_orden_compra INT         NOT NULL CONSTRAINT fk_recepcion_orden REFERENCES compras.ordenes_compra (id_orden_compra),
    fecha_recepcion TIMESTAMP   NOT NULL DEFAULT CURRENT_TIMESTAMP,
    estado          VARCHAR(20) NOT NULL DEFAULT 'procesada'
        CHECK (estado IN ('procesada', 'anulada'))
);


-- Tabla de rompimiento: producto_proveedor
CREATE TABLE compras.producto_proveedor (
    id_producto        INT            NOT NULL,   -- FKL a catalogo.productos
    id_proveedor       INT            NOT NULL CONSTRAINT fk_prodprov_proveedor REFERENCES compras.proveedores (id_proveedor),
    costo_referencia   NUMERIC(12, 2) NOT NULL CHECK (costo_referencia >= 0),
    plazo_entrega_dias INT            NOT NULL CHECK (plazo_entrega_dias >= 0),
    estado             VARCHAR(10)    NOT NULL DEFAULT 'activo' CHECK (estado IN ('activo', 'inactivo')),
    PRIMARY KEY (id_producto, id_proveedor)
);


-- Tabla de rompimiento: detalle_orden_compra
CREATE TABLE compras.detalle_orden_compra (
    id_orden_compra     INT            NOT NULL CONSTRAINT fk_detalleord_orden REFERENCES compras.ordenes_compra (id_orden_compra),
    id_producto         INT            NOT NULL,   -- FKL a catalogo.productos
    cantidad_solicitada INT            NOT NULL CHECK (cantidad_solicitada > 0),
    costo_unitario      NUMERIC(12, 2) NOT NULL CHECK (costo_unitario >= 0),
    PRIMARY KEY (id_orden_compra, id_producto)
);


-- Tabla de rompimiento: detalle_recepcion
CREATE TABLE compras.detalle_recepcion (
    id_recepcion      INT NOT NULL CONSTRAINT fk_detallerec_recepcion REFERENCES compras.recepciones_compra (id_recepcion),
    id_producto       INT NOT NULL,   -- FKL a catalogo.productos
    cantidad_recibida INT NOT NULL CHECK (cantidad_recibida > 0),
    PRIMARY KEY (id_recepcion, id_producto)
);
```

### 3.2 Vistas y consultas

**`v_resumen_cumplimiento_ordenes`.** Muestra, por cada orden de compra, el proveedor, las unidades y el valor solicitados, las unidades recibidas en recepciones procesadas y el porcentaje de cumplimiento.

```sql
--- vistas de prueba --- compras

--  v_resumen_cumplimiento_ordenes
CREATE OR REPLACE VIEW compras.v_resumen_cumplimiento_ordenes AS
SELECT
    oc.id_orden_compra,
    oc.fecha_orden,
    oc.fecha_estimada,
    oc.estado AS estado_orden,
    p.id_proveedor,
    p.razon_social AS proveedor,
    p.ciudad AS ciudad_proveedor,
    oc.id_almacen_destino,
    COALESCE(SUM(doc.cantidad_solicitada), 0) AS total_unidades_solicitadas,
    COALESCE(SUM(doc.cantidad_solicitada * doc.costo_unitario), 0.00) AS valor_total_orden,
    COALESCE(SUM(dr.cantidad_recibida), 0) AS total_unidades_recibidas,
    ROUND(
        CASE
            WHEN SUM(doc.cantidad_solicitada) > 0
                THEN (
                    COALESCE(SUM(dr.cantidad_recibida), 0)::NUMERIC
                    / SUM(doc.cantidad_solicitada)::NUMERIC
                ) * 100.0
            ELSE 0.00
        END,
        2
    ) AS porcentaje_cumplimiento
FROM compras.ordenes_compra oc
JOIN compras.proveedores p
    ON oc.id_proveedor = p.id_proveedor
LEFT JOIN compras.detalle_orden_compra doc
    ON oc.id_orden_compra = doc.id_orden_compra
LEFT JOIN compras.recepciones_compra rc
    ON oc.id_orden_compra = rc.id_orden_compra
    AND rc.estado = 'procesada'
LEFT JOIN compras.detalle_recepcion dr
    ON rc.id_recepcion = dr.id_recepcion
    AND doc.id_producto = dr.id_producto
GROUP BY
    oc.id_orden_compra,
    oc.fecha_orden,
    oc.fecha_estimada,
    oc.estado,
    p.id_proveedor,
    p.razon_social,
    p.ciudad,
    oc.id_almacen_destino;
```

**`v_catalogo_costos_proveedores`.** Muestra, para los proveedores activos, los productos que ofrecen con su costo de referencia, plazo de entrega, estado de la oferta y el total de órdenes históricas.

```sql
-- v_catalogo_costos_proveedores
CREATE OR REPLACE VIEW compras.v_catalogo_costos_proveedores AS
SELECT
    p.id_proveedor,
    p.identificacion,
    p.razon_social,
    p.ciudad,
    pp.id_producto,
    pp.costo_referencia,
    pp.plazo_entrega_dias,
    pp.estado AS estado_oferta_producto,
    COUNT(DISTINCT oc.id_orden_compra) AS total_ordenes_historicas
FROM compras.proveedores p
JOIN compras.producto_proveedor pp
    ON p.id_proveedor = pp.id_proveedor
LEFT JOIN compras.ordenes_compra oc
    ON p.id_proveedor = oc.id_proveedor
WHERE p.estado = 'activo'
GROUP BY
    p.id_proveedor,
    p.identificacion,
    p.razon_social,
    p.ciudad,
    pp.id_producto,
    pp.costo_referencia,
    pp.plazo_entrega_dias,
    pp.estado;
```

---

## 4. Inventarios (`inventarios`)

> Controla la existencia física por almacén y sede, el stock mínimo y el movimiento de mercancía entre almacenes mediante transferencias.

### 4.1 Creación de tablas (DDL)

Se crea el esquema `inventarios` con tres tablas. `inventarios` es la tabla madre particionada por lista según `id_sede`, con una partición para cada sede (Norte, Sur, Centro y Centro de Distribución Nacional) y una partición `DEFAULT` para sedes no mapeadas; por eso su llave primaria incluye `id_sede`. `transferencias` registra los movimientos entre almacenes y `detalle_transferencia` los productos trasladados, con restricciones `CHECK` que impiden existencias negativas, cantidades no positivas y transferencias con el mismo almacén de origen y destino.

```sql
-- CREACIÓN DEL ESQUEMA Y DE LAS TABLAS
CREATE SCHEMA IF NOT EXISTS inventarios;


-- 1. INVENTARIOS (Existencias de productos por almacén) - Tabla madre particionada por LISTA (id_sede)
CREATE TABLE inventarios.inventarios (
    id_sede             INT        NOT NULL,   -- Clave de partición (FKL a organizacion.sedes)
    id_almacen          INT        NOT NULL,   -- FKL a organizacion.almacenes
    id_producto         INT        NOT NULL,   -- FKL a catalogo.productos
    existencia_actual   INT        NOT NULL DEFAULT 0
        CONSTRAINT chk_existencia_no_negativa CHECK (existencia_actual >= 0),
    stock_minimo        INT        NOT NULL DEFAULT 10
        CONSTRAINT chk_stock_min_no_negativo  CHECK (stock_minimo >= 0),
    fecha_actualizacion TIMESTAMP  NOT NULL DEFAULT CURRENT_TIMESTAMP,
    -- La PK de una tabla particionada debe incluir la clave de partición
    CONSTRAINT pk_inventarios PRIMARY KEY (id_sede, id_almacen, id_producto)
) PARTITION BY LIST (id_sede);


-- Particiones de inventarios por sede
-- 1. Sede Norte
CREATE TABLE inventarios.inventarios_sede_norte
    PARTITION OF inventarios.inventarios FOR VALUES IN (1);

-- 2. Sede Sur
CREATE TABLE inventarios.inventarios_sede_sur
    PARTITION OF inventarios.inventarios FOR VALUES IN (2);

-- 3. Sede Centro
CREATE TABLE inventarios.inventarios_sede_centro
    PARTITION OF inventarios.inventarios FOR VALUES IN (3);

-- 4. Centro de Distribución Nacional
CREATE TABLE inventarios.inventarios_sede_distribucion
    PARTITION OF inventarios.inventarios FOR VALUES IN (4);

-- 5. Partición por defecto: captura registros de cualquier sede nueva no mapeada
CREATE TABLE inventarios.inventarios_sede_default
    PARTITION OF inventarios.inventarios DEFAULT;


-- 2. TRANSFERENCIAS (Movimientos de stock entre sedes/almacenes)
CREATE TABLE inventarios.transferencias (
    id_transferencia   INT         GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    id_almacen_origen  INT         NOT NULL,   -- FKL a organizacion.almacenes
    id_almacen_destino INT         NOT NULL,   -- FKL a organizacion.almacenes
    fecha_solicitud    TIMESTAMP   NOT NULL DEFAULT CURRENT_TIMESTAMP,
    fecha_despacho     TIMESTAMP,
    fecha_recepcion    TIMESTAMP,
    estado             VARCHAR(20) NOT NULL DEFAULT 'solicitada'
        CHECK (estado IN ('solicitada', 'despachada', 'completada', 'cancelada')),
    CONSTRAINT chk_almacenes_diferentes
        CHECK (id_almacen_origen <> id_almacen_destino)
);


-- 3. DETALLE_TRANSFERENCIA (Productos trasladados en cada transferencia)
CREATE TABLE inventarios.detalle_transferencia (
    id_transferencia  INT NOT NULL CONSTRAINT fk_dettransf_transferencia REFERENCES inventarios.transferencias (id_transferencia) ON DELETE CASCADE,
    id_producto       INT NOT NULL,   -- FKL a catalogo.productos
    cantidad_enviada  INT NOT NULL CONSTRAINT chk_cant_enviada_pos CHECK (cantidad_enviada > 0),
    cantidad_recibida INT CONSTRAINT chk_cant_recibida_valida CHECK (cantidad_recibida >= 0),
    PRIMARY KEY (id_transferencia, id_producto)
);
```

### 4.2 Vistas y consultas

**`v_alertas_reabastecimiento_almacen`.** Muestra los productos cuya existencia está en o por debajo del stock mínimo, con su déficit y un nivel de prioridad (crítica o alerta), ordenados de menor a mayor existencia.

```sql
---- Script vista de prueba --- inventarios

--  v_alertas_reabastecimiento_almacen
CREATE OR REPLACE VIEW inventarios.v_alertas_reabastecimiento_almacen AS
SELECT
    i.id_almacen,
    i.id_producto,
    i.existencia_actual,
    i.stock_minimo,
    (i.stock_minimo - i.existencia_actual) AS unidades_deficit,
    CASE
        WHEN i.existencia_actual = 0
            THEN 'CRÍTICA - STOCK AGOTADO'
        WHEN i.existencia_actual <= i.stock_minimo
            THEN 'ALERTA - REABASTECER'
        ELSE 'NORMAL - STOCK ADECUADO'
    END AS nivel_prioridad_alerta,
    i.fecha_actualizacion
FROM inventarios.inventarios i
WHERE i.existencia_actual <= i.stock_minimo
ORDER BY
    i.existencia_actual ASC,
    i.stock_minimo DESC;
```

**`v_balance_transferencias_bodegas`.** Muestra, por cada transferencia, su origen, destino, estado, variedad de productos, unidades enviadas y recibidas, y la discrepancia entre ambas.

```sql
--  v_balance_transferencias_bodegas
CREATE OR REPLACE VIEW inventarios.v_balance_transferencias_bodegas AS
SELECT
    t.id_transferencia,
    t.id_almacen_origen,
    t.id_almacen_destino,
    t.fecha_solicitud,
    t.fecha_despacho,
    t.fecha_recepcion,
    t.estado AS estado_transferencia,
    COUNT(dt.id_producto) AS variedad_productos_trasladados,
    COALESCE(SUM(dt.cantidad_enviada), 0) AS total_unidades_enviadas,
    COALESCE(SUM(dt.cantidad_recibida), 0) AS total_unidades_recibidas,
    (
        COALESCE(SUM(dt.cantidad_enviada), 0)
        - COALESCE(SUM(dt.cantidad_recibida), 0)
    ) AS discrepancia_unidades
FROM inventarios.transferencias t
LEFT JOIN inventarios.detalle_transferencia dt
    ON t.id_transferencia = dt.id_transferencia
GROUP BY
    t.id_transferencia,
    t.id_almacen_origen,
    t.id_almacen_destino,
    t.fecha_solicitud,
    t.fecha_despacho,
    t.fecha_recepcion,
    t.estado;
```

---

## 5. Ventas (`ventas`)

> Maneja el ciclo comercial orientado al cliente: clientes, pedidos de venta, detalle de cada pedido, pagos parciales o totales y devoluciones.

### 5.1 Creación de tablas (DDL)

Se crea el esquema `ventas` con seis tablas. `pedidos_venta` es la tabla madre particionada por lista según `id_sede`, con una partición por sede y una partición `DEFAULT`, y su llave primaria es `(id_pedido, id_sede)`. Por eso `detalle_pedido`, `pagos` y `devoluciones` incluyen `id_sede` y se enlazan con ella mediante una llave foránea compuesta; sede, almacén, empleado y producto son referencias lógicas a otros microservicios, y las restricciones `CHECK` controlan estados, medios de pago y cantidades.

```sql
-- CREACIÓN DEL ESQUEMA Y DE LAS TABLAS
CREATE SCHEMA IF NOT EXISTS ventas;


-- 1. CLIENTES (Tabla Maestra Independiente)
CREATE TABLE ventas.clientes (
    id_cliente      INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tipo_documento  VARCHAR(5) NOT NULL,
    num_documento   VARCHAR(20) NOT NULL
        CONSTRAINT uq_cliente_num_doc UNIQUE,
    nombre_completo VARCHAR(120) NOT NULL,
    correo          VARCHAR(100) NOT NULL,
    telefono        VARCHAR(20) NOT NULL,
    estado          VARCHAR(10) NOT NULL DEFAULT 'activo'
        CHECK (estado IN ('activo', 'inactivo'))
);


-- 2. PEDIDOS DE VENTA (Sede / Almacén / Empleado son FKL) - Tabla madre particionada por LISTA (id_sede)
CREATE TABLE ventas.pedidos_venta (
    id_pedido        INT           GENERATED ALWAYS AS IDENTITY,
    id_sede          INT           NOT NULL,   -- Clave de partición (FKL a organizacion.sedes)
    id_almacen       INT           NOT NULL,   -- FKL a organizacion.almacenes
    id_cliente       INT           NOT NULL
        CONSTRAINT fk_pedido_cliente REFERENCES ventas.clientes (id_cliente),
    id_empleado      INT           NOT NULL,   -- FKL a identidad.empleados
    fecha_pedido     DATE          NOT NULL DEFAULT CURRENT_DATE,
    estado           VARCHAR(15)   NOT NULL DEFAULT 'pendiente'
        CHECK (estado IN ('pendiente', 'completado', 'cancelado', 'devolucion')),
    total_registrado NUMERIC(14,2) NOT NULL DEFAULT 0.00
        CHECK (total_registrado >= 0),
    -- La PK de una tabla particionada debe incluir la clave de partición
    CONSTRAINT pk_pedidos_venta PRIMARY KEY (id_pedido, id_sede)
) PARTITION BY LIST (id_sede);


-- Particiones de pedidos_venta por sede
-- 1. Sede Norte
CREATE TABLE ventas.pedidos_venta_sede_norte
    PARTITION OF ventas.pedidos_venta FOR VALUES IN (1);

-- 2. Sede Sur
CREATE TABLE ventas.pedidos_venta_sede_sur
    PARTITION OF ventas.pedidos_venta FOR VALUES IN (2);

-- 3. Sede Centro
CREATE TABLE ventas.pedidos_venta_sede_centro
    PARTITION OF ventas.pedidos_venta FOR VALUES IN (3);

-- 4. Centro de Distribución Nacional
CREATE TABLE ventas.pedidos_venta_sede_distribucion
    PARTITION OF ventas.pedidos_venta FOR VALUES IN (4);

-- 5. Partición por defecto: cualquier sede futura o no categorizada
CREATE TABLE ventas.pedidos_venta_sede_default
    PARTITION OF ventas.pedidos_venta DEFAULT;


-- 3. DETALLE DE PEDIDO
CREATE TABLE ventas.detalle_pedido (
    id_pedido       INT           NOT NULL,
    id_sede         INT           NOT NULL,   -- Se propaga para poder referenciar la PK compuesta
    id_producto     INT           NOT NULL,   -- FKL a catalogo.productos
    cantidad        INT           NOT NULL CHECK (cantidad > 0),
    precio_unitario NUMERIC(12,2) NOT NULL CHECK (precio_unitario >= 0),
    PRIMARY KEY (id_pedido, id_producto),
    CONSTRAINT fk_detpedido_pedido FOREIGN KEY (id_pedido, id_sede)
        REFERENCES ventas.pedidos_venta (id_pedido, id_sede) ON DELETE CASCADE
);


-- 4. PAGOS
CREATE TABLE ventas.pagos (
    id_pago     INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    id_pedido   INT NOT NULL,
    id_sede     INT NOT NULL,   -- Se propaga para poder referenciar la PK compuesta
    fecha_pago  DATE NOT NULL DEFAULT CURRENT_DATE,
    valor       NUMERIC(14,2) NOT NULL CHECK (valor > 0),
    medio_pago  VARCHAR(20) NOT NULL
        CHECK (medio_pago IN ('efectivo', 'tarjeta_credito', 'tarjeta_debito', 'transferencia')),
    estado      VARCHAR(15) NOT NULL DEFAULT 'aprobado'
        CHECK (estado IN ('aprobado', 'rechazado', 'anulado')),
    CONSTRAINT fk_pago_pedido FOREIGN KEY (id_pedido, id_sede)
        REFERENCES ventas.pedidos_venta (id_pedido, id_sede)
);


-- 5. DEVOLUCIONES
CREATE TABLE ventas.devoluciones (
    id_devolucion   INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    id_pedido       INT NOT NULL,
    id_sede         INT NOT NULL,   -- Se propaga para poder referenciar la PK compuesta
    fecha_solicitud DATE NOT NULL DEFAULT CURRENT_DATE,
    motivo          VARCHAR(200) NOT NULL,
    estado          VARCHAR(15) NOT NULL DEFAULT 'pendiente'
        CHECK (estado IN ('pendiente', 'aprobada', 'rechazada')),
    CONSTRAINT fk_devolucion_pedido FOREIGN KEY (id_pedido, id_sede)
        REFERENCES ventas.pedidos_venta (id_pedido, id_sede)
);


-- 6. DETALLE DE DEVOLUCION
CREATE TABLE ventas.detalle_devolucion (
    id_devolucion       INT NOT NULL
        CONSTRAINT fk_detdev_devolucion
        REFERENCES ventas.devoluciones (id_devolucion)
        ON DELETE CASCADE,
    id_producto         INT NOT NULL,   -- FKL a catalogo.productos
    cantidad            INT NOT NULL CHECK (cantidad > 0),
    condicion_producto  VARCHAR(20) NOT NULL
        CHECK (condicion_producto IN ('buen_estado', 'defectuoso', 'empaque_abierto')),
    PRIMARY KEY (id_devolucion, id_producto)
);
```

### 5.2 Vistas y consultas

**`v_cartera_y_saldo_pedidos`.** Muestra, por cada pedido, el cliente, el valor total, lo recaudado con pagos aprobados, el saldo pendiente y el estado de cartera (pagado total, pago parcial o pendiente de pago).

```sql
--- Vistas de prueba para ventas ----
-- =============================================================================
-- VISTAS: Microservicio de Ventas y Pagos
-- =============================================================================


-- Vista 3.1: v_cartera_y_saldo_pedidos
CREATE OR REPLACE VIEW ventas.v_cartera_y_saldo_pedidos AS
SELECT
    pv.id_pedido,
    pv.fecha_pedido,
    pv.id_sede,
    pv.id_almacen,
    pv.id_empleado AS id_vendedor,
    c.id_cliente,
    c.tipo_documento || '-' || c.num_documento AS documento_cliente,
    c.nombre_completo AS cliente,
    pv.total_registrado AS valor_total_pedido,
    COALESCE(
        SUM(CASE WHEN p.estado = 'aprobado' THEN p.valor ELSE 0 END),
        0.00
    ) AS total_recaudado,
    (
        pv.total_registrado
        - COALESCE(
            SUM(CASE WHEN p.estado = 'aprobado' THEN p.valor ELSE 0 END),
            0.00
        )
    ) AS saldo_pendiente,
    CASE
        WHEN COALESCE(
            SUM(CASE WHEN p.estado = 'aprobado' THEN p.valor ELSE 0 END),
            0.00
        ) >= pv.total_registrado
            THEN 'PAGADO TOTAL'
        WHEN COALESCE(
            SUM(CASE WHEN p.estado = 'aprobado' THEN p.valor ELSE 0 END),
            0.00
        ) > 0
            THEN 'PAGO PARCIAL'
        ELSE 'PENDIENTE DE PAGO'
    END AS estado_cartera,
    pv.estado AS estado_pedido
FROM ventas.pedidos_venta pv
JOIN ventas.clientes c
    ON pv.id_cliente = c.id_cliente
LEFT JOIN ventas.pagos p
    ON pv.id_pedido = p.id_pedido
    AND pv.id_sede = p.id_sede
GROUP BY
    pv.id_pedido,
    pv.fecha_pedido,
    pv.id_sede,
    pv.id_almacen,
    pv.id_empleado,
    c.id_cliente,
    c.tipo_documento,
    c.num_documento,
    c.nombre_completo,
    pv.total_registrado,
    pv.estado;
```

**`v_devoluciones_impacto_ventas`.** Muestra cada producto devuelto con su devolución, pedido y cliente, la condición del producto y el impacto monetario calculado con el precio unitario del pedido.

```sql
-- Vista 3.2: v_devoluciones_impacto_ventas
CREATE OR REPLACE VIEW ventas.v_devoluciones_impacto_ventas AS
SELECT
    d.id_devolucion,
    d.fecha_solicitud,
    d.estado AS estado_devolucion,
    d.motivo,
    pv.id_pedido,
    pv.fecha_pedido,
    c.id_cliente,
    c.nombre_completo AS cliente,
    dd.id_producto,
    dd.cantidad AS cantidad_devuelta,
    dd.condicion_producto,
    dp.precio_unitario,
    (dd.cantidad * dp.precio_unitario) AS impacto_monetario_devolucion
FROM ventas.devoluciones d
JOIN ventas.pedidos_venta pv
    ON d.id_pedido = pv.id_pedido
    AND d.id_sede = pv.id_sede
JOIN ventas.clientes c
    ON pv.id_cliente = c.id_cliente
JOIN ventas.detalle_devolucion dd
    ON d.id_devolucion = dd.id_devolucion
LEFT JOIN ventas.detalle_pedido dp
    ON pv.id_pedido = dp.id_pedido
    AND pv.id_sede = dp.id_sede
    AND dd.id_producto = dp.id_producto;
```

---

## 6. Identidad (`identidad`)

> Actúa como módulo de seguridad y administración de personal: empleados, cuentas de usuario y registro centralizado de auditoría de accesos.

### 6.1 Creación de tablas (DDL)

Se crea el esquema `identidad` con las tablas `cargos`, `empleados`, `usuarios` y `auditoria_accesos`. `cargos` centraliza los cargos laborales, distintos de los roles de autorización RBAC; `empleados` conserva su cargo como texto con una llave foránea al catálogo y un documento numérico único de 8 a 10 dígitos. `usuarios` conserva una cuenta por empleado y su hash de contraseña. Los roles RBAC no se almacenan como columna de `usuarios`.

```sql
--- creacion de tablas identidad ---

CREATE SCHEMA IF NOT EXISTS identidad;

CREATE TABLE IF NOT EXISTS identidad.cargos (
    cargo VARCHAR(60) PRIMARY KEY
);

INSERT INTO identidad.cargos (cargo) VALUES
    ('Auditor'),
    ('Auxiliar de Abastecimiento y Logística'),
    ('Auxiliar de Logística'),
    ('Empleado de compras'),
    ('Empleado de consulta'),
    ('Empleado de ventas'),
    ('Encargado de almacen'),
    ('Gerente General'),
    ('Responsable de Compras'),
    ('Responsable de Inventario'),
    ('Vendedor')
ON CONFLICT (cargo) DO NOTHING;

CREATE TABLE IF NOT EXISTS identidad.empleados (
    id_empleado     INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    id_sede         INTEGER      NOT NULL,
    num_documento   VARCHAR(20)  NOT NULL UNIQUE
                    CHECK (num_documento ~ '^[0-9]{8,10}$'),
    nombre_completo VARCHAR(120) NOT NULL,
    cargo           VARCHAR(60)  NOT NULL REFERENCES identidad.cargos (cargo),
    correo          VARCHAR(100),
    estado          VARCHAR(10)  NOT NULL CHECK (estado IN ('activo','inactivo'))
);

CREATE TABLE IF NOT EXISTS identidad.usuarios (
    id_usuario     INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    id_empleado    INTEGER      NOT NULL UNIQUE REFERENCES identidad.empleados (id_empleado),
    nombre_usuario VARCHAR(50)  NOT NULL UNIQUE,
    password_hash  VARCHAR(255) NOT NULL,
    estado         VARCHAR(10)  NOT NULL CHECK (estado IN ('activo','inactivo')),
    fecha_creacion TIMESTAMP    NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS identidad.auditoria_accesos (
    id_auditoria      BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    id_usuario        INTEGER      NOT NULL REFERENCES identidad.usuarios (id_usuario),
    fecha_hora        TIMESTAMP    NOT NULL DEFAULT now(),
    accion            VARCHAR(30)  NOT NULL,
    objeto_consultado VARCHAR(120) NOT NULL
);
```

### 6.2 Vistas y consultas

**Conteos.** Muestra cuántas filas hay en `empleados`, `usuarios` y `auditoria_accesos`.

```sql
--- pruebas de consultas identidad ---

-- Conteos.
SELECT 'empleados' AS tabla, count(*) AS filas FROM identidad.empleados
UNION ALL SELECT 'usuarios', count(*) FROM identidad.usuarios
UNION ALL SELECT 'auditoria_accesos', count(*) FROM identidad.auditoria_accesos;
```

**Empleados usados por compras e inventarios.** Muestra id, nombre, cargo y sede de los empleados 10 y 11.

```sql
-- Empleados que ya usan compras e inventarios
SELECT id_empleado, nombre_completo, cargo, id_sede FROM identidad.empleados WHERE id_empleado IN (10, 11) ORDER BY id_empleado;
```

**Empleados por sede.** Cuenta cuántos empleados hay en cada sede.

```sql
-- Empleados por sede

SELECT id_sede, count(*) AS empleados FROM identidad.empleados GROUP BY id_sede ORDER BY id_sede;
```

**Empleados por cargo.** Cuenta cuántos empleados hay por cada cargo.

```sql
-- Empleados por cargo.
SELECT cargo, count(*) FROM identidad.empleados GROUP BY cargo ORDER BY cargo;
```

**Empleados sin cuenta de usuario.** Lista los empleados que no tienen ninguna cuenta de usuario asociada.

```sql
-- Empleados sin cuenta de usuario
SELECT e.id_empleado, e.nombre_completo FROM identidad.empleados e
WHERE NOT EXISTS (SELECT 1 FROM identidad.usuarios u WHERE u.id_empleado = e.id_empleado) ORDER BY e.id_empleado;
```

**Auditoría.** Cuenta los eventos por tipo de acción y muestra la fecha del primer y del último evento registrado.

```sql
-- Auditoría.
SELECT accion, count(*) FROM identidad.auditoria_accesos GROUP BY accion ORDER BY accion;
SELECT min(fecha_hora) AS primera, max(fecha_hora) AS ultima FROM identidad.auditoria_accesos;
```
