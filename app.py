import os
from flask import Flask, render_template, redirect, url_for, request, flash
from werkzeug.security import generate_password_hash, check_password_hash

from datetime import date, time, datetime, timedelta 
from sqlalchemy import distinct, or_

from flask_login import LoginManager, login_user, logout_user, login_required, current_user

from models import db, Admin, Doctor, Patient, Department, Appointment, DoctorAvailability, Treatment



# 1. FLASK APP & LOGIN MANAGER SETUP


login_manager = LoginManager()
login_manager.login_view = 'patient_login' # Default view for unauthorized access
login_manager.login_message_category = 'info' # Use Bootstrap class for flash message

def create_app():
    """Factory function to create and configure the Flask application."""
    app = Flask(__name__)
    
    # Loads configuration from config.py
    app.config.from_pyfile("config.py") 
    
    # Initialize Extensions
    db.init_app(app)
    login_manager.init_app(app)
    
    return app


app = create_app()





@login_manager.user_loader
def load_user(user_id):
    """
    Given a user_id (string, e.g., 'A_1', 'D_5', 'P_10'), finds the corresponding user object.
    """
    if not user_id:
        return None

    try:
        user_type, actual_id = user_id.split('_')
        actual_id = int(actual_id)
    except ValueError:
        return None
    
    if user_type == 'A':
        return Admin.query.get(actual_id)
    elif user_type == 'D':
        return Doctor.query.get(actual_id)
    elif user_type == 'P':
        return Patient.query.get(actual_id)
    return None


# 3. DATABASE UTILITY FUNCTIONS (MANDATORY REQUIREMENT)


def create_and_init_db(app):
    """
    Creates database tables, inserts the pre-existing Admin user, and seeds Departments.
    """
    with app.app_context():
        print("Initializing database...")
        db.create_all()
        print("All database tables created successfully.")

        # MANDATORY: Create the pre-existing Admin (Superuser)
        if not Admin.query.filter_by(email='admin@hms.com').first():
            default_admin_password = '123' 
            admin_password_hash = generate_password_hash(default_admin_password)
            
            admin_user = Admin(
                full_name='Super Admin',
                email='admin@hms.com', 
                password=admin_password_hash,
                contact_no='0000000000',
                created_at=datetime.utcnow()
            )
            db.session.add(admin_user)
            
            print("================================================================")
            print("✅ Admin User Created Programmatically!")
            print(f"   Email: admin@hms.com")
            print(f"   Password (for testing): {default_admin_password}")
            print("================================================================")
        else:
            print("Admin user already exists. Skipping creation.")
        
        
        # NEW: Initialize Departments (Seeding)
       
        if Department.query.count() == 0:
            departments_list = [
                Department(dept_name='Cardiology', description='Heart and circulatory system issues.'),
                Department(dept_name='Neurology', description='Brain, spinal cord, and nervous system disorders.'),
                Department(dept_name='Pediatrics', description='Medical care of infants, children, and adolescents.'),
                Department(dept_name='Oncology', description='Diagnosis and treatment of cancer.'),
                Department(dept_name='General Medicine', description='General diagnosis and non-surgical treatment.')
            ]
            db.session.bulk_save_objects(departments_list)
            print("✅ Initial Departments populated.")
        else:
            print("Departments already exist. Skipping population.")
            
        db.session.commit()





# ----------------- PATIENT: DOCTOR SEARCH & BOOKING ROUTES -----------------

# NOTE: generate_time_slots function removed - we now use full time ranges instead of 30-minute slots

