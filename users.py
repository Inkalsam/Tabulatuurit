"""Database operations for user accounts and user profile lists."""

from werkzeug.security import check_password_hash, generate_password_hash

import db

def get_user(user_id):
    """Return a user's public profile fields, or None if not found."""
    sql = "SELECT id, username FROM users WHERE id = ?"
    result = db.query(sql, [user_id])
    return result[0] if result else None

def get_song_count(user_id):
    """Return the number of songs created by a user."""
    sql = "SELECT COUNT(*) AS count FROM songs WHERE user_id = ?"
    return db.query(sql, [user_id])[0]["count"]

def get_songs(user_id, limit=10, offset=0):
    """Return one page of songs created by a user."""
    sql = """SELECT id, title FROM songs
             WHERE user_id = ?
             ORDER BY id DESC
             LIMIT ? OFFSET ?"""
    return db.query(sql, [user_id, limit, offset])

def get_review_stats(user_id):
    """Return review count and average for a user's songs."""
    sql = """SELECT COUNT(reviews.id) AS review_count,
                    AVG(reviews.rating) AS review_average
             FROM reviews
             JOIN songs ON reviews.song_id = songs.id
             WHERE songs.user_id = ?"""
    result = db.query(sql, [user_id])
    return result[0]["review_count"], result[0]["review_average"]

def get_reviewed_song_count(user_id):
    """Return the number of songs reviewed by a user."""
    sql = "SELECT COUNT(*) AS count FROM reviews WHERE user_id = ?"
    return db.query(sql, [user_id])[0]["count"]

def get_reviewed_songs(user_id, limit=10, offset=0):
    """Return one page of songs reviewed by a user with their ratings."""
    sql = """SELECT songs.id, songs.title, reviews.rating
             FROM reviews
             JOIN songs ON reviews.song_id = songs.id
             WHERE reviews.user_id = ?
             ORDER BY reviews.id DESC
             LIMIT ? OFFSET ?"""
    return db.query(sql, [user_id, limit, offset])

def create_user(username, password):
    """Create a new user account with a hashed password."""
    password_hash = generate_password_hash(password)
    sql = "INSERT INTO users (username, password_hash) VALUES (?, ?)"
    db.execute(sql, [username, password_hash])

def check_login(username, password):
    """Return the user ID when the credentials are valid."""
    sql = "SELECT id, password_hash FROM users WHERE username = ?"
    result = db.query(sql, [username])
    if not result:
        return None

    user_id = result[0]["id"]
    password_hash = result[0]["password_hash"]
    if check_password_hash(password_hash, password):
        return user_id
    return None
