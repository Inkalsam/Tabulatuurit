"""Database operations for songs, comments, reviews, and images."""

import logging
import sqlite3
import db

def get_all_classes():
    """Return all classification values grouped by classification title."""
    sql = "SELECT title, value FROM classes ORDER BY id"
    result = db.query(sql)

    classes = {}
    for row in result:
        title = row["title"]
        value = row["value"]
        classes.setdefault(title, []).append(value)
    return classes



def add_song(title, artist, tabulature, user_id, classes):
    """Insert a song and its selected classifications."""
    if not title or not artist or not tabulature:
        return "Kaikki kentät ovat pakollisia", 400
    try:
        sql = (
            "INSERT INTO songs (title, artist, tab, user_id) "
            "VALUES (?, ?, ?, ?)"
        )
        db.execute(sql, [title, artist, tabulature, user_id])
        song_id = db.last_insert_id()

        sql = (
            "INSERT INTO song_classes (song_id, title, value) "
            "VALUES (?, ?, ?)"
        )
        for class_title, value in classes:
            db.execute(sql, [song_id, class_title, value])
    except sqlite3.Error:
        logging.getLogger(__name__).exception("Creating song failed")
        return "Kappaleen luominen epäonnistui", 500
    return None


def add_comment(song_id, user_id, content):
    """Insert a comment for a song."""
    sql = "INSERT INTO comments (song_id, user_id, content) VALUES (?, ?, ?)"
    db.execute(sql, [song_id, user_id, content])

def get_comments(song_id):
    """Return a song's comments with their authors."""
    sql = """SELECT comments.content, users.id AS user_id, users.username
             FROM comments
             JOIN users ON comments.user_id = users.id
             WHERE comments.song_id = ?
             ORDER BY comments.id DESC"""
    result = db.query(sql, [song_id])
    return result

def get_images(song_id):
    """Return the image IDs associated with a song."""
    sql = "SELECT id FROM images WHERE song_id = ?"
    return db.query(sql, [song_id])

def add_image(song_id, image):
    """Store an image for a song."""
    sql = "INSERT INTO images (song_id, image) VALUES (?, ?)"
    db.execute(sql, [song_id, image])

def get_image(image_id):
    """Return image data by ID, or None when it does not exist."""
    sql = "SELECT image FROM images WHERE id = ?"
    result = db.query(sql, [image_id])
    return result[0]["image"] if result else None

def remove_image(song_id, image_id):
    """Delete an image only when it belongs to the given song."""
    sql = "DELETE FROM images WHERE id = ? AND song_id = ?"
    db.execute(sql, [image_id, song_id])


def get_review_data(song_id, user_id):
    """Return the review count, average rating, and user's rating."""
    summary = db.query(
        "SELECT COUNT(*) AS count, AVG(rating) AS average "
        "FROM reviews WHERE song_id = ?",
        [song_id],
    )[0]
    user_review = db.query(
        "SELECT rating FROM reviews WHERE song_id = ? AND user_id = ?",
        [song_id, user_id],
    )
    return summary["count"], summary["average"], (
        user_review[0]["rating"] if user_review else None
    )

def save_review(song_id, user_id, rating):
    """Insert or update a user's rating for a song."""
    db.execute(
        """INSERT INTO reviews (song_id, user_id, rating)
           VALUES (?, ?, ?)
           ON CONFLICT (song_id, user_id)
           DO UPDATE SET rating = excluded.rating""",
        [song_id, user_id, rating],
    )


def get_song_count():
    """Return the total number of songs."""
    return db.query("SELECT COUNT(*) AS count FROM songs")[0]["count"]

def get_songs(limit=10, offset=0):
    """Return one page of songs with their review statistics."""
    sql = """SELECT songs.id,
                    songs.title,
                    users.id AS user_id,
                    users.username,
                    (SELECT COUNT(*) FROM comments
                     WHERE comments.song_id = songs.id) AS comments_count,
                    (SELECT COUNT(*) FROM reviews
                     WHERE reviews.song_id = songs.id) AS review_count,
                    (SELECT AVG(reviews.rating) FROM reviews
                     WHERE reviews.song_id = songs.id) AS review_average
             FROM songs
             LEFT JOIN users ON songs.user_id = users.id
             ORDER BY songs.id DESC
             LIMIT ? OFFSET ?"""
    return db.query(sql, [limit, offset])

