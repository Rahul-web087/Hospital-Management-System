import os
import re
from datetime import datetime, date, time, timedelta
from uuid import uuid4
from flask import (
    Blueprint, render_template, request, redirect,
    url_for, flash, current_app
)
from flask_login import login_required, current_user
from werkzeug.utils import secure_filename

from extensions import db
from models.user import User
from models.patient import Patient
from models.doctor import Doctor
from models.appointment import Appointment


patient = Blueprint(
    "patient",
    __name__,
    url_prefix="/patients"
)


# =====================================
# Patient List
# =====================================

@patient.route("/")
@login_required
def list_patients():

    if not current_user.has_role(
        User.ROLE_ADMIN,
        User.ROLE_RECEPTIONIST
    ):
        flash("Access denied.", "danger")
        return redirect(url_for("auth.login"))

    patients = Patient.query.order_by(
        Patient.id.desc()
    ).all()

    return render_template(
        "patient/list.html",
        patients=patients
    )


# =====================================
# Patient Profile
# =====================================

@patient.route("/profile/<int:id>")
@login_required
def profile(id):

    if not current_user.has_role(
        User.ROLE_ADMIN,
        User.ROLE_RECEPTIONIST
    ):
        flash("Access denied.", "danger")
        return redirect(url_for("auth.login"))

    patient_data = Patient.query.get_or_404(id)

    return render_template(
        "patient/profile.html",
        patient=patient_data
    )


# =====================================
# Add Patient
# =====================================

@patient.route("/add", methods=["GET", "POST"])
@login_required
def add_patient():
    if not current_user.has_role(
            User.ROLE_ADMIN,
            User.ROLE_RECEPTIONIST
    ):
        flash("Access denied.", "danger")
        return redirect(url_for("auth.login"))

    if request.method == "POST":

        full_name = request.form.get("full_name")
        email = request.form.get("email")
        phone = request.form.get("phone")
        gender = request.form.get("gender")
        dob = request.form.get("date_of_birth")

        if dob:
            date_of_birth = datetime.strptime(
                dob,
                "%Y-%m-%d"
            ).date()
        else:
            date_of_birth = None
        address = request.form.get("address")

        blood_group = request.form.get("blood_group")
        emergency_contact = request.form.get("emergency_contact")
        emergency_phone = request.form.get("emergency_phone")
        medical_history = request.form.get("medical_history")
        allergies = request.form.get("allergies")
        insurance_provider = request.form.get("insurance_provider")
        insurance_number = request.form.get("insurance_number")

        status = request.form.get("status") == "1"

        if User.query.filter_by(email=email).first():

            flash(
                "Email already exists.",
                "danger"
            )

            return redirect(
                url_for("patient.add_patient")
            )

        photo = "default-patient.png"

        file = request.files.get("photo")

        if file and file.filename:

            filename = secure_filename(file.filename)

            extension = filename.rsplit(".", 1)[1].lower()

            filename = f"{uuid4().hex}.{extension}"

            upload_folder = os.path.join(
                current_app.root_path,
                "static",
                "uploads",
                "patients"
            )

            os.makedirs(
                upload_folder,
                exist_ok=True
            )

            file.save(
                os.path.join(
                    upload_folder,
                    filename
                )
            )

            photo = filename

        user = User(
            full_name=full_name,
            email=email,
            phone=phone,
            gender=gender,
            date_of_birth=date_of_birth,
            address=address,
            role="patient"
        )

        user.set_password("patient123")

        db.session.add(user)
        db.session.flush()

        patient_data = Patient(
            user_id=user.id,
            patient_code=f"PAT{user.id:05d}",
            blood_group=blood_group,
            emergency_contact=emergency_contact,
            emergency_phone=emergency_phone,
            medical_history=medical_history,
            allergies=allergies,
            insurance_provider=insurance_provider,
            insurance_number=insurance_number,
            photo=photo,
            status=status
        )

        db.session.add(patient_data)
        db.session.commit()

        flash(
            "Patient added successfully.",
            "success"
        )

        return redirect(
            url_for("patient.list_patients")
        )

    return render_template(
        "patient/add.html"
    )

# =====================================
# Edit Patient
# =====================================

