import secrets
import markupsafe
from flask import Flask, abort
import sqlite3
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
import db
import songs as song_service
import users

app = Flask(__name__)
app.config.from_object(config)
db.initialize_schema()

@app.errorhandler(403)
def handle_forbidden(_error):
    return "Ei käyttöoikeutta", 403

TAB_STRINGS = ("e", "B", "G", "D", "A", "E")
TAB_MEASURE_LENGTH = 19
TAB_MEASURES_PER_ROW = 4
TAB_MAX_LENGTH = 1000
SONGS_PER_PAGE = 10

@app.before_request
def ensure_csrf_token():
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_hex(16)

@app.route("/")
def index():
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
    form_token = request.form.get("csrf_token", "")
    session_token = session.get("csrf_token", "")
    if (
        not form_token
        or not session_token
        or not secrets.compare_digest(form_token, session_token)
    ):
        abort(403)

@app.template_filter()
def show_lines(content):
    content = str(markupsafe.escape(content))
    content = content.replace("\n", "<br />")
    return markupsafe.Markup(content)

def initial_tabulature():
    measure = "-" * TAB_MEASURE_LENGTH
    return "\n".join(f"{string}|{measure}|" for string in TAB_STRINGS)

def add_tab_measure(tabulature):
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
    if len(extended) > TAB_MAX_LENGTH:
        return (
            tabulature,
            "Tabulatuuri on saavuttanut 1000 merkin enimmäispituuden.",
        )
    return extended, None

@app.route("/find_song")
def find_song():
    query = request.args.get("query", "").strip()
    genre = request.args.get("genre", "").strip()
    genres = song_service.get_all_classes().get("Genre", [])
    if genre and genre not in genres:
        abort(400)
    results = song_service.search_songs(query, genre) if query or genre else []
    return render_template(
        "find_song.html",
        query=query,
        genre=genre,
        genres=genres,
        results=results,
    )

def render_songs_form(form_data=None):
    form_data = form_data or {}
    return render_template(
        "songs.html",
        classes=song_service.get_all_classes(),
        title=form_data.get("title", ""),
        artist=form_data.get("artist", ""),
        tabulatuuri=form_data.get("tabulatuuri", initial_tabulature()),
        selected_classes=form_data.get("selected_classes", []),
    )

@app.route("/songs", strict_slashes=False)
def songs():
    login_redirect = require_user_logged_in()
    if login_redirect:
        return login_redirect
    saved_form_data = get_flashed_messages(category_filter=["song_form"])
    return render_songs_form(saved_form_data[-1] if saved_form_data else None)

@app.route("/create_comment", methods=["POST"])
def create_comment():
    login_redirect = require_user_logged_in()
    if login_redirect:
        return login_redirect
    check_csrf()

    song_id = request.form.get("song_id", "").strip()
    if not song_id:
        flash("VIRHE: kappaleen ID puuttuu")
        return redirect(url_for("index"))
    if not song_id.isdigit():
        flash("VIRHE: virheellinen kappaleen ID")
        return redirect(url_for("index"))
    song_id = int(song_id)
    if not song_service.get_song(song_id):
        flash("Kappaletta ei löytynyt")
        return redirect(url_for("index"))

    submitted_content = request.form.get("content", "")
    content = submitted_content.strip()
    if not content:
        flash("VIRHE: kommentti puuttuu")
        flash(submitted_content, "comment_content")
        return redirect(url_for("song", song_id=song_id))
    if len(content) > 500:
        flash("VIRHE: kommentin pituus on liian pitkä")
        flash(submitted_content, "comment_content")
        return redirect(url_for("song", song_id=song_id))

    user_id = session.get("user_id")
    song_service.add_comment(song_id, user_id, content)
    return redirect(url_for("song", song_id=song_id))



