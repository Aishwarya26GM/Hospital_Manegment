from flask_sqlalchemy import SQLAlchemy
from datetime import datetime, date, time
from flask_login import UserMixin
from sqlalchemy import Date, Time

db = SQLAlchemy()

# ============================================================
# Admin Table (UPDATED: Inherits UserMixin, Removed login_logs relationship)
# ============================================================
class Admin(db.Model, UserMixin):
    __tablename__ = 'admins'

    admin_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    full_name = db.Column(db.String(100))
    email = db.Column(db.String(100), unique=True, nullable=False)
    # Note: Password field stores the HASHED password (set via generate_password_hash)
    password = db.Column(db.String(100), nullable=False) 
    contact_no = db.Column(db.String(15))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Required for Flask-Login: Returns a unique string ID (e.g., 'A_1')
    def get_id(self):
        return f'A_{self.admin_id}'

    # Relationships (REMOVED: login_logs = db.relationship('LoginLog', backref='admin', lazy=True))
    # Removed to fix the NoForeignKeysError. Logs will be queried manually.
    pass


# ============================================================
# Department Table
# ============================================================
class Department(db.Model):
    __tablename__ = 'departments'

    dept_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    dept_name = db.Column(db.String(100), unique=True, nullable=False)
    description = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Relationships
    doctors = db.relationship('Doctor', backref='department', lazy=True)


# ============================================================
# Doctor Table (UPDATED: Inherits UserMixin, Removed login_logs relationship)
# ============================================================
class Doctor(db.Model, UserMixin):
    __tablename__ = 'doctors'

    doctor_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    dept_id = db.Column(db.Integer, db.ForeignKey('departments.dept_id'), nullable=False)
    full_name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(100), unique=True, nullable=False)
    password = db.Column(db.String(100), nullable=False)
    contact_no = db.Column(db.String(15))
    specialization = db.Column(db.String(100))
    is_active = db.Column(db.Boolean, default=True) # Used for Admin Blacklisting
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Required for Flask-Login: Returns a unique string ID (e.g., 'D_5')
    def get_id(self):
        return f'D_{self.doctor_id}'

    # Relationships
    availability = db.relationship('DoctorAvailability', backref='doctor', lazy=True)
    appointments = db.relationship('Appointment', backref='doctor', lazy=True)
    treatments = db.relationship('Treatment', backref='doctor', lazy=True)
    # REMOVED: login_logs = db.relationship('LoginLog', backref='doctor', lazy=True)
    pass


# ============================================================
# Doctor Availability Table
# ============================================================
class DoctorAvailability(db.Model):
    __tablename__ = 'doctor_availability'

    avail_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    doctor_id = db.Column(db.Integer, db.ForeignKey('doctors.doctor_id'), nullable=False)
    available_date = db.Column(Date, nullable=False) # Only one definition
    start_time = db.Column(Time, nullable=False)
    end_time = db.Column(Time, nullable=False)
    status = db.Column(db.String(20), default="Available")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


# ============================================================
# Patient Table (UPDATED: Inherits UserMixin, Removed login_logs relationship)
# ============================================================
class Patient(db.Model, UserMixin):
    __tablename__ = 'patients'

    patient_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    full_name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(100), unique=True, nullable=False)
    password = db.Column(db.String(100), nullable=False)
    contact_no = db.Column(db.String(15))
    gender = db.Column(db.String(10))
    date_of_birth = db.Column(db.Date)
    address = db.Column(db.Text)
    is_blacklisted = db.Column(db.Boolean, default=False) # Used for Admin Blacklisting
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Required for Flask-Login: Returns a unique string ID (e.g., 'P_10')
    def get_id(self):
        return f'P_{self.patient_id}'

    # Relationships
    appointments = db.relationship('Appointment', backref='patient', lazy=True)
    treatments = db.relationship('Treatment', backref='patient', lazy=True)
    # REMOVED: login_logs = db.relationship('LoginLog', backref='patient', lazy=True)
    pass


# ============================================================
# Appointment Table
# ============================================================
class Appointment(db.Model):
    __tablename__ = 'appointments'

    appointment_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    doctor_id = db.Column(db.Integer, db.ForeignKey('doctors.doctor_id'), nullable=False)
    patient_id = db.Column(db.Integer, db.ForeignKey('patients.patient_id'), nullable=False)
    appointment_date = db.Column(Date, nullable=False)
    appointment_time = db.Column(Time, nullable=False)  # Start time of appointment
    appointment_end_time = db.Column(Time, nullable=False)  # End time of appointment (NEW)
    status = db.Column(db.String(20), default="Booked")  # Booked, Completed, Cancelled
    note = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    __table_args__ = (
        # Mandatory constraint: Prevent multiple appointments at the same date and time for the same doctor
        db.UniqueConstraint('doctor_id', 'appointment_date', 'appointment_time', name='unique_appointment_slot'),
    )

    # Relationships
    treatments = db.relationship('Treatment', backref='appointment', lazy=True)


# ============================================================
# Treatment Table
# ============================================================
class Treatment(db.Model):
    __tablename__ = 'treatments'

    treatment_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    appointment_id = db.Column(db.Integer, db.ForeignKey('appointments.appointment_id'), nullable=False)
    # Including FKs here allows for easy history retrieval even if appointment is deleted
    doctor_id = db.Column(db.Integer, db.ForeignKey('doctors.doctor_id'), nullable=False) 
    patient_id = db.Column(db.Integer, db.ForeignKey('patients.patient_id'), nullable=False)
    diagnosis = db.Column(db.Text)
    prescription = db.Column(db.Text)
    doctor_notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


# ============================================================
# Login Logs Table (FIXED: Relationships moved to manual query)
# ============================================================
class LoginLog(db.Model):
    __tablename__ = 'login_logs'

    log_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_type = db.Column(db.String(20))  # Admin, Doctor, Patient
    user_id = db.Column(db.Integer)       # This ID links to the PK of the respective user table
    login_time = db.Column(db.DateTime, default=datetime.utcnow)
    logout_time = db.Column(db.DateTime)


# ============================================================
# Blacklist Table (FIXED: Relationships moved to manual query)
# ============================================================
class Blacklist(db.Model):
    __tablename__ = 'blacklist'

    blacklist_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_type = db.Column(db.String(20))  # Doctor or Patient
    user_id = db.Column(db.Integer)       # This ID links to the PK of the respective user table
    reason = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)