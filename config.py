
import os

class Config:
    # Configuración general
    SECRET_KEY = 'farmacias_bolivia_secret_key_2025'
    DEBUG = True
    
    # Configuración de MySQL — BD corregida
    MYSQL_HOST = 'localhost'
    MYSQL_USER = 'root'
    MYSQL_PASSWORD = ''
    MYSQL_DATABASE = 'farmacias_bolivia_corregida'
    MYSQL_PORT = 3306
    
    # Configuración de archivos
    UPLOAD_FOLDER = 'uploads/recetas'
    MAX_CONTENT_LENGTH = 10 * 1024 * 1024  # 10MB máximo
    ALLOWED_EXTENSIONS = {'pdf', 'png', 'jpg', 'jpeg'}
    
    # Configuración de sesión
    SESSION_TYPE = 'filesystem'
    SESSION_PERMANENT = False
    SESSION_USE_SIGNER = True
    SESSION_FILE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'session_files')
    
    # Configuración de la aplicación
    APP_NAME = 'Farmacias Bolivia'
    APP_VERSION = '2.0.0'
    
    # Métodos de pago (alineados con ENUM de la BD)
    METODOS_PAGO = ['EFECTIVO', 'TARJETA', 'TRANSFERENCIA', 'QR']
    
    # Estados de pedido (alineados con ENUM de la BD)
    ESTADOS_PEDIDO = [
        'PENDIENTE', 'REVISION_RECETA', 'CONFIRMADO',
        'PREPARANDO', 'EN_CAMINO', 'ENTREGADO', 'CANCELADO'
    ]
    
    # IVA
    IVA_PORCENTAJE = 13