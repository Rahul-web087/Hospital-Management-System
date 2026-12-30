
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
from models.department import Department


department = Blueprint(
    "department",
    __name__,
    url_prefix="/departments"
)


# Admin access protection
def check_admin():
    if not current_user.is_admin:
        abort(403)


# List Departments
@department.route("/")
@login_required
def list_departments():

    check_admin()

    departments = Department.query.order_by(
        Department.name.asc()
    ).all()

    return render_template(
        "department/list.html",
        departments=departments
    )


# Add Department
@department.route("/add", methods=["GET", "POST"])
@login_required
def add_department():

    check_admin()

    if request.method == "POST":

        name = request.form.get("name", "").strip()
        description = request.form.get("description", "").strip()

        if not name:
            flash("Department name is required.", "danger")
            return redirect(url_for("department.add_department"))

        existing = Department.query.filter_by(name=name).first()

        if existing:
            flash("Department already exists.", "danger")
            return redirect(url_for("department.add_department"))

        new_department = Department(
            name=name,
            description=description
        )

        db.session.add(new_department)
        db.session.commit()

        flash("Department added successfully.", "success")

        return redirect(
            url_for("department.list_departments")
        )

    return render_template("department/add.html")


# Edit Department
@department.route("/edit/<int:id>", methods=["GET", "POST"])
@login_required
def edit_department(id):

    check_admin()

    department_data = Department.query.get_or_404(id)

    if request.method == "POST":

        name = request.form.get("name", "").strip()
        description = request.form.get("description", "").strip()

        if not name:
            flash("Department name is required.", "danger")
            return redirect(
                url_for("department.edit_department", id=id)
            )

        existing = Department.query.filter(
            Department.name == name,
            Department.id != id
        ).first()

        if existing:
            flash("Another department already uses this name.", "danger")
            return redirect(
                url_for("department.edit_department", id=id)
            )

        department_data.name = name
        department_data.description = description
        department_data.status = bool(request.form.get("status"))

        db.session.commit()

        flash("Department updated successfully.", "success")

        return redirect(
            url_for("department.list_departments")
        )

    return render_template(
        "department/edit.html",
        department=department_data
    )


# Delete Department - POST only
@department.route("/delete/<int:id>", methods=["POST"])
@login_required
def delete_department(id):

    check_admin()

    department_data = Department.query.get_or_404(id)

    try:
        db.session.delete(department_data)
        db.session.commit()

        flash("Department deleted successfully.", "success")

    except Exception:
        db.session.rollback()

        flash(
            "Unable to delete department. It may be linked to existing doctors.",
            "danger"
        )

    return redirect(
        url_for("department.list_departments")
    )
