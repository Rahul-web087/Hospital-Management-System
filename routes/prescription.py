
from datetime import datetime

from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    url_for,
    flash,
    abort
)

from flask_login import login_required, current_user

from extensions import db
from models.prescription import Prescription, PrescriptionMedicine
from models.appointment import Appointment
from models.patient import Patient
from models.doctor import Doctor


prescription = Blueprint(
    "prescription",
    __name__,
    url_prefix="/prescriptions"
)


# =====================================
# Access Helpers
# =====================================

def get_current_doctor():
    return Doctor.query.filter_by(
        user_id=current_user.id
    ).first_or_404()


def can_view_all():
    return current_user.has_role("admin", "receptionist")


def prescription_query():
    query = Prescription.query

    if current_user.is_admin or current_user.is_receptionist:
        return query

    if current_user.is_doctor:
        doctor = get_current_doctor()
        return query.filter(
            Prescription.doctor_id == doctor.id
        )

    abort(403)


def check_prescription_access(record):
    if current_user.is_admin or current_user.is_receptionist:
        return

    if current_user.is_doctor:
        doctor = get_current_doctor()

        if record.doctor_id == doctor.id:
            return

    abort(403)


def validate_appointment(appointment_id, patient_id, doctor_id):
    appointment = Appointment.query.filter_by(
        id=appointment_id,
        patient_id=patient_id,
        doctor_id=doctor_id
    ).first()

    if not appointment:
        abort(400, description="Invalid appointment, patient or doctor selection.")

    return appointment


def get_medicine_values():
    medicines = request.form.getlist("medicine_name[]")
    dosages = request.form.getlist("dosage[]")
    frequencies = request.form.getlist("frequency[]")
    durations = request.form.getlist("duration[]")
    instructions = request.form.getlist("instructions[]")

    result = []

    for i, name in enumerate(medicines):
        name = name.strip()

        if not name:
            continue

        result.append({
            "medicine_name": name,
            "dosage": dosages[i] if i < len(dosages) else "",
            "frequency": frequencies[i] if i < len(frequencies) else "",
            "duration": durations[i] if i < len(durations) else "",
            "instructions": instructions[i] if i < len(instructions) else ""
        })

    return result


# =====================================
# Prescription List
# =====================================

@prescription.route("/")
@login_required
def list_prescriptions():

    prescriptions = prescription_query().order_by(
        Prescription.id.desc()
    ).all()

    return render_template(
        "prescription/list.html",
        prescriptions=prescriptions
    )


# =====================================
# View Prescription
# =====================================

@prescription.route("/view/<int:id>")
@login_required
def view_prescription(id):

    data = Prescription.query.get_or_404(id)
    check_prescription_access(data)

    medicines = PrescriptionMedicine.query.filter_by(
        prescription_id=id
    ).all()

    return render_template(
        "prescription/view.html",
        prescription=data,
        medicines=medicines
    )


# =====================================
# Add Prescription
# =====================================

@prescription.route("/add", methods=["GET", "POST"])
@login_required
def add_prescription():

    if not (current_user.is_admin or current_user.is_doctor):
        abort(403)

    doctor_data = None

    if current_user.is_doctor:
        doctor_data = get_current_doctor()

        doctors = [doctor_data]

        appointments = Appointment.query.filter_by(
            doctor_id=doctor_data.id
        ).order_by(
            Appointment.appointment_date.desc()
        ).all()

        patient_ids = {
            appointment.patient_id for appointment in appointments
        }

        patients = Patient.query.filter(
            Patient.id.in_(patient_ids)
        ).all() if patient_ids else []

    else:
        doctors = Doctor.query.order_by(Doctor.id.desc()).all()

        appointments = Appointment.query.order_by(
            Appointment.appointment_date.desc()
        ).all()

        patients = Patient.query.order_by(Patient.id.desc()).all()

    if request.method == "POST":

        try:
            appointment_id = request.form.get("appointment_id", type=int)
            patient_id = request.form.get("patient_id", type=int)

            if current_user.is_doctor:
                doctor_id = doctor_data.id
            else:
                doctor_id = request.form.get("doctor_id", type=int)

            if not all([appointment_id, patient_id, doctor_id]):
                raise ValueError("Please select a valid appointment, patient and doctor.")

            validate_appointment(
                appointment_id,
                patient_id,
                doctor_id
            )

            diagnosis = request.form.get("diagnosis", "").strip()

            if not diagnosis:
                raise ValueError("Diagnosis is required.")

            follow_up = request.form.get("follow_up_date")

            follow_up_date = (
                datetime.strptime(follow_up, "%Y-%m-%d").date()
                if follow_up else None
            )

            last = Prescription.query.order_by(
                Prescription.id.desc()
            ).first()

            number = last.id + 1 if last else 1

            data = Prescription(
                prescription_no=f"PRE{number:05d}",
                appointment_id=appointment_id,
                patient_id=patient_id,
                doctor_id=doctor_id,
                diagnosis=diagnosis,
                symptoms=request.form.get("symptoms"),
                notes=request.form.get("notes"),
                follow_up_date=follow_up_date,
                status=request.form.get("status", "Active")
            )

            db.session.add(data)
            db.session.flush()

            for item in get_medicine_values():
                db.session.add(
                    PrescriptionMedicine(
                        prescription_id=data.id,
                        **item
                    )
                )

            db.session.commit()

            flash("Prescription created successfully.", "success")

            return redirect(url_for("prescription.list_prescriptions"))

        except ValueError as e:
            db.session.rollback()
            flash(str(e), "danger")

        except Exception:
            db.session.rollback()
            current_app.logger.exception("Prescription creation failed.")
            flash("Unable to create prescription. Please check the details.", "danger")

    return render_template(
        "prescription/add.html",
        appointments=appointments,
        patients=patients,
        doctors=doctors
    )


