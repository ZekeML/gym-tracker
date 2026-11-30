import sqlite3
from contextlib import contextmanager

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
