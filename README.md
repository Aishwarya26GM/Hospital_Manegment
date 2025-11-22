# MediConnect HMS

A lightweight Hospital Management System (HMS) built with Flask, SQLAlchemy and Flask-Login. This project provides user roles (Admin, Doctor, Patient), appointment booking, doctor availability management, and basic admin interfaces.

**Quick start**

- Create and activate a Python virtual environment:

```bash
python3 -m venv venv
source venv/bin/activate
```

- Install dependencies (add packages to `requirements.txt` if not present):

```bash
pip install flask flask_sqlalchemy flask_login werkzeug
```

- Run the app:

```bash
python3 app.py
```

Open `http://localhost:5005` in your browser.

**Notes**
- The app seeds a default admin (`admin@hms.com` / `123`) and initial departments on first run via `create_and_init_db(app)`.
- The project uses a role-prefixed session id scheme (e.g. `P_10`, `D_5`, `A_1`) for Flask-Login; see `app.py` and `models.py` for details.
- If you change models, run a proper DB migration (Alembic) or recreate the SQLite `site.db` used in development.

**Suggested improvements**
- Add `requirements.txt` and optionally `runtime.txt` for deployment.
- Add Alembic migrations for schema changes instead of recreating the DB.
- Move secrets (like `SECRET_KEY`) to environment variables for production.

**License & Contact**
- This repository is for development and learning. Update the README with your license and contact details as needed.
