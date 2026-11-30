import sqlite3
from contextlib import contextmanager
from datetime import date

from app import db


@contextmanager
def _connection(db_path):
    connection = db.connect(db_path)
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def list_exercises(db_path):
    with _connection(db_path) as connection:
        return connection.execute(
            "SELECT id, name FROM exercise ORDER BY name_key"
        ).fetchall()


def create_exercise(db_path, name, name_key):
    try:
        with _connection(db_path) as connection:
            cursor = connection.execute(
                "INSERT INTO exercise (name, name_key) VALUES (?, ?)",
                (name, name_key),
            )
            return cursor.lastrowid
    except sqlite3.IntegrityError as error:
        raise ValueError("Ya existe un ejercicio con ese nombre.") from error


def rename_exercise(db_path, exercise_id, name, name_key):
    try:
        with _connection(db_path) as connection:
            cursor = connection.execute(
                "UPDATE exercise SET name = ?, name_key = ? WHERE id = ?",
                (name, name_key, exercise_id),
            )
            if cursor.rowcount == 0:
                raise ValueError("El ejercicio no existe.")
    except sqlite3.IntegrityError as error:
        raise ValueError("Ya existe un ejercicio con ese nombre.") from error


def delete_exercise(db_path, exercise_id):
    try:
        with _connection(db_path) as connection:
            cursor = connection.execute(
                "DELETE FROM exercise WHERE id = ?", (exercise_id,)
            )
            if cursor.rowcount == 0:
                raise ValueError("El ejercicio no existe.")
    except sqlite3.IntegrityError as error:
        raise ValueError(
            "No se puede eliminar el ejercicio porque está en uso en una plantilla "
            "o en una sesión."
        ) from error


def _template_version(row):
    return {
        "id": row["id"],
        "weekday": row["weekday"],
        "valid_from": date.fromisoformat(row["valid_from"]),
        "is_rest": bool(row["is_rest"]),
    }


def list_template_versions(db_path, weekday=None):
    with _connection(db_path) as connection:
        if weekday is None:
            rows = connection.execute(
                "SELECT id, weekday, valid_from, is_rest FROM template_version "
                "ORDER BY weekday, valid_from"
            ).fetchall()
        else:
            rows = connection.execute(
                "SELECT id, weekday, valid_from, is_rest FROM template_version "
                "WHERE weekday = ? ORDER BY valid_from",
                (weekday,),
            ).fetchall()

    return [_template_version(row) for row in rows]


def list_template_items(db_path, version_id):
    with _connection(db_path) as connection:
        return connection.execute(
            """
            SELECT ti.id, ti.exercise_id, e.name AS exercise_name,
                   ti.position, ti.planned_sets, ti.planned_reps
            FROM template_item AS ti
            JOIN exercise AS e ON e.id = ti.exercise_id
            WHERE ti.template_version_id = ?
            ORDER BY ti.position
            """,
            (version_id,),
        ).fetchall()


def template_item_counts(db_path):
    with _connection(db_path) as connection:
        rows = connection.execute(
            "SELECT template_version_id, COUNT(*) AS total "
            "FROM template_item GROUP BY template_version_id"
        ).fetchall()

    return {row["template_version_id"]: row["total"] for row in rows}


def save_template_version(
    db_path,
    weekday,
    valid_from,
    is_rest,
    items,
    existing_version_id=None,
):
    try:
        with _connection(db_path) as connection:
            if existing_version_id is None:
                cursor = connection.execute(
                    "INSERT INTO template_version (weekday, valid_from, is_rest) "
                    "VALUES (?, ?, ?)",
                    (weekday, valid_from.isoformat(), int(is_rest)),
                )
                version_id = cursor.lastrowid
            else:
                version_id = existing_version_id
                connection.execute(
                    "UPDATE template_version SET is_rest = ? WHERE id = ?",
                    (int(is_rest), version_id),
                )
                connection.execute(
                    "DELETE FROM template_item WHERE template_version_id = ?",
                    (version_id,),
                )

            for position, item in enumerate(items, start=1):
                connection.execute(
                    """
                    INSERT INTO template_item
                        (template_version_id, exercise_id, position,
                         planned_sets, planned_reps)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        version_id,
                        item["exercise_id"],
                        position,
                        item["planned_sets"],
                        item["planned_reps"],
                    ),
                )

            return version_id
    except sqlite3.IntegrityError as error:
        raise ValueError(
            "Uno de los ejercicios seleccionados no existe."
        ) from error
