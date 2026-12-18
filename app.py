"""StockScan IA (MVP). Flask + SQLite. Se ejecuta con: python app.py y se abre http://127.0.0.1:5000"""
import json
import os
import sqlite3
import uuid
from datetime import datetime
from functools import wraps
from pathlib import Path

from flask import Flask, flash, g, redirect, render_template, request, send_from_directory, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

import ia

BASE = Path(__file__).parent
UPLOADS = BASE / "uploads"
UPLOADS.mkdir(exist_ok=True)
MINUTOS_MANUAL = 5  # línea base del preinforme (Ev. Sumativa 3)
META_MINUTOS = 1

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "dev-solo-local-cambiar")
app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024

SCHEMA = """
CREATE TABLE IF NOT EXISTS usuarios (id INTEGER PRIMARY KEY, email TEXT UNIQUE NOT NULL, hash TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS documentos (
  id INTEGER PRIMARY KEY, usuario_id INTEGER, imagen TEXT, motor TEXT, ia_json TEXT,
  proveedor TEXT, numero TEXT, fecha TEXT, estado TEXT DEFAULT 'pendiente',
  creado TEXT, validado TEXT, segundos REAL, campos INTEGER, corregidos INTEGER, latencia REAL);
CREATE TABLE IF NOT EXISTS lineas (id INTEGER PRIMARY KEY, documento_id INTEGER, producto TEXT, cantidad INTEGER, precio INTEGER, confianza REAL);
CREATE TABLE IF NOT EXISTS inventario (producto TEXT PRIMARY KEY, stock INTEGER, ultimo_precio INTEGER, actualizado TEXT);
"""


def db():
    if "db" not in g:
        g.db = sqlite3.connect(BASE / "stockscan.db")
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def cerrar(_):
    if (c := g.pop("db", None)):
        c.close()


def init_db():
    with app.app_context():
        db().executescript(SCHEMA)
        if not db().execute("SELECT 1 FROM usuarios").fetchone():  # usuario de demostración
            db().execute("INSERT INTO usuarios (email, hash) VALUES (?, ?)", ("demo@stockscan.cl", generate_password_hash("demo1234")))
        db().commit()


def login_requerido(f):
    @wraps(f)
    def w(*a, **k):
        return f(*a, **k) if session.get("uid") else redirect(url_for("login"))
    return w


ahora = lambda: datetime.now().isoformat(timespec="seconds")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        u = db().execute("SELECT * FROM usuarios WHERE email = ?", (request.form["email"].strip().lower(),)).fetchone()
        if u and check_password_hash(u["hash"], request.form["password"]):
            session["uid"], session["email"] = u["id"], u["email"]
            return redirect(url_for("escanear"))
        flash("Correo o contraseña incorrectos")
    return render_template("login.html")


@app.route("/registro", methods=["POST"])
def registro():
    email, pw = request.form["email"].strip().lower(), request.form["password"]
    if len(pw) < 8:
        flash("La contraseña debe tener al menos 8 caracteres")
    else:
        try:
            db().execute("INSERT INTO usuarios (email, hash) VALUES (?, ?)", (email, generate_password_hash(pw)))
            db().commit()
            flash("Cuenta creada, ahora inicia sesión")
        except sqlite3.IntegrityError:
            flash("Ese correo ya está registrado")
    return redirect(url_for("login"))


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/")
@login_requerido
def inicio():
    return redirect(url_for("escanear"))


@app.route("/escanear", methods=["GET", "POST"])
@login_requerido
def escanear():
    if request.method == "POST":
        f = request.files.get("imagen")
        ext = Path(f.filename).suffix.lower() if f and f.filename else ""
        if ext not in (".jpg", ".jpeg", ".png"):
            flash("Sube una imagen JPG o PNG")
            return redirect(url_for("escanear"))
        nombre = uuid.uuid4().hex + ext
        f.save(UPLOADS / nombre)
        t0 = datetime.now()
        datos, motor = ia.extraer(UPLOADS / nombre, request.form.get("motor") == "llm")
        latencia = (datetime.now() - t0).total_seconds()
        cur = db().execute(
            "INSERT INTO documentos (usuario_id, imagen, motor, ia_json, proveedor, numero, fecha, creado, latencia) VALUES (?,?,?,?,?,?,?,?,?)",
            (session["uid"], nombre, motor, json.dumps(datos, ensure_ascii=False), datos.get("proveedor"), datos.get("numero"), datos.get("fecha"), ahora(), latencia))
        db().commit()
        return redirect(url_for("documento", doc_id=cur.lastrowid))
    return render_template("escanear.html")


