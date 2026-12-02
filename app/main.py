from datetime import date
from pathlib import Path
from urllib.parse import urlencode

from fastapi import FastAPI, Form, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app import db, repository
from app.logic.templates import resolve_version, version_for_session
from app.logic.validation import normalize_exercise_name, validate_template_items

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_DB_PATH = BASE_DIR.parent / "data" / "gym.db"

WEEKDAYS = (
    "Lunes",
    "Martes",
    "Miércoles",
    "Jueves",
    "Viernes",
    "Sábado",
    "Domingo",
)

templates = Jinja2Templates(directory=BASE_DIR / "templates")


def create_app(db_path=None, today_provider=None):
    if db_path is None:
        db_path = DEFAULT_DB_PATH
    if today_provider is None:
        today_provider = date.today

    application = FastAPI(title="Gym Tracker")
    application.mount(
        "/static", StaticFiles(directory=BASE_DIR / "static"), name="static"
    )
    db.init_db(db_path)

    def redirect_with_messages(path, *, ok=None, error=None):
        params = {}
        if ok is not None:
            params["ok"] = ok
        if error is not None:
            params["error"] = error

        if params:
            path = f"{path}?{urlencode(params)}"
        return RedirectResponse(path, status_code=303)

    def redirect_to_exercises(*, ok=None, error=None):
        return redirect_with_messages("/exercises", ok=ok, error=error)

    def redirect_to_template(weekday, *, ok=None, error=None):
        return redirect_with_messages(f"/templates/{weekday}", ok=ok, error=error)

    @application.get("/", response_class=HTMLResponse)
    def home(request: Request):
        today = today_provider()
        versions = repository.list_template_versions(db_path, today.weekday())
        current = resolve_version(versions, today.weekday(), today)
        counts = repository.template_item_counts(db_path)

        return templates.TemplateResponse(
            request,
            "index.html",
            {
                "title": "Gym Tracker",
                "active": "home",
                "today": today,
                "weekday_name": WEEKDAYS[today.weekday()],
                "state": _template_state(current, counts),
                "valid_from": (
                    current["valid_from"] if current is not None else None
                ),
            },
        )

    @application.get("/sessions/new", response_class=HTMLResponse)
    def session_new_page(
        request: Request,
        weekday: str | None = None,
        session_date: str | None = Query(None, alias="date"),
    ):
        today = today_provider()
        chosen_date = today
        error_message = None

        if session_date is not None and session_date.strip():
            try:
                chosen_date = date.fromisoformat(session_date.strip())
            except ValueError:
                error_message = "La fecha no es válida."

        versions = repository.list_template_versions(db_path)
        versions_by_weekday = {number: [] for number in range(7)}
        for version in versions:
            versions_by_weekday[version["weekday"]].append(version)

        choices = []
        for number, name in enumerate(WEEKDAYS):
            version = version_for_session(
                versions_by_weekday[number], number, chosen_date
            )
            if version is None or version["is_rest"]:
                continue
            choices.append(
                {
                    "weekday": number,
                    "name": name,
                    "version": version,
                }
            )

        selected_weekday = None
        weekday_was_requested = weekday is not None
        if weekday_was_requested and weekday.strip():
            try:
                requested_weekday = int(weekday)
            except ValueError:
                error_message = (
                    error_message or "La plantilla elegida no es válida."
                )
            else:
                if requested_weekday not in range(7):
                    error_message = (
                        error_message or "La plantilla elegida no es válida."
                    )
                elif any(
                    choice["weekday"] == requested_weekday
                    for choice in choices
                ):
                    selected_weekday = requested_weekday
                else:
                    error_message = error_message or (
                        "Esa plantilla no es de entrenamiento en la fecha "
                        "elegida."
                    )

        if not weekday_was_requested and any(
            choice["weekday"] == today.weekday() for choice in choices
        ):
            selected_weekday = today.weekday()

        selected_choice = next(
            (
                choice
                for choice in choices
                if choice["weekday"] == selected_weekday
            ),
            None,
        )
        items = (
            repository.list_template_items(
                db_path, selected_choice["version"]["id"]
            )
            if selected_choice is not None
            else []
        )

        return templates.TemplateResponse(
            request,
            "session_new.html",
            {
                "title": "Registrar sesión",
                "active": "sessions",
                "today": today,
                "chosen_date": chosen_date,
                "choices": choices,
                "selected_weekday": selected_weekday,
                "selected_choice": selected_choice,
                "items": items,
                "error_message": error_message,
            },
        )

    @application.get("/exercises", response_class=HTMLResponse)
    def exercises_page(
        request: Request,
        ok: str | None = None,
        error: str | None = None,
    ):
        exercises = repository.list_exercises(db_path)
        return templates.TemplateResponse(
            request,
            "exercises.html",
            {
                "title": "Ejercicios",
                "active": "exercises",
                "exercises": exercises,
                "ok_message": ok,
                "error_message": error,
            },
        )

    @application.post("/exercises")
    def create_exercise(name: str = Form("")):
        try:
            display_name, name_key = normalize_exercise_name(name)
            repository.create_exercise(db_path, display_name, name_key)
        except ValueError as error:
            return redirect_to_exercises(error=str(error))
        return redirect_to_exercises(ok="Ejercicio creado.")

    @application.post("/exercises/{exercise_id}/rename")
    def rename_exercise(exercise_id: int, name: str = Form("")):
        try:
            display_name, name_key = normalize_exercise_name(name)
            repository.rename_exercise(db_path, exercise_id, display_name, name_key)
        except ValueError as error:
            return redirect_to_exercises(error=str(error))
        return redirect_to_exercises(ok="Ejercicio renombrado.")

    @application.post("/exercises/{exercise_id}/delete")
    def delete_exercise(exercise_id: int):
        try:
            repository.delete_exercise(db_path, exercise_id)
        except ValueError as error:
            return redirect_to_exercises(error=str(error))
        return redirect_to_exercises(ok="Ejercicio eliminado.")

    @application.get("/templates", response_class=HTMLResponse)
    def templates_page(request: Request):
        today = today_provider()
        versions = repository.list_template_versions(db_path)
        counts = repository.template_item_counts(db_path)

        versions_by_weekday = {weekday: [] for weekday in range(7)}
        for version in versions:
            versions_by_weekday[version["weekday"]].append(version)

        days = []
        for weekday, name in enumerate(WEEKDAYS):
            current = resolve_version(versions_by_weekday[weekday], weekday, today)
            days.append(
                {
                    "weekday": weekday,
                    "name": name,
                    "state": _template_state(current, counts),
                    "valid_from": (
                        current["valid_from"] if current is not None else None
                    ),
                }
            )

        return templates.TemplateResponse(
            request,
            "templates.html",
            {
                "title": "Plantillas",
                "active": "templates",
                "days": days,
            },
        )

    @application.get("/templates/{weekday}", response_class=HTMLResponse)
    def template_edit_page(
        request: Request,
        weekday: int,
        ok: str | None = None,
        error: str | None = None,
    ):
        _require_weekday(weekday)
        today = today_provider()
        versions = repository.list_template_versions(db_path, weekday)
        current = resolve_version(versions, weekday, today)
        items = (
            repository.list_template_items(db_path, current["id"])
            if current is not None
            else []
        )
        exercises = repository.list_exercises(db_path)

        return templates.TemplateResponse(
            request,
            "template_edit.html",
            {
                "title": f"{WEEKDAYS[weekday]} — Plantilla",
                "active": "templates",
                "weekday": weekday,
                "weekday_name": WEEKDAYS[weekday],
                "is_rest": bool(current["is_rest"]) if current is not None else False,
                "valid_from": current["valid_from"] if current is not None else None,
                "items": items,
                "exercises": exercises,
                "empty_rows": range(len(items), len(items) + 3),
                "ok_message": ok,
                "error_message": error,
            },
        )

    @application.post("/templates/{weekday}")
    async def save_template(weekday: int, request: Request):
        _require_weekday(weekday)
        today = today_provider()
        form = await request.form()
        is_rest = form.get("is_rest") is not None

        try:
            if is_rest:
                items = []
            else:
                raw_items = _template_items_from_form(form)
                if not raw_items:
                    raise ValueError(
                        "Un día de entrenamiento debe tener al menos un ejercicio "
                        "o marcarse como descanso."
                    )
                items = validate_template_items(raw_items)

            versions = repository.list_template_versions(db_path, weekday)
            current = resolve_version(versions, weekday, today)
            current_items = (
                repository.list_template_items(db_path, current["id"])
                if current is not None
                else []
            )

            if current is not None and _same_template(
                current, current_items, is_rest, items
            ):
                return redirect_to_template(weekday, ok="Sin cambios.")

            existing_today_id = next(
                (
                    version["id"]
                    for version in versions
                    if version["valid_from"] == today
                ),
                None,
            )
            repository.save_template_version(
                db_path,
                weekday,
                today,
                is_rest,
                items,
                existing_version_id=existing_today_id,
            )
        except ValueError as error:
            return redirect_to_template(weekday, error=str(error))

        return redirect_to_template(weekday, ok="Plantilla guardada.")

    return application


