import os
import sqlite3
from flask import Flask, request, render_template, redirect, url_for, session, send_file, flash
import qrcode
import io
from itsdangerous import URLSafeSerializer
from datetime import datetime
from flask import Response

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "clave_super_secreta")

ADMIN_USER = "lapaach"
ADMIN_PASS = "Marketingpaach2025"

serializer = URLSafeSerializer(app.secret_key)

def init_db():
    conn = sqlite3.connect("tickets.db")
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS codes
                 (id INTEGER PRIMARY KEY AUTOINCREMENT, code TEXT UNIQUE, used INTEGER DEFAULT 0)''')
    c.execute('''CREATE TABLE IF NOT EXISTS guests
                 (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, dni TEXT, birthdate TEXT, phone TEXT, email TEXT, code TEXT, qr_token TEXT, redeemed INTEGER DEFAULT 0)''')
    conn.commit()
    conn.close()

@app.route("/")
def home():
    return "Bienvenido a La Paach QR Platform"

@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if request.method == "POST":
        user = request.form.get("username")
        password = request.form.get("password")
        if user == ADMIN_USER and password == ADMIN_PASS:
            session["admin"] = True
            return redirect(url_for("admin_panel"))
        else:
            flash("Credenciales incorrectas", "danger")
    return render_template("login.html")

@app.route("/admin/logout")
def admin_logout():
    session.pop("admin", None)
    return redirect(url_for("admin_login"))

@app.route("/admin")
def admin_panel():
    if not session.get("admin"):
        return redirect(url_for("admin_login"))
    return render_template("admin.html")

@app.route("/admin/generate_code", methods=["POST"])
def generate_code():
    if not session.get("admin"):
        return redirect(url_for("admin_login"))
    code = request.form.get("code")
    conn = sqlite3.connect("tickets.db")
    c = conn.cursor()
    try:
        c.execute("INSERT INTO codes (code) VALUES (?)", (code,))
        conn.commit()
        flash("Código generado correctamente", "success")
    except:
        flash("El código ya existe", "danger")
    conn.close()
    return redirect(url_for("admin_panel"))

@app.route("/redeem", methods=["GET", "POST"])
def redeem():
    if request.method == "POST":
        code = request.form.get("code")
        name = request.form.get("name")
        dni = request.form.get("dni")
        birthdate = request.form.get("birthdate")
        phone = request.form.get("phone")
        email = request.form.get("email")

        # validar mayor de edad
        try:
            birth = datetime.strptime(birthdate, "%Y-%m-%d")
            age = (datetime.now() - birth).days // 365
            if age < 18:
                return "Solo mayores de edad pueden canjear.", 403
        except:
            return "Fecha de nacimiento inválida", 400

        today = datetime.today().strftime("%A")
        if today not in ["Friday", "Saturday"]:
            return "Los QR solo se generan viernes y sábado.", 403

        conn = sqlite3.connect("tickets.db")
        c = conn.cursor()
        c.execute("SELECT * FROM codes WHERE code=? AND used=0", (code,))
        row = c.fetchone()
        if not row:
            return "Código inválido o ya usado.", 400

        token = serializer.dumps({"name": name, "dni": dni, "date": str(datetime.now().date())})

        c.execute("INSERT INTO guests (name,dni,birthdate,phone,email,code,qr_token,redeemed) VALUES (?,?,?,?,?,?,?,1)",
                  (name, dni, birthdate, phone, email, code, token))
        c.execute("UPDATE codes SET used=1 WHERE code=?", (code,))
        conn.commit()
        conn.close()

        # Generar QR
        qr_url = url_for("verify", token=token, _external=True)
        img = qrcode.make(qr_url)
        buf = io.BytesIO()
        img.save(buf, "PNG")
        buf.seek(0)
        return send_file(buf, mimetype="image/png", as_attachment=True, download_name="la_paach_qr.png")

    return render_template("redeem.html")

@app.route("/verify")
def verify():
    token = request.args.get("token")
    try:
        data = serializer.loads(token)
        return f"✅ QR válido para {data['name']} - DNI {data['dni']} - Fecha {data['date']}"
    except:
        return "❌ QR inválido o manipulado.", 400

if __name__ == "__main__":
    init_db()
    app.run(host="0.0.0.0", port=5000)
