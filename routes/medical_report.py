
import cloudinary.uploader
from datetime import datetime

from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    url_for,
    flash,
    abort,
    current_app
)

from flask_login import login_required, current_user

from extensions import db
from models.medical_report import MedicalReport
from models.patient import Patient
from models.doctor import Doctor
from models.appointment import Appointment


medical_report = Blueprint(
    "medical_report",
    __name__,
    url_prefix="/medical-reports"
)


# =====================================
# Access Helpers
# =====================================

def get_current_doctor():
    return Doctor.query.filter_by(
        user_id=current_user.id
    ).first_or_404()


def report_query():
    query = MedicalReport.query

    if current_user.is_admin or current_user.is_receptionist:
        return query

    if current_user.is_doctor:
        doctor = get_current_doctor()

        return query.filter(
            MedicalReport.doctor_id == doctor.id
        )

    abort(403)


def check_report_access(report):
    if current_user.is_admin or current_user.is_receptionist:
        return

    if current_user.is_doctor:
        doctor = get_current_doctor()

        if report.doctor_id == doctor.id:
            return

    abort(403)


def validate_appointment(appointment_id, patient_id, doctor_id):

    appointment = Appointment.query.filter_by(
        id=appointment_id,
        patient_id=patient_id,
        doctor_id=doctor_id
    ).first()

    if not appointment:
        abort(
            400,
            description="Invalid appointment, patient or doctor selection."
        )

    return appointment


# =====================================
# Medical Report List
# =====================================

@medical_report.route("/")
@login_required
def list_reports():

    reports = report_query().order_by(
        MedicalReport.created_at.desc()
    ).all()

    return render_template(
        "medical_report/list.html",
        reports=reports
    )


# =====================================
# View Medical Report
# =====================================

@medical_report.route("/view/<int:id>")
@login_required
def view_report(id):

    report = MedicalReport.query.get_or_404(id)
    check_report_access(report)

    return render_template(
        "medical_report/view.html",
        report=report
    )


# =====================================
# Add Medical Report
# =====================================

@medical_report.route("/add", methods=["GET", "POST"])
@login_required
def add_report():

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
            appointment.patient_id
            for appointment in appointments
        }

        patients = Patient.query.filter(
            Patient.id.in_(patient_ids)
        ).all() if patient_ids else []

    else:

        doctors = Doctor.query.order_by(
            Doctor.user_id
        ).all()

        appointments = Appointment.query.order_by(
            Appointment.appointment_date.desc()
        ).all()

        patients = Patient.query.order_by(
            Patient.user_id
        ).all()

    if request.method == "POST":

        try:

            patient_id = request.form.get(
                "patient_id",
                type=int
            )

            appointment_id = request.form.get(
                "appointment_id",
                type=int
            )

            if current_user.is_doctor:
                doctor_id = doctor_data.id
            else:
                doctor_id = request.form.get(
                    "doctor_id",
                    type=int
                )

            if not all([patient_id, appointment_id, doctor_id]):
                raise ValueError(
                    "Please select a valid patient, appointment and doctor."
                )

            validate_appointment(
                appointment_id,
                patient_id,
                doctor_id
            )

            report_type = request.form.get(
                "report_type",
                ""
            ).strip()

            report_date_value = request.form.get(
                "report_date"
            )

            if not report_type or not report_date_value:
                raise ValueError(
                    "Report type and report date are required."
                )

            report_date = datetime.strptime(
                report_date_value,
                "%Y-%m-%d"
            ).date()

            last = MedicalReport.query.order_by(
                MedicalReport.id.desc()
            ).first()

            number = last.id + 1 if last else 1

            report_file = None

            file = request.files.get("report_file")

            if file and file.filename:

                result = cloudinary.uploader.upload(
                    file,
                    folder="hospital-management/reports",
                    resource_type="auto"
                )

                report_file = result["secure_url"]

            report = MedicalReport(
                report_no=f"REP{number:05d}",
                patient_id=patient_id,
                doctor_id=doctor_id,
                appointment_id=appointment_id,
                report_type=report_type,
                report_date=report_date,
                report_file=report_file,
                findings=request.form.get("findings"),
                diagnosis=request.form.get("diagnosis"),
                remarks=request.form.get("remarks"),
                status=request.form.get("status", "Pending")
            )

            db.session.add(report)
            db.session.commit()

            flash(
                "Medical Report created successfully.",
                "success"
            )

            return redirect(
                url_for("medical_report.list_reports")
            )

        except ValueError as e:

            db.session.rollback()
            flash(str(e), "danger")

        except Exception:

            db.session.rollback()

            current_app.logger.exception(
                "Medical report creation failed."
            )

            flash(
                "Unable to create medical report. Please check the details.",
                "danger"
            )

    return render_template(
        "medical_report/add.html",
        patients=patients,
        doctors=doctors,
        appointments=appointments
    )


# =====================================
# Edit Medical Report
# =====================================