@app.route('/patient/appointments/search', methods=['GET'])
@login_required
def doctor_search():
    """
    Handles Doctor search by specialization/name and displays available time ranges.
    """
    if not isinstance(current_user, Patient):
        flash('Access denied.', 'danger')
        return redirect(url_for('home'))

    search_term = request.args.get('search_term', '').strip()
    appointment_date_str = request.args.get('appointment_date')
    
    # Flag to determine if search results should be shown
    searched = search_term or appointment_date_str 
    
    today = datetime.utcnow().date()
    doctors_with_slots = []
    
    try:
        if appointment_date_str:
            appointment_date = datetime.strptime(appointment_date_str, '%Y-%m-%d').date()
            
            # --- 1. Find Matching Doctors ---
            doctor_query = Doctor.query.filter(Doctor.is_active == True)
            
            if search_term:
                search_pattern = f'%{search_term}%'
                doctor_query = doctor_query.filter(
                    or_(
                        Doctor.full_name.ilike(search_pattern),
                        Doctor.specialization.ilike(search_pattern)
                    )
                )
            
            matching_doctors = doctor_query.all()
            
            # --- 2. Process Availability for Each Doctor ---
            if matching_doctors:
                # Fetch all existing appointments for the filtered date to check booking status
                booked_slots_query = Appointment.query.filter(
                    Appointment.appointment_date == appointment_date,
                    Appointment.status == 'Booked'
                )
                # Store booked time ranges as (doctor_id, start_time, end_time)
                booked_slots = {
                    (appt.doctor_id, appt.appointment_time.strftime('%H:%M'), appt.appointment_end_time.strftime('%H:%M')): True 
                    for appt in booked_slots_query
                }

                for doctor in matching_doctors:
                    # Fetch doctor's availability slots for the specific date
                    available_slots = DoctorAvailability.query.filter(
                        DoctorAvailability.doctor_id == doctor.doctor_id,
                        DoctorAvailability.available_date == appointment_date
                    ).all()
                    
                    if available_slots:
                        # Process each available slot as a full time range (no breaking into 30-min slots)
                        doctor_slots = []
                        for slot in available_slots:
                            start_time_str = slot.start_time.strftime('%H:%M')
                            end_time_str = slot.end_time.strftime('%H:%M')
                            
                            # Check if this exact time range is already booked
                            is_booked = booked_slots.get((doctor.doctor_id, start_time_str, end_time_str), False)
                            
                            doctor_slots.append({
                                'start_time': start_time_str,
                                'end_time': end_time_str,
                                'is_booked': is_booked
                            })
                            
                        # Attach the processed slots to the doctor object for the template
                        doctor.available_slots = doctor_slots
                        doctors_with_slots.append(doctor)

    except Exception as e:
        flash(f"An error occurred during the search: {e}", 'danger')
        print(f"Doctor Search Error: {e}")
        return redirect(url_for('doctor_search'))


    return render_template(
        'patient/doctor_search.html',
        doctors_with_slots=doctors_with_slots,
        search_term=search_term,
        appointment_date=appointment_date_str,
        today_date=today.strftime('%Y-%m-%d'),
        searched=searched
    )


@app.route('/patient/appointments/book', methods=['POST'])
@login_required
def book_appointment_post():
    """Handles the POST request to create a new appointment with time range."""
    if not isinstance(current_user, Patient):
        flash('Access denied. Log in as a patient to book an appointment.', 'danger')
        return redirect(url_for('home'))

    doctor_id = request.form.get('doctor_id')
    appointment_date_str = request.form.get('appointment_date')
    appointment_time_str = request.form.get('appointment_time')
    appointment_end_time_str = request.form.get('appointment_end_time')  
    note = request.form.get('note')
    
    try:
        
        appt_date = datetime.strptime(appointment_date_str, '%Y-%m-%d').date()
        appt_time = datetime.strptime(appointment_time_str, '%H:%M').time()
        appt_end_time = datetime.strptime(appointment_end_time_str, '%H:%M').time()  
        
        
        existing_appointment = Appointment.query.filter(
            Appointment.doctor_id == doctor_id,
            Appointment.appointment_date == appt_date,
            Appointment.appointment_time == appt_time,
            Appointment.appointment_end_time == appt_end_time,  
            Appointment.status != 'Cancelled'
        ).first()

        if existing_appointment:
            flash('Booking failed. This exact time slot was just booked by another patient.', 'danger')
            return redirect(url_for('doctor_search', appointment_date=appointment_date_str))
            
        # 2. Check if the Patient is Blacklisted (Guardrail)
        if current_user.is_blacklisted:
            flash('Booking failed. Your account is currently blacklisted by the hospital administration.', 'danger')
            return redirect(url_for('patient_dashboard'))

        # 3. Create Appointment with time range
        new_appointment = Appointment(
            doctor_id=doctor_id,
            patient_id=current_user.patient_id,
            appointment_date=appt_date,
            appointment_time=appt_time,
            appointment_end_time=appt_end_time, 
            status='Booked',
            note=note
        )

        db.session.add(new_appointment)
        db.session.commit()
        
        flash('Appointment successfully booked! See you soon.', 'success')
        return redirect(url_for('patient_dashboard'))

    except Exception as e:
        db.session.rollback()
        print(f"Appointment Booking Error: {e}")
        flash('Failed to book appointment due to an internal error.', 'danger')
        return redirect(url_for('doctor_search', appointment_date=appointment_date_str))

# ============================================================
# 4. APPLICATION ROUTES
# ============================================================

@app.route('/')
def home():
    """Renders the main homepage (index.html)."""
    return render_template('index.html')

# ----------------- LOGIN ROUTES (GET) -----------------

@app.route('/admin/login')
def admin_login():
    """Renders the login form specifically for Admin."""
    return render_template('login.html', user_type='Admin') 

@app.route('/doctor/login')
def doctor_login():
    """Renders the login form specifically for Doctor."""
    return render_template('login.html', user_type='Doctor')

@app.route('/patient/login')
def patient_login():
    """Renders the login form specifically for Patient."""
    return render_template('login.html', user_type='Patient')

# ----------------- PATIENT REGISTRATION (GET/POST) -----------------

