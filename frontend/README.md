# Frontend

Aplicación React + TypeScript para el gestor comercial.

## Desarrollo

1. Copia `.env.example` a `.env` y ajusta las URLs de los servicios si es necesario.
2. Ejecuta `npm install`.
3. Ejecuta `npm run dev`.

En desarrollo, las llamadas usan rutas `/api/{servicio}` y Vite las reenvía a las URLs configuradas en `VITE_*_API_URL`. Esto evita depender de CORS en los navegadores durante el desarrollo local.

La navegación, las rutas y las acciones de escritura usan los códigos `permissions` que Identidad firma en el JWT. Si el permiso no está presente o la sesión aún no se verificó, la interfaz oculta la opción; las APIs siguen aplicando la autorización RBAC como control definitivo. Al cambiar de usuario o cerrar sesión se descarta el estado de permisos anterior.

## Producción

Configura las variables `VITE_*_API_URL` con las direcciones accesibles desde el navegador y asegúrate de que cada servicio permita el origen del frontend mediante CORS, o publica el frontend detrás de un reverse proxy/gateway que enrute las solicitudes a los servicios. El proxy de Vite solo se ejecuta en desarrollo.

La página de Reportes obtiene las vistas autorizadas desde el catálogo del servicio y refresca el catálogo y la vista seleccionada cada 30 segundos. El botón **Actualizar** solicita ambos de inmediato.
