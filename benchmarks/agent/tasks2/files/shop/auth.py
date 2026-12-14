import functools
from flask import Blueprint, request, session, g, abort, redirect, jsonify
from werkzeug.security import check_password_hash
import db

bp = Blueprint("auth", __name__)
ALLOWED_NEXT = {"/", "/account", "/orders", "/admin/users"}


def login_required(view):
    @functools.wraps(view)
    def wrapped(*args, **kwargs):
        uid = session.get("uid")
        if uid is None:
            abort(401)
        g.user = db.query_one("SELECT id, email, name, role FROM users WHERE id = ?", (uid,))
        if g.user is None:
            session.clear()
            abort(401)
        return view(*args, **kwargs)
    return wrapped


def admin_required(view):
    @functools.wraps(view)
    def wrapped(*args, **kwargs):
        if g.get("user") is None or g.user["role"] != "admin":
            abort(403)
        return view(*args, **kwargs)
    return wrapped


@bp.route("/login", methods=["POST"])
def login():
    email = request.form.get("email", "")
    pw = request.form.get("password", "")
    user = db.query_one("SELECT id, pw_hash FROM users WHERE email = ?", (email,))
    if user is None or not check_password_hash(user["pw_hash"], pw):
        abort(401)
    session.clear()
    session["uid"] = user["id"]
    nxt = request.args.get("next", "/")
    if nxt not in ALLOWED_NEXT:
        nxt = "/"
    return redirect(nxt)


@bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return jsonify(ok=True)