@app.route('/patient/register', methods=['GET', 'POST'])
def patient_register():
    if request.method == 'GET':
        return render_template('patient_register.html')
    
    if request.method == 'POST':
        full_name = request.form.get('full_name')
        email = request.form.get('email')
        password = request.form.get('password')
        contact_no = request.form.get('contact_no')
        gender = request.form.get('gender')
        dob_str = request.form.get('date_of_birth')
        address = request.form.get('address')
        
        if Patient.query.filter_by(email=email).first():
            flash('Registration failed: An account with this email already exists.', 'danger')
            return redirect(url_for('patient_register'))

        if not (full_name and email and password and dob_str):
            flash('Registration failed: Please fill in all required fields.', 'danger')
            return redirect(url_for('patient_register'))

        try:
            date_of_birth = datetime.strptime(dob_str, '%Y-%m-%d').date()
            hashed_password = generate_password_hash(password)
            
            new_patient = Patient(
                full_name=full_name,
                email=email,
                password=hashed_password,
                contact_no=contact_no,
                gender=gender,
                date_of_birth=date_of_birth,
                address=address,
                created_at=datetime.utcnow()
            )
            
            db.session.add(new_patient)
            db.session.commit()
            
            flash('Registration successful! Please log in with your new account.', 'success')
            return redirect(url_for('patient_login'))

        except Exception as e:
            db.session.rollback()
            print(f"Registration Error: {e}")
            flash('An internal error occurred during registration. Please try again.', 'danger')
            return redirect(url_for('patient_register'))

# ----------------- LOGIN ROUTE (POST) -----------------

@app.route('/login/<user_type>', methods=['POST'])
def login_post(user_type):
    """Handles the login form submission dynamically for all three roles."""
    email = request.form.get('email')
    password = request.form.get('password')
    
    user = None
    redirect_route = 'home' 

    if user_type == 'Admin':
        user = Admin.query.filter_by(email=email).first()
        redirect_route = 'admin_dashboard' 
    elif user_type == 'Doctor':
        user = Doctor.query.filter_by(email=email).first()
        redirect_route = 'doctor_dashboard' 
    elif user_type == 'Patient':
        user = Patient.query.filter_by(email=email).first()
        redirect_route = 'patient_dashboard' 
    
    if user and check_password_hash(user.password, password):
        login_user(user) 
        flash(f'Welcome back, {user.full_name}!', 'success')
        return redirect(url_for(redirect_route))
    else:
        flash('Login failed. Check your email and password.', 'danger')
        return redirect(url_for(f'{user_type.lower()}_login'))

# ----------------- LOGOUT ROUTE -----------------

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('You have been logged out successfully.', 'info')
    return redirect(url_for('home'))

# ----------------- DASHBOARD AND MANAGEMENT ROUTES -----------------

@app.route('/admin/dashboard')
@login_required
def admin_dashboard():
    # 1. Access Guard 
    if not isinstance(current_user, Admin):
         flash('Access denied. You are not authorized to view the Admin Dashboard.', 'danger')
         return redirect(url_for('home'))

    # 2. Fetch Core Metrics (Mandatory Requirement)
    try:
        doctors_count = Doctor.query.count()
        patients_count = Patient.query.count()
        appointments_count = Appointment.query.count() 

    except Exception as e:
        print(f"Database error fetching metrics: {e}")
        doctors_count = 0
        patients_count = 0
        appointments_count = 0
        flash('Error fetching dashboard metrics from the database.', 'warning')


    # 3. Render Template, passing the counts
    return render_template(
        'admin/dashboard.html',
        doctors_count=doctors_count,
        patients_count=patients_count,
        appointments_count=appointments_count
    )

# ----------------- ADMIN: DOCTOR MANAGEMENT ROUTES (CRUD) -----------------

@app.route('/admin/doctors')
@login_required
def manage_doctors():
    """Renders the main Doctor Management table with search functionality."""
    if not isinstance(current_user, Admin):
        flash('Access denied.', 'danger')
        return redirect(url_for('home'))

    # Get search parameters from the URL query string
    search_term = request.args.get('search_term', '').strip()
    status_filter = request.args.get('status_filter', 'all')
    
    # Start with all doctors
    query = Doctor.query
    
    # 1. Apply Status Filter
    if status_filter == 'active':
        query = query.filter(Doctor.is_active == True)
    elif status_filter == 'blacklisted':
        query = query.filter(Doctor.is_active == False)
    
    # 2. Apply Search Term (by name or specialization)
    if search_term:
        search_pattern = f'%{search_term}%'
        query = query.filter(
            or_(
                Doctor.full_name.ilike(search_pattern),
                Doctor.specialization.ilike(search_pattern)
            )
        )
    
    doctors = query.order_by(Doctor.doctor_id.asc()).all()
    departments = Department.query.all() # Needed to populate the dropdowns in modals

    return render_template(
        'admin/doctor_management.html',
        doctors=doctors,
        departments=departments,
        search_term=search_term,
        status_filter=status_filter
    )


