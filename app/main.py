from pathlib import Path
from urllib.parse import urlencode

from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app import db, repository
from app.logic.validation import normalize_exercise_name

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_DB_PATH = BASE_DIR.parent / "data" / "gym.db"

templates = Jinja2Templates(directory=BASE_DIR / "templates")


def create_app(db_path=None):
    if db_path is None:
        db_path = DEFAULT_DB_PATH

    application = FastAPI(title="Gym Tracker")
    application.mount(
        "/static", StaticFiles(directory=BASE_DIR / "static"), name="static"
    )
    db.init_db(db_path)

    def redirect_to_exercises(*, ok=None, error=None):
        params = {}
        if ok is not None:
            params["ok"] = ok
        if error is not None:
            params["error"] = error

        url = "/exercises"
        if params:
            url = f"{url}?{urlencode(params)}"
        return RedirectResponse(url, status_code=303)

    @application.get("/", response_class=HTMLResponse)
    def home(request: Request):
        return templates.TemplateResponse(
            request,
            "index.html",
            {"title": "Gym Tracker", "active": "home"},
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

    return application
