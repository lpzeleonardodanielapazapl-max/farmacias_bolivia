# utils/auth.py — Adaptado al schema de farmacias_bolivia_corregida
import bcrypt
from flask import session, request, redirect, url_for, flash
from functools import wraps
from .conexion import db

# ======================================================
# TABLA HASH EN MEMORIA
# ======================================================
tabla_hash_usuarios = {}
tabla_hash_clientes = {}


def _is_bcrypt_hash(value):
    return isinstance(value, str) and value.startswith(('$2a$', '$2b$', '$2y$'))


def _normalize_usuario(usuario):
    """
    Normaliza un registro de la tabla `usuario` al formato interno.
    Schema: id_usuario, nombre_usuario, contrasena, rol, id_sucursal
    """
    u = dict(usuario)
    # nombre_usuario es el identificador principal en la tabla usuario
    u['ci']            = u.get('ci') or u.get('nombre_usuario') or str(u.get('id_usuario', ''))
    u['email']         = u.get('email', None)
    u['nombre_usuario']= u.get('nombre_usuario', '')
    u['rol']           = u.get('rol', '')
    u['id_sucursal']   = u.get('id_sucursal', None)
    # nombre para mostrar: usar nombre_usuario si no hay nombre explícito
    if not u.get('nombre'):
        u['nombre'] = u.get('nombres') or u.get('nombre_usuario') or ''
    if not u.get('apellido_paterno'):
        u['apellido_paterno'] = u.get('apellidos') or ''
    # password_hash unificado
    if not u.get('password_hash'):
        u['password_hash'] = u.get('contrasena') or ''
    return u


def _normalize_cliente(cliente):
    """
    Normaliza un registro de la tabla `cliente` al formato interno.
    Schema: id_cliente, ci, nombres, apellidos, telefono, direccion, email, contrasena, fecha_registro
    """
    c = dict(cliente)
    # nombres / apellidos (schema nuevo usa plurales)
    c['nombre']           = c.get('nombre') or c.get('nombres') or ''
    c['apellido_paterno'] = c.get('apellido_paterno') or c.get('apellidos') or ''
    c['password_hash']    = c.get('contrasena') or c.get('password_hash') or ''
    return c


# ======================================================
# CARGA DE TABLAS HASH
# ======================================================

def cargar_tabla_hash_usuarios():
    """Carga todos los usuarios internos a la tabla hash en memoria"""
    global tabla_hash_usuarios
    tabla_hash_usuarios = {}

    query = "SELECT * FROM usuario"
    usuarios = db.execute_query(query)

    if usuarios:
        for raw in usuarios:
            u = _normalize_usuario(raw)
            tabla_hash_usuarios[u['nombre_usuario']] = u
            tabla_hash_usuarios[u['nombre_usuario'].upper()] = u
            if u.get('ci'):
                tabla_hash_usuarios[u['ci']] = u
            if u.get('email'):
                tabla_hash_usuarios[u['email']] = u
            if u.get('id_usuario') is not None:
                tabla_hash_usuarios[str(u['id_usuario'])] = u

    print(f"📋 Tabla Hash usuarios cargada: {len(set(v['id_usuario'] for v in tabla_hash_usuarios.values() if v.get('id_usuario')))} usuarios únicos")
    return usuarios


def cargar_tabla_hash_clientes():
    """Carga todos los clientes a la tabla hash en memoria"""
    global tabla_hash_clientes
    tabla_hash_clientes = {}

    query = "SELECT * FROM cliente"
    clientes = db.execute_query(query)

    if clientes:
        for raw in clientes:
            c = _normalize_cliente(raw)
            tabla_hash_clientes[c['ci']] = c
            if c.get('email'):
                tabla_hash_clientes[c['email']] = c

    print(f"📋 Tabla Hash clientes cargada: {len(set(v['id_cliente'] for v in tabla_hash_clientes.values() if v.get('id_cliente')))} clientes únicos")
    return clientes