# =====================================
# Edit Prescription
# =====================================

@prescription.route("/edit/<int:id>", methods=["GET", "POST"])
@login_required
def edit_prescription(id):

    if not (current_user.is_admin or current_user.is_doctor):
        abort(403)

    data = Prescription.query.get_or_404(id)
    check_prescription_access(data)

    if current_user.is_doctor:
        doctor_data = get_current_doctor()
        doctors = [doctor_data]

        appointments = Appointment.query.filter_by(
            doctor_id=doctor_data.id
        ).order_by(
            Appointment.appointment_date.desc()
        ).all()

        patient_ids = {
            appointment.patient_id for appointment in appointments
        }

        patients = Patient.query.filter(
            Patient.id.in_(patient_ids)
        ).all() if patient_ids else []

    else:
        doctors = Doctor.query.order_by(Doctor.id.desc()).all()

        appointments = Appointment.query.order_by(
            Appointment.appointment_date.desc()
        ).all()

        patients = Patient.query.order_by(Patient.id.desc()).all()

    if request.method == "POST":

        try:
            appointment_id = request.form.get("appointment_id", type=int)
            patient_id = request.form.get("patient_id", type=int)

            doctor_id = (
                data.doctor_id
                if current_user.is_doctor
                else request.form.get("doctor_id", type=int)
            )

            if not all([appointment_id, patient_id, doctor_id]):
                raise ValueError("Please select a valid appointment, patient and doctor.")

            validate_appointment(
                appointment_id,
                patient_id,
                doctor_id
            )

            diagnosis = request.form.get("diagnosis", "").strip()

            if not diagnosis:
                raise ValueError("Diagnosis is required.")

            data.appointment_id = appointment_id
            data.patient_id = patient_id
            data.doctor_id = doctor_id
            data.diagnosis = diagnosis
            data.symptoms = request.form.get("symptoms")
            data.notes = request.form.get("notes")

            follow_up = request.form.get("follow_up_date")

            data.follow_up_date = (
                datetime.strptime(follow_up, "%Y-%m-%d").date()
                if follow_up else None
            )

            if current_user.is_admin:
                data.status = request.form.get("status", data.status)

            PrescriptionMedicine.query.filter_by(
                prescription_id=id
            ).delete()

            for item in get_medicine_values():
                db.session.add(
                    PrescriptionMedicine(
                        prescription_id=id,
                        **item
                    )
                )

            db.session.commit()

            flash("Prescription updated successfully.", "success")

            return redirect(url_for("prescription.list_prescriptions"))

        except ValueError as e:
            db.session.rollback()
            flash(str(e), "danger")

        except Exception:
            db.session.rollback()
            current_app.logger.exception("Prescription update failed.")
            flash("Unable to update prescription. Please check the details.", "danger")

    medicines = PrescriptionMedicine.query.filter_by(
        prescription_id=id
    ).all()

    return render_template(
        "prescription/edit.html",
        prescription=data,
        medicines=medicines,
        appointments=appointments,
        patients=patients,
        doctors=doctors
    )


# =====================================
# Delete Prescription - Admin Only
# =====================================

@prescription.route("/delete/<int:id>", methods=["POST"])
@login_required
def delete_prescription(id):

    if not current_user.is_admin:
        abort(403)

    data = Prescription.query.get_or_404(id)

    try:
        PrescriptionMedicine.query.filter_by(
            prescription_id=id
        ).delete()

        db.session.delete(data)
        db.session.commit()

        flash("Prescription deleted successfully.", "success")

    except Exception:
        db.session.rollback()
        current_app.logger.exception("Prescription deletion failed.")
        flash("Unable to delete prescription.", "danger")

    return redirect(url_for("prescription.list_prescriptions"))


# =====================================
# Change Prescription Status
# =====================================

@prescription.route("/status/<int:id>/<status>", methods=["POST"])
@login_required
def change_status(id, status):

    data = Prescription.query.get_or_404(id)
    check_prescription_access(data)

    if not (current_user.is_admin or current_user.is_doctor):
        abort(403)

    allowed = ["Active", "Completed", "Cancelled"]

    if status not in allowed:
        abort(400, description="Invalid prescription status.")

    data.status = status
    db.session.commit()

    flash("Prescription status updated successfully.", "success")

    return redirect(url_for("prescription.list_prescriptions"))


# =====================================
# Active Prescriptions
# =====================================

@prescription.route("/active")
@login_required
def active_prescriptions():

    prescriptions = prescription_query().filter_by(
        status="Active"
    ).order_by(
        Prescription.created_at.desc()
    ).all()

    return render_template(
        "prescription/list.html",
        prescriptions=prescriptions
    )


# =====================================
# Completed Prescriptions
# =====================================

@prescription.route("/completed")
@login_required
def completed_prescriptions():

    prescriptions = prescription_query().filter_by(
        status="Completed"
    ).order_by(
        Prescription.created_at.desc()
    ).all()

    return render_template(
        "prescription/list.html",
        prescriptions=prescriptions
    )


# =====================================
# Print Prescription
# =====================================

@prescription.route("/print/<int:id>")
@login_required
def print_prescription(id):

    data = Prescription.query.get_or_404(id)
    check_prescription_access(data)

    medicines = PrescriptionMedicine.query.filter_by(
        prescription_id=id
    ).all()

    return render_template(
        "prescription/print.html",
        prescription=data,
        medicines=medicines
    )
