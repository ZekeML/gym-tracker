import re
from contextlib import closing
from datetime import date

import pytest
from fastapi.testclient import TestClient

from app import db
from app.main import create_app


TODAY = date(2026, 1, 5)
NEXT_WEEK = date(2026, 1, 12)


@pytest.fixture
def db_path(tmp_path):
    return tmp_path / "gym-test.db"


@pytest.fixture
def client(db_path):
    app = create_app(db_path, today_provider=lambda: TODAY)
    with TestClient(app) as test_client:
        yield test_client


def add_exercise(db_path, name):
    with closing(db.connect(db_path)) as conn:
        cursor = conn.execute(
            "INSERT INTO exercise (name, name_key) VALUES (?, ?)",
            (name, name.lower()),
        )
        conn.commit()
        return cursor.lastrowid


def save_template(client, weekday, *, is_rest=False, rows=()):
    data = {}
    if is_rest:
        data["is_rest"] = "on"

    for index, (exercise_id, planned_sets, planned_reps) in enumerate(rows):
        data[f"exercise_id_{index}"] = str(exercise_id)
        data[f"planned_sets_{index}"] = str(planned_sets)
        data[f"planned_reps_{index}"] = str(planned_reps)

    return client.post(
        f"/templates/{weekday}", data=data, follow_redirects=True
    )


def weekday_select(html):
    match = re.search(
        r'<select[^>]*name="weekday"[^>]*>.*?</select>', html, re.DOTALL
    )
    assert match is not None
    return match.group(0)


def date_input(html):
    match = re.search(r'<input[^>]*name="date"[^>]*>', html)
    assert match is not None
    return match.group(0)


def set_field_names(html):
    return re.findall(r'name="(weight|reps)_(\d+)_(\d+)"', html)


def test_home_shows_today_state_and_register_link(client, db_path):
    press = add_exercise(db_path, "Press de banca")
    remo = add_exercise(db_path, "Remo con barra")
    save_template(client, 0, rows=[(press, 3, 10), (remo, 4, 8)])

    response = client.get("/")

    assert response.status_code == 200
    assert "Lunes" in response.text
    assert "2026-01-05" in response.text
    assert "2 ejercicios" in response.text
    assert "Registrar sesión" in response.text
    assert 'href="/sessions/new"' in response.text


def test_home_shows_rest_day(client):
    save_template(client, 0, is_rest=True)

    response = client.get("/")

    assert "Descanso" in response.text


def test_home_shows_unconfigured_day(client):
    response = client.get("/")

    assert "Sin configurar" in response.text


def test_session_page_defaults_to_today_template_and_date(client, db_path):
    press = add_exercise(db_path, "Press de banca")
    remo = add_exercise(db_path, "Remo con barra")
    save_template(client, 0, rows=[(press, 3, 10), (remo, 2, 8)])

    response = client.get("/sessions/new")
    text = response.text

    assert response.status_code == 200
    assert "2026-01-05" in date_input(text)
    assert re.search(r'<option value="0"[^>]*selected', weekday_select(text))
    assert "Press de banca" in text
    assert "Remo con barra" in text
    assert "Previsto: 3 series de 10" in text
    assert "Previsto: 2 series de 8" in text
    assert "Agregar serie" in text
    assert 'name="note"' in text
    assert text.count('inputmode="decimal"') == 5
    assert text.count('inputmode="numeric"') == 5
    assert set_field_names(text) == [
        ("weight", str(press), "1"),
        ("reps", str(press), "1"),
        ("weight", str(press), "2"),
        ("reps", str(press), "2"),
        ("weight", str(press), "3"),
        ("reps", str(press), "3"),
        ("weight", str(remo), "1"),
        ("reps", str(remo), "1"),
        ("weight", str(remo), "2"),
        ("reps", str(remo), "2"),
    ]


