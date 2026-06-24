import os
import sys
import sqlite3
from fastapi import FastAPI, File, UploadFile, Form
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="Aion Services - Motor Magonia API")

# Configuración de CORS: Permite que tu web externa envíe datos a tu PC
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # En producción puedes cambiar "*" por ["https://aionservices.cl"]
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Carpeta donde se guardarán las fotos originales de los clientes
UPLOAD_DIR = "fotos_originales"
os.makedirs(UPLOAD_DIR, exist_ok=True)

# Nombre de la Base de Datos SQLite
DB_NAME = "aion_pedidos.db"

def inicializar_base_de_datos():
    """Crea la tabla de pedidos si no existe en el sistema."""
    conexion = sqlite3.connect(DB_NAME)
    cursor = conexion.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS pedidos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre TEXT NOT NULL,
            whatsapp TEXT NOT NULL,
            plan TEXT NOT NULL,
            ciudad TEXT NOT NULL,
            nombre_archivo TEXT NOT NULL,
            fecha_registro TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conexion.commit()
    conexion.close()
    print("[ BASE DE DATOS ] Tabla 'pedidos' lista y verificada.")

# Inicializar la base de datos al arrancar la API
inicializar_base_de_datos()

@app.post("/api/restaurar")
async def recibir_pedido(
    nombre: str = Form(...),
    whatsapp: str = Form(...),
    plan: str = Form(...),
    ciudad: str = Form(...),
    foto: UploadFile = File(...)
):
    try:
        # 1. Sanitizar el nombre del archivo para guardarlo de forma segura
        filename = f"{whatsapp}_{foto.filename.replace(' ', '_')}"
        file_path = os.path.join(UPLOAD_DIR, filename)
        
        # 2. Leer el archivo binario de la imagen y guardarlo en el disco duro
        contenido = await foto.read()
        with open(file_path, "wb") as f:
            f.write(contenido)
            
        # 3. GUARDAR EL REGISTRO EN LA BASE DE DATOS SQLITE
        conexion = sqlite3.connect(DB_NAME)
        cursor = conexion.cursor()
        cursor.execute("""
            INSERT INTO pedidos (nombre, whatsapp, plan, ciudad, nombre_archivo)
            VALUES (?, ?, ?, ?, ?)
        """, (nombre, whatsapp, plan, ciudad, filename))
        conexion.commit()
        conexion.close()

        # 4. Mostrar en consola para control visual del operador
        print(f"\n--- NUEVO PEDIDO REGISTRADO EN BASE DE DATOS ---")
        print(f"Cliente: {nombre}")
        print(f"WhatsApp: {whatsapp}")
        print(f"Plan: {plan}")
        print(f"Ciudad: {ciudad}")
        print(f"Archivo guardado en: {file_path}")
        print(f"------------------------------------------------\n")

        # Responder al frontend que todo salió perfecto
        return {
            "status": "success",
            "message": f"¡Gracias {nombre}! Tu pedido fue registrado en nuestra base de datos y la fotografía fue recibida con éxito.",
            "archivo_guardado": filename
        }
        
    except Exception as e:
        return {"status": "error", "message": f"Hubo un problema al procesar el pedido: {str(e)}"}

@app.get("/api/pedidos")
def listar_pedidos():
    """Endpoint administrativo secreto para ver los pedidos registrados desde el navegador."""
    try:
        conexion = sqlite3.connect(DB_NAME)
        # Configurar para que devuelva los registros como diccionarios/JSON limpios
        conexion.row_factory = sqlite3.Row
        cursor = conexion.cursor()
        cursor.execute("SELECT * FROM pedidos ORDER BY fecha_registro DESC")
        filas = cursor.fetchall()
        conexion.close()
        
        # Convertir a lista de diccionarios estándar
        pedidos = [dict(fila) for fila in filas]
        return {"status": "success", "total": len(pedidos), "pedidos": pedidos}
    except Exception as e:
        return {"status": "error", "message": str(e)}