def search_conditions(query, genre):
    """Build the WHERE conditions and parameters for song searches."""
    conditions = []
    params = []
    if query:
        search_term = f"%{query}%"
        conditions.append("(songs.title LIKE ? OR songs.artist LIKE ?)")
        params.extend([search_term, search_term])
    if genre:
        conditions.append(
            """EXISTS (
                   SELECT 1 FROM song_classes
                   WHERE song_classes.song_id = songs.id
                     AND song_classes.title = 'Genre'
                     AND song_classes.value = ?
               )"""
        )
        params.append(genre)
    return conditions, params


def search_songs(query, genre, page, page_size):
    """Return one page of songs matching the search criteria."""
    conditions, params = search_conditions(query, genre)
    sql = """SELECT songs.id,
                    songs.title,
                    songs.artist,
                    users.id AS user_id,
                    users.username,
                    (SELECT COUNT(*) FROM reviews
                     WHERE reviews.song_id = songs.id) AS review_count,
                    (SELECT AVG(reviews.rating) FROM reviews
                     WHERE reviews.song_id = songs.id) AS review_average
             FROM songs
             LEFT JOIN users ON songs.user_id = users.id
             """
    if conditions:
        sql += " WHERE " + " AND ".join(conditions)
    sql += " ORDER BY songs.id DESC LIMIT ? OFFSET ?"
    params.extend([page_size, (page - 1) * page_size])
    return db.query(sql, params)


def count_search_songs(query, genre=""):
    """Return the number of songs matching the search criteria."""
    conditions, params = search_conditions(query, genre)
    sql = "SELECT COUNT(*) AS count FROM songs"
    if conditions:
        sql += " WHERE " + " AND ".join(conditions)
    result = db.query(sql, params)
    return result[0]["count"]

def get_song(song_id):
    """Return a song and its author, or None when it does not exist."""
    sql = """SELECT songs.id,
                    songs.title,
                    songs.artist,
                    songs.tab,
                    users.id AS user_id,
                    users.username
             FROM songs
             LEFT JOIN users ON songs.user_id = users.id
             WHERE songs.id = ?"""
    result = db.query(sql, [song_id])
    return result[0] if result else None

def get_classes(song_id):
    """Return the classification values assigned to a song."""
    result = db.query(
        "SELECT title, value FROM song_classes WHERE song_id = ?",
        [song_id],
    )
    return {row["title"]: row["value"] for row in result}

def update_song(song_id, user_id, title, artist, tabulature, classes):
    """Update a song and replace its selected classifications."""
    if not title or not artist or not tabulature:
        return "Kaikki kentät ovat pakollisia", 400
    try:
        sql = (
            "UPDATE songs SET title = ?, artist = ?, tab = ? "
            "WHERE id = ? AND user_id = ?"
        )
        db.execute(sql, [title, artist, tabulature, song_id, user_id])
        db.execute("DELETE FROM song_classes WHERE song_id = ?", [song_id])
        sql = (
            "INSERT INTO song_classes (song_id, title, value) "
            "VALUES (?, ?, ?)"
        )
        for class_title, value in classes:
            db.execute(sql, [song_id, class_title, value])
    except sqlite3.Error:
        logging.getLogger(__name__).exception(
            "Updating song failed"
        )
        return "Kappaleen muokkaaminen epäonnistui", 500
    return None

def delete_song(song_id, user_id):
    """Delete a song and all related records owned by the user."""
    try:
        db.execute(
            """DELETE FROM comments
               WHERE song_id IN (
                   SELECT id FROM songs WHERE id = ? AND user_id = ?
               )""",
            [song_id, user_id],
        )
        db.execute(
            """DELETE FROM images
               WHERE song_id IN (
                   SELECT id FROM songs WHERE id = ? AND user_id = ?
               )""",
            [song_id, user_id],
        )
        db.execute(
            """DELETE FROM reviews
               WHERE song_id IN (
                   SELECT id FROM songs WHERE id = ? AND user_id = ?
               )""",
            [song_id, user_id],
        )
        db.execute(
            """DELETE FROM song_classes
               WHERE song_id IN (
                   SELECT id FROM songs WHERE id = ? AND user_id = ?
               )""",
            [song_id, user_id],
        )
        sql = "DELETE FROM songs WHERE id = ? AND user_id = ?"
        db.execute(sql, [song_id, user_id])
    except sqlite3.Error:
        logging.getLogger(__name__).exception(
            "Deleting song failed"
        )
        return "Kappaleen poistaminen epäonnistui", 500
    return None
