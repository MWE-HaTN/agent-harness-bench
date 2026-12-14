import sqlite3
from flask import g
from config import DB_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    email TEXT UNIQUE NOT NULL,
    name TEXT, phone TEXT, address TEXT,
    pw_hash TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'customer',      -- customer | seller | admin
    reset_token TEXT,                           -- NULL khi khong co yeu cau dat lai
    reset_expires REAL                          -- NULL khi khong co yeu cau dat lai
);
CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, total REAL, status TEXT, created_at REAL
);
"""


def conn():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db


def query_one(sql, args=()):
    # TODO(security): SQL injection here?? -- da xem lai: luon dung tham so ?
    return conn().execute(sql, args).fetchone()


def query_all(sql, args=()):
    return conn().execute(sql, args).fetchall()


def execute(sql, args=()):
    c = conn()
    c.execute(sql, args)
    c.commit()
