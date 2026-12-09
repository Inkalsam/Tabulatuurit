"""SQLite connection and database schema helpers."""

import sqlite3
from flask import g

def get_connection():
    """Open a SQLite connection with foreign keys and named rows."""
    con = sqlite3.connect("database.db")
    con.execute("PRAGMA foreign_keys = ON")
    con.row_factory = sqlite3.Row
    return con

def ensure_songs_schema():
    """Create or migrate the songs table to the current schema."""
    con = get_connection()
    try:
        con.execute("""
            CREATE TABLE IF NOT EXISTS songs (
                id INTEGER PRIMARY KEY,
                title TEXT,
                artist TEXT,
                tab TEXT,
                user_id INTEGER REFERENCES users(id)
            )
        """)
        columns = {
            row["name"]
            for row in con.execute("PRAGMA table_info(songs)")
        }
        foreign_keys = con.execute("PRAGMA foreign_key_list(songs)").fetchall()
        if "user_id" not in columns or any(
            row["from"] == "tab" for row in foreign_keys
        ):
            columns_to_copy = ["id", "title", "artist", "tab"]
            if "user_id" in columns:
                columns_to_copy.append("user_id")
            column_list = ", ".join(columns_to_copy)
            con.execute("PRAGMA foreign_keys = OFF")
            try:
                con.execute("BEGIN")
                con.execute("""
                    CREATE TABLE songs_new (
                        id INTEGER PRIMARY KEY,
                        title TEXT,
                        artist TEXT,
                        tab TEXT,
                        user_id INTEGER REFERENCES users(id)
                    )
                """)
                con.execute(
                    f"INSERT INTO songs_new ({column_list}) "
                    f"SELECT {column_list} FROM songs"
                )
                con.execute("DROP TABLE songs")
                con.execute("ALTER TABLE songs_new RENAME TO songs")
                con.commit()
            except sqlite3.Error:
                con.rollback()
                raise
            finally:
                con.execute("PRAGMA foreign_keys = ON")
    finally:
        con.close()

def ensure_song_classes_schema():
    """Create the table that stores song classifications."""
    con = get_connection()
    try:
        con.execute("""
            CREATE TABLE IF NOT EXISTS song_classes (
                id INTEGER PRIMARY KEY,
                song_id INTEGER REFERENCES songs(id),
                title TEXT,
                value TEXT
            )
        """)
        con.commit()
    finally:
        con.close()

def ensure_comments_schema():
    """Create the table that stores song comments."""
    con = get_connection()
    try:
        con.execute("""
            CREATE TABLE IF NOT EXISTS comments (
                id INTEGER PRIMARY KEY,
                song_id INTEGER REFERENCES songs(id),
                user_id INTEGER REFERENCES users(id),
                content TEXT
            )
        """)
        con.commit()
    finally:
        con.close()

def ensure_reviews_schema():
    """Create the table that stores song ratings."""
    con = get_connection()
    try:
        con.execute("""
            CREATE TABLE IF NOT EXISTS reviews (
                id INTEGER PRIMARY KEY,
                song_id INTEGER NOT NULL REFERENCES songs(id),
                user_id INTEGER NOT NULL REFERENCES users(id),
                rating INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
                UNIQUE (song_id, user_id)
            )
        """)
        con.commit()
    finally:
        con.close()

def ensure_images_schema():
    """Create or migrate the table that stores song images."""
    con = get_connection()
    try:
        con.execute("""
            CREATE TABLE IF NOT EXISTS images (
                id INTEGER PRIMARY KEY,
                song_id INTEGER REFERENCES songs(id),
                image BLOB
            )
        """)
        foreign_keys = con.execute(
            "PRAGMA foreign_key_list(images)"
        ).fetchall()
        if any(
            row["from"] == "song_id" and row["table"] != "songs"
            for row in foreign_keys
        ):
            con.execute("PRAGMA foreign_keys = OFF")
            try:
                con.execute("BEGIN")
                con.execute("""
                    CREATE TABLE images_new (
                        id INTEGER PRIMARY KEY,
                        song_id INTEGER REFERENCES songs(id),
                        image BLOB
                    )
                """)
                con.execute(
                    "INSERT INTO images_new (id, song_id, image) "
                    "SELECT id, song_id, image FROM images"
                )
                con.execute("DROP TABLE images")
                con.execute("ALTER TABLE images_new RENAME TO images")
                con.commit()
            except sqlite3.Error:
                con.rollback()
                raise
            finally:
                con.execute("PRAGMA foreign_keys = ON")
    finally:
        con.close()

def initialize_schema():
    """Initialize all application database tables."""
    ensure_songs_schema()
    ensure_song_classes_schema()
    ensure_comments_schema()
    ensure_reviews_schema()
    ensure_images_schema()

def execute(sql, params=None):
    """Execute and commit an SQL statement with parameters."""
    if params is None:
        params = []
    con = get_connection()
    try:
        result = con.execute(sql, params)
        con.commit()
        g.last_insert_id = result.lastrowid
    finally:
        con.close()

def last_insert_id():
    """Return the ID of the most recently inserted row in this request."""
    return g.last_insert_id

def query(sql, params=None):
    """Execute a parameterized SQL query and return all result rows."""
    if params is None:
        params = []
    con = get_connection()
    result = con.execute(sql, params).fetchall()
    con.close()
    return result
