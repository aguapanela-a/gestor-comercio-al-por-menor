CREATE TABLE IF NOT EXISTS inventarios.aplicaciones_recepcion_compra (
    id_aplicacion BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    clave_idempotencia VARCHAR(128) NOT NULL UNIQUE,
    id_recepcion BIGINT NOT NULL CHECK (id_recepcion > 0),
    id_orden_compra BIGINT NOT NULL CHECK (id_orden_compra > 0),
    id_sede INTEGER NOT NULL CHECK (id_sede > 0),
    id_almacen INTEGER NOT NULL CHECK (id_almacen > 0),
    id_producto INTEGER NOT NULL CHECK (id_producto > 0),
    cantidad_delta INTEGER NOT NULL CHECK (cantidad_delta > 0),
    cantidad_acumulada INTEGER NOT NULL CHECK (cantidad_acumulada >= 0),
    fecha_aplicacion TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

COMMENT ON TABLE inventarios.aplicaciones_recepcion_compra IS
'Registro idempotente de incrementos de inventario por recepciones de órdenes de compra';
