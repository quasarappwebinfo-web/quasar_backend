# Resumen semanal de bitácoras

Los sábados a las **7:00 p. m., hora de Colombia**, los super admin activos reciben **un solo correo** con el PDF de la semana de cada obra activa.

La semana va de lunes a sábado. Cada PDF es el mismo informe ejecutivo de la bitácora (`build_informe_pdf`): actividades de las bitácoras que cruzan esos días, asistencia y fotos. Una obra sin bitácora en esa semana igual lleva su PDF, y el informe lo dice.

No entran obras inactivas, terminadas o canceladas. El correo sale solo si el usuario es super admin (`is_super = 1` o rol `super_admin`), está activo y tiene correo.

## Qué corre el sábado

El servicio `cron` de Compose no levanta la API. A las 19:00 llama:

```bash
python -m app.cli enviar-resumen-bitacora --programado
```

`--programado` respeta `BITACORA_WEEKLY_MAIL_ENABLED`.

| Entorno | ¿Envía solo? |
|---------|----------------|
| Producción | Sí. El compose deja `BITACORA_WEEKLY_MAIL_ENABLED=true` en el servicio `cron`. |
| Local y pruebas | No. El flag queda en `false` para no mandar el correo de prueba cada sábado. |

Hace falta Gmail (`GMAIL_ADDRESS` y `GMAIL_APPLICATION_PASSWORD`), el mismo de la recuperación de acceso. Es `smtp.gmail.com:587` con STARTTLS y no usa un buzón de Hostinger. Sin eso el comando termina con error y no hay correo.

## Probarlo sin esperar al sábado

Desde la carpeta del backend, contra el stack que ya está arriba:

```bash
docker compose --env-file .env exec backend python -m app.cli enviar-resumen-bitacora --sin-enviar
```

Arma los PDF y no los envía. Para mandar el correo de una vez, en local o en pruebas:

```bash
docker compose --env-file .env exec backend python -m app.cli enviar-resumen-bitacora
```

En el servidor de pruebas el archivo es `docker-compose.staging.yml`. En producción, `docker-compose.prod.yml`. `--fecha 2026-12-06` usa esa fecha como referencia; si cae entre lunes y viernes, el rango corta ese día.

## Dejarlo andando

El servicio entra con el resto del stack. La imagen tiene que incluir `cron`, así que el primer despliegue de este cambio reconstruye:

```bash
docker compose --env-file .env up -d --build
```

En producción:

```bash
docker compose -f docker-compose.prod.yml --env-file .env up -d --build
```

Los logs del sábado:

```bash
docker compose -f docker-compose.prod.yml --env-file .env logs cron
```

Para apagarlo en producción sin bajar la API, en el servicio `cron` pon `BITACORA_WEEKLY_MAIL_ENABLED: "false"` y vuelve a levantar ese servicio.
