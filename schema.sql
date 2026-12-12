CREATE TABLE users (
    id INTEGER PRIMARY KEY,
    username TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL
);

CREATE TABLE songs (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    artist TEXT NOT NULL,
    tab TEXT NOT NULL,
    user_id INTEGER NOT NULL REFERENCES users
);

CREATE TABLE comments (
    id INTEGER PRIMARY KEY,
    song_id INTEGER NOT NULL REFERENCES songs,
    user_id INTEGER NOT NULL REFERENCES users,
    content TEXT NOT NULL
);

CREATE TABLE reviews (
    id INTEGER PRIMARY KEY,
    song_id INTEGER NOT NULL REFERENCES songs(id),
    user_id INTEGER NOT NULL REFERENCES users(id),
    rating INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
    UNIQUE (song_id, user_id)
);

CREATE TABLE classes (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    value TEXT NOT NULL,
    UNIQUE (title, value)
);

CREATE TABLE song_classes (
    id INTEGER PRIMARY KEY,
    song_id INTEGER NOT NULL REFERENCES songs,
    title TEXT NOT NULL,
    value TEXT NOT NULL
);

CREATE TABLE images (
    id INTEGER PRIMARY KEY,
    song_id INTEGER NOT NULL REFERENCES songs(id),
    image BLOB NOT NULL
);

CREATE INDEX idx_comments_song_id ON comments(song_id);
CREATE INDEX idx_reviews_user_id ON reviews(user_id);
CREATE INDEX idx_song_classes_song_id ON song_classes(song_id);
CREATE INDEX idx_images_song_id ON images(song_id);