@app.route('/admin/doctors/add', methods=['POST'])
@login_required
def add_doctor_post():
    """Handles the form submission to add a new doctor."""
    if not isinstance(current_user, Admin):
        flash('Access denied.', 'danger')
        return redirect(url_for('home'))
    
    full_name = request.form.get('full_name')
    email = request.form.get('email')
    password = request.form.get('password')
    dept_id = request.form.get('dept_id')
    contact_no = request.form.get('contact_no')

    if Doctor.query.filter_by(email=email).first():
        flash('Doctor with this email already exists.', 'danger')
        return redirect(url_for('manage_doctors'))
    
    if not password or len(password) < 8:
        flash('Password is required and must be at least 8 characters.', 'danger')
        return redirect(url_for('manage_doctors'))

    try:
        hashed_password = generate_password_hash(password)
        
        # Ensure dept_id is treated as an integer
        dept_id_int = int(dept_id)
        
        new_doctor = Doctor(
            full_name=full_name,
            email=email,
            password=hashed_password,
            dept_id=dept_id_int,
            contact_no=contact_no,
            specialization=Department.query.get(dept_id_int).dept_name
        )

        db.session.add(new_doctor)
        db.session.commit()
        flash(f'Doctor {full_name} added successfully!', 'success')
        
    except Exception as e:
        db.session.rollback()
        print(f"Error adding doctor: {e}")
        flash('Failed to add doctor due to a database error.', 'danger')

    return redirect(url_for('manage_doctors'))


@app.route('/admin/doctors/edit/<int:doctor_id>', methods=['POST'])
@login_required
def edit_doctor_post(doctor_id):
    """Handles the form submission to edit an existing doctor."""
    if not isinstance(current_user, Admin):
        flash('Access denied.', 'danger')
        return redirect(url_for('home'))

    doctor = Doctor.query.get_or_404(doctor_id)

    try:
        doctor.full_name = request.form.get('full_name')
        doctor.email = request.form.get('email')
        doctor.contact_no = request.form.get('contact_no')
        
        dept_id = request.form.get('dept_id')
        doctor.dept_id = int(dept_id) # Ensure dept_id is integer
        
        # Handle specialization update
        doctor.specialization = Department.query.get(doctor.dept_id).dept_name
        
        # Handle password change (only if provided)
        new_password = request.form.get('password')
        if new_password:
            doctor.password = generate_password_hash(new_password)

        # Handle blacklist/active status
        is_active_form = request.form.get('is_active') 
        doctor.is_active = True if is_active_form == 'on' else False

        db.session.commit()
        flash(f'Doctor {doctor.full_name} updated successfully!', 'info')
    
    except Exception as e:
        db.session.rollback()
        print(f"Error updating doctor: {e}")
        flash('Failed to update doctor due to a database error.', 'danger')

    return redirect(url_for('manage_doctors'))


@app.route('/admin/doctors/delete/<int:doctor_id>')
@login_required
def delete_doctor(doctor_id):
    """Marks a doctor as inactive (Blacklist) - Soft Delete."""
    if not isinstance(current_user, Admin):
        flash('Access denied.', 'danger')
        return redirect(url_for('home'))

    doctor = Doctor.query.get_or_404(doctor_id)
    
    try:
        doctor.is_active = False 
        db.session.commit()
        flash(f'Doctor {doctor.full_name} has been deactivated (blacklisted).', 'warning')
        
    except Exception as e:
        db.session.rollback()
        print(f"Error deleting doctor: {e}")
        flash('Failed to deactivate doctor due to a database error.', 'danger')

    return redirect(url_for('manage_doctors'))

# ----------------- ADMIN: OTHER MANAGEMENT PLACEHOLDERS -----------------

# --- In app.py ---
# Make sure you have imported: Admin, Patient, db

# ----------------- ADMIN: PATIENT MANAGEMENT ROUTES -----------------

@app.route('/admin/patients', methods=['GET'])
@login_required
def manage_patients():
    """
    Handles viewing and searching patient records by name, ID, or contact.
    """
    if not isinstance(current_user, Admin): 
        flash('Access denied.', 'danger')
        return redirect(url_for('home'))

    # Get search parameters from the URL query string
    search_term = request.args.get('search_term', '').strip()
    status_filter = request.args.get('status_filter', 'all')
    
    # Start with all patients
    query = Patient.query

    # 1. Apply Status Filter
    if status_filter == 'active':
        query = query.filter(Patient.is_blacklisted == False)
    elif status_filter == 'blacklisted':
        query = query.filter(Patient.is_blacklisted == True)

    # 2. Apply Search Term (Mandatory Requirement)
    if search_term:
        # Search by Name, Email, or Contact No.
        search_pattern = f'%{search_term}%'
        query = query.filter(
            (Patient.full_name.ilike(search_pattern)) | 
            (Patient.email.ilike(search_pattern)) | 
            (Patient.contact_no.ilike(search_pattern))
        )

    # Fetch final list of patients
    patients = query.order_by(Patient.patient_id.asc()).all()
    
    return render_template(
        'admin/manage_patients.html',
        patients=patients,
        search_term=search_term,
        status_filter=status_filter
    )