@patient.route("/edit/<int:id>", methods=["GET", "POST"])
@login_required
def edit_patient(id):
    if not current_user.has_role(
            User.ROLE_ADMIN,
            User.ROLE_RECEPTIONIST
    ):
        flash("Access denied.", "danger")
        return redirect(url_for("auth.login"))

    patient_data = Patient.query.get_or_404(id)

    if request.method == "POST":

        email = request.form.get("email")

        existing_user = User.query.filter(
            User.email == email,
            User.id != patient_data.user.id
        ).first()

        if existing_user:

            flash(
                "Email already exists.",
                "danger"
            )

            return redirect(
                url_for(
                    "patient.edit_patient",
                    id=id
                )
            )


        # --------------------
        # Update User
        # --------------------

        patient_data.user.full_name = request.form.get(
            "full_name"
        )

        patient_data.user.email = email

        patient_data.user.phone = request.form.get(
            "phone"
        )

        patient_data.user.gender = request.form.get(
            "gender"
        )

        patient_data.user.address = request.form.get(
            "address"
        )

        # Convert string to Python date object
        dob = request.form.get("date_of_birth")

        if dob:
            patient_data.user.date_of_birth = datetime.strptime(
                dob,
                "%Y-%m-%d"
            ).date()
        else:
            patient_data.user.date_of_birth = None

        # --------------------
        # Update Patient
        # --------------------

        patient_data.blood_group = request.form.get(
            "blood_group"
        )

        patient_data.emergency_contact = request.form.get(
            "emergency_contact"
        )

        patient_data.emergency_phone = request.form.get(
            "emergency_phone"
        )

        patient_data.medical_history = request.form.get(
            "medical_history"
        )

        patient_data.allergies = request.form.get(
            "allergies"
        )

        patient_data.insurance_provider = request.form.get(
            "insurance_provider"
        )

        patient_data.insurance_number = request.form.get(
            "insurance_number"
        )

        patient_data.status = (
            request.form.get("status") == "1"
        )

        # --------------------
        # Upload New Photo
        # --------------------

        file = request.files.get("photo")

        if file and file.filename:

            filename = secure_filename(
                file.filename
            )

            extension = filename.rsplit(
                ".",
                1
            )[1].lower()

            filename = f"{uuid4().hex}.{extension}"

            upload_folder = os.path.join(
                current_app.root_path,
                "static",
                "uploads",
                "patients"
            )

            os.makedirs(
                upload_folder,
                exist_ok=True
            )

            if patient_data.photo != "default-patient.png":

                old_photo = os.path.join(
                    upload_folder,
                    patient_data.photo
                )

                if os.path.exists(old_photo):
                    os.remove(old_photo)

            file.save(
                os.path.join(
                    upload_folder,
                    filename
                )
            )

            patient_data.photo = filename

        db.session.commit()

        flash(
            "Patient updated successfully.",
            "success"
        )

        return redirect(
            url_for(
                "patient.list_patients"
            )
        )

    return render_template(
        "patient/edit.html",
        patient=patient_data
    )


# =====================================
# Delete Patient
# =====================================

@patient.route("/delete/<int:id>", methods=["POST"])
@login_required
def delete_patient(id):
    if not current_user.has_role(
            User.ROLE_ADMIN,
            User.ROLE_RECEPTIONIST
    ):
        flash("Access denied.", "danger")
        return redirect(url_for("auth.login"))

    patient_data = Patient.query.get_or_404(id)

    upload_folder = os.path.join(
        current_app.root_path,
        "static",
        "uploads",
        "patients"
    )

    # Delete patient photo
    if (
        patient_data.photo
        and patient_data.photo != "default-patient.png"
    ):

        photo_path = os.path.join(
            upload_folder,
            patient_data.photo
        )

        if os.path.exists(photo_path):
            os.remove(photo_path)

    # Delete linked user
    user = patient_data.user

    db.session.delete(patient_data)

    if user:
        db.session.delete(user)

    db.session.commit()

    flash(
        "Patient deleted successfully.",
        "success"
    )

    return redirect(
        url_for("patient.list_patients")
    )





# =====================================
# Patient Dashboard
# =====================================


@patient.route("/dashboard")
@login_required
def dashboard():

    # Check patient role
    if not current_user.is_patient:
        flash("Access denied.", "danger")
        return redirect(url_for("auth.login"))

    # Get logged-in patient's profile
    patient_data = Patient.query.filter_by(
        user_id=current_user.id
    ).first()

    if not patient_data:
        flash("Patient profile not found.", "warning")
        return redirect(url_for("auth.login"))

    today = datetime.today().date()

    # Total appointments
    total_appointments = Appointment.query.filter_by(
        patient_id=patient_data.id
    ).count()

    # Upcoming appointments
    upcoming_appointments = Appointment.query.filter(
        Appointment.patient_id == patient_data.id,
        Appointment.appointment_date >= today,
        Appointment.status.in_(["Pending", "Confirmed"])
    ).order_by(
        Appointment.appointment_date.asc(),
        Appointment.appointment_time.asc()
    ).all()

    return render_template(
        "patient/dashboard.html",
        patient=patient_data,
        appointments=upcoming_appointments,
        total_appointments=total_appointments,
        prescriptions=[],
        total_prescriptions=0,
        total_reports=0,
        total_bills=0
    )



