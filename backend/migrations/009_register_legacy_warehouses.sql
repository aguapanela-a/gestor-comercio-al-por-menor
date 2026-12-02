BEGIN;

LOCK TABLE organizacion.almacenes IN ACCESS EXCLUSIVE MODE;

DO $$
BEGIN
    IF EXISTS (
        SELECT 1
        FROM (VALUES
            (101, 1, 'Almacen legado 101'),
            (102, 1, 'Almacen legado 102'),
            (103, 2, 'Almacen legado 103'),
            (104, 3, 'Almacen legado 104'),
            (105, 1, 'Almacen legado 105')
        ) AS expected(id_almacen, id_sede, nombre)
        JOIN organizacion.almacenes AS existing
          ON existing.id_almacen = expected.id_almacen
        WHERE existing.id_sede <> expected.id_sede
           OR existing.nombre <> expected.nombre
    ) THEN
        RAISE EXCEPTION
            'An existing warehouse ID conflicts with the expected legacy mapping';
    END IF;

    IF EXISTS (
        SELECT 1
        FROM (VALUES (1), (2), (3)) AS required_site(id_sede)
        WHERE NOT EXISTS (
            SELECT 1
            FROM organizacion.sedes AS site
            WHERE site.id_sede = required_site.id_sede
        )
    ) THEN
        RAISE EXCEPTION
            'A site required by the legacy warehouse mapping does not exist';
    END IF;
END
$$;

INSERT INTO organizacion.almacenes
    (id_almacen, id_sede, nombre, tipo_almacen, estado)
OVERRIDING SYSTEM VALUE
SELECT expected.id_almacen,
       expected.id_sede,
       expected.nombre,
       'principal',
       'inactivo'
FROM (VALUES
    (101, 1, 'Almacen legado 101'),
    (102, 1, 'Almacen legado 102'),
    (103, 2, 'Almacen legado 103'),
    (104, 3, 'Almacen legado 104'),
    (105, 1, 'Almacen legado 105')
) AS expected(id_almacen, id_sede, nombre)
WHERE NOT EXISTS (
    SELECT 1
    FROM organizacion.almacenes AS existing
    WHERE existing.id_almacen = expected.id_almacen
);

DO $$
DECLARE
    sequence_name TEXT;
    sequence_last_value BIGINT;
    sequence_is_called BOOLEAN;
    max_warehouse_id BIGINT;
BEGIN
    sequence_name := pg_get_serial_sequence(
        'organizacion.almacenes',
        'id_almacen'
    );
    IF sequence_name IS NULL THEN
        RAISE EXCEPTION
            'Could not resolve the warehouse identity sequence';
    END IF;

    EXECUTE format(
        'SELECT last_value, is_called FROM %s',
        sequence_name::regclass
    )
    INTO sequence_last_value, sequence_is_called;

    SELECT COALESCE(MAX(id_almacen), 0)
    INTO max_warehouse_id
    FROM organizacion.almacenes;

    IF sequence_last_value < max_warehouse_id
       OR (
           sequence_last_value = max_warehouse_id
           AND sequence_is_called IS FALSE
       ) THEN
        EXECUTE format(
            'ALTER SEQUENCE %s RESTART WITH %s',
            sequence_name::regclass,
            max_warehouse_id + 1
        );
    END IF;
END
$$;

COMMIT;
