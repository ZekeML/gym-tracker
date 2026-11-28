# MEMORY — Gym Tracker

## Estado actual
- Spec 001 (fase 1) aprobada. T1, T2 y T3 completadas; T4 no iniciada.
- Python 3.15.0 funciona: todas las dependencias instalaron con wheels para 3.15.
  No se usó el respaldo de Python 3.13/3.14.
- `.venv` creado en la raíz; dependencias en `requirements.txt` (sin versiones fijas).
- `app/main.py` crea FastAPI y sirve `/` con `app/templates/index.html`.
- `app/schema.sql` define las 5 tablas y sus restricciones.
- `app/db.py`: `connect(path)` activa `PRAGMA foreign_keys = ON` en cada conexión;
  `init_db(path)` crea las tablas si faltan y fija `PRAGMA user_version = 1`.
- `app/logic/dates.py`: `week_start(day)` devuelve el lunes de esa semana.
- `app/logic/validation.py`: `validate_set`, `validate_session_date` y
  `validate_template_items`, sin acceso a base ni web y sin `date.today()`.
- `app/logic/templates.py`: `resolve_version(versions, weekday, day)`.
- `pytest`: 95 pruebas en verde (app, base de datos y lógica pura).

## Decisiones
- `pytest.ini` agrega la raíz al `pythonpath` para importar `app` al correr `pytest`.
- Starlette 1.10 avisa que `httpx` está deprecado para su TestClient
  (sugiere `httpx2`). Es solo una advertencia; no se cambió la dependencia
  porque el plan fija `httpx`.
- `exercise.name_key` es una columna normal: la normalización (minúsculas) la
  hará la capa de aplicación en T4; la base solo garantiza su unicidad.
- Las claves foráneas de `template_item.template_version_id` y
  `session_set.session_id` usan el comportamiento por defecto (NO ACTION),
  porque el plan solo pide `ON DELETE RESTRICT` para `exercise_id`.
- `init_db` es idempotente (`CREATE TABLE IF NOT EXISTS`) y se puede llamar
  sobre una base existente sin perder datos.
- Las pruebas de base usan `tmp_path` de pytest; nunca tocan `data/`.
- `validate_set` devuelve `(peso, reps)` o `None` si ambos campos están vacíos;
  lanza `ValueError` con mensaje en español si falta un campo o hay un valor
  inválido. Acepta coma o punto decimal y rechaza `NaN`/`inf`.
- `validate_session_date` devuelve la fecha si no es futura; si es futura,
  lanza `ValueError`.
- `validate_template_items` recibe una lista de diccionarios con
  `exercise_id`, `planned_sets` y `planned_reps`; devuelve una lista normalizada
  con enteros y lanza `ValueError` si un ejercicio se repite o un valor previsto
  no es un entero mayor que 0.
- `resolve_version` recibe versiones tipo diccionario (`weekday`, `valid_from`
  como `date`) y devuelve la versión vigente o `None`. Una fecha anterior a la
  primera versión devuelve `None`, tal como dice el algoritmo del plan.
- Los mensajes de validación están en español porque son textos de interfaz.

## Siguiente
- T4: ejercicios (rutas, pantallas y repositorio).
