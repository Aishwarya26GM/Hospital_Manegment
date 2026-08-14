from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak
from reportlab.lib.units import mm

import os

DOC_PATH = os.path.join(os.path.dirname(__file__), 'interview.pdf')

styles = getSampleStyleSheet()
styles.add(ParagraphStyle(name='Heading', fontSize=14, leading=16, spaceAfter=8))
styles.add(ParagraphStyle(name='Question', fontSize=11, leading=14, spaceAfter=4))
styles.add(ParagraphStyle(name='Answer', fontSize=10, leading=13, leftIndent=6, spaceAfter=8))


def build_doc():
    doc = SimpleDocTemplate(DOC_PATH, pagesize=A4,
                            rightMargin=20*mm, leftMargin=20*mm,
                            topMargin=20*mm, bottomMargin=20*mm)

    story = []

    # Title
    story.append(Paragraph('Hospital Management System — Interview Q&A', styles['Heading']))
    story.append(Paragraph('Project-based master question-and-answer reference (Technical / Managerial / HR)', styles['Normal']))
    story.append(Spacer(1, 12))

    # Project Summary
    story.append(Paragraph('Project Summary', styles['Heading']))
    summary = (
        'This project is a Flask-based Hospital Management System (HMS) with user roles (Admin, Doctor, Patient), ' 
        'SQLAlchemy models for Admin/Doctor/Patient/Appointment/Treatment/Availability, ' 
        'and routes for authentication, booking appointments, and basic admin management. The code uses hashed passwords, ' 
        'login management via Flask-Login, and an SQLite database by default.'
    )
    story.append(Paragraph(summary, styles['Normal']))
    story.append(Spacer(1, 10))

    # Key Components
    story.append(Paragraph('Key Components to Focus On', styles['Heading']))
    components = [
        'Flask application structure and route handling',
        'Flask-Login integration and get_id / user_loader pattern',
        'SQLAlchemy models and relationships, UniqueConstraint in Appointment',
        'Booking logic: overlap checks, reusing cancelled slots, transaction handling',
        'Doctor availability modeling and querying for date ranges',
        'Security: password hashing, access control checks, input validation',
        'Deployment and configuration (SQLite default, config.py, SECRET_KEY)'
    ]
    for c in components:
        story.append(Paragraph('- ' + c, styles['Normal']))

    story.append(PageBreak())

    # Technical Questions
    story.append(Paragraph('Technical Round — Questions & Answers', styles['Heading']))

    tech_qas = []

    tech_qas.append((
        'Explain how user authentication works in this project (Admin/Doctor/Patient).',
        'The project uses Flask-Login. Each user model (`Admin`, `Doctor`, `Patient`) implements `get_id()` returning a prefixed string (e.g., "A_1"). ' 
        'The `user_loader` splits this id to get the type and DB id, then queries the corresponding table. Passwords are stored hashed using `werkzeug.security.generate_password_hash` and checked via `check_password_hash`.'
    ))

    tech_qas.append((
        'How does the appointment booking prevent overlapping bookings?',
        'Before inserting, the code checks for overlapping appointments for the patient and also queries for an existing appointment for the same doctor/date/time. ' 
        'There is a UniqueConstraint on (`doctor_id`, `appointment_date`, `appointment_time`, `status`) to prevent duplicate booked slots; the code also checks for overlapping patient appointments to avoid conflicts.'
    ))

    tech_qas.append((
        'What is the purpose of storing `appointment_end_time` explicitly?',
        'Storing an explicit end time allows checking for overlapping intervals and handling appointments of variable length. It simplifies overlap detection and scheduling logic.'
    ))

    tech_qas.append((
        'Describe how Doctor availability is modeled and queried.',
        '`DoctorAvailability` records `available_date`, `start_time`, and `end_time`. The search route builds a date range (single date or next 7 days) and queries availabilities between those dates, then filters out slots already marked booked via the `Appointment` table.'
    ))

    tech_qas.append((
        'Why use `status` in the unique constraint on `Appointment`?',
        'Including `status` (e.g., Cancelled vs Booked) lets cancelled slots be recreated without violating the unique constraint; it avoids permanently blocking a slot after cancellation.'
    ))

    tech_qas.append((
        'How are admin actions restricted to admins only?',
        'Routes check `isinstance(current_user, Admin)` and redirect with flash messages when unauthorized. Flask-Login ensures `@login_required` protects routes from anonymous users.'
    ))

    tech_qas.append((
        'Point out potential race conditions in the booking flow and how to mitigate them.',
        'Two requests could check slot availability simultaneously and both insert bookings. Mitigation: use DB-level transactions and row-level locks where available, or a stronger uniqueness constraint combined with catching IntegrityError and retrying. Moving critical checks and insert into a single DB transaction reduces race windows.'
    ))

    tech_qas.append((
        'How would you add email notifications on booking?',
        'Integrate an email service (SMTP or third-party like SendGrid). On successful booking commit, enqueue an email send via a background worker (Celery/RQ) to avoid blocking the request. Include appointment details and cancellation policy.'
    ))

    tech_qas.append((
        'What tests would you write for this app?',
        'Unit tests for model constraints, booking logic (overlap detection), and route responses. Integration tests for full booking flow, authentication, and admin actions. Use Flask test client, pytest, and a temporary SQLite DB in-memory for speed.'
    ))

    tech_qas.append((
        'Explain the implications of using SQLite in production and alternatives.',
        'SQLite is file-based and lacks robust concurrency and scaling features. For production use, prefer PostgreSQL or MySQL. Migrate using Alembic and ensure connection pooling and backups.'
    ))

    extra_tech = [
        ('How does the app protect sensitive configuration values?', '`SECRET_KEY` is stored in `config.py` — recommend using environment variables or a secrets manager for production.'),
        ('How would you implement role-based access more robustly?', 'Use a decorator or RBAC system that checks roles/permissions rather than `isinstance` checks sprinkled across routes.'),
        ('Explain how SQLAlchemy relationships are defined here.', 'Relationships use `db.relationship` with backrefs; foreign keys are defined with `db.ForeignKey` on the child side.'),
        ('How to handle timezones for appointment dates/times?', 'Store UTC datetimes in DB and localize for display. Use timezone-aware datetimes (pytz or zoneinfo) and normalize user input.'),
    ]

    for q,a in tech_qas + extra_tech:
        story.append(Paragraph('Q: ' + q, styles['Question']))
        story.append(Paragraph('A: ' + a, styles['Answer']))

    story.append(PageBreak())

    # Managerial Round
    story.append(Paragraph('Managerial / System Design Round — Questions & Answers', styles['Heading']))

    mgmt = [
        ('Sketch a scalable architecture for this HMS if used by multiple hospitals.',
         'Use a web tier (Gunicorn + Flask) behind a load balancer, stateless app servers with shared DB (Postgres), object storage for static assets, background workers for email/notifications, and caching (Redis) for frequent reads. Use multi-tenant design or separate schemas per hospital.'),
        ('How would you ensure high availability and backups for patient data?',
         'Use managed DB services with automated backups and replicas, encrypt data at rest, implement regular backups and restore drills, and ensure DR strategy and failover routing.'),
        ('Which metrics would you monitor in production?',
         'Request latency, error rate, DB query times, queue length for background workers, CPU/memory on app servers, and business metrics like daily bookings and active users.'),
    ]

    for q,a in mgmt:
        story.append(Paragraph('Q: ' + q, styles['Question']))
        story.append(Paragraph('A: ' + a, styles['Answer']))

    story.append(PageBreak())

    # HR Round
    story.append(Paragraph('HR Round — Questions & Suggested Answers', styles['Heading']))

    hr = [
        ('Tell me about this project and your contribution.',
         'Describe the app briefly: Flask backend, SQLAlchemy models, role-based auth, booking features. Then state your concrete contributions: implemented booking logic, fixed race conditions, added unit tests, improved security, etc.'),
        ('How do you handle deadlines and teamwork?',
         'Explain your process: break tasks into small deliverables, communicate blockers early, write tests, and use version control with clear PRs and code reviews.'),
        ('Describe a challenging bug you fixed in this project.',
         'Pick a realistic issue: race condition during booking leading to double-bookings. Explain diagnosis (reproduced with concurrent requests), fix (DB-level uniqueness, transactional commit and error handling), and tests added.'),
    ]

    for q,a in hr:
        story.append(Paragraph('Q: ' + q, styles['Question']))
        story.append(Paragraph('A: ' + a, styles['Answer']))

    story.append(Spacer(1, 8))
    story.append(Paragraph('End of document', styles['Normal']))

    doc.build(story)


if __name__ == '__main__':
    print('Generating interview.pdf...')
    build_doc()
    print('Saved to', DOC_PATH)
