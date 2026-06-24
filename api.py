import os
import sys
import sqlite3
import time
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.base import MIMEBase
from email import encoders
from fastapi import FastAPI, File, UploadFile, Form
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="Aion Services - Motor Magonia API")

# Configuración de CORS: Permite que tu web externa envíe datos a tu PC
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Carpeta donde se guardarán las fotos originales de los clientes
UPLOAD_DIR = "fotos_originales"
os.makedirs(UPLOAD_DIR, exist_ok=True)

# Nombre de la Base de Datos SQLite
DB_NAME = "aion_pedidos.db"

# --- CONFIGURACIÓN DE SEGURIDAD DE ZOHO ---
ZOHO_EMAIL = os.environ.get("ZOHO_EMAIL")
ZOHO_PASSWORD = os.environ.get("ZOHO_PASSWORD")

def inicializar_base_de_datos():
    """Crea la tabla de pedidos si no existe en el sistema."""
    conexion = sqlite3.connect(DB_NAME)
    cursor = conexion.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS pedidos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre TEXT NOT NULL,
            email TEXT NOT NULL,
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

def limpiar_archivos_viejos():
    """Borra fotos que tengan más de 24 horas (86400 segundos) en el servidor para no saturar la nube."""
    ahora = time.time()
    for filename in os.listdir(UPLOAD_DIR):
        filepath = os.path.join(UPLOAD_DIR, filename)
        if os.path.isfile(filepath):
            if ahora - os.path.getmtime(filepath) > 86400:
                try:
                    os.remove(filepath)
                    print(f"[ LIMPIEZA ] Archivo viejo eliminado: {filename}")
                except Exception:
                    pass

def enviar_respaldo_email(nombre, email_cliente, whatsapp, plan, ciudad, ruta_archivo, nombre_archivo):
    """Se conecta al servidor SMTP de Zoho y envía un correo con los datos y la foto adjunta."""
    if not ZOHO_EMAIL or not ZOHO_PASSWORD:
        print("[ ALERTA ] Zoho Mail no configurado. El pedido se guardará solo en base de datos local.")
        return False

    try:
        # 1. Configurar el encabezado del correo
        msg = MIMEMultipart()
        msg['From'] = ZOHO_EMAIL
        msg['To'] = ZOHO_EMAIL # Te lo envías a ti mismo
        msg['Subject'] = f"Nuevo Pedido Aion: {nombre} ({plan})"

        # 2. Diseñar el cuerpo del correo (Formato profesional)
        cuerpo = f"""
        NUEVO PEDIDO REGISTRADO EN LAB AION
        ==================================================
        Cliente: {nombre}
        WhatsApp: {whatsapp}
        Email de Contacto: {email_cliente}
        Plan Seleccionado: {plan}
        Ciudad/Comuna: {ciudad}
        Nombre del Archivo: {nombre_archivo}
        ==================================================
        Este archivo se auto-eliminará de la nube en 24 horas. 
        Descárgalo y procésalo en tu suite local Magonia.
        """
        msg.attach(MIMEText(cuerpo, 'plain'))

        # 3. Adjuntar la foto original en alta resolución
        with open(ruta_archivo, 'rb') as adjunto:
            part = MIMEBase('application', 'octet-stream')
            part.set_payload(adjunto.read())
            encoders.encode_base64(part)
            part.add_header('Content-Disposition', f"attachment; filename= {nombre_archivo}")
            msg.attach(part)

        # 4. Conectarse de forma segura mediante SSL al servidor de Zoho (Puerto 465)
        server = smtplib.SMTP_SSL('smtp.zoho.com', 465)
        server.login(ZOHO_EMAIL, ZOHO_PASSWORD)
        server.sendmail(ZOHO_EMAIL, ZOHO_EMAIL, msg.as_string())
        server.quit()
        print("[ EMAIL ] Notificación y foto enviadas exitosamente a Zoho Mail.")
        return True
    except Exception as e:
        print(f"[ ERROR EMAIL ] Fallo al enviar respaldo a Zoho: {e}")
        return False

# Inicializar la base de datos al arrancar la API
inicializar_base_de_datos()

@app.post("/api/restaurar")
async def recibir_pedido(
    nombre: str = Form(...),
    email: str = Form(...),
    whatsapp: str = Form(...),
    plan: str = Form(...),
    ciudad: str = Form(...),
    foto: UploadFile = File(...)
):
    # Ejecutar la escoba de auto-limpieza en cada solicitud
    limpiar_archivos_viejos()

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
            INSERT INTO pedidos (nombre, email, whatsapp, plan, ciudad, nombre_archivo)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (nombre, email, whatsapp, plan, ciudad, filename))
        conexion.commit()
        conexion.close()

        # 4. ENVIAR RESPALDO POR CORREO ZOHO CON LA FOTO ADJUNTA
        enviar_respaldo_email(nombre, email, whatsapp, plan, ciudad, file_path, filename)

        # Responder al frontend que todo salió perfecto
        return {
            "status": "success",
            "message": f"¡Gracias {nombre}! Tu pedido fue registrado y la fotografía fue recibida con éxito en el Laboratorio.",
            "archivo_guardado": filename
        }
        
    except Exception as e:
        return {"status": "error", "message": f"Hubo un problema al procesar el pedido: {str(e)}"}

@app.get("/api/pedidos")
def listar_pedidos():
    """Endpoint administrativo secreto para ver los pedidos registrados desde el navegador."""
    try:
        conexion = sqlite3.connect(DB_NAME)
        conexion.row_factory = sqlite3.Row
        cursor = conexion.cursor()
        cursor.execute("SELECT * FROM pedidos ORDER BY fecha_registro DESC")
        filas = cursor.fetchall()
        conexion.close()
        
        pedidos = [dict(fila) for fila in filas]
        return {"status": "success", "total": len(pedidos), "pedidos": pedidos}
    except Exception as e:
        return {"status": "error", "message": str(e)}