@app.route("/user/<int:user_id>")
def show_user(user_id):
    user = users.get_user(user_id)
    if not user:
        return "Käyttäjää ei löytynyt", 404
    song_count = users.get_song_count(user_id)
    page_count = max(1, (song_count + SONGS_PER_PAGE - 1) // SONGS_PER_PAGE)
    page = request.args.get("page", 1, type=int) or 1
    page = min(max(page, 1), page_count)
    songs = users.get_songs(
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
        user=user,
        songs=songs,
        reviewed_songs=reviewed_songs,
        song_count=song_count,
        page=page,
        page_count=page_count,
        reviewed_song_count=reviewed_song_count,
        review_page=review_page,
        review_page_count=review_page_count,
        review_count=review_count,
        review_average=review_average,
        is_own_profile=session.get("user_id") == user["id"],
    )

@app.route("/songs/<int:song_id>")
def song(song_id):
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

@app.route("/image/<int:image_id>")
def show_image(image_id):
    image = song_service.get_image(image_id)
    if not image:
        abort(404)

    response = make_response(bytes(image))
    response.headers.set("Content-Type", "image/png")
    return response

@app.route("/images/<int:song_id>")
def edit_images(song_id):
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
    login_redirect = require_user_logged_in()
    if login_redirect:
        return login_redirect
    check_csrf()

    song_id = request.form.get("song_id", "").strip()
    if not song_id.isdigit():
        flash("VIRHE: virheellinen kappaleen ID")
        return redirect(url_for("index"))
    song_id = int(song_id)
    song_details = song_service.get_song(song_id)
    if not song_details:
        abort(404)
    if song_details["user_id"] != session["user_id"]:
        abort(403)

    image_file = request.files.get("image")
    if not image_file or not image_file.filename:
        flash("VIRHE: kuva puuttuu")
        return redirect(url_for("edit_images", song_id=song_id))
    if not image_file.filename.lower().endswith(".png"):
        flash("VIRHE: väärä tiedostomuoto")
        return redirect(url_for("edit_images", song_id=song_id))

    image = image_file.stream.read(100 * 1024 + 1)
    if len(image) > 100 * 1024:
        flash("VIRHE: liian suuri kuva")
        return redirect(url_for("edit_images", song_id=song_id))
    if not image.startswith(b"\x89PNG\r\n\x1a\n"):
        flash("VIRHE: tiedosto ei ole PNG-kuva")
        return redirect(url_for("edit_images", song_id=song_id))

    song_service.add_image(song_id, image)
    return redirect(url_for("edit_images", song_id=song_id))

@app.route("/remove_image", methods=["POST"])
def remove_images():
    login_redirect = require_user_logged_in()
    if login_redirect:
        return login_redirect
    check_csrf()

    song_id = request.form.get("song_id", "").strip()
    if not song_id.isdigit():
        flash("VIRHE: virheellinen kappaleen ID")
        return redirect(url_for("index"))
    song_id = int(song_id)
    song_details = song_service.get_song(song_id)
    if not song_details:
        abort(404)
    if song_details["user_id"] != session["user_id"]:
        abort(403)

    for image_id in request.form.getlist("image_id"):
        song_service.remove_image(song_id, image_id)

    return redirect(url_for("edit_images", song_id=song_id))


@app.route("/songs/<int:song_id>/review", methods=["POST"])
def create_review(song_id):
    login_redirect = require_user_logged_in()
    if login_redirect:
        return login_redirect
    check_csrf()

    song_details = song_service.get_song(song_id)
    if not song_details:
        return "Kappaletta ei löytynyt", 404
    if session["user_id"] == song_details["user_id"]:
        flash("Et voi arvioida omaa kappalettasi")
        return redirect(url_for("song", song_id=song_id))

    rating_value = request.form.get("rating", "")
    if not rating_value.isdigit():
        flash("VIRHE: arvosanan tulee olla kokonaisluku väliltä 1–5")
        return redirect(url_for("song", song_id=song_id))
    rating = int(rating_value)
    if rating < 1 or rating > 5:
        flash("VIRHE: arvosanan tulee olla kokonaisluku väliltä 1–5")
        return redirect(url_for("song", song_id=song_id))

    song_service.save_review(song_id, session["user_id"], rating)
    return redirect(url_for("song", song_id=song_id))

@app.route("/songs/<int:song_id>/edit", methods=["GET", "POST"])
def edit_song(song_id):
    song_details = song_service.get_song(song_id)
    if not song_details:
        return "Kappaletta ei löytynyt", 404
    song_to_edit = song_details
    if (
        not session.get("user_id")
        or session["user_id"] != song_to_edit["user_id"]
    ):
        abort(403)

    if request.method == "POST":
        check_csrf()
        form_data = {
            "title": request.form.get("title", ""),
            "artist": request.form.get("artist", ""),
            "tabulatuuri": request.form.get("tabulatuuri", ""),
            "selected_classes": request.form.getlist("classes"),
        }
        if request.form.get("action") == "add_measure":
            tabulatuuri, error = add_tab_measure(form_data["tabulatuuri"])
            if error:
                flash(error)
            form_data["tabulatuuri"] = tabulatuuri
            return render_edit_song_form(song_to_edit, form_data)

        title = form_data["title"].strip()
        artist = form_data["artist"].strip()
        tabulatuuri = form_data["tabulatuuri"].strip()
        error = None
        if not title:
            error = "VIRHE: kappaleen nimi puuttuu"
        elif len(title) > 50:
            error = "VIRHE: kappaleen nimi on liian pitkä"
        elif not artist:
            error = "VIRHE: artistin nimi puuttuu"
        elif len(artist) > 50:
            error = "VIRHE: artistin nimi on liian pitkä"
        elif not tabulatuuri:
            error = "VIRHE: tabulatuuri puuttuu"
        elif len(tabulatuuri) > TAB_MAX_LENGTH:
            error = "VIRHE: tabulatuurin pituus on liian pitkä"
        if error:
            flash(error)
            flash(form_data, f"edit_song_form_{song_id}")
            return redirect(url_for("edit_song", song_id=song_id))

        classes = []
        all_classes = song_service.get_all_classes()
        for entry in request.form.getlist("classes"):
            if entry:
                parts = entry.split(":", 1)
                if len(parts) != 2:
                    abort(403)
                title_name, value = parts
                if (
                    title_name not in all_classes
                    or value not in all_classes[title_name]
                ):
                    abort(403)
                classes.append((title_name, value))
        result = song_service.update_song(
            song_id, session["user_id"], title, artist, tabulatuuri, classes
        )
        if result is not None:
            return result
        return redirect(url_for("song", song_id=song_id))

    song_classes = song_service.get_classes(song_id)
    saved_form_data = get_flashed_messages(
        category_filter=[f"edit_song_form_{song_id}"]
    )
    form_data = (
        saved_form_data[-1]
        if saved_form_data
        else {
            "title": song_to_edit["title"],
            "artist": song_to_edit["artist"],
            "tabulatuuri": song_to_edit["tab"],
            "selected_classes": [
                f"{class_name}:{value}"
                for class_name, value in song_classes.items()
            ],
        }
    )
    return render_edit_song_form(song_to_edit, form_data)

def render_edit_song_form(song, form_data):
    return render_template(
        "edit_song.html",
        song=song,
        classes=song_service.get_all_classes(),
        form_title=form_data["title"],
        form_artist=form_data["artist"],
        form_tabulatuuri=form_data["tabulatuuri"],
        selected_classes=form_data["selected_classes"],
    )

@app.route("/songs/<int:song_id>/delete", methods=["GET", "POST"])
def delete_song(song_id):
    song_details = song_service.get_song(song_id)
    if not song_details:
        return "Kappaletta ei löytynyt", 404
    if (
        not session.get("user_id")
        or session["user_id"] != song_details["user_id"]
    ):
        abort(403)

    if request.method == "GET":
        return render_template("remove_song.html", song=song_details)

    check_csrf()
    result = song_service.delete_song(song_id, session["user_id"])
    if result is not None:
        return result
    return redirect(url_for("index"))

@app.route("/songs/create", methods=["POST"])
def create_item():
    login_redirect = require_user_logged_in()
    if login_redirect:
        return login_redirect
    check_csrf()

    if request.form.get("action") == "add_measure":
        tabulatuuri, error = add_tab_measure(
            request.form.get("tabulatuuri", "")
        )
        if error:
            flash(error)
        return render_songs_form({
            "title": request.form.get("title", ""),
            "artist": request.form.get("artist", ""),
            "tabulatuuri": tabulatuuri,
            "selected_classes": request.form.getlist("classes"),
        })

    form_data = {
        "title": request.form.get("title", ""),
        "artist": request.form.get("artist", ""),
        "tabulatuuri": request.form.get("tabulatuuri", ""),
        "selected_classes": request.form.getlist("classes"),
    }
    title = form_data["title"].strip()
    artist = form_data["artist"].strip()
    tabulatuuri = form_data["tabulatuuri"].strip()
    error = None
    if not title:
        error = "VIRHE: kappaleen nimi puuttuu"
    elif len(title) > 50:
        error = "VIRHE: kappaleen nimi on liian pitkä"
    elif not artist:
        error = "VIRHE: artistin nimi puuttuu"
    elif len(artist) > 50:
        error = "VIRHE: artistin nimi on liian pitkä"
    elif not tabulatuuri:
        error = "VIRHE: tabulatuuri puuttuu"
    elif len(tabulatuuri) > TAB_MAX_LENGTH:
        error = "VIRHE: tabulatuurin pituus on liian pitkä"
    if error:
        flash(error)
        flash(form_data, "song_form")
        return redirect(url_for("songs"))
    user_id = session.get("user_id")

    all_classes = song_service.get_all_classes()

    classes = []
    for entry in request.form.getlist("classes"):
        if entry:
            parts = entry.split(":", 1)
            if len(parts) != 2:
                abort(403)
            title_name, value = parts
            if (
                title_name not in all_classes
                or value not in all_classes[title_name]
            ):
                abort(403)
            classes.append((title_name, value))
    result = song_service.add_song(
        title, artist, tabulatuuri, user_id, classes
    )
    if result is not None:
        return result

    return redirect(url_for("index"))

@app.route("/register")
def register():
    return render_template("register.html")

@app.route("/create", methods=["POST"])
def create():
    check_csrf()

    username = request.form.get("username", "").strip()
    password1 = request.form.get("password1", "")
    password2 = request.form.get("password2", "")
    if not username or not password1 or not password2:
        flash("VIRHE: kaikki kentät ovat pakollisia")
        return redirect(url_for("register"))
    if len(username) > 30:
        flash("VIRHE: tunnus voi olla enintään 30 merkkiä")
        return redirect(url_for("register"))
    if len(password1) > 100:
        flash("VIRHE: salasana voi olla enintään 100 merkkiä")
        return redirect(url_for("register"))
    if password1 != password2:
        flash("VIRHE: salasanat eivät ole samat")
        return redirect(url_for("register"))

    try:
        users.create_user(username, password1)
    except sqlite3.IntegrityError:
        flash("VIRHE: tunnus on jo varattu")
        return redirect(url_for("register"))

    flash("Tunnus luotu")
    return redirect(url_for("index"))

def require_user_logged_in():
    if not session.get("user_id"):
        return redirect(url_for("login"))

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "GET":
        return render_template("login.html")
    check_csrf()

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        if not username or not password:
            flash("VIRHE: Tunnus ja salasana ovat pakollisia")
            return redirect(url_for("login"))

        user_id = users.check_login(username, password)
        if user_id:
            session["user_id"] = user_id
            session["username"] = username
            session["csrf_token"] = secrets.token_hex(16)
            return redirect("/")
        else:
            flash("Virhe: Väärä tunnus tai salasana")
            return redirect(url_for("login"))

@app.route("/logout", methods=["POST"])
def logout():
    check_csrf()
    session.clear()
    return redirect("/")


if __name__ == "__main__":
    app.run(debug=True)
