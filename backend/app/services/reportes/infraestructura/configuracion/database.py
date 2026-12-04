
from collections.abc import Generator

import psycopg
from psycopg import Connection
from psycopg.conninfo import make_conninfo

from app.core.config import settings
from app.shared.exceptions import DatabaseConfigurationError


REMOTE_DATABASES = {
    "catalogo": (
        settings.database_catalogo_host,
        settings.database_catalogo_name,
        settings.database_catalogo_user,
        settings.database_catalogo_password,
    ),
    "organizacion": (
        settings.database_organizacion_host,
        settings.database_organizacion_name,
        settings.database_organizacion_user,
        settings.database_organizacion_password,
    ),
    "compras": (
        settings.database_compras_host,
        settings.database_compras_name,
        settings.database_compras_user,
        settings.database_compras_password,
    ),
    "inventarios": (
        settings.database_inventarios_host,
        settings.database_inventarios_name,
        settings.database_inventarios_user,
        settings.database_inventarios_password,
    ),
    "ventas": (
        settings.database_ventas_host,
        settings.database_ventas_name,
        settings.database_ventas_user,
        settings.database_ventas_password,
    ),
    "identidad": (
        settings.database_identidad_host,
        settings.database_identidad_name,
        settings.database_identidad_user,
        settings.database_identidad_password,
    ),
}


def get_connection() -> Generator[Connection[dict[str, object]], None, None]:
    required_settings = {
        "DATABASE_REPORTES_HOST": settings.database_reportes_host,
        "DATABASE_REPORTES_NAME": settings.database_reportes_name,
        "DATABASE_REPORTES_USER": settings.database_reportes_user,
        "DATABASE_REPORTES_PASSWORD": settings.database_reportes_password,
    }

    missing = [name for name, value in required_settings.items() if not value]

    for database, values in REMOTE_DATABASES.items():
        names = ("HOST", "NAME", "USER", "PASSWORD")
        missing.extend(
            f"DATABASE_{database.upper()}_{name}"
            for name, value in zip(names, values)
            if not value
        )

    if missing:
        raise DatabaseConfigurationError(
            f"Falta configuración de base de datos para reportes: {', '.join(missing)}"
        )

    connection = psycopg.connect(
        host=settings.database_reportes_host,
        dbname=settings.database_reportes_name,
        user=settings.database_reportes_user,
        password=settings.database_reportes_password,
        port=settings.database_port,
        sslmode=settings.database_sslmode,
        row_factory=psycopg.rows.dict_row,
    )

    try:
        for database, (host, name, user, password) in REMOTE_DATABASES.items():
            conninfo = make_conninfo(
                host=host,
                dbname=name,
                user=user,
                password=password,
                port=settings.database_port,
                sslmode=settings.database_sslmode,
            )

            connection.execute(
                "SELECT set_config(%s, %s, false)",
                (f"app.dblink.{database}", conninfo),
            )

        yield connection
    finally:
        connection.close()
