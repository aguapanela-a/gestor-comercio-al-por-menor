BEGIN;

ALTER FOREIGN TABLE ext_ventas.devoluciones
    ADD COLUMN IF NOT EXISTS id_pedido INTEGER,
    ADD COLUMN IF NOT EXISTS id_sede INTEGER;

CREATE OR REPLACE VIEW reportes.vista_compras_pendientes AS
WITH recibido AS (
    SELECT r.id_orden_compra, dr.id_producto,
           sum(dr.cantidad_recibida) AS cantidad_recibida
    FROM ext_compras.recepciones_compra AS r
    JOIN ext_compras.detalle_recepcion AS dr
      ON dr.id_recepcion = r.id_recepcion
    WHERE r.estado = 'procesada'
    GROUP BY r.id_orden_compra, dr.id_producto
)
SELECT oc.id_orden_compra, pr.razon_social AS proveedor,
       oc.id_almacen_destino, a.nombre AS almacen_destino,
       oc.fecha_orden, oc.fecha_estimada, oc.estado AS estado_orden,
       d.id_producto, p.nombre AS producto, d.cantidad_solicitada,
       COALESCE(rc.cantidad_recibida, 0) AS cantidad_recibida,
       d.cantidad_solicitada - COALESCE(rc.cantidad_recibida, 0)
           AS cantidad_pendiente,
       a.id_sede
FROM ext_compras.ordenes_compra AS oc
JOIN ext_compras.detalle_orden_compra AS d
  ON d.id_orden_compra = oc.id_orden_compra
JOIN ext_compras.proveedores AS pr
  ON pr.id_proveedor = oc.id_proveedor
JOIN ext_catalogo.productos AS p
  ON p.id_producto = d.id_producto
JOIN ext_organizacion.almacenes AS a
  ON a.id_almacen = oc.id_almacen_destino
LEFT JOIN recibido AS rc
  ON rc.id_orden_compra = d.id_orden_compra
 AND rc.id_producto = d.id_producto
WHERE oc.estado <> 'cancelada'
  AND d.cantidad_solicitada > COALESCE(rc.cantidad_recibida, 0);

CREATE OR REPLACE VIEW reportes.vista_transferencias_en_transito AS
SELECT t.id_transferencia,
       t.id_almacen_origen,
       ao.nombre AS almacen_origen,
       so.nombre AS sede_origen,
       t.id_almacen_destino,
       ad.nombre AS almacen_destino,
       sd.nombre AS sede_destino,
       t.fecha_despacho,
       CURRENT_DATE - t.fecha_despacho::date AS dias_transcurridos,
       d.id_producto,
       p.nombre AS producto,
       d.cantidad_enviada,
       so.id_sede AS id_sede_origen,
       sd.id_sede AS id_sede_destino
FROM ext_inventarios.transferencias AS t
JOIN ext_inventarios.detalle_transferencia AS d
  ON d.id_transferencia = t.id_transferencia
JOIN ext_catalogo.productos AS p
  ON p.id_producto = d.id_producto
JOIN ext_organizacion.almacenes AS ao
  ON ao.id_almacen = t.id_almacen_origen
JOIN ext_organizacion.sedes AS so
  ON so.id_sede = ao.id_sede
JOIN ext_organizacion.almacenes AS ad
  ON ad.id_almacen = t.id_almacen_destino
JOIN ext_organizacion.sedes AS sd
  ON sd.id_sede = ad.id_sede
WHERE t.fecha_despacho IS NOT NULL
  AND t.fecha_recepcion IS NULL
  AND t.estado <> 'cancelada';

CREATE OR REPLACE VIEW reportes.vista_devoluciones_por_producto AS
WITH vendidas AS (
    SELECT p.id_sede, d.id_producto,
           sum(d.cantidad) AS cantidad_vendida
    FROM ext_ventas.detalle_pedido AS d
    JOIN ext_ventas.pedidos_venta AS p
      ON p.id_pedido = d.id_pedido
     AND p.id_sede = d.id_sede
    WHERE p.estado IN ('completado', 'devolucion')
    GROUP BY p.id_sede, d.id_producto
), devueltas AS (
    SELECT p.id_sede, dd.id_producto,
           sum(dd.cantidad) AS cantidad_devuelta
    FROM ext_ventas.detalle_devolucion AS dd
    JOIN ext_ventas.devoluciones AS dv
      ON dv.id_devolucion = dd.id_devolucion
    JOIN ext_ventas.pedidos_venta AS p
      ON p.id_pedido = dv.id_pedido
     AND p.id_sede = dv.id_sede
    WHERE dv.estado <> 'rechazada'
    GROUP BY p.id_sede, dd.id_producto
)
SELECT p.id_producto,
       p.sku,
       p.nombre AS producto,
       c.nombre AS categoria,
       v.cantidad_vendida,
       COALESCE(dv.cantidad_devuelta, 0) AS cantidad_devuelta,
       ROUND(
           100.0 * COALESCE(dv.cantidad_devuelta, 0)
           / NULLIF(v.cantidad_vendida, 0),
           2
       ) AS porcentaje_devolucion,
       v.id_sede
FROM vendidas AS v
JOIN ext_catalogo.productos AS p
  ON p.id_producto = v.id_producto
JOIN ext_catalogo.categorias AS c
  ON c.id_categoria = p.id_categoria
LEFT JOIN devueltas AS dv
  ON dv.id_sede = v.id_sede
 AND dv.id_producto = v.id_producto;

COMMIT;
