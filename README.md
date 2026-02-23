# Student Result Website — Deployment

Quick steps to run locally:

```
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
python app.py            # development server (debug=True)
```

Run with Gunicorn (production-like):

```
pip install -r requirements.txt
gunicorn app:app
```

Deploy to Render:

1. Push this repository to GitHub.
2. Create a new Web Service on Render and connect your GitHub repo.
3. Build command: `pip install -r requirements.txt`
4. Start command: `gunicorn app:app --log-file -`
5. Ensure `students.db` is writable by the service (app auto-initializes DB on first run).
