import os

import psycopg
from dotenv import load_dotenv
from flask import Flask, jsonify, request
from psycopg.rows import dict_row

load_dotenv()

VERSION = "v1"

app = Flask(__name__)


def connect_db():
    return psycopg.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=os.getenv("DB_PORT", "5433"),
        dbname=os.environ["POSTGRES_DB"],
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
        connect_timeout=5,
        row_factory=dict_row,
    )


@app.get("/")
def index():
    return '<h1>Hello, DevOps!</h1><p><a href="/notes">Notes</a></p>'


@app.get("/notes")
def list_notes():
    with connect_db() as conn:
        notes = conn.execute("SELECT id, content FROM notes ORDER BY id").fetchall()
    return jsonify(notes)


@app.post("/notes")
def add_note():
    data = request.get_json(silent=True)
    content = data.get("content") if isinstance(data, dict) else None
    if not isinstance(content, str) or not content.strip() or len(content) > 1000:
        return jsonify(error="content must contain 1 to 1000 characters"), 400

    with connect_db() as conn:
        note = conn.execute(
            "INSERT INTO notes (content) VALUES (%s) RETURNING id, content",
            (content.strip(),),
        ).fetchone()
    return jsonify(note), 201


@app.get("/health")
def health():
    with connect_db() as conn:
        conn.execute("SELECT 1 FROM notes LIMIT 1")
    return jsonify(status="ok", version=VERSION)


@app.errorhandler(psycopg.Error)
def database_error(error):
    app.logger.error("Database request failed: %s", error)
    return jsonify(error="Database unavailable", version=VERSION), 503


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("APP_PORT", "8000")))