# patient  appointment



@patient.route("/appointments")
@login_required
def appointments():

    if not current_user.is_patient:
        flash("Access denied.", "danger")
        return redirect(url_for("auth.login"))

    patient_data = Patient.query.filter_by(
        user_id=current_user.id
    ).first()

    if not patient_data:
        flash("Patient profile not found.", "warning")
        return redirect(url_for("auth.login"))

    appointments_list = Appointment.query.filter_by(
        patient_id=patient_data.id
    ).order_by(
        Appointment.appointment_date.desc(),
        Appointment.appointment_time.desc()
    ).all()

    return render_template(
        "patient/appointments.html",
        appointments=appointments_list
    )


# ==========================================
# APPOINTMENT BOOKING HELPERS
# ==========================================


def generate_doctor_slots(available_time, interval=15):
    """
    Generate appointment slots from doctor's available time.

    Supports:
    9:00 AM to 1:00 PM
    9:00 AM 1:00 PM
    9 AM - 1 PM
    09:00 AM - 01:00 PM
    """

    slots = []

    if not available_time:
        return slots

    time_pattern = (
        r"\d{1,2}(?::\d{1,2}|(?:\.\d{1,2}))?"
        r"\s*[ap]m"
    )

    ranges = re.split(r"[\n,;]+", available_time)

    def parse_clock(value):

        value = value.strip().lower().replace(".", ":")

        match = re.fullmatch(
            r"(\d{1,2})(?::(\d{1,2}))?\s*(am|pm)",
            value
        )

        if not match:
            raise ValueError("Invalid availability time")

        hour = int(match.group(1))
        minute = int(match.group(2) or 0)
        period = match.group(3).upper()

        if hour < 1 or hour > 12 or minute > 59:
            raise ValueError("Invalid time")

        normalized = f"{hour}:{minute:02d} {period}"

        return datetime.strptime(
            normalized,
            "%I:%M %p"
        ).time()

    range_pattern = (
        rf"^\s*({time_pattern})"
        rf"\s*(?:to|[-–—]|\s+)\s*"
        rf"({time_pattern})\s*$"
    )

    for time_range in ranges:

        match = re.fullmatch(
            range_pattern,
            time_range,
            re.IGNORECASE
        )

        if not match:
            continue

        try:

            start_time = parse_clock(match.group(1))
            end_time = parse_clock(match.group(2))

            start_minutes = (
                start_time.hour * 60 + start_time.minute
            )

            end_minutes = (
                end_time.hour * 60 + end_time.minute
            )

            if end_minutes <= start_minutes:
                continue

            current = start_minutes

            while current < end_minutes:

                slots.append(
                    time(
                        hour=current // 60,
                        minute=current % 60
                    )
                )

                current += interval

        except ValueError:
            continue

    return sorted(set(slots))




def get_doctor_available_days(available_days):
    """
    Convert doctor availability into weekday numbers.

    Supports:
    Monday  Saturday
    Monday-Saturday
    Monday to Saturday
    Monday, Wednesday, Friday
    Mon, Wed, Fri
    """

    if not available_days:
        return set()

    day_numbers = {
        "monday": 0,
        "tuesday": 1,
        "wednesday": 2,
        "thursday": 3,
        "friday": 4,
        "saturday": 5,
        "sunday": 6
    }

    pattern = (
        r"\b(monday|tuesday|wednesday|thursday|"
        r"friday|saturday|sunday|mon|tue|wed|"
        r"thu|fri|sat|sun)\b"
    )

    matches = list(re.finditer(
        pattern,
        available_days.lower()
    ))

    if not matches:
        return set()

    available = set()

    for index, match in enumerate(matches):

        day_name = match.group(1)

        full_name = next(
            (
                name for name in day_numbers
                if name == day_name
                or name.startswith(day_name)
            ),
            None
        )

        if not full_name:
            continue

        start_day = day_numbers[full_name]

        if index + 1 < len(matches):

            next_match = matches[index + 1]
            separator = available_days.lower()[
                match.end():next_match.start()
            ]

            next_name = next_match.group(1)

            next_full_name = next(
                (
                    name for name in day_numbers
                    if name == next_name
                    or name.startswith(next_name)
                ),
                None
            )

            # Treat Monday  Saturday, Monday-Saturday
            # and Monday to Saturday as a day range.
            is_range = (
                next_full_name is not None
                and (
                    re.fullmatch(
                        r"\s*(?:to|-|–|—)\s*",
                        separator
                    )
                    or re.fullmatch(r"\s{2,}", separator)
                )
            )

            if is_range:

                end_day = day_numbers[next_full_name]

                current_day = start_day

                while True:
                    available.add(current_day)

                    if current_day == end_day:
                        break

                    current_day = (current_day + 1) % 7

                continue

        available.add(start_day)

    return available