# ======================================================
# VERIFICACIÓN DE CREDENCIALES
# ======================================================

def verificar_usuario_hash(identificador, password):
    """Verifica credenciales de usuario interno (ADMIN/FARMACEUTICO/CAJERO)"""
    # Recargar de la base de datos para evitar caches obsoletos en memoria
    try:
        cargar_tabla_hash_usuarios()
    except Exception as e:
        print(f"⚠️ Error al recargar tabla hash de usuarios: {e}")

    print(f"🔍 Verificando usuario: {identificador}")
    if not identificador:
        return None

    clave = str(identificador).strip()
    usuario = (
        tabla_hash_usuarios.get(clave) or
        tabla_hash_usuarios.get(clave.lower()) or
        tabla_hash_usuarios.get(clave.upper())
    )

    if not usuario:
        print(f"❌ Usuario no encontrado: {identificador}")
        return None

    password_hash = usuario.get('password_hash') or ''
    print(f"✅ Usuario encontrado: {usuario.get('nombre_usuario')} (Rol: {usuario.get('rol')})")

    if _is_bcrypt_hash(password_hash):
        try:
            if not bcrypt.checkpw(password.encode('utf-8'), password_hash.encode('utf-8')):
                print(f"❌ Contraseña incorrecta para {usuario.get('nombre_usuario')}")
                return None
        except Exception as e:
            print(f"❌ Error verificando contraseña bcrypt: {e}")
            return None
    else:
        if password != password_hash:
            print(f"❌ Contraseña incorrecta (texto plano) para {usuario.get('nombre_usuario')}")
            return None

    return {
        'id_usuario':     usuario.get('id_usuario'),
        'nombre_usuario': usuario.get('nombre_usuario'),
        'ci':             usuario.get('ci'),
        'email':          usuario.get('email'),
        'nombre':         usuario.get('nombre'),
        'apellido_paterno': usuario.get('apellido_paterno'),
        'rol':            usuario.get('rol'),
        'id_sucursal':    usuario.get('id_sucursal')
    }


def verificar_cliente_hash(identificador, password=None):
    """
    Verifica credenciales de cliente.
    Si se pasa password se valida con bcrypt, si no se hace solo búsqueda por CI/email.
    """
    # Recargar de la base de datos para evitar caches obsoletos en memoria
    try:
        cargar_tabla_hash_clientes()
    except Exception as e:
        print(f"⚠️ Error al recargar tabla hash de clientes: {e}")

    if not identificador:
        return None

    clave = str(identificador).strip()
    cliente = (
        tabla_hash_clientes.get(clave) or
        tabla_hash_clientes.get(clave.lower()) or
        tabla_hash_clientes.get(clave.upper())
    )

    if not cliente:
        print(f"❌ Cliente no encontrado: {identificador}")
        return None

    # Si se proporciona contraseña, verificarla
    if password is not None:
        password_hash = cliente.get('password_hash') or ''
        if _is_bcrypt_hash(password_hash):
            try:
                if not bcrypt.checkpw(password.encode('utf-8'), password_hash.encode('utf-8')):
                    print(f"❌ Contraseña incorrecta para cliente {clave}")
                    return None
            except Exception as e:
                print(f"❌ Error verificando contraseña cliente: {e}")
                return None
        elif password_hash and password != password_hash:
            print(f"❌ Contraseña incorrecta (texto plano) para cliente {clave}")
            return None

    return {
        'id_cliente':      cliente.get('id_cliente'),
        'ci':              cliente.get('ci'),
        'nombre':          cliente.get('nombre'),
        'apellido_paterno': cliente.get('apellido_paterno'),
        'email':           cliente.get('email'),
        'telefono':        cliente.get('telefono'),
        'direccion':       cliente.get('direccion')
    }


