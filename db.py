"""Database helpers for opening connections and running SQL queries."""

import sqlite3
from pathlib import Path

from flask import g


def get_connection():
    """Open a database connection with foreign keys and named rows."""
    database_path = Path(__file__).resolve().with_name("database.db")
    con = sqlite3.connect(database_path)
    con.execute("PRAGMA foreign_keys = ON")
    con.row_factory = sqlite3.Row
    return con


def execute(sql, params=None):
    """Execute an SQL statement and commit the transaction."""
    if params is None:
        params = []
    con = get_connection()
    try:
        result = con.execute(sql, params)
        con.commit()
        g.last_insert_id = result.lastrowid
    finally:
        con.close()

def execute_many(statements):
    """Run several (sql, params) statements in one transaction."""
    con = get_connection()
    try:
        with con:
            for sql, params in statements:
                con.execute(sql, params)
    finally:
        con.close()


def last_insert_id():
    """Return the row ID created by the latest INSERT."""
    return g.last_insert_id


def query(sql, params=None):
    """Execute an SQL query and return all result rows."""
    if params is None:
        params = []
    con = get_connection()
    try:
        return con.execute(sql, params).fetchall()
    finally:
        con.close()