def _require_weekday(weekday):
    if weekday not in range(7):
        raise HTTPException(status_code=404, detail="Día de la semana inexistente.")


def _template_state(version, counts):
    if version is None:
        return "Sin configurar"
    if version["is_rest"]:
        return "Descanso"

    count = counts.get(version["id"], 0)
    return f"{count} ejercicio" if count == 1 else f"{count} ejercicios"


def _form_text(form, key):
    value = form.get(key, "")
    return value.strip() if isinstance(value, str) else ""


def _template_items_from_form(form):
    indices = set()
    for key in form.keys():
        if key.startswith("exercise_id_"):
            suffix = key.removeprefix("exercise_id_")
            if suffix.isdigit():
                indices.add(int(suffix))

    items = []
    for index in sorted(indices):
        if form.get(f"remove_{index}") is not None:
            continue

        exercise_id = _form_text(form, f"exercise_id_{index}")
        planned_sets = _form_text(form, f"planned_sets_{index}")
        planned_reps = _form_text(form, f"planned_reps_{index}")

        if not exercise_id and not planned_sets and not planned_reps:
            continue
        if not exercise_id:
            raise ValueError(
                "Elegí un ejercicio en cada fila con series o repeticiones."
            )

        try:
            exercise_id_value = int(exercise_id)
        except ValueError as error:
            raise ValueError("Elegí un ejercicio válido.") from error

        items.append(
            {
                "exercise_id": exercise_id_value,
                "planned_sets": planned_sets,
                "planned_reps": planned_reps,
            }
        )

    return items


def _same_template(version, current_items, is_rest, items):
    if version["is_rest"] != is_rest:
        return False

    current_values = [
        (item["exercise_id"], item["planned_sets"], item["planned_reps"])
        for item in current_items
    ]
    new_values = [
        (item["exercise_id"], item["planned_sets"], item["planned_reps"])
        for item in items
    ]
    return current_values == new_values
