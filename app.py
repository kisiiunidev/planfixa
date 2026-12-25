import os
import re
import secrets
import sqlite3
from contextlib import closing
from datetime import date

from flask import Flask, abort, flash, redirect, render_template, request, session, url_for, send_file

import content

def create_app(config=None):
    app = Flask(__name__, instance_relative_config=True)

    instance_path = (
        "/tmp/instance"
        if os.environ.get("VERCEL")
        else app.instance_path
    )

    app.config.update(
        SECRET_KEY=os.environ.get("SECRET_KEY") or secrets.token_hex(32),
        INSTANCE_PATH=instance_path,
        DATABASE=os.path.join(instance_path, "inquiries.db"),
        MAX_CONTENT_LENGTH=64 * 1024,
        SESSION_COOKIE_SAMESITE="Lax",
    )

    app.config.update(config or {})

    os.makedirs(app.config["INSTANCE_PATH"], exist_ok=True)

    def db():
        return closing(sqlite3.connect(app.config["DATABASE"]))

    with db() as con, con:
        con.execute(
            "CREATE TABLE IF NOT EXISTS inquiries ("
            "id INTEGER PRIMARY KEY, name TEXT, email TEXT, "
            "service TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP)"
        )

    def csrf_token():
        return session.setdefault("csrf", secrets.token_hex(16))

    @app.context_processor
    def inject():
        return dict(
            NAV=content.NAV,
            SERVICES=content.SERVICES,
            year=date.today().year,
            csrf_token=csrf_token,
        )

    def page(form=None, status=200):
        return render_template(
            "index.html",
            form=form or {},
            FEATURES=content.FEATURES,
            PROJECTS=content.PROJECTS,
            REVIEWS=content.REVIEWS,
            TEAM=content.TEAM,
        ), status
        
    @app.get("/inquiries")
    def inquiries():
        with db() as con:
            con.row_factory = sqlite3.Row
            rows = con.execute(
                "SELECT id, name, email, service, created_at "
                "FROM inquiries ORDER BY id DESC"
            ).fetchall()

        return render_template("inquiries.html", inquiries=rows)

    @app.get("/")
    def index():
        return page()
    
    @app.route("/download-db")
    def download_db():
        return send_file(
            app.config["DATABASE"],
            as_attachment=True,
            download_name="inquiries.db"
        )

    @app.post("/order")
    def order():
        sent = request.form.get("csrf_token", "")

        if (
            not sent
            or not secrets.compare_digest(
                sent.encode(),
                session.get("csrf", "").encode()
            )
        ):
            abort(400)

        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip()
        service = request.form.get("service", "")

        valid = (
            0 < len(name) <= 100
            and len(email) <= 200
            and re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email)
            and service in content.SERVICES
        )

        if not valid:
            flash(
                "Enter your name, a valid email address and a service.",
                "error"
            )
            return page(request.form, 400)

        if not request.form.get("website"):
            with db() as con, con:
                con.execute(
                    "INSERT INTO inquiries (name, email, service) "
                    "VALUES (?, ?, ?)",
                    (name, email, service)
                )

        flash("Request received. We will reach out shortly.", "success")

        return redirect(
            url_for("index", _anchor="contact"),
            code=303
        )

    return app

app = create_app()

if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1")
