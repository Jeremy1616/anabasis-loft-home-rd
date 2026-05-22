# Tarea — Capa de seguridad (skill `setup-security`)

**Fecha:** 2026-05-21
**Estado:** ✅ Completo

## Lo que se hizo

- `core/utils/security.py` — 5 defensas implementadas. 14/14 ataques bloqueados.
- `core/utils/config_loader.py` — whitelist de `agency_id` + 3 capas anti path-traversal.
- `config/agencies/test_agency.json` — agencia ficticia para desarrollo (sin datos reales de Loft Home RD).
- `api/modal_endpoint.py` — endpoint con 4 capas de seguridad (esqueleto; el grafo se conectó después).
- `.env.example` — template de variables de entorno.
- `scripts/test_security.py` — 20 tests, 14 ataques bloqueados. ✅

## Reglas de seguridad aplicadas (del CLAUDE.md)

1. Nunca path traversal — whitelist `agency_id` antes de tocar filesystem.
2. Nunca exponer `str(e)` al cliente — log interno, mensaje genérico afuera (`safe_error_response`).
3. Verificación HMAC de webhooks Meta + autenticación del endpoint (`N8N_SHARED_SECRET`).

## Cómo verificar

```bash
./.venv/Scripts/python.exe scripts/test_security.py
```