@app.route("/documento/<int:doc_id>", methods=["GET", "POST"])
@login_requerido
def documento(doc_id):
    doc = db().execute("SELECT * FROM documentos WHERE id = ? AND usuario_id = ?", (doc_id, session["uid"])).fetchone()
    if not doc:
        return redirect(url_for("historial"))
    ia_datos = json.loads(doc["ia_json"])

    if request.method == "POST" and doc["estado"] == "pendiente":
        if request.form.get("accion") == "reescanear":
            db().execute("DELETE FROM documentos WHERE id = ?", (doc_id,))
            db().commit()
            return redirect(url_for("escanear"))
        f = request.form
        cab = {k: f.get(k, "").strip() for k in ("proveedor", "numero", "fecha")}
        items = [{"producto": p.strip(), "cantidad": int(c or 0), "precio": int(pr or 0)}
                 for p, c, pr in zip(f.getlist("producto"), f.getlist("cantidad"), f.getlist("precio")) if p.strip()]
        # detección de duplicados (programación convencional, no IA)
        dup = db().execute("SELECT id FROM documentos WHERE estado='validado' AND lower(proveedor)=lower(?) AND numero=? AND usuario_id=?",
                           (cab["proveedor"], cab["numero"], session["uid"])).fetchone()
        if dup:
            flash(f"Documento duplicado: el N° {cab['numero']} de {cab['proveedor']} ya fue registrado (documento #{dup['id']}).")
            return redirect(url_for("documento", doc_id=doc_id))
        # cuántos campos tuvo que corregir el usuario respecto a la salida de la IA
        campos = 3 + 3 * max(len(items), len(ia_datos.get("items", [])))
        corregidos = sum(str(cab[k]) != str(ia_datos.get(k, "")) for k in cab)
        orig = ia_datos.get("items", [])
        for i in range(max(len(items), len(orig))):
            a, b = (items[i] if i < len(items) else {}), (orig[i] if i < len(orig) else {})
            corregidos += sum(str(a.get(k, "")) != str(b.get(k, "")) for k in ("producto", "cantidad", "precio"))
        t = ahora()
        segundos = (datetime.fromisoformat(t) - datetime.fromisoformat(doc["creado"])).total_seconds() + (doc["latencia"] or 0)
        db().execute("UPDATE documentos SET proveedor=?, numero=?, fecha=?, estado='validado', validado=?, segundos=?, campos=?, corregidos=? WHERE id=?",
                     (cab["proveedor"], cab["numero"], cab["fecha"], t, segundos, campos, corregidos, doc_id))
        for i, it in enumerate(items):
            conf = orig[i].get("confianza") if i < len(orig) else None
            db().execute("INSERT INTO lineas (documento_id, producto, cantidad, precio, confianza) VALUES (?,?,?,?,?)", (doc_id, it["producto"], it["cantidad"], it["precio"], conf))
            db().execute("""INSERT INTO inventario (producto, stock, ultimo_precio, actualizado) VALUES (?,?,?,?)
                            ON CONFLICT(producto) DO UPDATE SET stock = stock + excluded.stock, ultimo_precio = excluded.ultimo_precio, actualizado = excluded.actualizado""",
                         (it["producto"], it["cantidad"], it["precio"], t))
        db().commit()
        flash(f"Inventario actualizado: {len(items)} productos registrados.")
        return redirect(url_for("inventario"))

    lineas = db().execute("SELECT * FROM lineas WHERE documento_id = ?", (doc_id,)).fetchall() if doc["estado"] == "validado" else None
    return render_template("documento.html", doc=doc, datos=ia_datos, lineas=lineas)


@app.route("/inventario")
@login_requerido
def inventario():
    q = request.args.get("q", "")
    filas = db().execute("SELECT * FROM inventario WHERE producto LIKE ? ORDER BY producto", (f"%{q}%",)).fetchall()
    return render_template("inventario.html", filas=filas, q=q)


@app.route("/historial")
@login_requerido
def historial():
    docs = db().execute("SELECT * FROM documentos WHERE usuario_id = ? ORDER BY id DESC", (session["uid"],)).fetchall()
    return render_template("historial.html", docs=docs)


@app.route("/metricas")
@login_requerido
def metricas():
    r = db().execute("""SELECT COUNT(*) n, AVG(segundos) seg, SUM(campos) campos, SUM(corregidos) corr,
                        (SELECT COUNT(*) FROM lineas l JOIN documentos d ON d.id=l.documento_id WHERE d.estado='validado' AND d.usuario_id=:u) productos,
                        AVG(latencia) lat FROM documentos WHERE estado='validado' AND usuario_id=:u""", {"u": session["uid"]}).fetchone()
    min_ia = (r["seg"] or 0) / 60
    m = {"docs": r["n"], "productos": r["productos"], "min_manual": MINUTOS_MANUAL, "min_ia": round(min_ia, 2),
         "reduccion": round(100 * (MINUTOS_MANUAL - min_ia) / MINUTOS_MANUAL) if r["n"] else 0,
         "pct_corr": round(100 * (r["corr"] or 0) / r["campos"], 1) if r["campos"] else 0,
         "latencia": round(r["lat"] or 0, 2), "meta": META_MINUTOS}
    modelos = [json.loads(f.read_text(encoding="utf-8")) for f in sorted(Path(__file__).parent.glob("metricas_modelo_*.json"), reverse=True)]
    return render_template("metricas.html", m=m, modelos=modelos)


@app.route("/uploads/<path:nombre>")
@login_requerido
def uploads(nombre):
    return send_from_directory(UPLOADS, nombre)


init_db()

if __name__ == "__main__":
    app.run(debug=os.getenv("FLASK_DEBUG") == "1")

