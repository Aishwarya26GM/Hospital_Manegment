from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak
from reportlab.lib.units import mm
import os

DOC_PATH = os.path.join(os.path.dirname(__file__), 'tech.pdf')

styles = getSampleStyleSheet()
styles.add(ParagraphStyle(name='H1', fontSize=16, leading=18, spaceAfter=10))
styles.add(ParagraphStyle(name='H2', fontSize=13, leading=15, spaceAfter=8))
styles.add(ParagraphStyle(name='Body', fontSize=11, leading=14, spaceAfter=6))


def build_doc():
    doc = SimpleDocTemplate(DOC_PATH, pagesize=A4,
                            rightMargin=20*mm, leftMargin=20*mm,
                            topMargin=20*mm, bottomMargin=20*mm)
    story = []

    story.append(Paragraph('MediConnect HMS — Technical Overview', styles['H1']))
    story.append(Paragraph('An end-to-end workflow description and technology stack used in this project.', styles['Body']))
    story.append(Spacer(1, 8))

    # Tech Stack
    story.append(Paragraph('Technology Stack', styles['H2']))
    stack = [
        ('Backend Framework', 'Flask — lightweight Python web framework used for routing, request handling, and template rendering.'),
        ('Database ORM', 'Flask-SQLAlchemy / SQLAlchemy — ORM layer mapping Python models to the relational DB.'),
        ('Database', 'SQLite (development) — file-based DB. Recommended production DB: PostgreSQL or MySQL.'),
        ('Authentication', 'Flask-Login — session management and user loader pattern with `get_id()` on models.'),
        ('Password Hashing', 'Werkzeug security utilities (`generate_password_hash`, `check_password_hash`).'),
        ('Templating', 'Jinja2 — server-side HTML templating for pages under `templates/`.'),
        ('PDF Generation', 'ReportLab — used to programmatically generate PDFs (e.g., interview.pdf, tech.pdf).'),
        ('Migrations', 'Alembic — recommended for schema migrations (not strictly configured in repo).'),
        ('Deployment', 'Gunicorn as WSGI server (common); containerization or PaaS recommended for production.'),
        ('Background Jobs', 'Suggested: Celery or RQ + Redis for sending emails and long-running tasks.'),
    ]
    for title, desc in stack:
        story.append(Paragraph(f'<b>{title}:</b> {desc}', styles['Body']))

    story.append(PageBreak())

    # High-level Architecture
    story.append(Paragraph('High-level Architecture', styles['H2']))
    arch = (
        'Client (browser) <-> Flask App (routes, controllers) <-> SQLAlchemy (ORM) <-> Database (SQLite/Postgres).\n'
        'Static files served by web server or CDN. Background workers handle emails/notifications. Use load balancer and multiple app instances for scale.'
    )
    story.append(Paragraph(arch, styles['Body']))

    story.append(Paragraph('Key Components & Files', styles['H2']))
    files = [
        ('app.py', 'App factory (`create_app()`), route definitions, authentication, booking logic, and admin management.'),
        ('models.py', 'SQLAlchemy models: `Admin`, `Doctor`, `Patient`, `Appointment`, `DoctorAvailability`, `Treatment`, `LoginLog`, `Blacklist`.'),
        ('config.py', 'Application configuration and `SECRET_KEY`, DB URI, track modifications flag.'),
        ('templates/', 'Jinja2 templates for patient, doctor, and admin UIs.'),
        ('requirements.txt', 'Pinned Python package dependencies.'),
    ]
    for f, d in files:
        story.append(Paragraph(f'<b>{f}:</b> {d}', styles['Body']))

    story.append(PageBreak())

    # End-to-end Request Flow
    story.append(Paragraph('End-to-end Request Flow (Example: Book Appointment)', styles['H2']))
    flow_steps = [
        '1) Patient logs in via `/patient/login` (POST to `/login/Patient`) — credentials checked with `check_password_hash` and `login_user` called.',
        '2) Patient searches doctors via `/patient/appointments/search` — server reads `Doctor` and `DoctorAvailability` rows, builds slot list and marks booked slots from `Appointment`.',
        '3) Patient submits booking (POST `/patient/appointments/book`) — server validates slot, checks for overlapping patient appointments, checks existing slot status, then creates or updates `Appointment` row in a DB transaction.',
        '4) On success, server flashes message and redirects to patient dashboard; ideally, a background task would send confirmation email.'
    ]
    for s in flow_steps:
        story.append(Paragraph(s, styles['Body']))

    story.append(PageBreak())

    # Database Schema & Important Constraints
    story.append(Paragraph('Database Schema & Constraints', styles['H2']))
    schema_notes = [
        ('Appointment Unique Constraint', 'A UniqueConstraint on (`doctor_id`, `appointment_date`, `appointment_time`, `status`) prevents duplicate booked slots while allowing cancelled slots to be reused.'),
        ('DoctorAvailability', 'Holds per-day slots with `available_date`, `start_time`, `end_time` so availability can be queried by date ranges.'),
        ('Relations', '`Doctor` --< `DoctorAvailability`, `Doctor` --< `Appointment`, `Patient` --< `Appointment`, `Appointment` --< `Treatment`.'),
    ]
    for t, d in schema_notes:
        story.append(Paragraph(f'<b>{t}:</b> {d}', styles['Body']))

    story.append(PageBreak())

    # Security & Best Practices
    story.append(Paragraph('Security Considerations & Best Practices', styles['H2']))
    security = [
        'Store `SECRET_KEY` and other sensitive values in environment variables or a secrets manager; do not hardcode in `config.py` for production.',
        'Use HTTPS in production; set secure cookie flags and session protection.',
        'Hash passwords (already done) and consider rate-limiting login endpoints to reduce brute-force risk.',
        'Use DB transactions and handle IntegrityError for concurrency/race conditions in booking flows.',
        'Validate and sanitize user input where applicable; keep templates escaping enabled (Jinja2 does by default).'
    ]
    for s in security:
        story.append(Paragraph(s, styles['Body']))

    story.append(PageBreak())

    # Deployment & Dev Workflow
    story.append(Paragraph('Deployment & Developer Workflow', styles['H2']))
    deploy = [
        'Development: Use SQLite and a local venv. Run `python app.py` after installing pinned dependencies.',
        'Production: Use PostgreSQL, run app via Gunicorn behind a reverse proxy (NGINX), use environment variables for config, and run workers for background jobs.',
        'Migrations: Use Alembic to manage schema changes; do not recreate DB in production.',
        'CI/CD: Linting (flake8/ruff), tests (pytest), and automated deployment pipelines to staging/production.'
    ]
    for d in deploy:
        story.append(Paragraph(d, styles['Body']))

    story.append(PageBreak())

    # Monitoring & Observability
    story.append(Paragraph('Monitoring & Observability', styles['H2']))
    monitoring = [
        'Collect application logs and centralize (ELK/Cloud logging).',
        'Monitor metrics: request latency, error rates, DB query times, queue lengths.',
        'Set up alerting for critical errors and degraded performance.'
    ]
    for m in monitoring:
        story.append(Paragraph(m, styles['Body']))

    story.append(Spacer(1, 8))
    story.append(Paragraph('Generated by project tooling', styles['Body']))

    doc.build(story)


if __name__ == '__main__':
    print('Generating tech.pdf...')
    build_doc()
    print('Saved to', DOC_PATH)
