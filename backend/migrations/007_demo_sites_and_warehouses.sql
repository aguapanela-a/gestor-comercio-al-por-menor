BEGIN;

DO $$
DECLARE
    pereira_site_count INTEGER;
    occidente_site_count INTEGER;
    bucaramanga_site_count INTEGER;
    oriente_site_count INTEGER;
    catatumbo_site_count INTEGER;
BEGIN
    SELECT count(*) INTO pereira_site_count
    FROM organizacion.sedes
    WHERE lower(btrim(ciudad)) = 'pereira';

    SELECT count(*) INTO occidente_site_count
    FROM organizacion.sedes
    WHERE lower(btrim(nombre)) = 'sede occidente';

    IF pereira_site_count > 1 OR occidente_site_count > 1
       OR (
           pereira_site_count = 1
           AND occidente_site_count = 1
           AND (
               SELECT id_sede FROM organizacion.sedes
               WHERE lower(btrim(ciudad)) = 'pereira'
           ) <> (
               SELECT id_sede FROM organizacion.sedes
               WHERE lower(btrim(nombre)) = 'sede occidente'
           )
       ) THEN
        RAISE EXCEPTION
            'Pereira and Occidente resolve to multiple sites; reconcile before migration';
    END IF;

    SELECT count(*) INTO bucaramanga_site_count
    FROM organizacion.sedes
    WHERE lower(btrim(ciudad)) = 'bucaramanga';

    SELECT count(*) INTO oriente_site_count
    FROM organizacion.sedes
    WHERE lower(btrim(nombre)) = 'sede oriente';

    IF bucaramanga_site_count > 1 OR oriente_site_count > 1
       OR (
           bucaramanga_site_count = 1
           AND oriente_site_count = 1
           AND (
               SELECT id_sede FROM organizacion.sedes
               WHERE lower(btrim(ciudad)) = 'bucaramanga'
           ) <> (
               SELECT id_sede FROM organizacion.sedes
               WHERE lower(btrim(nombre)) = 'sede oriente'
           )
       ) THEN
        RAISE EXCEPTION
            'Bucaramanga and Oriente resolve to multiple sites; reconcile before migration';
    END IF;

    SELECT count(*) INTO catatumbo_site_count
    FROM organizacion.sedes
    WHERE id_sede = 6
      AND lower(btrim(nombre)) = 'sede catatumbo'
      AND estado = 'activo';

    IF catatumbo_site_count <> 1 THEN
        RAISE EXCEPTION
            'Expected active Sede Catatumbo (id_sede=6) was not found';
    END IF;
END
$$;

INSERT INTO organizacion.sedes
    (nombre, ciudad, direccion, tipo_sede, estado)
SELECT 'Sede Occidente', 'Pereira', 'Avenida 30 de Agosto # 50-20', 'comercial', 'activo'
WHERE NOT EXISTS (
    SELECT 1
    FROM organizacion.sedes
    WHERE lower(btrim(nombre)) = 'sede occidente'
       OR lower(btrim(ciudad)) = 'pereira'
);

INSERT INTO organizacion.sedes
    (nombre, ciudad, direccion, tipo_sede, estado)
SELECT 'Sede Oriente', 'Bucaramanga', 'Carrera 33 # 36-70', 'comercial', 'activo'
WHERE NOT EXISTS (
    SELECT 1
    FROM organizacion.sedes
    WHERE lower(btrim(nombre)) = 'sede oriente'
       OR lower(btrim(ciudad)) = 'bucaramanga'
);

WITH site AS (
    SELECT id_sede
    FROM organizacion.sedes
    WHERE lower(btrim(nombre)) = 'sede occidente'
       OR lower(btrim(ciudad)) = 'pereira'
)
INSERT INTO organizacion.almacenes (id_sede, nombre, tipo_almacen, estado)
SELECT id_sede, 'Bodega Occidente', 'principal', 'activo'
FROM site
WHERE NOT EXISTS (
    SELECT 1 FROM organizacion.almacenes
    WHERE id_sede = site.id_sede AND lower(btrim(nombre)) = 'bodega occidente'
);

WITH site AS (
    SELECT id_sede
    FROM organizacion.sedes
    WHERE lower(btrim(nombre)) = 'sede occidente'
       OR lower(btrim(ciudad)) = 'pereira'
)
INSERT INTO organizacion.almacenes (id_sede, nombre, tipo_almacen, estado)
SELECT id_sede, 'Punto de Venta Occidente', 'venta', 'activo'
FROM site
WHERE NOT EXISTS (
    SELECT 1 FROM organizacion.almacenes
    WHERE id_sede = site.id_sede AND lower(btrim(nombre)) = 'punto de venta occidente'
);

WITH site AS (
    SELECT id_sede
    FROM organizacion.sedes
    WHERE lower(btrim(nombre)) = 'sede oriente'
       OR lower(btrim(ciudad)) = 'bucaramanga'
)
INSERT INTO organizacion.almacenes (id_sede, nombre, tipo_almacen, estado)
SELECT id_sede, 'Bodega Oriente', 'principal', 'activo'
FROM site
WHERE NOT EXISTS (
    SELECT 1 FROM organizacion.almacenes
    WHERE id_sede = site.id_sede AND lower(btrim(nombre)) = 'bodega oriente'
);

WITH site AS (
    SELECT id_sede
    FROM organizacion.sedes
    WHERE lower(btrim(nombre)) = 'sede oriente'
       OR lower(btrim(ciudad)) = 'bucaramanga'
)
INSERT INTO organizacion.almacenes (id_sede, nombre, tipo_almacen, estado)
SELECT id_sede, 'Punto de Venta Oriente', 'venta', 'activo'
FROM site
WHERE NOT EXISTS (
    SELECT 1 FROM organizacion.almacenes
    WHERE id_sede = site.id_sede AND lower(btrim(nombre)) = 'punto de venta oriente'
);

WITH site AS (
    SELECT id_sede
    FROM organizacion.sedes
    WHERE id_sede = 6
)
INSERT INTO organizacion.almacenes (id_sede, nombre, tipo_almacen, estado)
SELECT id_sede, 'Bodega Catatumbo', 'principal', 'activo'
FROM site
WHERE NOT EXISTS (
    SELECT 1 FROM organizacion.almacenes
    WHERE id_sede = site.id_sede AND lower(btrim(nombre)) = 'bodega catatumbo'
);

WITH site AS (
    SELECT id_sede
    FROM organizacion.sedes
    WHERE id_sede = 6
)
INSERT INTO organizacion.almacenes (id_sede, nombre, tipo_almacen, estado)
SELECT id_sede, 'Punto de Venta Catatumbo', 'venta', 'activo'
FROM site
WHERE NOT EXISTS (
    SELECT 1 FROM organizacion.almacenes
    WHERE id_sede = site.id_sede AND lower(btrim(nombre)) = 'punto de venta catatumbo'
);

COMMIT;
