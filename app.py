import json
import re
from datetime import datetime, timezone
from uuid import uuid4
from flask import g, Response
from prometheus_client import Counter, generate_latest, CONTENT_TYPE_LATEST
import os

import psycopg
from dotenv import load_dotenv
from flask import Flask, jsonify, request
from psycopg.rows import dict_row

load_dotenv()

VERSION = "v2"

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


requests_total = Counter("submission_requests", "Submission attempts", ["version", "status"])


def event(name, status, **fields):
    print(json.dumps(dict(time=datetime.now(timezone.utc).isoformat(), version=VERSION,
                          request_id=g.request_id, event=name, status=status, **fields)), flush=True)


@app.after_request
def record(response):
    if hasattr(g, "request_id"):
        response.headers["X-Request-ID"] = g.request_id
        requests_total.labels(VERSION, str(response.status_code)).inc()
        event("completed", response.status_code)
    return response


@app.get("/metrics")
def metrics():
    return Response(generate_latest(), content_type=CONTENT_TYPE_LATEST)


@app.get("/submissions/<int:number>")
def read_submission(number):
    with connect_db() as conn:
        row = conn.execute("SELECT * FROM submissions WHERE id=%s", (number,)).fetchone()
    return jsonify(row) if row else (jsonify(error="Not found"), 404)


def confirm(number):
    if os.getenv("FAIL_CONFIRMATION") == "1":
        raise ConnectionError("Confirmation unavailable")
    event("confirmed", "sent", submission_id=number)


@app.post("/submissions")
def submit():
    g.request_id = uuid4().hex
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(error="Expected JSON object"), 400
    group, key = data.get("group_code"), data.get("submission_key")
    if not isinstance(group, str) or not re.fullmatch(r"SE-[0-9]{2}", group):
        return jsonify(error="Invalid group"), 400
    if not isinstance(key, str) or not key.strip() or len(key) > 128 or "\x00" in key:
        return jsonify(error="Invalid key"), 400

    with connect_db() as conn:
        row = conn.execute(
            "INSERT INTO submissions(group_code, submission_key) VALUES (%s,%s) "
            "ON CONFLICT (submission_key) DO NOTHING RETURNING *", (group, key)
        ).fetchone()
        if not row:
            existing = conn.execute("SELECT * FROM submissions WHERE submission_key=%s",
                                    (key,)).fetchone()
            if existing["group_code"] != group:
                return jsonify(error="Key already used"), 400
            return jsonify(existing), 200

    event("saved", "committed", submission_id=row["id"])
    try:
        confirm(row["id"])
    except ConnectionError:
        event("confirmation_failed", 503, submission_id=row["id"])
        return jsonify(error="Confirmation unavailable", id=row["id"]), 503
    return jsonify(row), 201


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("APP_PORT", "8000")))
