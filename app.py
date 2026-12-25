import os
import re
import csv
import json
import secrets
import io
from dotenv import load_dotenv

from functools import wraps
from datetime import date, datetime, timezone

import firebase_admin
from firebase_admin import credentials, firestore

from flask import (
    Flask, abort, flash, redirect, render_template,
    request, session, url_for, send_file, Response
)

import content

load_dotenv()
def initialize_firebase():
    try:
        firebase_admin.get_app()
    except ValueError:
        service_account = os.environ.get("FIREBASE_SERVICE_ACCOUNT")

        if service_account:
            credentials_data = json.loads(service_account)
            cred = credentials.Certificate(credentials_data)

        elif os.environ.get("FIREBASE_SERVICE_ACCOUNT_FILE"):
            cred = credentials.Certificate(
                os.environ["FIREBASE_SERVICE_ACCOUNT_FILE"]
            )

        else:
            raise RuntimeError(
                "Firebase credentials are not configured."
            )

        firebase_admin.initialize_app(cred)

    return firestore.client()


def create_app(config=None):
    app = Flask(__name__)

    app.config.update(
        SECRET_KEY=os.environ.get("SECRET_KEY") or secrets.token_hex(32),
        MAX_CONTENT_LENGTH=64 * 1024,
        SESSION_COOKIE_SAMESITE="Lax",
    )

    app.config.update(config or {})

    # Firebase connection
    db = initialize_firebase()
    inquiries_collection = db.collection("inquiries")

    # Admin authentication
    def admin_required(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            username = os.environ.get("ADMIN_USERNAME", "")
            password = os.environ.get("ADMIN_PASSWORD", "")

            auth = request.authorization

            if (
                not username
                or not password
                or not auth
                or not secrets.compare_digest(auth.username or "", username)
                or not secrets.compare_digest(auth.password or "", password)
            ):
                
                return Response(
                    "Authentication required.",
                    401,
                    {"WWW-Authenticate": 'Basic realm="Admin Area"'}
                )

            return f(*args, **kwargs)

        return decorated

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

    # Display all inquiries
    @app.get("/inquiries")
    @admin_required
    def inquiries():
        documents = (
            inquiries_collection
            .order_by("created_at", direction=firestore.Query.DESCENDING)
            .stream()
        )

        rows = []

        for document in documents:
            data = document.to_dict()

            created_at = data.get("created_at")

            if created_at:
                created_at = created_at.strftime("%Y-%m-%d %H:%M:%S")
            else:
                created_at = "Pending"

            rows.append({
                "id": document.id,
                "name": data.get("name", ""),
                "email": data.get("email", ""),
                "service": data.get("service", ""),
                "created_at": created_at,
            })

        return render_template(
            "inquiries.html",
            inquiries=rows
        )

    # Download inquiries as CSV
    @app.get("/download-db")
    @admin_required
    def download_db():
        documents = inquiries_collection.stream()

        output = io.StringIO()
        writer = csv.writer(output)

        writer.writerow([
            "ID",
            "Name",
            "Email",
            "Service",
            "Created At"
        ])

        for document in documents:
            data = document.to_dict()

            created_at = data.get("created_at")

            if created_at:
                created_at = created_at.strftime("%Y-%m-%d %H:%M:%S")

            writer.writerow([
                document.id,
                data.get("name", ""),
                data.get("email", ""),
                data.get("service", ""),
                created_at or "",
            ])

        output.seek(0)

        return send_file(
            io.BytesIO(output.getvalue().encode("utf-8-sig")),
            mimetype="text/csv",
            as_attachment=True,
            download_name="inquiries.csv"
        )

    @app.get("/")
    def index():
        return page()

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
            and re.fullmatch(
                r"[^@\s]+@[^@\s]+\.[^@\s]+",
                email
            )
            and service in content.SERVICES
        )

        if not valid:
            flash(
                "Enter your name, a valid email address and a service.",
                "error"
            )
            return page(request.form, 400)

        # Save inquiry to Firebase
        if not request.form.get("website"):
            inquiries_collection.add({
                "name": name,
                "email": email,
                "service": service,
                "created_at": firestore.SERVER_TIMESTAMP,
            })

        flash(
            "Request received. We will reach out shortly.",
            "success"
        )

        return redirect(
            url_for("index", _anchor="contact"),
            code=303
        )

    return app


app = create_app()


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        debug=os.environ.get("FLASK_DEBUG") == "1"
    )