def registrar_cliente(ci, nombres, apellidos, email, telefono, direccion, contrasena_plain=None):
    """Registra un nuevo cliente en la BD (schema: nombres, apellidos, contrasena)"""
    import bcrypt as _bcrypt
    
    if contrasena_plain:
        contrasena_hash = _bcrypt.hashpw(contrasena_plain.encode('utf-8'), _bcrypt.gensalt()).decode('utf-8')
    else:
        # Sin contraseña: se genera un hash aleatorio
        contrasena_hash = _bcrypt.hashpw(ci.encode('utf-8'), _bcrypt.gensalt()).decode('utf-8')

    query = """
        INSERT INTO cliente (ci, nombres, apellidos, email, telefono, direccion, contrasena)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
    """
    params = (ci, nombres, apellidos, email, telefono, direccion, contrasena_hash)
    resultado = db.execute_insert(query, params)

    if resultado:
        cargar_tabla_hash_clientes()  # Recargar tabla hash
        return resultado

    return None


# ======================================================
# MANEJO DE SESIÓN
# ======================================================

def login_user(user_data, es_cliente=False):
    """Inicia sesión para un usuario interno o cliente"""
    if es_cliente:
        session.clear()
        session['cliente_id']     = user_data['id_cliente']
        session['cliente_nombre'] = f"{user_data['nombre']} {user_data['apellido_paterno']}"
        session['cliente_ci']     = user_data['ci']
        session['cliente_email']  = user_data.get('email', '')
        session['tipo_usuario']   = 'cliente'
        session['logged_in']      = True
        print(f"✅ Sesión iniciada CLIENTE: {user_data['nombre']}")
    else:
        session.clear()
        session['user_id']       = user_data['id_usuario']
        session['user_nombre']   = f"{user_data['nombre']} {user_data.get('apellido_paterno', '')}"
        session['user_ci']       = user_data.get('ci', '')
        session['user_email']    = user_data.get('email', '')
        session['rol']           = user_data['rol']
        session['sucursal_id']   = user_data.get('id_sucursal')
        session['tipo_usuario']  = 'admin'
        session['logged_in']     = True
        print(f"✅ Sesión iniciada ADMIN: {user_data['nombre']} (Rol: {user_data['rol']})")


def logout_user():
    """Cierra la sesión"""
    session.clear()
    flash('Sesión cerrada correctamente', 'info')


def get_current_user():
    """Obtiene datos del usuario interno actual desde BD"""
    if 'user_id' in session:
        query = "SELECT id_usuario, nombre_usuario, rol, id_sucursal FROM usuario WHERE id_usuario = %s"
        result = db.execute_query(query, (session['user_id'],))
        return result[0] if result else None
    return None


def get_current_cliente():
    """Obtiene datos del cliente actual desde BD"""
    if 'cliente_id' in session:
        query = "SELECT id_cliente, ci, nombres, apellidos, email, telefono, direccion FROM cliente WHERE id_cliente = %s"
        result = db.execute_query(query, (session['cliente_id'],))
        if result:
            return _normalize_cliente(result[0])
    return None


# ======================================================
# DECORADORES PARA RUTAS
# ======================================================

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get('logged_in'):
            flash('Por favor, inicia sesión para acceder a esta página', 'warning')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function


def rol_required(*roles):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if not session.get('logged_in'):
                flash('Por favor, inicia sesión', 'warning')
                return redirect(url_for('login'))
            if session.get('tipo_usuario') != 'admin':
                flash('Acceso denegado. No tienes permisos suficientes.', 'danger')
                return redirect(url_for('cliente_dashboard'))
            if session.get('rol') not in roles:
                flash('Acceso denegado. No tienes permisos suficientes.', 'danger')
                return redirect(url_for('admin_dashboard'))
            return f(*args, **kwargs)
        return decorated_function
    return decorator


def admin_required(f):
    return rol_required('ADMIN')(f)


def farmaceutico_required(f):
    return rol_required('ADMIN', 'FARMACEUTICO')(f)


def cajero_required(f):
    return rol_required('ADMIN', 'CAJERO')(f)
