"""Flask routes and helpers for the Tabulatuurit application."""

import sqlite3
import secrets

import markupsafe
from flask import Flask, abort
from flask import (
    flash,
    get_flashed_messages,
    make_response,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
import config
import songs as song_service
import users

app = Flask(__name__)
app.secret_key = config.secret_key

@app.errorhandler(403)
def handle_forbidden(_error):
    """Return the standard response for forbidden requests."""
    return "Ei käyttöoikeutta", 403

@app.errorhandler(OverflowError)
def handle_too_large_number(_error):
    """Treat IDs too large for SQLite as missing resources."""
    return "Sivua ei löytynyt", 404

TAB_STRINGS = ("e", "B", "G", "D", "A", "E")
TAB_MEASURE_LENGTH = 19
TAB_MEASURES_PER_ROW = 4
TAB_MAX_LENGTH = 1000
SONGS_PER_PAGE = 10
SQLITE_INTEGER_MAX = (1 << 63) - 1
TAB_TOO_LONG_ERROR = "Tabulatuuri voi olla enintään 1000 merkkiä"


def html_length(value):
    """Return a string's length in the UTF-16 units used by HTML maxlength."""
    return len(value.encode("utf-16-le")) // 2


def is_valid_number(value):
    """Check that a string is a number small enough for SQLite."""
    return value.isdecimal() and len(value) <= 18


def normalize_newlines(value):
    """Normalize textarea line endings to the single newline counted by HTML."""
    return value.replace("\r\n", "\n").replace("\r", "\n")


@app.before_request
def ensure_csrf_token():
    """Create a CSRF token for the session if one does not exist."""
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_hex(16)

@app.route("/")
def index():
    """Display a paginated list of songs."""
    song_count = song_service.get_song_count()
    page_count = max(1, (song_count + SONGS_PER_PAGE - 1) // SONGS_PER_PAGE)
    page = request.args.get("page", 1, type=int) or 1
    page = min(max(page, 1), page_count)
    page_songs = song_service.get_songs(
        limit=SONGS_PER_PAGE,
        offset=(page - 1) * SONGS_PER_PAGE,
    )
    return render_template(
        "index.html",
        songs=page_songs,
        song_count=song_count,
        page=page,
        page_count=page_count,
    )

def check_csrf():
    """Stop the request if the submitted CSRF token is invalid."""
    form_token = request.form.get("csrf_token", "")
    session_token = session.get("csrf_token", "")
    if (
        not form_token
        or not session_token
        or not secrets.compare_digest(
            form_token.encode(), session_token.encode()
        )
    ):
        abort(403)

@app.template_filter()
def show_lines(content):
    """Escape text and convert newline characters to HTML breaks."""
    content = str(markupsafe.escape(content))
    content = content.replace("\n", "<br />")
    return markupsafe.Markup(content)

def initial_tabulature():
    """Return an empty six-string tabulature measure."""
    measure = "-" * TAB_MEASURE_LENGTH
    return "\n".join(f"{string}|{measure}|" for string in TAB_STRINGS)

def add_tab_measure(tabulature):
    """Append a measure and arrange measures four across."""
    tabulature = normalize_newlines(tabulature)
    if not tabulature.strip():
        return initial_tabulature(), None

    lines = tabulature.splitlines()
    if len(lines) % len(TAB_STRINGS) != 0:
        return (
            tabulature,
            "Lisää tahti edellyttää kuuden rivin tabulatuuriblokkeja.",
        )

    measures = []
    string_labels = list(TAB_STRINGS)
    for block_start in range(0, len(lines), len(TAB_STRINGS)):
        rows = []
        block_labels = []
        for line in lines[block_start:block_start + len(TAB_STRINGS)]:
            label, separator, contents = line.partition("|")
            if not separator:
                return (
                    tabulature,
                    "Jokaisen tabulatuuririvin tulee sisältää pystyviiva.",
                )
            row_measures = contents.split("|")
            if row_measures[-1] == "":
                row_measures.pop()
            rows.append(row_measures)
            block_labels.append(label)

        measure_count = len(rows[0])
        if not measure_count or any(len(row) != measure_count for row in rows):
            return (
                tabulature,
                "Kaikilla tabulatuuririveillä tulee olla sama määrä tahteja.",
            )
        if block_start == 0:
            string_labels = block_labels
        measures.extend(
            [[row[index] for row in rows] for index in range(measure_count)]
        )

    measures.append(["-" * TAB_MEASURE_LENGTH] * len(TAB_STRINGS))
    extended_lines = []
    for row_start in range(0, len(measures), TAB_MEASURES_PER_ROW):
        row_measures = measures[row_start:row_start + TAB_MEASURES_PER_ROW]
        for string_index, label in enumerate(string_labels):
            measure_text = "|".join(
                measure[string_index] for measure in row_measures
            )
            extended_lines.append(f"{label}|{measure_text}|")
    extended = "\n".join(extended_lines)
    if html_length(extended) > TAB_MAX_LENGTH:
        return tabulature, TAB_TOO_LONG_ERROR
    return extended, None

@app.route("/find_song")
def find_song():
    """Render song search results for a query and optional genre."""
    query = request.args.get("query", "").strip()
    genre = request.args.get("genre", "").strip()
    if len(query) > 50:
        abort(400)
    genres = song_service.get_all_classes().get("Genre", [])
    if genre and genre not in genres:
        abort(400)
    if query or genre:
        result_count = song_service.count_search_songs(query, genre)
        page_count = max(
            1, (result_count + SONGS_PER_PAGE - 1) // SONGS_PER_PAGE
        )
        page = request.args.get("page", 1, type=int) or 1
        page = min(max(page, 1), page_count)
        results = song_service.search_songs(
            query,
            genre,
            page,
            SONGS_PER_PAGE,
        )
    else:
        result_count = 0
        page = 1
        page_count = 0
        results = []
    return render_template(
        "find_song.html",
        query=query,
        genre=genre,
        genres=genres,
        results=results,
        result_count=result_count,
        page=page,
        page_count=page_count,
    )

def render_songs_form(form_data=None):
    """Render the song creation form with supplied values."""
    form_data = form_data or {}
    return render_template(
        "songs.html",
        classes=song_service.get_all_classes(),
        title=form_data.get("title", ""),
        artist=form_data.get("artist", ""),
        tabulature=form_data.get("tabulature", initial_tabulature()),
        selected_classes=form_data.get("selected_classes", []),
    )

def validate_song_form(form_data):
    """Return a validation error for submitted song form data."""
    title_value = form_data["title"]
    artist_value = form_data["artist"]
    tabulature_value = normalize_newlines(form_data["tabulature"])
    title = title_value.strip()
    artist = artist_value.strip()
    tabulature = tabulature_value.strip()
    if not title:
        return "Kappaleen nimi puuttuu"
    if html_length(title_value) > 50:
        return "Kappaleen nimi on liian pitkä"
    if not artist:
        return "Artistin nimi puuttuu"
    if html_length(artist_value) > 50:
        return "Artistin nimi on liian pitkä"
    if not tabulature:
        return "Tabulatuuri puuttuu"
    if html_length(tabulature_value) > TAB_MAX_LENGTH:
        return TAB_TOO_LONG_ERROR
    return None

def get_selected_classes(entries):
    """Validate and return selected class-title/value pairs."""
    all_classes = song_service.get_all_classes()
    selected = []
    for entry in entries:
        if not entry:
            continue
        parts = entry.split(":", 1)
        if len(parts) != 2:
            abort(403)
        title_name, value = parts
        if (
            title_name not in all_classes
            or value not in all_classes[title_name]
        ):
            abort(403)
        if title_name in [name for name, _ in selected]:
            abort(403)
        selected.append((title_name, value))
    return selected

@app.route("/songs", strict_slashes=False)
def new_song_form():
    """Display the song creation form to a logged-in user."""
    login_redirect = require_user_logged_in()
    if login_redirect:
        return login_redirect
    saved_form_data = get_flashed_messages(category_filter=["song_form"])
    return render_songs_form(saved_form_data[-1] if saved_form_data else None)

@app.route("/create_comment", methods=["POST"])
def create_comment():
    """Validate and save a comment submitted for a song."""
    check_csrf()
    login_redirect = require_user_logged_in()
    if login_redirect:
        return login_redirect

    song_id = request.form.get("song_id", "").strip()
    if not song_id:
        flash("Kappaleen ID puuttuu")
        return redirect(url_for("index"))
    if not is_valid_number(song_id):
        flash("Virheellinen kappaleen ID")
        return redirect(url_for("index"))
    song_id = int(song_id)
    if not song_service.get_song(song_id):
        flash("Kappaletta ei löytynyt")
        return redirect(url_for("index"))

    submitted_content = normalize_newlines(request.form.get("content", ""))
    content = submitted_content.strip()
    if not content:
        flash("Kommentti puuttuu")
        flash(submitted_content, "comment_content")
        return redirect(url_for("song", song_id=song_id))
    if html_length(submitted_content) > 500:
        flash("Kommentin pituus on liian pitkä")
        flash(submitted_content, "comment_content")
        return redirect(url_for("song", song_id=song_id))

    user_id = session.get("user_id")
    song_service.add_comment(song_id, user_id, content)
    return redirect(url_for("song", song_id=song_id))



@app.route(f"/user/<int(max={SQLITE_INTEGER_MAX}):user_id>")
def show_user(user_id):
    """Display a user's songs, reviews, and profile statistics."""
    profile_user = users.get_user(user_id)
    if not profile_user:
        return "Käyttäjää ei löytynyt", 404
    song_count = users.get_song_count(user_id)
    page_count = max(1, (song_count + SONGS_PER_PAGE - 1) // SONGS_PER_PAGE)
    page = request.args.get("page", 1, type=int) or 1
    page = min(max(page, 1), page_count)
    uploaded_songs = users.get_songs(
        user_id,
        limit=SONGS_PER_PAGE,
        offset=(page - 1) * SONGS_PER_PAGE,
    )
    reviewed_song_count = users.get_reviewed_song_count(user_id)
    review_page_count = max(
        1, (reviewed_song_count + SONGS_PER_PAGE - 1) // SONGS_PER_PAGE
    )
    review_page = request.args.get("review_page", 1, type=int) or 1
    review_page = min(max(review_page, 1), review_page_count)
    reviewed_songs = users.get_reviewed_songs(
        user_id,
        limit=SONGS_PER_PAGE,
        offset=(review_page - 1) * SONGS_PER_PAGE,
    )
    review_count, review_average = users.get_review_stats(user_id)
    return render_template(
        "show_user.html",
        user=profile_user,
        songs=uploaded_songs,
        reviewed_songs=reviewed_songs,
        song_count=song_count,
        page=page,
        page_count=page_count,
        reviewed_song_count=reviewed_song_count,
        review_page=review_page,
        review_page_count=review_page_count,
        review_count=review_count,
        review_average=review_average,
        is_own_profile=session.get("user_id") == profile_user["id"],
    )

@app.route(f"/songs/<int(max={SQLITE_INTEGER_MAX}):song_id>")
def song(song_id):
    """Display a song with its tabulature, reviews, and comments."""
    song_details = song_service.get_song(song_id)
    if not song_details:
        return "Kappaletta ei löytynyt", 404
    classes = song_service.get_classes(song_id)
    song_comments = song_service.get_comments(song_id)
    images = song_service.get_images(song_id)
    review_count, review_average, user_rating = song_service.get_review_data(
        song_id, session.get("user_id")
    )
    return render_template(
        "show_song.html",
        song=song_details,
        classes=classes,
        comments=song_comments,
        review_count=review_count,
        review_average=review_average,
        user_rating=user_rating,
        images=images,
    )

@app.route(f"/image/<int(max={SQLITE_INTEGER_MAX}):image_id>")
def show_image(image_id):
    """Return a stored song image as a PNG response."""
    image = song_service.get_image(image_id)
    if not image:
        abort(404)

    response = make_response(bytes(image))
    response.headers.set("Content-Type", "image/png")
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response

@app.route(f"/images/<int(max={SQLITE_INTEGER_MAX}):song_id>")
def edit_images(song_id):
    """Display image management controls to the song owner."""
    login_redirect = require_user_logged_in()
    if login_redirect:
        return login_redirect
    song_details = song_service.get_song(song_id)
    if not song_details:
        abort(404)
    if song_details["user_id"] != session["user_id"]:
        abort(403)

    images = song_service.get_images(song_id)
    return render_template("images.html", song=song_details, images=images)

@app.route("/add_image", methods=["POST"])
def add_image():
    """Validate and save a PNG image for a song."""
    check_csrf()
    login_redirect = require_user_logged_in()
    if login_redirect:
        return login_redirect

    song_id = request.form.get("song_id", "").strip()
    if not is_valid_number(song_id):
        flash("Virheellinen kappaleen ID")
        return redirect(url_for("index"))
    song_id = int(song_id)
    song_details = song_service.get_song(song_id)
    if not song_details:
        abort(404)
    if song_details["user_id"] != session["user_id"]:
        abort(403)

    image_file = request.files.get("image")
    if not image_file or not image_file.filename:
        flash("Kuva puuttuu")
        return redirect(url_for("edit_images", song_id=song_id))
    if not image_file.filename.lower().endswith(".png"):
        flash("Väärä tiedostomuoto")
        return redirect(url_for("edit_images", song_id=song_id))

    image = image_file.stream.read(100 * 1024 + 1)
    if len(image) > 100 * 1024:
        flash("Liian suuri kuva")
        return redirect(url_for("edit_images", song_id=song_id))
    if not image.startswith(b"\x89PNG\r\n\x1a\n"):
        flash("Tiedosto ei ole PNG-kuva")
        return redirect(url_for("edit_images", song_id=song_id))

    song_service.add_image(song_id, image)
    return redirect(url_for("edit_images", song_id=song_id))

@app.route("/remove_image", methods=["POST"])
def remove_image():
    """Remove selected images from a song owned by the user."""
    check_csrf()
    login_redirect = require_user_logged_in()
    if login_redirect:
        return login_redirect

    song_id = request.form.get("song_id", "").strip()
    if not is_valid_number(song_id):
        flash("Virheellinen kappaleen ID")
        return redirect(url_for("index"))
    song_id = int(song_id)
    song_details = song_service.get_song(song_id)
    if not song_details:
        abort(404)
    if song_details["user_id"] != session["user_id"]:
        abort(403)

    image_values = request.form.getlist("image_id")
    if any(not is_valid_number(image_id) for image_id in image_values):
        abort(400)
    image_ids = [int(image_id) for image_id in image_values]
    for image_id in image_ids:
        song_service.remove_image(song_id, image_id)

    return redirect(url_for("edit_images", song_id=song_id))


@app.route(
    f"/songs/<int(max={SQLITE_INTEGER_MAX}):song_id>/review",
    methods=["POST"],
)
def create_review(song_id):
    """Validate and save a review for a song."""
    check_csrf()
    login_redirect = require_user_logged_in()
    if login_redirect:
        return login_redirect

    song_details = song_service.get_song(song_id)
    if not song_details:
        return "Kappaletta ei löytynyt", 404
    if session["user_id"] == song_details["user_id"]:
        flash("Et voi arvioida omaa kappalettasi")
        return redirect(url_for("song", song_id=song_id))

    rating_value = request.form.get("rating", "")
    if not is_valid_number(rating_value):
        flash("Arvosanan tulee olla kokonaisluku väliltä 1–5")
        return redirect(url_for("song", song_id=song_id))
    rating = int(rating_value)
    if rating < 1 or rating > 5:
        flash("Arvosanan tulee olla kokonaisluku väliltä 1–5")
        return redirect(url_for("song", song_id=song_id))

    song_service.save_review(song_id, session["user_id"], rating)
    return redirect(url_for("song", song_id=song_id))

@app.route(
    f"/songs/<int(max={SQLITE_INTEGER_MAX}):song_id>/edit",
    methods=["GET", "POST"],
)
def edit_song(song_id):
    """Edit a song when the logged-in user owns it."""
    login_redirect = require_user_logged_in()
    if login_redirect:
        return login_redirect
    if request.method == "POST":
        check_csrf()

    song_details = song_service.get_song(song_id)
    if not song_details:
        return "Kappaletta ei löytynyt", 404
    if session["user_id"] != song_details["user_id"]:
        abort(403)

    if request.method == "POST":
        form_data = {
            "title": request.form.get("title", ""),
            "artist": request.form.get("artist", ""),
            "tabulature": request.form.get("tabulature", ""),
            "selected_classes": request.form.getlist("classes"),
        }
        if request.form.get("action") == "add_measure":
            tabulature, error = add_tab_measure(form_data["tabulature"])
            if error:
                flash(error)
            form_data["tabulature"] = tabulature
            return render_edit_song_form(song_details, form_data)

        title = form_data["title"].strip()
        artist = form_data["artist"].strip()
        tabulature = normalize_newlines(
            form_data["tabulature"]
        ).strip()
        error = validate_song_form(form_data)
        if error:
            flash(error)
            flash(form_data, f"edit_song_form_{song_id}")
            return redirect(url_for("edit_song", song_id=song_id))

        classes = get_selected_classes(request.form.getlist("classes"))
        song_service.update_song(
            song_id, session["user_id"], title, artist, tabulature, classes
        )
        return redirect(url_for("song", song_id=song_id))

    song_classes = song_service.get_classes(song_id)
    saved_form_data = get_flashed_messages(
        category_filter=[f"edit_song_form_{song_id}"]
    )
    form_data = (
        saved_form_data[-1]
        if saved_form_data
        else {
            "title": song_details["title"],
            "artist": song_details["artist"],
            "tabulature": song_details["tab"],
            "selected_classes": [
                f"{class_name}:{value}"
                for class_name, value in song_classes.items()
            ],
        }
    )
    return render_edit_song_form(song_details, form_data)

def render_edit_song_form(song_details, form_data):
    """Render the song editing form with its current values."""
    return render_template(
        "edit_song.html",
        song=song_details,
        classes=song_service.get_all_classes(),
        form_title=form_data["title"],
        form_artist=form_data["artist"],
        form_tabulature=form_data["tabulature"],
        selected_classes=form_data["selected_classes"],
    )

@app.route(
    f"/songs/<int(max={SQLITE_INTEGER_MAX}):song_id>/delete",
    methods=["GET", "POST"],
)
def delete_song(song_id):
    """Display or process the song deletion form for the owner."""
    login_redirect = require_user_logged_in()
    if login_redirect:
        return login_redirect
    if request.method == "POST":
        check_csrf()

    song_details = song_service.get_song(song_id)
    if not song_details:
        return "Kappaletta ei löytynyt", 404
    if session["user_id"] != song_details["user_id"]:
        abort(403)

    if request.method == "GET":
        return render_template("remove_song.html", song=song_details)

    song_service.delete_song(song_id, session["user_id"])
    return redirect(url_for("index"))

@app.route("/songs/create", methods=["POST"])
def create_song():
    """Create a song or add a measure to the submitted tabulature."""
    check_csrf()
    login_redirect = require_user_logged_in()
    if login_redirect:
        return login_redirect

    if request.form.get("action") == "add_measure":
        tabulature, error = add_tab_measure(
            request.form.get("tabulature", "")
        )
        if error:
            flash(error)
        return render_songs_form({
            "title": request.form.get("title", ""),
            "artist": request.form.get("artist", ""),
            "tabulature": tabulature,
            "selected_classes": request.form.getlist("classes"),
        })

    form_data = {
        "title": request.form.get("title", ""),
        "artist": request.form.get("artist", ""),
        "tabulature": request.form.get("tabulature", ""),
        "selected_classes": request.form.getlist("classes"),
    }
    title = form_data["title"].strip()
    artist = form_data["artist"].strip()
    tabulature = normalize_newlines(form_data["tabulature"]).strip()
    error = validate_song_form(form_data)
    if error:
        flash(error)
        flash(form_data, "song_form")
        return redirect(url_for("new_song_form"))
    user_id = session.get("user_id")

    classes = get_selected_classes(request.form.getlist("classes"))
    song_service.add_song(title, artist, tabulature, user_id, classes)
    return redirect(url_for("index"))

@app.route("/register")
def register():
    """Display the account registration form."""
    return render_template("register.html")

@app.route("/create", methods=["POST"])
def create():
    """Validate and create a user account."""
    check_csrf()

    submitted_username = request.form.get("username", "")
    username = submitted_username.strip()
    password1 = request.form.get("password1", "")
    password2 = request.form.get("password2", "")
    if not username or not password1 or not password2:
        flash("Kaikki kentät ovat pakollisia")
        return redirect(url_for("register"))
    if html_length(password1) < 8:
        flash("Salasanan tulee olla vähintään 8 merkkiä")
        return redirect(url_for("register"))
    if html_length(submitted_username) > 30:
        flash("Tunnus voi olla enintään 30 merkkiä")
        return redirect(url_for("register"))
    if (
        html_length(password1) > 100
        or html_length(password2) > 100
    ):
        flash("Salasana voi olla enintään 100 merkkiä")
        return redirect(url_for("register"))
    if password1 != password2:
        flash("Salasanat eivät ole samat")
        return redirect(url_for("register"))

    try:
        users.create_user(username, password1)
    except sqlite3.IntegrityError:
        flash("Tunnus on jo varattu")
        return redirect(url_for("register"))

    flash("Tunnus luotu")
    return redirect(url_for("index"))

def require_user_logged_in():
    """Redirect to login when the session has no authenticated user."""
    if not session.get("user_id"):
        return redirect(url_for("login"))
    return None

@app.route("/login", methods=["GET", "POST"])
def login():
    """Display the login page or process a login form."""
    if request.method == "GET":
        return render_template("login.html")
    check_csrf()

    submitted_username = request.form.get("username", "")
    username = submitted_username.strip()
    password = request.form.get("password", "")

    if not username or not password:
        flash("Tunnus ja salasana ovat pakollisia")
        return redirect(url_for("login"))
    if html_length(submitted_username) > 30:
        flash("Tunnus voi olla enintään 30 merkkiä")
        return redirect(url_for("login"))
    if html_length(password) > 100:
        flash("Salasana voi olla enintään 100 merkkiä")
        return redirect(url_for("login"))

    user_id = users.check_login(username, password)
    if not user_id:
        flash("Väärä tunnus tai salasana")
        return redirect(url_for("login"))

    session.clear()
    session["user_id"] = user_id
    session["username"] = username
    session["csrf_token"] = secrets.token_hex(16)
    return redirect("/")

@app.route("/logout", methods=["POST"])
def logout():
    """Clear the user session after validating the CSRF token."""
    check_csrf()
    session.clear()
    return redirect("/")


if __name__ == "__main__":
    app.run()
