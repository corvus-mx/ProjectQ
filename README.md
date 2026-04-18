# TableSaaS

**MVP SaaS** para convertir fotos de tablas manuscritas en archivos Excel.
Backend API-first, OCR offline (PaddleOCR), multi-tenant con auth + API keys,
y procesamiento async en background.

## Arquitectura

```
                            ┌────────────────┐
      usuario / integración ─┤  FastAPI (API) │──┐
                            └────────────────┘   │ enqueue
                                    │           ▼
                            ┌────────────────┐  ┌────────────┐
                            │  PostgreSQL    │◄─┤  Redis +   │
                            │  (users,       │  │  ARQ queue │
                            │   conversions) │  └────────────┘
                            └────────────────┘           │
                                    │                    ▼
                                    │            ┌──────────────┐
                                    └────────────┤   Worker     │
                                                 │ (PaddleOCR + │
                                                 │  img2table)  │
                                                 └──────┬───────┘
                                                        │
                                               ┌────────▼─────────┐
                                               │ Storage          │
                                               │ (local / S3 /    │
                                               │  MinIO)          │
                                               └──────────────────┘
```

### Componentes

| Capa | Tecnología | Por qué |
|---|---|---|
| API | FastAPI + Pydantic v2 | Async, OpenAPI auto, tipos estrictos |
| Auth | JWT (PyJWT) + Argon2 | Stateless, password hashing moderno |
| Programática | API keys con hash SHA-256 | Un secreto por cliente, revocables |
| DB | PostgreSQL + SQLAlchemy 2 async | Estándar, migraciones con Alembic |
| Queue | ARQ sobre Redis | Async nativo, más simple que Celery |
| Storage | Local / S3 (boto3) / MinIO | Adaptador swapeable — dev local, prod S3 |
| OCR | PaddleOCR (Apache 2.0) | Mejor open source para manuscrito multi-idioma |
| Tabla | img2table (MIT) | Detección de estructura + export a Excel |
| Frontend | HTML mínimo + vanilla JS | MVP — reemplazar con Next/React cuando toque |
| Logs | structlog | JSON estructurado, request IDs |
| Observabilidad | `/healthz`, `/readyz`, X-Request-ID | Kubernetes-ready |

## Estructura del repo

```
app/
  core/        config, logging, security (JWT + Argon2 + API keys), errores
  db/          SQLAlchemy Base, sesión async, modelos
  schemas/     Pydantic request/response
  services/    storage adapter, extracción OCR, cuotas
  workers/     ARQ worker + tasks (process_conversion)
  api/
    deps.py    FastAPI dependencies (auth, db, arq)
    routes/    auth, users, conversions, api_keys, health
  main.py      app factory
  static/      frontend estático
alembic/       migraciones
tests/         pytest + httpx ASGITransport
Dockerfile.api
Dockerfile.worker
docker-compose.yml
pyproject.toml
Makefile
```

## Correr en local

**Con Docker Compose** (recomendado — todo en un comando):

```bash
cp .env.example .env
docker compose up --build
```

Abre <http://localhost:8000>.

**Sin Docker** (solo si ya tienes Postgres + Redis):

```bash
pip install -e ".[dev,ocr]"
cp .env.example .env
# Ajusta DATABASE_URL, REDIS_URL, JWT_SECRET en .env
alembic upgrade head

# Terminal 1
uvicorn app.main:app --reload

# Terminal 2
arq app.workers.worker.WorkerSettings
```

## API

Documentación interactiva en `/docs` (Swagger) y `/redoc`.

### Flujo básico

```bash
# 1. Registrar
curl -X POST http://localhost:8000/v1/auth/register \
  -H "Content-Type: application/json" \
  -d '{"email":"u@ex.com","password":"supersecret123"}'
# → {"access_token": "eyJ...", ...}

# 2. Subir foto (devuelve 202 + conversion_id)
TOKEN=eyJ...
curl -X POST http://localhost:8000/v1/conversions \
  -H "Authorization: Bearer $TOKEN" \
  -F "file=@tabla.jpg" -F "lang=es"
# → {"id":"abc…","status":"queued",...}

# 3. Consultar estado
curl -H "Authorization: Bearer $TOKEN" \
  http://localhost:8000/v1/conversions/abc…

# 4. Descargar cuando status=completed
curl -OJ -H "Authorization: Bearer $TOKEN" \
  http://localhost:8000/v1/conversions/abc…/download
```

