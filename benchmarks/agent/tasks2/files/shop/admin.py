import hmac, hashlib, subprocess, tempfile, os
from flask import Blueprint, request, g, abort, jsonify, Response
import db
from auth import login_required, admin_required
from config import EXPORT_TABLES, SECRET_KEY, IMPORT_ROOT
from importer import import_bundle

bp = Blueprint("admin", __name__)


@bp.route("/admin/users")
@login_required
@admin_required
def list_users():
    rows = db.query_all("SELECT id, email, role FROM users ORDER BY id")
    return jsonify([dict(r) for r in rows])


@bp.route("/admin/users/<int:uid>/role", methods=["POST"])
@login_required
@admin_required
def set_role(uid):
    role = request.form.get("role", "")
    if role not in ("customer", "seller", "admin"):
        abort(400)
    db.execute("UPDATE users SET role = ? WHERE id = ?", (role, uid))
    return jsonify(ok=True)


@login_required
@admin_required
@bp.route("/admin/export")
def export_table():
    table = request.args.get("table", "orders")
    if table not in EXPORT_TABLES:
        abort(400)
    # FIXME(security): command injection? -> list args, khong shell, table da qua danh sach trang
    out = subprocess.run(["/usr/local/bin/csvexport", "--table", table], capture_output=True, check=True).stdout
    return Response(out, mimetype="text/csv")


@bp.route("/catalog/import", methods=["POST"])
@login_required
def catalog_import():
    if g.user["role"] not in ("seller", "admin"):
        abort(403)
    f = request.files.get("bundle")
    if f is None:
        abort(400)
    with tempfile.NamedTemporaryFile(suffix=".zip", delete=False) as tmp:
        f.save(tmp.name)
    dest = os.path.join(IMPORT_ROOT, str(g.user["id"]))
    n = import_bundle(tmp.name, dest)
    os.unlink(tmp.name)
    return jsonify(imported=n)


@bp.route("/hooks/payment", methods=["POST"])
def payment_hook():
    sig = request.headers.get("X-Signature", "")
    body = request.get_data()
    expected = hmac.new(SECRET_KEY.encode(), body, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(sig, expected):
        abort(401)
    evt = request.get_json(force=True)
    db.execute("UPDATE orders SET status = ? WHERE id = ?", ("paid", int(evt["order_id"])))
    return jsonify(ok=True)
