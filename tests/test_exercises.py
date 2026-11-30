from contextlib import closing

import pytest
from fastapi.testclient import TestClient

from app import db
from app.main import create_app


@pytest.fixture
def db_path(tmp_path):
    return tmp_path / "gym-test.db"


@pytest.fixture
def client(db_path):
    app = create_app(db_path)
    with TestClient(app) as test_client:
        yield test_client


def create_exercise(client, name):
    return client.post("/exercises", data={"name": name}, follow_redirects=True)


def get_exercise_id(db_path, name):
    with closing(db.connect(db_path)) as conn:
        row = conn.execute("SELECT id FROM exercise WHERE name = ?", (name,)).fetchone()
    return row["id"]


def insert_exercise(conn, name):
    cursor = conn.execute(
        "INSERT INTO exercise (name, name_key) VALUES (?, ?)",
        (name, name.lower()),
    )
    return cursor.lastrowid


def test_exercises_page_shows_menu_and_empty_state(client):
    response = client.get("/exercises")

    assert response.status_code == 200
    assert "Inicio" in response.text
    assert "Ejercicios" in response.text
    assert "Todavía no hay ejercicios." in response.text


def test_create_exercise(client, db_path):
    response = create_exercise(client, "Press de banca")

    assert response.status_code == 200
    assert "Press de banca" in response.text
    assert "Ejercicio creado." in response.text

    with closing(db.connect(db_path)) as conn:
        row = conn.execute("SELECT name, name_key FROM exercise").fetchone()
    assert row["name"] == "Press de banca"
    assert row["name_key"] == "press de banca"


def test_create_redirects_after_post(client):
    response = client.post(
        "/exercises", data={"name": "Press de banca"}, follow_redirects=False
    )

    assert response.status_code == 303
    assert response.headers["location"].startswith("/exercises")


def test_duplicate_name_is_rejected_ignoring_case(client, db_path):
    create_exercise(client, "Press de banca")

    response = create_exercise(client, "PRESS DE BANCA")

    assert "Ya existe un ejercicio con ese nombre." in response.text
    with closing(db.connect(db_path)) as conn:
        assert conn.execute("SELECT COUNT(*) FROM exercise").fetchone()[0] == 1


@pytest.mark.parametrize("name", ["", "   ", "\t\n"])
def test_empty_name_is_rejected(client, db_path, name):
    response = create_exercise(client, name)

    assert "El nombre del ejercicio no puede estar vacío." in response.text
    with closing(db.connect(db_path)) as conn:
        assert conn.execute("SELECT COUNT(*) FROM exercise").fetchone()[0] == 0


def test_name_is_trimmed_and_internal_spaces_collapsed(client, db_path):
    create_exercise(client, "  Press   de banca  ")

    with closing(db.connect(db_path)) as conn:
        row = conn.execute("SELECT name, name_key FROM exercise").fetchone()
    assert row["name"] == "Press de banca"
    assert row["name_key"] == "press de banca"


def test_accents_are_not_ignored(client, db_path):
    create_exercise(client, "Sentadilla")

    response = create_exercise(client, "Sentádilla")

    assert "Ejercicio creado." in response.text
    with closing(db.connect(db_path)) as conn:
        assert conn.execute("SELECT COUNT(*) FROM exercise").fetchone()[0] == 2


def test_rename_shows_new_name(client, db_path):
    create_exercise(client, "Press de banca")
    exercise_id = get_exercise_id(db_path, "Press de banca")

    response = client.post(
        f"/exercises/{exercise_id}/rename",
        data={"name": "Press inclinado"},
        follow_redirects=True,
    )

    assert "Press inclinado" in response.text
    assert "Ejercicio renombrado." in response.text
    with closing(db.connect(db_path)) as conn:
        row = conn.execute(
            "SELECT name FROM exercise WHERE id = ?", (exercise_id,)
        ).fetchone()
    assert row["name"] == "Press inclinado"


