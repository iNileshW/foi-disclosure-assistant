import os
import sqlite3

DB_PATH = os.environ.get("DB_PATH", "disclosure.db")


def connect():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def execute(sql, params=()):
    conn = connect()
    conn.execute(sql, params)
    conn.commit()
    conn.close()


def query(sql, params=()):
    conn = connect()
    rows = conn.execute(sql, params).fetchall()
    conn.close()
    return rows


def init():
    conn = connect()
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS foi_requests (
            id INTEGER PRIMARY KEY,
            reference TEXT NOT NULL,
            requester TEXT NOT NULL,
            received TEXT NOT NULL,
            request_text TEXT NOT NULL,
            task_summary TEXT
        );
        CREATE TABLE IF NOT EXISTS documents (
            id INTEGER PRIMARY KEY,
            request_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            body TEXT NOT NULL,
            exempt INTEGER NOT NULL DEFAULT 0,
            released_body TEXT
        );
        CREATE TABLE IF NOT EXISTS llm_log (
            id INTEGER PRIMARY KEY,
            ts TEXT NOT NULL,
            task TEXT NOT NULL,
            request TEXT NOT NULL,
            response TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS redaction_log (
            id INTEGER PRIMARY KEY,
            ts TEXT NOT NULL,
            doc_id INTEGER NOT NULL,
            span TEXT NOT NULL,
            exemption TEXT NOT NULL,
            reviewer TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS pending_redactions (
            id INTEGER PRIMARY KEY,
            request_id INTEGER NOT NULL,
            doc_id INTEGER NOT NULL,
            span TEXT NOT NULL,
            exemption TEXT NOT NULL,
            created_ts TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending'
        );
        """
    )
    conn.commit()
    conn.close()
