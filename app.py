from flask import Flask, render_template, request, redirect, url_for, flash
import sqlite3
# SEGURIDAD Y LOGIN
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import check_password_hash
# LOGICA DE NEGOCIO
from database import sp_registrar_venta 

app = Flask(__name__)
app.secret_key = 'clave_secreta_cooperativa' # Necesario para la seguridad

# --- CONFIGURACIÓN DE LOGIN ---
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login' # Si no estás logueado, te manda aquí

# Modelo de Usuario
class User(UserMixin):
    def __init__(self, id, username, rol):
        self.id = id
        self.username = username
        self.rol = rol

@login_manager.user_loader
def load_user(user_id):
    conn = get_db_connection()
    user = conn.execute('SELECT * FROM usuarios WHERE id = ?', (user_id,)).fetchone()
    conn.close()
    if user:
        return User(user['id'], user['username'], user['rol'])
    return None

# --- FUNCIONES DE BASE DE DATOS ---
def calcular_impuesto(monto):
    return round(monto * 0.18, 2) if monto else 0.0

def get_db_connection():
    conn = sqlite3.connect('cooperativa.db')
    conn.row_factory = sqlite3.Row
    conn.create_function("impuesto", 1, calcular_impuesto)
    return conn

# ==========================================
# RUTAS DE ACCESO (LOGIN / LOGOUT)
# ==========================================

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        conn = get_db_connection()
        user_db = conn.execute('SELECT * FROM usuarios WHERE username = ?', (username,)).fetchone()
        conn.close()
        
        if user_db and check_password_hash(user_db['password'], password):
            user_obj = User(user_db['id'], user_db['username'], user_db['rol'])
            login_user(user_obj)
            return redirect(url_for('index'))
        else:
            flash('Usuario o contraseña incorrectos')
            
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))

# ==========================================
# RUTAS DEL SISTEMA
# ==========================================

@app.route('/')
@login_required
def index():
    return render_template('index.html', user=current_user)

# --- 1. PRODUCTORES ---
@app.route('/productores', methods=('GET', 'POST'))
@login_required
def productores():
    if current_user.rol != 'admin':
        return "⛔ ACCESO DENEGADO: Se requiere permiso de Administrador."

    conn = get_db_connection()
    if request.method == 'POST':
        conn.execute('INSERT INTO productores (nombre_completo, dni, comunidad, telefono) VALUES (?, ?, ?, ?)',
                     (request.form['nombre'], request.form['dni'], request.form['comunidad'], request.form['telefono']))
        conn.commit()
        conn.close()
        return redirect(url_for('productores'))

    productores_db = conn.execute('SELECT * FROM productores').fetchall()
    conn.close()
    return render_template('productores.html', productores=productores_db)

# --- 2. COSECHAS (Con Temporada) ---
@app.route('/cosechas', methods=('GET', 'POST'))
@login_required
def cosechas():
    if current_user.rol not in ['admin', 'almacen']:
        return "⛔ ACCESO DENEGADO: Solo personal de Almacén."

    conn = get_db_connection()
    if request.method == 'POST':
        cur = conn.cursor()
        # a) Parcela General
        cur.execute('INSERT INTO parcelas (id_productor, ubicacion, hectareas) VALUES (?, ?, ?)',
                    (request.form['id_productor'], 'Parcela General', 0))
        id_parcela = cur.lastrowid
        # b) Cultivo y Temporada
        cur.execute('INSERT INTO cultivos (id_parcela, nombre_producto, fecha_siembra, temporada) VALUES (?, ?, DATE("now"), ?)',
                    (id_parcela, request.form['producto'], request.form['temporada']))
        id_cultivo = cur.lastrowid
        # c) Cosecha
        cur.execute('INSERT INTO movimientos_cosecha (id_cultivo, fecha_cosecha, cantidad_kg) VALUES (?, DATE("now"), ?)',
                    (id_cultivo, float(request.form['kilos'])))
        conn.commit()
        conn.close()
        return redirect(url_for('cosechas'))

    lista_productores = conn.execute('SELECT id, nombre_completo FROM productores').fetchall()
    inventario = conn.execute('SELECT c.nombre_producto, SUM(m.cantidad_kg) as total_kg FROM movimientos_cosecha m JOIN cultivos c ON m.id_cultivo = c.id GROUP BY c.nombre_producto').fetchall()
    historial = conn.execute('SELECT p.nombre_completo, c.nombre_producto, c.temporada, m.cantidad_kg, m.fecha_cosecha FROM movimientos_cosecha m JOIN cultivos c ON m.id_cultivo = c.id JOIN parcelas pa ON c.id_parcela = pa.id JOIN productores p ON pa.id_productor = p.id ORDER BY m.id DESC LIMIT 10').fetchall()
    conn.close()
    return render_template('cosechas.html', productores=lista_productores, inventario=inventario, historial=historial)

# --- 3. VENTAS (Con Procedimiento Almacenado) ---
@app.route('/ventas', methods=('GET', 'POST'))
@login_required
def ventas():
    if current_user.rol not in ['admin', 'ventas']:
        return "⛔ ACCESO DENEGADO: Solo personal de Ventas."

    conn = get_db_connection()
    mensaje_error = None

    if request.method == 'POST':
        # Llamamos al procedimiento que está en database.py
        resultado = sp_registrar_venta(
            request.form['cliente'], 
            request.form['producto'], 
            float(request.form['cantidad']), 
            float(request.form['precio'])
        )
        if resultado["status"] == "ok":
            return redirect(url_for('recibo', id_venta=resultado["id_venta"]))
        else:
            mensaje_error = resultado["mensaje"]

    productos_disponibles = conn.execute('SELECT DISTINCT nombre_producto FROM cultivos').fetchall()
    ventas_recientes = conn.execute('SELECT id, cliente, fecha_venta, total_venta, impuesto(total_venta) as igv_calculado FROM ventas ORDER BY id DESC LIMIT 5').fetchall()
    conn.close()
    return render_template('ventas.html', productos=productos_disponibles, ventas=ventas_recientes, error=mensaje_error)

@app.route('/recibo/<int:id_venta>')
@login_required
def recibo(id_venta):
    conn = get_db_connection()
    venta = conn.execute('SELECT * FROM ventas WHERE id = ?', (id_venta,)).fetchone()
    detalles = conn.execute('SELECT * FROM detalle_venta WHERE id_venta = ?', (id_venta,)).fetchall()
    conn.close()
    return render_template('recibo.html', venta=venta, detalles=detalles)

# --- 4. AUDITORÍA (Nueva Ruta) ---
@app.route('/auditoria')
@login_required
def auditoria():
    if current_user.rol != 'admin':
        return "⛔ Solo el Administrador puede ver la bitácora."
    conn = get_db_connection()
    logs = conn.execute('SELECT * FROM auditoria_sistema ORDER BY id DESC LIMIT 50').fetchall()
    conn.close()
    return render_template('auditoria.html', logs=logs)

# ==========================================
# ARRANQUE
# ==========================================
if __name__ == '__main__':
    print("🚀 Servidor iniciado en http://127.0.0.1:5000")
    app.run(debug=True, host='0.0.0.0')