@medical_report.route(
    "/edit/<int:id>",
    methods=["GET", "POST"]
)
@login_required
def edit_report(id):

    if not (current_user.is_admin or current_user.is_doctor):
        abort(403)

    report = MedicalReport.query.get_or_404(id)
    check_report_access(report)

    if current_user.is_doctor:

        doctor_data = get_current_doctor()

        doctors = [doctor_data]

        appointments = Appointment.query.filter_by(
            doctor_id=doctor_data.id
        ).order_by(
            Appointment.appointment_date.desc()
        ).all()

        patient_ids = {
            appointment.patient_id
            for appointment in appointments
        }

        patients = Patient.query.filter(
            Patient.id.in_(patient_ids)
        ).all() if patient_ids else []

    else:

        doctors = Doctor.query.order_by(
            Doctor.user_id
        ).all()

        appointments = Appointment.query.order_by(
            Appointment.appointment_date.desc()
        ).all()

        patients = Patient.query.order_by(
            Patient.user_id
        ).all()

    if request.method == "POST":

        try:

            patient_id = request.form.get(
                "patient_id",
                type=int
            )

            appointment_id = request.form.get(
                "appointment_id",
                type=int
            )

            if current_user.is_doctor:
                doctor_id = report.doctor_id
            else:
                doctor_id = request.form.get(
                    "doctor_id",
                    type=int
                )

            if not all([patient_id, appointment_id, doctor_id]):
                raise ValueError(
                    "Please select a valid patient, appointment and doctor."
                )

            validate_appointment(
                appointment_id,
                patient_id,
                doctor_id
            )

            report_type = request.form.get(
                "report_type",
                ""
            ).strip()

            report_date_value = request.form.get(
                "report_date"
            )

            if not report_type or not report_date_value:
                raise ValueError(
                    "Report type and report date are required."
                )

            report.patient_id = patient_id
            report.doctor_id = doctor_id
            report.appointment_id = appointment_id
            report.report_type = report_type

            report.report_date = datetime.strptime(
                report_date_value,
                "%Y-%m-%d"
            ).date()

            report.findings = request.form.get("findings")
            report.diagnosis = request.form.get("diagnosis")
            report.remarks = request.form.get("remarks")

            # Only admin can change report status from edit form.
            if current_user.is_admin:
                report.status = request.form.get(
                    "status",
                    report.status
                )

            # Upload new report file if provided.
            file = request.files.get("report_file")

            if file and file.filename:

                result = cloudinary.uploader.upload(
                    file,
                    folder="hospital-management/reports",
                    resource_type="auto"
                )

                report.report_file = result["secure_url"]

            db.session.commit()

            flash(
                "Medical Report updated successfully.",
                "success"
            )

            return redirect(
                url_for("medical_report.list_reports")
            )

        except ValueError as e:

            db.session.rollback()
            flash(str(e), "danger")

        except Exception:

            db.session.rollback()

            current_app.logger.exception(
                "Medical report update failed."
            )

            flash(
                "Unable to update medical report. Please check the details.",
                "danger"
            )

    return render_template(
        "medical_report/edit.html",
        report=report,
        patients=patients,
        doctors=doctors,
        appointments=appointments
    )


# =====================================
# Delete Medical Report - Admin Only
# =====================================

@medical_report.route(
    "/delete/<int:id>",
    methods=["POST"]
)
@login_required
def delete_report(id):

    if not current_user.is_admin:
        abort(403)

    report = MedicalReport.query.get_or_404(id)

    try:

        db.session.delete(report)
        db.session.commit()

        flash(
            "Medical Report deleted successfully.",
            "success"
        )

    except Exception:

        db.session.rollback()

        current_app.logger.exception(
            "Medical report deletion failed."
        )

        flash(
            "Unable to delete medical report.",
            "danger"
        )

    return redirect(
        url_for("medical_report.list_reports")
    )


# =====================================
# Change Report Status
# =====================================

@medical_report.route(
    "/status/<int:id>/<status>",
    methods=["POST"]
)
@login_required
def change_status(id, status):

    report = MedicalReport.query.get_or_404(id)
    check_report_access(report)

    if not (current_user.is_admin or current_user.is_doctor):
        abort(403)

    allowed_status = [
        "Pending",
        "Completed"
    ]

    if status not in allowed_status:
        abort(400, description="Invalid report status.")

    report.status = status
    db.session.commit()

    flash(
        "Report status updated successfully.",
        "success"
    )

    return redirect(
        url_for("medical_report.list_reports")
    )


# =====================================
# Pending Reports
# =====================================

@medical_report.route("/pending")
@login_required
def pending_reports():

    reports = report_query().filter_by(
        status="Pending"
    ).order_by(
        MedicalReport.created_at.desc()
    ).all()

    return render_template(
        "medical_report/list.html",
        reports=reports
    )


# =====================================
# Completed Reports
# =====================================

@medical_report.route("/completed")
@login_required
def completed_reports():

    reports = report_query().filter_by(
        status="Completed"
    ).order_by(
        MedicalReport.created_at.desc()
    ).all()

    return render_template(
        "medical_report/list.html",
        reports=reports
    )


# =====================================
# Print Medical Report
# =====================================

@medical_report.route("/print/<int:id>")
@login_required
def print_report(id):

    report = MedicalReport.query.get_or_404(id)
    check_report_access(report)

    return render_template(
        "medical_report/print.html",
        report=report
    )