@app.route('/admin/patients/toggle_status/<int:patient_id>')
@login_required
def toggle_patient_status(patient_id):
    """Admin functionality to toggle the is_blacklisted status of a patient."""
    if not isinstance(current_user, Admin):
        flash('Access denied.', 'danger')
        return redirect(url_for('home'))

    patient = Patient.query.get_or_404(patient_id)
    
    try:
        # Toggle the status
        if patient.is_blacklisted:
            patient.is_blacklisted = False
            message = f'Patient {patient.full_name} ({patient.patient_id}) has been REACTIVATED.'
            category = 'success'
        else:
            patient.is_blacklisted = True
            message = f'Patient {patient.full_name} ({patient.patient_id}) has been BLACKLISTED.'
            category = 'warning'
        
        db.session.commit()
        flash(message, category)
        
    except Exception as e:
        db.session.rollback()
        print(f"Error toggling patient status: {e}")
        flash('Failed to update patient status due to a database error.', 'danger')

    # Redirect back to the patient list (preserving search parameters if needed, but simple redirect is okay for now)
    return redirect(url_for('manage_patients'))


@app.route('/admin/patients/edit/<int:patient_id>', methods=['POST'])
@login_required
def edit_patient_post(patient_id):
    """Handles the form submission to edit an existing patient."""
    if not isinstance(current_user, Admin):
        flash('Access denied.', 'danger')
        return redirect(url_for('home'))

    patient = Patient.query.get_or_404(patient_id)

    try:
        patient.full_name = request.form.get('full_name')
        patient.email = request.form.get('email')
        patient.contact_no = request.form.get('contact_no')
        patient.gender = request.form.get('gender')
        patient.address = request.form.get('address')
        
        # Handle date of birth
        dob_str = request.form.get('date_of_birth')
        if dob_str:
            patient.date_of_birth = datetime.strptime(dob_str, '%Y-%m-%d').date()
        
        # Handle password change (only if provided)
        new_password = request.form.get('password')
        if new_password:
            patient.password = generate_password_hash(new_password)

        db.session.commit()
        flash(f'Patient {patient.full_name} updated successfully!', 'info')
    
    except Exception as e:
        db.session.rollback()
        print(f"Error updating patient: {e}")
        flash('Failed to update patient due to a database error.', 'danger')

    return redirect(url_for('manage_patients'))

# --- In app.py ---
from datetime import date, time, datetime # Ensure all datetime components are imported

# Make sure you have imported: Admin, Appointment, Doctor, Patient, db

# ----------------- ADMIN: APPOINTMENT MANAGEMENT ROUTE -----------------

@app.route('/admin/appointments')
@login_required
def manage_appointments():
    """
    Handles viewing and filtering of all appointment records.
    Filter options: upcoming, completed, cancelled, all.
    """
    if not isinstance(current_user, Admin):
        flash('Access denied.', 'danger')
        return redirect(url_for('home'))

    # Get filter parameter from the URL query string
    filter_type = request.args.get('filter_type', 'upcoming')
    
    query = Appointment.query.join(Doctor).join(Patient)
    title = f"{filter_type.capitalize()} Appointments"
    current_date = datetime.utcnow().date()

    # Apply Filters
    if filter_type == 'upcoming':
        # Upcoming includes Booked appointments that are today or in the future
        query = query.filter(Appointment.status == 'Booked', Appointment.appointment_date >= current_date)
    
    elif filter_type == 'completed':
        query = query.filter(Appointment.status == 'Completed')
    
    elif filter_type == 'cancelled':
        query = query.filter(Appointment.status == 'Cancelled')
    
    # Order by Date and Time
    appointments = query.order_by(Appointment.appointment_date.desc(), Appointment.appointment_time.desc()).all()

    return render_template(
        'admin/view_appointments.html',
        appointments=appointments,
        filter_type=filter_type,
        title=title
    )
    
# Ensure all necessary models are imported: Doctor, Appointment, Patient

# ----------------- DOCTOR DASHBOARD ROUTE (UPDATED FOR 7 DAYS) -----------------

