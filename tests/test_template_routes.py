from contextlib import closing
from datetime import date

import pytest
from fastapi.testclient import TestClient

from app import db
from app.main import create_app


TODAY = date(2026, 1, 5)
NEXT_WEEK = date(2026, 1, 12)
WEEKDAY_NAMES = [
    "Lunes",
    "Martes",
    "Miércoles",
    "Jueves",
    "Viernes",
    "Sábado",
    "Domingo",
]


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


def fetch_versions(db_path, weekday=None):
    with closing(db.connect(db_path)) as conn:
        if weekday is None:
            return conn.execute(
                "SELECT id, weekday, valid_from, is_rest FROM template_version "
                "ORDER BY weekday, valid_from"
            ).fetchall()
        return conn.execute(
            "SELECT id, weekday, valid_from, is_rest FROM template_version "
            "WHERE weekday = ? ORDER BY valid_from",
            (weekday,),
        ).fetchall()


def fetch_items(db_path, version_id):
    with closing(db.connect(db_path)) as conn:
        return conn.execute(
            "SELECT exercise_id, position, planned_sets, planned_reps "
            "FROM template_item WHERE template_version_id = ? ORDER BY position",
            (version_id,),
        ).fetchall()


def item_values(rows):
    return [
        (row["exercise_id"], row["planned_sets"], row["planned_reps"])
        for row in rows
    ]


def session_rows(db_path):
    with closing(db.connect(db_path)) as conn:
        return [
            tuple(row)
            for row in conn.execute(
                "SELECT date, template_weekday, note FROM session ORDER BY id"
            ).fetchall()
        ]


def session_set_rows(db_path):
    with closing(db.connect(db_path)) as conn:
        return [
            tuple(row)
            for row in conn.execute(
                "SELECT exercise_id, set_number, weight_kg, reps "
                "FROM session_set ORDER BY id"
            ).fetchall()
        ]


def test_save_creates_version_with_injected_date_and_full_list(client, db_path):
    press = add_exercise(db_path, "Press de banca")
    remo = add_exercise(db_path, "Remo con barra")

    response = save_template(client, 0, rows=[(press, 3, 10), (remo, 4, 8)])

    assert "Plantilla guardada." in response.text
    versions = fetch_versions(db_path, 0)
    assert len(versions) == 1
    assert versions[0]["valid_from"] == "2026-01-05"
    assert versions[0]["is_rest"] == 0
    assert item_values(fetch_items(db_path, versions[0]["id"])) == [
        (press, 3, 10),
        (remo, 4, 8),
    ]


def test_saving_twice_the_same_day_keeps_one_version(client, db_path):
    press = add_exercise(db_path, "Press de banca")

    save_template(client, 0, rows=[(press, 3, 10)])
    save_template(client, 0, rows=[(press, 4, 12)])

    versions = fetch_versions(db_path, 0)
    assert len(versions) == 1
    assert item_values(fetch_items(db_path, versions[0]["id"])) == [(press, 4, 12)]


def test_saving_another_weekday_keeps_the_previous_day_intact(client, db_path):
    press = add_exercise(db_path, "Press de banca")
    remo = add_exercise(db_path, "Remo con barra")

    save_template(client, 0, rows=[(press, 3, 10)])
    monday_version = fetch_versions(db_path, 0)[0]
    monday_items = item_values(fetch_items(db_path, monday_version["id"]))

    save_template(client, 1, rows=[(remo, 4, 8)])

    assert len(fetch_versions(db_path, 0)) == 1
    assert item_values(fetch_items(db_path, monday_version["id"])) == monday_items
    assert len(fetch_versions(db_path, 1)) == 1


def test_new_version_on_a_later_date_keeps_the_old_version(db_path):
    db.init_db(db_path)
    press = add_exercise(db_path, "Press de banca")
    remo = add_exercise(db_path, "Remo con barra")

    first_app = create_app(db_path, today_provider=lambda: TODAY)
    with TestClient(first_app) as first_client:
        save_template(first_client, 0, rows=[(press, 3, 10)])

    old_version = fetch_versions(db_path, 0)[0]
    old_items = item_values(fetch_items(db_path, old_version["id"]))

    second_app = create_app(db_path, today_provider=lambda: NEXT_WEEK)
    with TestClient(second_app) as second_client:
        save_template(second_client, 0, rows=[(press, 4, 12), (remo, 3, 8)])

    versions = fetch_versions(db_path, 0)
    assert [row["valid_from"] for row in versions] == ["2026-01-05", "2026-01-12"]
    assert item_values(fetch_items(db_path, versions[0]["id"])) == old_items
    assert item_values(fetch_items(db_path, versions[1]["id"])) == [
        (press, 4, 12),
        (remo, 3, 8),
    ]


