from datetime import datetime, timezone
from flask import Blueprint, abort, Response
from models import ShareLink

bp = Blueprint("public", __name__)

@bp.get("/s/<token>")
def view_shared_note(token):
    link = ShareLink.query.filter_by(token=token).first()
    if link is None or not link.is_active(datetime.now(timezone.utc)):
        abort(404)

    note = link.note
    title = _escape(note.title)
    description = _escape(note.content[:200])
    content = _escape(note.content)

    html = f"""<!doctype html>
    <html lang="id">
        <head>
            <meta charset="utf-8">
            <title>{title} - emutan</title>
            <meta property="og:title" content="{title}">
            <meta property="og:description" content="{description}">
            <meta property="og:type" content="article">
            <meta name="robots" content="noindex">
        </head>
        <body>
            <article>
                <h1>{title}</h1>
                <pre style="white-space: pre-wrap; font-family: inherit;">{content}</pre>
            </article>
        </body>
    </html>
    """
    return Response(html, mimetype="text/html")
    

def _escape(text):
    return (text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;"))