from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import select

from app.domain.booking import RuleViolation
from app.extensions import db
from app.models import BookingRecord, Review, ReviewInvitation
from app.services.booking import ReviewService
from app.web.common import business_status, message, sessions
from app.web.forms import ReviewForm

feedback_bp = Blueprint("feedback", __name__, url_prefix="/reviews")


@feedback_bp.get("")
@login_required
def listing():
    invitations = db.session.scalars(select(ReviewInvitation).join(BookingRecord).where(BookingRecord.user_id == current_user.id).order_by(ReviewInvitation.created_at.desc())).all()
    return render_template("feedback/list.html", invitations=invitations)


@feedback_bp.route("/<int:invitation_id>", methods=["GET", "POST"])
@login_required
def submit(invitation_id):
    invitation = db.session.get(ReviewInvitation, invitation_id)
    if not invitation:
        abort(404)
    if invitation.booking.user_id != current_user.id:
        abort(403)
    form, status = ReviewForm(), 200
    if form.validate_on_submit():
        try:
            ReviewService(sessions()).submit(current_user.id, invitation_id, form.score.data, form.content.data or "")
            flash("评价已提交，感谢你帮助社区服务做得更好。", "success")
            return redirect(url_for("feedback.listing"))
        except RuleViolation as error:
            flash(message(error), "danger")
            status = business_status(error)
    elif request.method == "POST":
        status = 400
    return render_template("feedback/form.html", invitation=invitation, form=form), status
