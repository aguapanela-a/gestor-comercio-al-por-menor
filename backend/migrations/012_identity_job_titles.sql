BEGIN;

CREATE TABLE IF NOT EXISTS identidad.cargos (
    cargo VARCHAR(60) PRIMARY KEY
);

INSERT INTO identidad.cargos (cargo)
SELECT DISTINCT cargo
FROM identidad.empleados
WHERE cargo IS NOT NULL
ON CONFLICT (cargo) DO NOTHING;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM pg_constraint
        WHERE conrelid = 'identidad.empleados'::regclass
          AND conname = 'empleados_cargo_fk'
    ) THEN
        ALTER TABLE identidad.empleados
            ADD CONSTRAINT empleados_cargo_fk
            FOREIGN KEY (cargo)
            REFERENCES identidad.cargos (cargo)
            NOT VALID;
    END IF;
END
$$;

ALTER TABLE identidad.empleados
    VALIDATE CONSTRAINT empleados_cargo_fk;

COMMIT;