def test_editing_a_template_does_not_change_a_registered_session(client, db_path):
    press = add_exercise(db_path, "Press de banca")

    with closing(db.connect(db_path)) as conn:
        session_id = conn.execute(
            "INSERT INTO session (date, template_weekday, note) VALUES (?, ?, ?)",
            ("2026-01-05", 0, "sesión previa"),
        ).lastrowid
        conn.execute(
            """
            INSERT INTO session_set
                (session_id, exercise_id, set_number, weight_kg, reps)
            VALUES (?, ?, ?, ?, ?)
            """,
            (session_id, press, 1, 50.0, 10),
        )
        conn.commit()

    before_sessions = session_rows(db_path)
    before_sets = session_set_rows(db_path)

    save_template(client, 0, rows=[(press, 5, 12)])

    assert session_rows(db_path) == before_sessions
    assert session_set_rows(db_path) == before_sets


def test_rest_day_creates_a_version_without_items(client, db_path):
    response = save_template(client, 2, is_rest=True)

    assert "Plantilla guardada." in response.text
    versions = fetch_versions(db_path, 2)
    assert len(versions) == 1
    assert versions[0]["is_rest"] == 1
    assert fetch_items(db_path, versions[0]["id"]) == []


def test_repeated_exercise_is_rejected_without_saving(client, db_path):
    press = add_exercise(db_path, "Press de banca")

    response = save_template(client, 0, rows=[(press, 3, 10), (press, 4, 8)])

    assert "Un ejercicio no puede repetirse en la misma plantilla." in response.text
    assert fetch_versions(db_path, 0) == []


@pytest.mark.parametrize(
    ("planned_sets", "planned_reps"),
    [
        (0, 10),
        (-1, 10),
        ("2.5", 10),
        ("x", 10),
        (3, 0),
        (3, -1),
        (3, "2.5"),
        (3, "x"),
    ],
)
def test_invalid_planned_values_are_rejected(
    client, db_path, planned_sets, planned_reps
):
    press = add_exercise(db_path, "Press de banca")

    response = save_template(
        client, 0, rows=[(press, planned_sets, planned_reps)]
    )

    assert "deben ser un entero mayor que 0." in response.text
    assert fetch_versions(db_path, 0) == []


def test_empty_training_day_is_rejected(client, db_path):
    response = save_template(client, 0)

    assert (
        "Un día de entrenamiento debe tener al menos un ejercicio o marcarse "
        "como descanso." in response.text
    )
    assert fetch_versions(db_path, 0) == []


def test_identical_content_reports_no_changes(client, db_path):
    press = add_exercise(db_path, "Press de banca")

    save_template(client, 0, rows=[(press, 3, 10)])
    response = save_template(client, 0, rows=[(press, 3, 10)])

    assert "Sin cambios." in response.text
    assert len(fetch_versions(db_path, 0)) == 1


@pytest.mark.parametrize("method", ["get", "post"])
def test_invalid_weekday_returns_404(client, method):
    if method == "get":
        response = client.get("/templates/7")
    else:
        response = client.post("/templates/7", data={})

    assert response.status_code == 404


def test_templates_overview_shows_seven_days_and_states(client, db_path):
    press = add_exercise(db_path, "Press de banca")
    remo = add_exercise(db_path, "Remo con barra")

    response = client.get("/templates")
    assert response.status_code == 200
    for name in WEEKDAY_NAMES:
        assert name in response.text
    assert response.text.count("Sin configurar") == 7

    save_template(client, 0, rows=[(press, 3, 10), (remo, 4, 8)])
    save_template(client, 1, is_rest=True)

    response = client.get("/templates")
    assert "2 ejercicios" in response.text
    assert "Descanso" in response.text
    assert "Desde 2026-01-05" in response.text


def test_edit_page_shows_saved_items_and_three_empty_rows(client, db_path):
    press = add_exercise(db_path, "Press de banca")
    save_template(client, 0, rows=[(press, 3, 10)])

    response = client.get("/templates/0")

    assert response.status_code == 200
    assert "Press de banca" in response.text
    assert 'value="3"' in response.text
    assert 'value="10"' in response.text
    assert "Quitar" in response.text
    assert 'name="exercise_id_3"' in response.text