def test_rename_to_existing_name_is_rejected(client, db_path):
    create_exercise(client, "Press de banca")
    create_exercise(client, "Remo con barra")
    exercise_id = get_exercise_id(db_path, "Press de banca")

    response = client.post(
        f"/exercises/{exercise_id}/rename",
        data={"name": "remo con barra"},
        follow_redirects=True,
    )

    assert "Ya existe un ejercicio con ese nombre." in response.text
    with closing(db.connect(db_path)) as conn:
        row = conn.execute(
            "SELECT name FROM exercise WHERE id = ?", (exercise_id,)
        ).fetchone()
    assert row["name"] == "Press de banca"


def test_rename_changing_only_case_is_allowed(client, db_path):
    create_exercise(client, "Press de banca")
    exercise_id = get_exercise_id(db_path, "Press de banca")

    response = client.post(
        f"/exercises/{exercise_id}/rename",
        data={"name": "PRESS DE BANCA"},
        follow_redirects=True,
    )

    assert "Ejercicio renombrado." in response.text
    with closing(db.connect(db_path)) as conn:
        row = conn.execute(
            "SELECT name FROM exercise WHERE id = ?", (exercise_id,)
        ).fetchone()
    assert row["name"] == "PRESS DE BANCA"


def test_delete_unused_exercise(client, db_path):
    create_exercise(client, "Press de banca")
    exercise_id = get_exercise_id(db_path, "Press de banca")

    response = client.post(
        f"/exercises/{exercise_id}/delete", follow_redirects=True
    )

    assert "Ejercicio eliminado." in response.text
    with closing(db.connect(db_path)) as conn:
        assert conn.execute("SELECT COUNT(*) FROM exercise").fetchone()[0] == 0


def test_delete_exercise_used_by_a_template_is_rejected(client, db_path):
    conn = db.connect(db_path)
    try:
        exercise_id = insert_exercise(conn, "Sentadilla")
        version_id = conn.execute(
            "INSERT INTO template_version (weekday, valid_from) VALUES (?, ?)",
            (0, "2026-01-05"),
        ).lastrowid
        conn.execute(
            """
            INSERT INTO template_item
                (template_version_id, exercise_id, position, planned_sets, planned_reps)
            VALUES (?, ?, ?, ?, ?)
            """,
            (version_id, exercise_id, 1, 3, 10),
        )
        conn.commit()
    finally:
        conn.close()

    response = client.post(
        f"/exercises/{exercise_id}/delete", follow_redirects=True
    )

    assert (
        "No se puede eliminar el ejercicio porque está en uso en una plantilla "
        "o en una sesión." in response.text
    )
    with closing(db.connect(db_path)) as conn:
        assert (
            conn.execute(
                "SELECT COUNT(*) FROM exercise WHERE id = ?", (exercise_id,)
            ).fetchone()[0]
            == 1
        )


def test_delete_exercise_used_by_a_session_is_rejected(client, db_path):
    conn = db.connect(db_path)
    try:
        exercise_id = insert_exercise(conn, "Sentadilla")
        session_id = conn.execute(
            "INSERT INTO session (date, template_weekday) VALUES (?, ?)",
            ("2026-01-05", 0),
        ).lastrowid
        conn.execute(
            """
            INSERT INTO session_set
                (session_id, exercise_id, set_number, weight_kg, reps)
            VALUES (?, ?, ?, ?, ?)
            """,
            (session_id, exercise_id, 1, 20.0, 10),
        )
        conn.commit()
    finally:
        conn.close()

    response = client.post(
        f"/exercises/{exercise_id}/delete", follow_redirects=True
    )

    assert (
        "No se puede eliminar el ejercicio porque está en uso en una plantilla "
        "o en una sesión." in response.text
    )
    with closing(db.connect(db_path)) as conn:
        assert (
            conn.execute(
                "SELECT COUNT(*) FROM exercise WHERE id = ?", (exercise_id,)
            ).fetchone()[0]
            == 1
        )


def test_html_in_name_is_escaped(client):
    response = create_exercise(client, "<b>x</b>")

    assert "&lt;b&gt;x&lt;/b&gt;" in response.text
    assert "<b>x</b>" not in response.text