### API keys (uso programático)

```bash
# Crear (la plaintext key sólo aparece una vez)
curl -X POST http://localhost:8000/v1/api-keys \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"name":"prod"}'
# → {"id":"…","key":"tsk_XYZ...","key_prefix":"tsk_XYZ…",...}

# Usar como alternativa al JWT
curl -H "X-API-Key: tsk_XYZ..." http://localhost:8000/v1/users/me
```

## Planes y cuotas

Configurables vía env (`.env.example`):

| Plan | Conversiones/mes |
|---|---|
| `free` | 10 |
| `pro` | 1000 |
| `enterprise` | ilimitado |

La cuota se valida en cada POST `/v1/conversions` y devuelve `402 quota_exceeded`
cuando se agota. Los conteos se miden por mes calendario UTC.

## Desarrollo

```bash
make install       # instala deps dev + ocr
make test          # corre pytest (usa SQLite in-memory, sin Docker)
make lint          # ruff
make typecheck     # mypy
make up            # solo dependencias (postgres/redis/minio)
make api           # uvicorn reload
make worker        # arq worker
make migrate       # alembic upgrade head
make revision msg="add thing"   # autogenera migración
```

## Seguridad

- Passwords: Argon2id (OWASP recomendado), nunca en plaintext.
- API keys: sólo se guarda SHA-256, prefijo visible para UI (`tsk_XYZ…`).
- JWT con TTL corto (60 min por defecto) — rotar `JWT_SECRET` rota toda la flota.
- SQL inyección: SQLAlchemy 2 con parámetros (nunca f-string en queries).
- Path traversal: el adaptador local valida que las claves no escapen el base path.
- Tamaño máximo de upload configurable (default 25 MB).

## Pendientes para producción

MVP ≠ listo-para-vender. Checklist antes de abrir a usuarios pagos:

- [x] Rate limiting por IP (slowapi; configurable en `.env`).
- [x] Borrado automático de archivos viejos (`cleanup_expired_files` cron en ARQ).
- [x] Endpoints admin (`/v1/admin/users`, `/v1/admin/conversions`).
- [x] CI con GitHub Actions (ruff + mypy + pytest + docker build).
- [ ] Billing real (Stripe webhooks → actualiza `users.plan`).
- [ ] Verificación de email + recuperación de contraseña.
- [ ] Rate limit por API key además de IP.
- [ ] TLS + reverse proxy (Caddy/nginx/Traefik).
- [ ] Backups automáticos de Postgres + lifecycle S3.
- [ ] Métricas/trazas (Prometheus + OpenTelemetry).
- [ ] Términos de servicio + política de privacidad (sobre todo por datos manuscritos).
- [ ] GPU en worker si se escala (PaddleOCR soporta CUDA).

## Admin

Para promover un usuario a admin (no hay endpoint — por diseño):

```bash
docker compose exec postgres psql -U tablesaas -d tablesaas \
  -c "UPDATE users SET is_admin = true WHERE email = 'tu@email.com';"
```

Luego los endpoints bajo `/v1/admin/*` se abren con el mismo JWT.

## Retention

Configurable vía env:

| Variable | Default | Qué hace |
|---|---|---|
| `INPUT_RETENTION_DAYS` | 30 | Borra imagen original tras N días (fila se conserva) |
| `OUTPUT_RETENTION_DAYS` | 90 | Borra Excel generado tras N días |

El worker corre `cleanup_expired_files` todos los días a las 03:17 UTC.

## Rate limiting

| Variable | Default | Qué hace |
|---|---|---|
| `RATE_LIMIT_ENABLED` | `true` | Master switch |
| `RATE_LIMIT_AUTH_PER_MINUTE` | 10 | Register/login por IP |
| `RATE_LIMIT_ANON_PER_MINUTE` | 30 | Resto anónimos |
| `RATE_LIMIT_USER_PER_MINUTE` | 120 | Usuarios autenticados (por ahora aplica por IP) |

## Licencia

Código: MIT. Stack OCR: Apache 2.0.
