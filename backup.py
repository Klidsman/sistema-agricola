import shutil
import os
from datetime import datetime

# CONFIGURACIÓN
ORIGEN = 'cooperativa.db'
CARPETA_DESTINO = 'backups'

def realizar_backup():
    # 1. Verificar que la base de datos existe
    if not os.path.exists(ORIGEN):
        print("❌ Error: No se encuentra el archivo de base de datos.")
        return

    # 2. Crear carpeta de backups si no existe
    if not os.path.exists(CARPETA_DESTINO):
        os.makedirs(CARPETA_DESTINO)

    # 3. Generar nombre con fecha y hora (Ej: cooperativa_2023-12-01_20-00.db)
    fecha_hora = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    nombre_backup = f"cooperativa_backup_{fecha_hora}.db"
    ruta_destino = os.path.join(CARPETA_DESTINO, nombre_backup)

    # 4. Copiar el archivo
    try:
        shutil.copy2(ORIGEN, ruta_destino)
        print(f"✅ Respaldo exitoso: {ruta_destino}")
        
        # Opcional: Limpieza (Borrar backups de más de 7 días)
        limpiar_backups_antiguos()
        
    except Exception as e:
        print(f"❌ Error al crear respaldo: {str(e)}")

def limpiar_backups_antiguos():
    # Mantiene solo los 7 archivos más recientes
    archivos = sorted(
        [os.path.join(CARPETA_DESTINO, f) for f in os.listdir(CARPETA_DESTINO)],
        key=os.path.getmtime
    )
    while len(archivos) > 7:
        os.remove(archivos[0])
        print(f"🗑️ Eliminado backup antiguo: {archivos[0]}")
        archivos.pop(0)

if __name__ == '__main__':
    realizar_backup()