@app.route('/doctor/dashboard')
@login_required
def doctor_dashboard():
    """
    Doctor's dashboard showing upcoming appointments (7 days) and unique patient list.
    """
    if not isinstance(current_user, Doctor):
        flash('Access denied. You are not a Doctor.', 'danger')
        return redirect(url_for('home'))

    doctor_id = current_user.doctor_id
    today = datetime.utcnow().date()
    # FEATURE COMPLETION: Define 7 days later (today + 6 more days)
    seven_days_later = today + timedelta(days=6)
    
    # 1. Fetch Upcoming Appointments (Today + Next 6 Days)
    upcoming_appointments = Appointment.query.filter(
        Appointment.doctor_id == doctor_id,
        Appointment.appointment_date >= today,
        Appointment.appointment_date <= seven_days_later,
        Appointment.status == 'Booked' # Only show booked appointments
    ).order_by(Appointment.appointment_date.asc(), Appointment.appointment_time.asc()).all()
    
    # 2. Fetch Unique Patient Roster (Mandatory Feature)
    # Get the IDs of all patients this doctor has ever had an appointment with
    patient_ids = db.session.query(
        distinct(Appointment.patient_id)
    ).filter(
        Appointment.doctor_id == doctor_id
    ).all()
    
    # Extract IDs into a list: [(1,), (5,)] -> [1, 5]
    unique_patient_ids = [pid[0] for pid in patient_ids]
    
    # Fetch the full Patient objects
    unique_patients = Patient.query.filter(Patient.patient_id.in_(unique_patient_ids)).all()

    # 3. Render Template
    return render_template(
        'doctor/dashboard.html',
        upcoming_appointments=upcoming_appointments, # VARIABLE NAME CHANGED
        unique_patients=unique_patients,
        today_date=today.strftime('%Y-%m-%d'),
        seven_days_later=seven_days_later.strftime('%Y-%m-%d') # NEW PASSING VARIABLE
    )

# --- Add Placeholder Routes for Doctor Links ---
# These are needed to prevent BuildErrors from the dashboard HTML links

@app.route('/doctor/availability')
@login_required
def doctor_availability():
    """Renders the form and displays the current 7-day availability."""
    if not isinstance(current_user, Doctor):
        flash('Access denied.', 'danger')
        return redirect(url_for('home'))

    doctor_id = current_user.doctor_id
    today = datetime.utcnow().date()
    seven_days_later = today + timedelta(days=7)
    
    # Fetch availability slots for the next 7 days
    availability_slots = DoctorAvailability.query.filter(
        DoctorAvailability.doctor_id == doctor_id,
        DoctorAvailability.available_date >= today,
        DoctorAvailability.available_date <= seven_days_later
    ).order_by(DoctorAvailability.available_date.asc(), DoctorAvailability.start_time.asc()).all()

    return render_template(
        'doctor/availability.html',
        availability_slots=availability_slots,
        today_date=today.strftime('%Y-%m-%d'),
        seven_days_later=seven_days_later.strftime('%Y-%m-%d')
    )


@app.route('/doctor/availability/add', methods=['POST'])
@login_required
def add_availability():
    """Handles adding a new availability slot."""
    if not isinstance(current_user, Doctor):
        flash('Access denied.', 'danger')
        return redirect(url_for('home'))
        
    doctor_id = current_user.doctor_id
    
    try:
        # Get and convert form data
        date_str = request.form.get('available_date')
        start_time_str = request.form.get('start_time')
        end_time_str = request.form.get('end_time')
        
        # Validation: Check if all fields are provided
        if not date_str or not start_time_str or not end_time_str:
            flash('All fields (date, start time, end time) are required.', 'danger')
            return redirect(url_for('doctor_availability'))

        # Parse date and times with better error handling
        try:
            available_date = datetime.strptime(date_str, '%Y-%m-%d').date()
        except ValueError:
            flash('Invalid date format. Please use the date picker.', 'danger')
            return redirect(url_for('doctor_availability'))
        
        try:
            start_time = datetime.strptime(start_time_str, '%H:%M').time()
        except ValueError:
            flash('Invalid start time format. Please use the time picker.', 'danger')
            return redirect(url_for('doctor_availability'))
        
        try:
            end_time = datetime.strptime(end_time_str, '%H:%M').time()
        except ValueError:
            flash('Invalid end time format. Please use the time picker.', 'danger')
            return redirect(url_for('doctor_availability'))
        
        # Validation: Ensure end time is after start time
        if start_time >= end_time:
            flash('Start time must be earlier than end time.', 'danger')
            return redirect(url_for('doctor_availability'))
            
        # Optional: Add validation for overlapping slots (Recommended Feature)

        new_slot = DoctorAvailability(
            doctor_id=doctor_id,
            available_date=available_date,
            start_time=start_time,
            end_time=end_time
        )
        
        db.session.add(new_slot)
        db.session.commit()
        flash('New availability slot saved successfully!', 'success')
        return redirect(url_for('doctor_availability'))

    except Exception as e:
        db.session.rollback()
        print(f"Error adding availability: {e}")
        print(f"Date string received: {request.form.get('available_date')}")
        print(f"Start time received: {request.form.get('start_time')}")
        print(f"End time received: {request.form.get('end_time')}")
        flash(f'Failed to save slot. Error: {str(e)}', 'danger')
        return redirect(url_for('doctor_availability'))


@app.route('/doctor/availability/delete/<int:avail_id>')
@login_required
def delete_availability(avail_id):
    """Handles deleting an availability slot."""
    if not isinstance(current_user, Doctor):
        flash('Access denied.', 'danger')
        return redirect(url_for('home'))

    slot = DoctorAvailability.query.get_or_404(avail_id)
    
    # Security check: Ensure the doctor is only deleting their own slot
    if slot.doctor_id != current_user.doctor_id:
        flash('Unauthorized action.', 'danger')
        return redirect(url_for('doctor_availability'))

    try:
        db.session.delete(slot)
        db.session.commit()
        flash('Availability slot removed.', 'warning')
    except Exception as e:
        db.session.rollback()
        print(f"Error deleting slot: {e}")
        flash('Failed to remove slot.', 'danger')

    return redirect(url_for('doctor_availability'))

