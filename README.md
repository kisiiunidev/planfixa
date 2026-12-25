# Planfixa Digital (Flask)

## Run
    python -m venv .venv
    source .venv/bin/activate        # Windows: .venv\Scripts\activate
    pip install -r requirements.txt
    python app.py                    # http://127.0.0.1:5000

## Edit
- Text, projects, reviews, team: `content.py`
- Layout: `templates/`
- Images: `static/img/`
- Styles: `static/css/styles.css` (plain CSS, no build step)

## Order form
Requests are saved to `instance/inquiries.db`. No email is sent. To read them:

    python -c "import sqlite3; [print(r) for r in sqlite3.connect('instance/inquiries.db').execute('select * from inquiries')]"

## Deploy
Set a fixed `SECRET_KEY` environment variable and use a production server, e.g.
`pip install waitress && waitress-serve app:app`. Keep `instance/` on persistent storage.
# planfixa
