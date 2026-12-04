BEGIN;

DO $$
BEGIN
    IF EXISTS (
        SELECT 1
        FROM identidad.empleados
        WHERE num_documento !~ '^[0-9]{8,10}$'
    ) THEN
        RAISE EXCEPTION
            'Replace invalid demonstration documents before applying this constraint';
    END IF;

    IF NOT EXISTS (
        SELECT 1
        FROM pg_constraint
        WHERE conrelid = 'identidad.empleados'::regclass
          AND conname = 'empleados_num_documento_format_check'
    ) THEN
        ALTER TABLE identidad.empleados
            ADD CONSTRAINT empleados_num_documento_format_check
            CHECK (num_documento ~ '^[0-9]{8,10}$')
            NOT VALID;
    END IF;
END
$$;

ALTER TABLE identidad.empleados
    VALIDATE CONSTRAINT empleados_num_documento_format_check;

COMMIT;