@app.route('/doctor/visit/<int:appointment_id>', methods=['GET'])
@login_required
def complete_appointment(appointment_id):
    """Renders the form to enter diagnosis and complete the visit."""
    if not isinstance(current_user, Doctor):
        flash('Access denied.', 'danger')
        return redirect(url_for('home'))

    appointment = Appointment.query.get_or_404(appointment_id)

    # Security check: Ensure the doctor is assigned to this appointment
    if appointment.doctor_id != current_user.doctor_id:
        flash('Appointment is not assigned to you.', 'danger')
        return redirect(url_for('doctor_dashboard'))
    
    # Check if the appointment is already completed/cancelled
    if appointment.status != 'Booked':
        flash(f'This appointment is already marked as "{appointment.status}".', 'warning')
        return redirect(url_for('doctor_dashboard'))

    return render_template('doctor/complete_visit.html', appointment=appointment)


@app.route('/doctor/visit/complete/<int:appointment_id>', methods=['POST'])
@login_required
def complete_appointment_post(appointment_id):
    """
    Handles form submission: Creates a Treatment record and updates Appointment status to 'Completed'.
    """
    if not isinstance(current_user, Doctor):
        flash('Access denied.', 'danger')
        return redirect(url_for('home'))

    appointment = Appointment.query.get_or_404(appointment_id)

    # Final Security/Status Check
    if appointment.doctor_id != current_user.doctor_id or appointment.status != 'Booked':
        flash('Cannot complete this visit.', 'danger')
        return redirect(url_for('doctor_dashboard'))
    
    diagnosis = request.form.get('diagnosis')
    prescription = request.form.get('prescription')
    doctor_notes = request.form.get('doctor_notes')

    try:
        # 1. Create the Treatment Record
        new_treatment = Treatment(
            appointment_id=appointment.appointment_id,
            doctor_id=current_user.doctor_id,
            patient_id=appointment.patient_id,
            diagnosis=diagnosis,
            prescription=prescription,
            doctor_notes=doctor_notes
        )
        db.session.add(new_treatment)
        
        # 2. Update the Appointment Status (Mandatory Requirement)
        appointment.status = 'Completed'
        
        db.session.commit()
        flash('Visit successfully finalized, and treatment notes were saved.', 'success')

    except Exception as e:
        db.session.rollback()
        print(f"Treatment Save Error: {e}")
        flash('Failed to save treatment notes due to a database error.', 'danger')
        # Redirect back to the entry form
        return redirect(url_for('complete_appointment', appointment_id=appointment_id))

    return redirect(url_for('doctor_dashboard'))

@app.route('/doctor/appointments/cancel/<int:appointment_id>')
@login_required
def doctor_cancel_appointment(appointment_id):
    """Allows a doctor to cancel an upcoming appointment."""
    if not isinstance(current_user, Doctor):
        flash('Access denied.', 'danger')
        return redirect(url_for('home'))

    appointment = Appointment.query.get_or_404(appointment_id)
    
    # 1. Security check: Ensure the doctor is only canceling their own appointment
    if appointment.doctor_id != current_user.doctor_id:
        flash('Unauthorized action.', 'danger')
        return redirect(url_for('doctor_dashboard'))
    
    # 2. Status check: Only allow cancellation if status is 'Booked'
    if appointment.status != 'Booked':
        flash(f'Appointment cannot be cancelled as it is already marked as "{appointment.status}".', 'danger')
        return redirect(url_for('doctor_dashboard'))

    try:
        appointment.status = 'Cancelled'
        db.session.commit()
        flash(f'Appointment for {appointment.patient.full_name} successfully cancelled.', 'warning')
    except Exception as e:
        db.session.rollback()
        print(f"Doctor Cancellation Error: {e}")
        flash('Failed to cancel appointment due to an internal error.', 'danger')

    return redirect(url_for('doctor_dashboard'))
@app.route('/doctor/history/<int:patient_id>')
@login_required
def view_patient_history(patient_id):
    """
    Doctor views the full history (all Treatment records) for a specific patient.
    """
    if not isinstance(current_user, Doctor):
        flash('Access denied.', 'danger')
        return redirect(url_for('home'))

    # 1. Fetch the Patient
    patient = Patient.query.get_or_404(patient_id)
    
    # 2. Fetch all Treatments for that patient, ordered newest first
    # IMPORTANT: We fetch ALL treatments for the patient, regardless of which doctor recorded them.
    # This fulfills the requirement: "Allow doctors to view the full history of their patients for informed consultation."
    treatments = Treatment.query.filter(
        Treatment.patient_id == patient_id
    ).order_by(Treatment.created_at.desc()).all()

    # 3. Render Template
    return render_template(
        'doctor/patient_history.html',
        patient=patient,
        treatments=treatments
    )