def generate_doctor_dates(
    available_days,
    start_date=None,
    days_ahead=60
):
    """
    Generate available appointment dates for the next 60 days.
    """

    allowed_days = get_doctor_available_days(
        available_days
    )

    if not allowed_days:
        return []

    if start_date is None:
        start_date = date.today()

    available_dates = []

    for offset in range(days_ahead + 1):

        selected_date = start_date + timedelta(days=offset)

        if selected_date.weekday() in allowed_days:

            available_dates.append(
                selected_date.isoformat()
            )

    return available_dates


# ==========================================
# BOOK APPOINTMENT
# ==========================================

@patient.route("/book-appointment", methods=["GET", "POST"])
@login_required
def book_appointment():

    # Patient access only
    if not current_user.is_patient:
        flash("Access denied.", "danger")
        return redirect(url_for("auth.login"))

    patient_data = Patient.query.filter_by(
        user_id=current_user.id
    ).first()

    if not patient_data:
        flash("Patient profile not found.", "warning")
        return redirect(url_for("auth.login"))

    # Get active doctors
    doctors = Doctor.query.join(
        User,
        Doctor.user_id == User.id
    ).filter(
        Doctor.status.is_(True),
        User.is_active.is_(True)
    ).order_by(
        User.full_name
    ).all()

    # Prepare availability data
    doctor_dates = {}
    doctor_slots = {}
    doctor_booked_slots = {}

    today = date.today()
    last_date = today + timedelta(days=60)

    for doctor in doctors:

        doctor_id = str(doctor.id)

        # Generate available weekdays
        doctor_dates[doctor_id] = generate_doctor_dates(
            doctor.available_days,
            start_date=today,
            days_ahead=60
        )

        # Generate time slots
        doctor_slots[doctor_id] = [
            slot.strftime("%H:%M")
            for slot in generate_doctor_slots(
                doctor.available_time
            )
        ]

        # Find already booked appointments
        booked_appointments = Appointment.query.filter(
            Appointment.doctor_id == doctor.id,
            Appointment.appointment_date >= today,
            Appointment.appointment_date <= last_date,
            Appointment.status.in_(
                ["Pending", "Confirmed"]
            )
        ).all()

        doctor_booked_slots[doctor_id] = {}

        for appointment in booked_appointments:

            booked_date = appointment.appointment_date.isoformat()

            doctor_booked_slots[doctor_id].setdefault(
                booked_date,
                []
            ).append(
                appointment.appointment_time.strftime("%H:%M")
            )

    # ======================================
    # POST: SAVE APPOINTMENT
    # ======================================

    if request.method == "POST":

        doctor_id = request.form.get(
            "doctor_id",
            type=int
        )

        appointment_date = request.form.get(
            "appointment_date",
            ""
        ).strip()

        appointment_time = request.form.get(
            "appointment_time",
            ""
        ).strip()

        visit_type = request.form.get(
            "visit_type",
            "OPD"
        )

        reason = request.form.get(
            "reason",
            ""
        ).strip()

        # Validate doctor
        doctor = Doctor.query.filter_by(
            id=doctor_id,
            status=True
        ).first()

        if not doctor or not doctor.user.is_active:

            flash(
                "Please select a valid active doctor.",
                "danger"
            )

            return redirect(
                url_for("patient.book_appointment")
            )

        # Validate date and time format
        try:

            selected_date = datetime.strptime(
                appointment_date,
                "%Y-%m-%d"
            ).date()

            selected_time = datetime.strptime(
                appointment_time,
                "%H:%M"
            ).time()

        except (ValueError, TypeError):

            flash(
                "Please select a valid appointment date and time.",
                "danger"
            )

            return redirect(
                url_for("patient.book_appointment")
            )

        # Do not allow past dates
        if selected_date < today:

            flash(
                "You cannot book an appointment in the past.",
                "danger"
            )

            return redirect(
                url_for("patient.book_appointment")
            )

        # Limit bookings to the next 60 days
        if selected_date > last_date:

            flash(
                "Please select a date within the next 60 days.",
                "danger"
            )

            return redirect(
                url_for("patient.book_appointment")
            )

        # Validate doctor's available weekday
        allowed_days = get_doctor_available_days(
            doctor.available_days
        )

        if selected_date.weekday() not in allowed_days:

            flash(
                "This doctor is not available on the selected day.",
                "danger"
            )

            return redirect(
                url_for("patient.book_appointment")
            )

        # Validate doctor's available time
        allowed_slots = generate_doctor_slots(
            doctor.available_time
        )

        if selected_time not in allowed_slots:

            flash(
                "This time is outside the doctor's availability.",
                "danger"
            )

            return redirect(
                url_for("patient.book_appointment")
            )

        # Do not allow past times today
        current_time = datetime.now().time().replace(
            second=0,
            microsecond=0
        )

        if (
            selected_date == today
            and selected_time <= current_time
        ):

            flash(
                "Please select a future appointment time.",
                "danger"
            )

            return redirect(
                url_for("patient.book_appointment")
            )

        # Validate visit type
        if visit_type not in ["OPD", "Follow-up"]:

            flash(
                "Invalid visit type.",
                "danger"
            )

            return redirect(
                url_for("patient.book_appointment")
            )

        # Validate reason
        if not reason:

            flash(
                "Please enter the reason for your appointment.",
                "danger"
            )

            return redirect(
                url_for("patient.book_appointment")
            )

        # Check whether slot is already booked
        existing_booking = Appointment.query.filter_by(
            doctor_id=doctor.id,
            appointment_date=selected_date,
            appointment_time=selected_time
        ).filter(
            Appointment.status.in_(
                ["Pending", "Confirmed"]
            )
        ).first()

        if existing_booking:

            flash(
                "This appointment slot is already booked. Please choose another time.",
                "warning"
            )

            return redirect(
                url_for("patient.book_appointment")
            )

        # Generate token number
        token_number = Appointment.query.filter_by(
            doctor_id=doctor.id,
            appointment_date=selected_date
        ).count() + 1

        # Create appointment
        new_appointment = Appointment(
            appointment_no=f"APT-{uuid4().hex[:12].upper()}",
            patient_id=patient_data.id,
            doctor_id=doctor.id,
            appointment_date=selected_date,
            appointment_time=selected_time,
            visit_type=visit_type,
            token_number=token_number,
            fee=doctor.consultation_fee,
            reason=reason,
            status="Pending"
        )

        db.session.add(new_appointment)

        try:

            db.session.commit()

        except Exception:

            db.session.rollback()

            current_app.logger.exception(
                "Appointment booking failed"
            )

            flash(
                "Unable to book the appointment. Please try again.",
                "danger"
            )

            return redirect(
                url_for("patient.book_appointment")
            )

        flash(
            "Appointment booked successfully. Awaiting confirmation.",
            "success"
        )

        return redirect(
            url_for("patient.appointments")
        )

    # ======================================
    # GET: DISPLAY BOOKING PAGE
    # ======================================

    return render_template(
        "patient/book_appointment.html",
        doctors=doctors,
        doctor_dates=doctor_dates,
        doctor_slots=doctor_slots,
        doctor_booked_slots=doctor_booked_slots,
        now_date=today.isoformat()
    )


# =====================================
# Toggle Patient Status
# =====================================

@patient.route("/status/<int:id>", methods=["POST"])
@login_required
def toggle_status(id):
    if not current_user.has_role(
            User.ROLE_ADMIN,
            User.ROLE_RECEPTIONIST
    ):
        flash("Access denied.", "danger")
        return redirect(url_for("auth.login"))

    patient_data = Patient.query.get_or_404(id)

    patient_data.status = not patient_data.status

    db.session.commit()

    flash(
        "Patient status updated successfully.",
        "success"
    )

    return redirect(
        url_for("patient.list_patients")
    )


# dumy route








@patient.route("/prescriptions")
def prescriptions():
    return "<h2>Prescriptions - Coming Soon</h2>"


@patient.route("/reports")
def reports():
    return "<h2>Reports - Coming Soon</h2>"


@patient.route("/bills")
def bills():
    return "<h2>Bills - Coming Soon</h2>"


@patient.route("/chatbot")
def chatbot():
    return "<h2>AI Chatbot - Coming Soon</h2>"