def test_session_page_lists_only_training_templates(client, db_path):
    press = add_exercise(db_path, "Press de banca")
    save_template(client, 0, rows=[(press, 3, 10)])
    save_template(client, 1, is_rest=True)

    select = weekday_select(client.get("/sessions/new").text)

    assert 'value="0"' in select
    assert 'value="1"' not in select
    assert 'value="2"' not in select


def test_session_page_loads_the_requested_template(client, db_path):
    press = add_exercise(db_path, "Press de banca")
    remo = add_exercise(db_path, "Remo con barra")
    save_template(client, 0, rows=[(press, 3, 10)])
    save_template(client, 1, rows=[(remo, 4, 8)])

    text = client.get("/sessions/new?weekday=1&date=2026-01-05").text

    assert "Remo con barra" in text
    assert "Press de banca" not in text
    assert re.search(r'<option value="1"[^>]*selected', weekday_select(text))
    assert "2026-01-05" in date_input(text)
    assert "Previsto: 4 series de 8" in text


def test_session_page_uses_the_version_valid_on_the_chosen_date(db_path):
    db.init_db(db_path)
    press = add_exercise(db_path, "Press de banca")
    remo = add_exercise(db_path, "Remo con barra")

    first_app = create_app(db_path, today_provider=lambda: TODAY)
    with TestClient(first_app) as first_client:
        save_template(first_client, 0, rows=[(press, 3, 10)])

    second_app = create_app(db_path, today_provider=lambda: NEXT_WEEK)
    with TestClient(second_app) as second_client:
        save_template(second_client, 0, rows=[(press, 4, 12), (remo, 2, 8)])

    app = create_app(db_path, today_provider=lambda: TODAY)
    with TestClient(app) as test_client:
        early = test_client.get("/sessions/new?weekday=0&date=2026-01-08").text
        late = test_client.get("/sessions/new?weekday=0&date=2026-01-15").text

    assert "Previsto: 3 series de 10" in early
    assert "Remo con barra" not in early
    assert "Previsto: 4 series de 12" in late
    assert "Remo con barra" in late


def test_session_page_before_first_version_uses_the_first_version(client, db_path):
    press = add_exercise(db_path, "Press de banca")
    save_template(client, 0, rows=[(press, 3, 10)])

    text = client.get("/sessions/new?weekday=0&date=2026-01-01").text

    assert "Previsto: 3 series de 10" in text
    assert "Press de banca" in text


def test_session_page_without_training_templates_links_to_templates(client):
    response = client.get("/sessions/new")

    assert response.status_code == 200
    assert "No hay plantillas de entrenamiento" in response.text
    assert 'href="/templates"' in response.text
    assert 'name="weight_' not in response.text


def test_session_page_with_only_rest_templates_has_no_session_form(client):
    save_template(client, 0, is_rest=True)

    text = client.get("/sessions/new").text

    assert "No hay plantillas de entrenamiento" in text
    assert 'name="weight_' not in text


def test_session_page_does_not_pick_another_day_when_today_is_rest(client, db_path):
    press = add_exercise(db_path, "Press de banca")
    save_template(client, 0, is_rest=True)
    save_template(client, 1, rows=[(press, 3, 10)])

    text = client.get("/sessions/new").text
    select = weekday_select(text)

    assert re.search(r'<option value=""[^>]*selected', select)
    assert 'name="weight_' not in text
    assert "Elegí una plantilla de entrenamiento" in text


def test_session_page_reports_an_invalid_date(client):
    text = client.get("/sessions/new?date=no-es-fecha").text

    assert "La fecha no es válida." in text


def test_session_page_reports_a_non_training_weekday(client, db_path):
    save_template(client, 0, is_rest=True)

    text = client.get("/sessions/new?weekday=0&date=2026-01-05").text

    assert "Esa plantilla no es de entrenamiento" in text
    assert 'name="weight_' not in text


def test_session_page_limits_the_date_to_today(client, db_path):
    press = add_exercise(db_path, "Press de banca")
    save_template(client, 0, rows=[(press, 3, 10)])

    text = client.get("/sessions/new").text

    assert 'max="2026-01-05"' in date_input(text)
