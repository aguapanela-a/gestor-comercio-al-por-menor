BEGIN;

ALTER TABLE ventas.devoluciones
    ADD COLUMN IF NOT EXISTS id_sede INTEGER;

DO $$
BEGIN
    IF EXISTS (
        SELECT d.id_pedido
        FROM ventas.devoluciones AS d
        JOIN ventas.pedidos_venta AS p
          ON p.id_pedido = d.id_pedido
        GROUP BY d.id_pedido
        HAVING count(DISTINCT p.id_sede) > 1
    ) THEN
        RAISE EXCEPTION
            'A return references an order ID present in multiple sites';
    END IF;

    IF EXISTS (
        SELECT 1
        FROM ventas.devoluciones AS d
        LEFT JOIN ventas.pedidos_venta AS p
          ON p.id_pedido = d.id_pedido
        WHERE p.id_pedido IS NULL
    ) THEN
        RAISE EXCEPTION
            'A return references an order that does not exist';
    END IF;

    IF EXISTS (
        SELECT 1
        FROM ventas.devoluciones AS d
        JOIN ventas.pedidos_venta AS p
          ON p.id_pedido = d.id_pedido
        WHERE d.id_sede IS NOT NULL
          AND d.id_sede <> p.id_sede
    ) THEN
        RAISE EXCEPTION
            'A return site conflicts with its referenced order';
    END IF;
END
$$;

UPDATE ventas.devoluciones AS d
SET id_sede = p.id_sede
FROM ventas.pedidos_venta AS p
WHERE p.id_pedido = d.id_pedido
  AND d.id_sede IS NULL;

ALTER TABLE ventas.devoluciones
    ALTER COLUMN id_sede SET NOT NULL;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM pg_constraint
        WHERE conrelid = 'ventas.devoluciones'::regclass
          AND conname = 'fk_devoluciones_pedido_sede'
    ) THEN
        ALTER TABLE ventas.devoluciones
            ADD CONSTRAINT fk_devoluciones_pedido_sede
            FOREIGN KEY (id_pedido, id_sede)
            REFERENCES ventas.pedidos_venta (id_pedido, id_sede)
            ON DELETE RESTRICT;
    END IF;
END
$$;

COMMIT;