@app.route('/patient/dashboard')
@login_required
def patient_dashboard():
    """
    Patient's dashboard showing upcoming appointments and treatment history.
    """
    if not isinstance(current_user, Patient):
        flash('Access denied. You are not a Patient.', 'danger')
        return redirect(url_for('home'))

    patient_id = current_user.patient_id
    current_datetime = datetime.utcnow()
    
    # 1. Fetch Upcoming Appointments (Booked, in the future)
    upcoming_appointments = Appointment.query.filter(
        Appointment.patient_id == patient_id,
        Appointment.status == 'Booked',
        Appointment.appointment_date >= current_datetime.date()
    ).order_by(Appointment.appointment_date.asc(), Appointment.appointment_time.asc()).all()
    
    # 2. Fetch Past/Completed Appointments (for History)
    # We join with Treatment to ensure we only show visits where notes were entered
    past_appointments = Appointment.query.filter(
        Appointment.patient_id == patient_id,
        Appointment.status == 'Completed'
    ).order_by(Appointment.appointment_date.desc()).all()

    # 3. Render Template
    departments = Department.query.all()
    active_doctors = Doctor.query.filter_by(is_active=True).all()
    return render_template(
        'patient/dashboard.html',
        upcoming_appointments=upcoming_appointments,
        past_appointments=past_appointments,
        departments=departments,
        active_doctors=active_doctors
        
    )


@app.route('/patient/appointments/cancel/<int:appointment_id>')
@login_required
def cancel_appointment(appointment_id):
    """Allows a patient to cancel an upcoming appointment."""
    if not isinstance(current_user, Patient):
        flash('Access denied.', 'danger')
        return redirect(url_for('home'))

    appointment = Appointment.query.get_or_404(appointment_id)
    
    # 1. Security check: Ensure the patient is only canceling their own appointment
    if appointment.patient_id != current_user.patient_id:
        flash('Unauthorized action.', 'danger')
        return redirect(url_for('patient_dashboard'))
    
    # 2. Status check: Only allow cancellation if status is 'Booked' and is in the future
    if appointment.status != 'Booked' or appointment.appointment_date < datetime.utcnow().date():
        flash('Appointment cannot be cancelled as it is already completed, cancelled, or passed.', 'danger')
        return redirect(url_for('patient_dashboard'))

    try:
        appointment.status = 'Cancelled'
        db.session.commit()
        flash('Appointment successfully cancelled.', 'warning')
    except Exception as e:
        db.session.rollback()
        print(f"Cancellation Error: {e}")
        flash('Failed to cancel appointment due to an internal error.', 'danger')

    return redirect(url_for('patient_dashboard'))

# ----------------- PATIENT: PROFILE MANAGEMENT ROUTES -----------------

@app.route('/patient/profile', methods=['GET', 'POST'])
@login_required
def patient_profile():
    """Allows patient to view and update their profile details."""
    if not isinstance(current_user, Patient): 
        flash('Access denied.', 'danger')
        return redirect(url_for('home'))

    patient = current_user # Get the patient object for updates

    if request.method == 'POST':
        full_name = request.form.get('full_name')
        contact_no = request.form.get('contact_no')
        gender = request.form.get('gender')
        dob_str = request.form.get('date_of_birth')
        address = request.form.get('address')
        new_password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')

        try:
            # 1. Update Core Fields
            patient.full_name = full_name
            patient.contact_no = contact_no
            patient.gender = gender
            patient.address = address
            
            # Convert DOB string to date object
            if dob_str:
                patient.date_of_birth = datetime.strptime(dob_str, '%Y-%m-%d').date()
            
            # 2. Handle Password Change
            if new_password:
                if len(new_password) < 8:
                    flash('New password must be at least 8 characters long.', 'danger')
                    return redirect(url_for('patient_profile'))
                if new_password != confirm_password:
                    flash('New password and confirmation do not match.', 'danger')
                    return redirect(url_for('patient_profile'))
                
                patient.password = generate_password_hash(new_password)
                flash('Password updated successfully.', 'info')

            # 3. Commit Changes
            db.session.commit()
            flash('Profile updated successfully!', 'success')

        except Exception as e:
            db.session.rollback()
            print(f"Profile Update Error: {e}")
            flash('Failed to update profile due to an internal error.', 'danger')
        
        return redirect(url_for('patient_profile'))

    # GET request: Render the form
    return render_template('patient/profile.html', current_user=patient)


# ============================================================
# 5. RUN THE APPLICATION
# ============================================================

if __name__ == '__main__':
    # 🌟 CRITICAL STEP: Initialize DB and Admin before running the server
    create_and_init_db(app) 
    
    # Use port 5001 to avoid the 'Address already in use' error
    app.run(debug=True, port=5005)