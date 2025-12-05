import sqlite3
from werkzeug.security import generate_password_hash 

def crear_base_datos():
    conn = sqlite3.connect('cooperativa.db')
    cursor = conn.cursor()

    # ==========================================
    # 1. CREACIÓN DE TODAS LAS TABLAS PRIMERO
    # ==========================================

    # Tablas de Negocio
    cursor.execute('''CREATE TABLE IF NOT EXISTS productores (id INTEGER PRIMARY KEY AUTOINCREMENT, nombre_completo TEXT, dni TEXT, comunidad TEXT, telefono TEXT)''')
    cursor.execute('''CREATE TABLE IF NOT EXISTS parcelas (id INTEGER PRIMARY KEY AUTOINCREMENT, id_productor INTEGER, ubicacion TEXT, hectareas REAL)''')
    cursor.execute('''CREATE TABLE IF NOT EXISTS cultivos (id INTEGER PRIMARY KEY AUTOINCREMENT, id_parcela INTEGER, nombre_producto TEXT, temporada TEXT, fecha_siembra DATE)''')
    cursor.execute('''CREATE TABLE IF NOT EXISTS movimientos_cosecha (id INTEGER PRIMARY KEY AUTOINCREMENT, id_cultivo INTEGER, fecha_cosecha DATE, cantidad_kg REAL)''')
    cursor.execute('''CREATE TABLE IF NOT EXISTS ventas (id INTEGER PRIMARY KEY AUTOINCREMENT, cliente TEXT, fecha_venta DATE, total_venta REAL)''')
    cursor.execute('''CREATE TABLE IF NOT EXISTS detalle_venta (id INTEGER PRIMARY KEY AUTOINCREMENT, id_venta INTEGER, producto TEXT, cantidad_kg REAL, precio_unitario REAL, subtotal REAL)''')

    # Tabla de Auditoría
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS auditoria_sistema (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        tabla_afectada TEXT,
        accion TEXT,
        descripcion TEXT,
        fecha DATETIME DEFAULT CURRENT_TIMESTAMP
    )
    ''')

    # Tabla de Usuarios (LA MOVIMOS AQUÍ ARRIBA)
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS usuarios (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL,
        rol TEXT NOT NULL
    )
    ''')

    # ==========================================
    # 2. CREACIÓN DE TRIGGERS (AHORA SÍ)
    # ==========================================
    
    # Trigger A: Registrar nueva venta (INSERT)
    cursor.execute('''
    CREATE TRIGGER IF NOT EXISTS auditar_venta_nueva
    AFTER INSERT ON ventas
    BEGIN
        INSERT INTO auditoria_sistema (tabla_afectada, accion, descripcion)
        VALUES ('ventas', 'INSERT', 'Nueva venta ID ' || NEW.id || ' por S/. ' || NEW.total_venta || ' al cliente ' || NEW.cliente);
    END;
    ''')

    # Trigger B: Alerta de robo/borrado de venta (DELETE)
    cursor.execute('''
    CREATE TRIGGER IF NOT EXISTS auditar_venta_eliminada
    AFTER DELETE ON ventas
    BEGIN
        INSERT INTO auditoria_sistema (tabla_afectada, accion, descripcion)
        VALUES ('ventas', 'DELETE', 'ALERTA CRÍTICA: Se eliminó la venta ID ' || OLD.id || ' que era por S/. ' || OLD.total_venta);
    END;
    ''')

    # Trigger C: Cambios en seguridad/usuarios (UPDATE)
    cursor.execute('''
    CREATE TRIGGER IF NOT EXISTS auditar_usuario_modificado
    AFTER UPDATE ON usuarios
    BEGIN
        INSERT INTO auditoria_sistema (tabla_afectada, accion, descripcion)
        VALUES ('usuarios', 'UPDATE', 'Se modificó el usuario: ' || OLD.username || '. Rol anterior: ' || OLD.rol || ' -> Nuevo rol: ' || NEW.rol);
    END;
    ''')

    # ==========================================
    # 3. DATOS INICIALES (USUARIOS)
    # ==========================================
    users = [
        ('admin', generate_password_hash('admin123'), 'admin'),     # El Jefe
        ('juan', generate_password_hash('almacen123'), 'almacen'),  # El del Almacén
        ('maria', generate_password_hash('ventas123'), 'ventas')    # La Vendedora
    ]
    cursor.executemany("INSERT OR IGNORE INTO usuarios (username, password, rol) VALUES (?, ?, ?)", users)

    print("--- SISTEMA INICIALIZADO ---")
    print("✅ Tablas creadas.")
    print("✅ Triggers de auditoría activados.")
    print("✅ Usuarios configurados.")
    
    conn.commit()
    conn.close()

# --- SIMULACIÓN DE PROCEDIMIENTO ALMACENADO ---
def sp_registrar_venta(cliente, producto, cantidad, precio):
    conn = sqlite3.connect('cooperativa.db')
    cursor = conn.cursor()
    try:
        # 1. Verificar Stock
        cursor.execute('SELECT (SELECT COALESCE(SUM(cantidad_kg), 0) FROM movimientos_cosecha m JOIN cultivos c ON m.id_cultivo = c.id WHERE c.nombre_producto = ?) - (SELECT COALESCE(SUM(cantidad_kg), 0) FROM detalle_venta WHERE producto = ?)', (producto, producto))
        stock = cursor.fetchone()[0]
        
        if stock < cantidad: 
            return {"status": "error", "mensaje": f"Stock insuficiente. Solo quedan {stock} kg."}
        
        # 2. Registrar Venta
        cursor.execute('INSERT INTO ventas (cliente, total_venta, fecha_venta) VALUES (?, ?, DATE("now"))', (cliente, cantidad*precio))
        id_venta = cursor.lastrowid
        
        # 3. Registrar Detalle
        cursor.execute('INSERT INTO detalle_venta (id_venta, producto, cantidad_kg, precio_unitario, subtotal) VALUES (?, ?, ?, ?, ?)', (id_venta, producto, cantidad, precio, cantidad*precio))
        
        conn.commit()
        return {"status": "ok", "id_venta": id_venta}
    except Exception as e:
        conn.rollback()
        return {"status": "error", "mensaje": str(e)}
    finally:
        conn.close()

if __name__ == '__main__':
    crear_base_datos()