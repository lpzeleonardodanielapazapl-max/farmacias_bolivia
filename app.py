# ======================================================
# APLICACIÓN PRINCIPAL - FARMACIAS BOLIVIA v2.0
# SISTEMA DE GESTIÓN INTEGRAL — SCHEMA CORREGIDO
# ======================================================

from flask import (Flask, render_template, request, redirect,
                   url_for, flash, session, jsonify, send_file)
from flask_session import Session
import os
import io
import csv
import uuid
from datetime import datetime
from werkzeug.utils import secure_filename

# Importar configuraciones
from config import Config

# Importar utilidades
from utils.conexion import db, test_connection
from utils.auth import (
    login_user, logout_user, get_current_user, get_current_cliente,
    verificar_usuario_hash, verificar_cliente_hash,
    registrar_cliente, cargar_tabla_hash_usuarios, cargar_tabla_hash_clientes,
    login_required, admin_required, farmaceutico_required, cajero_required
)

# Importar estructuras de datos
from estructura_datos import (
    ListaEnlazadaCarrito, ColaPedidos, PilaHistorial,
    ArbolBinarioMedicamentos, TablaHashUsuarios, GestionEstructuras
)

# ── Aplicación Flask ──────────────────────────────────
app = Flask(__name__)
app.config.from_object(Config)
Session(app)

# Carpeta de uploads absoluta
upload_folder = app.config['UPLOAD_FOLDER']
if not os.path.isabs(upload_folder):
    upload_folder = os.path.join(app.root_path, upload_folder)
app.config['UPLOAD_FOLDER'] = upload_folder
os.makedirs(upload_folder, exist_ok=True)

# Instancia global de estructuras de datos
estructuras   = GestionEstructuras()
initialized   = False


# ======================================================
# HELPERS
# ======================================================

def archivo_permitido(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in app.config['ALLOWED_EXTENSIONS']


def cargar_medicamentos_al_arbol():
    """Carga medicamentos al árbol binario (tabla: medicamentos)"""
    query = """
        SELECT m.id_medicamento, m.nombre_comercial, m.nombre_generico,
               m.precio_actual, COALESCE(SUM(i.stock_actual), 0) AS stock_actual
        FROM medicamento m
        LEFT JOIN inventario i ON m.id_medicamento = i.id_medicamento
        GROUP BY m.id_medicamento, m.nombre_comercial, m.nombre_generico, m.precio_actual
    """
    medicamentos = db.execute_query(query)
    if medicamentos:
        for med in medicamentos:
            estructuras.arbol_medicamentos.insertar(
                med['id_medicamento'],
                med['nombre_comercial'],
                med.get('nombre_generico', ''),
                float(med['precio_actual']),
                int(med.get('stock_actual', 0))
            )
        print(f"✅ {len(medicamentos)} medicamentos cargados al árbol binario")
    else:
        print("⚠️ No se encontraron medicamentos")
    return medicamentos


def recargar_arbol_medicamentos():
    """Vacía y vuelve a cargar el árbol de medicamentos desde la BD"""
    from estructura_datos import ArbolBinarioMedicamentos
    estructuras.arbol_medicamentos = ArbolBinarioMedicamentos()
    cargar_medicamentos_al_arbol()


def cargar_usuarios_al_hash():
    """Carga usuarios al hash interno"""
    query = "SELECT * FROM usuario"
    usuarios = db.execute_query(query)
    if usuarios:
        for user in usuarios:
            clave = user.get('nombre_usuario') or str(user.get('id_usuario'))
            estructuras.tabla_usuarios.insertar(clave, user)
        print(f"✅ {len(usuarios)} usuarios cargados")
    return usuarios


def check_and_add_categoria_column():
    """Migración: Agrega la columna categoria a medicamentos si no existe"""
    try:
        cols = db.execute_query("DESCRIBE medicamento")
        if cols:
            col_names = [col['Field'] for col in cols]
            if 'categoria' not in col_names:
                db.execute_update("ALTER TABLE medicamento ADD COLUMN categoria varchar(100) DEFAULT NULL")
                print("✅ Columna 'categoria' agregada exitosamente a la tabla medicamento")
    except Exception as e:
        print(f"⚠️ Error al migrar columna 'categoria': {e}")


# ======================================================
# INICIALIZACIÓN
# ======================================================

@app.before_request
def inicializar_sistema():
    global initialized
    if initialized:
        return
    initialized = True
    print("=" * 60)
    print("🚀 FARMACIAS BOLIVIA v2.0 — INICIANDO")
    print("=" * 60)
    if test_connection():
        check_and_add_categoria_column()
        cargar_tabla_hash_usuarios()
        cargar_tabla_hash_clientes()
        cargar_medicamentos_al_arbol()
        cargar_usuarios_al_hash()

        pedidos = db.execute_query("""
            SELECT p.*, CONCAT(c.nombres, ' ', c.apellidos) AS cliente_nombre
            FROM pedido p
            JOIN cliente c ON p.id_cliente = c.id_cliente
            WHERE p.estado = 'PENDIENTE'
        """) or []
        for pedido in pedidos:
            estructuras.cola_pedidos.encolar(pedido)
        print(f"✅ {len(pedidos)} pedidos pendientes en cola")
    else:
        print("❌ Error de conexión a BD")
    print("🎯 SISTEMA LISTO")
    print("=" * 60)


# ======================================================
# RUTAS PRINCIPALES
# ======================================================

@app.route('/')
def index():
    return render_template('index.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if session.get('logged_in'):
        tipo = session.get('tipo_usuario')
        if tipo == 'admin':
            rol = session.get('rol')
            if rol == 'ADMIN':
                return redirect(url_for('admin_dashboard'))
            elif rol == 'FARMACEUTICO':
                return redirect(url_for('farmaceutico_dashboard'))
            else:
                return redirect(url_for('admin_ventas'))
        return redirect(url_for('cliente_dashboard'))

    if request.method == 'POST':
        identificador = (request.form.get('identificador') or '').strip()
        password      = request.form.get('password') or ''
        tipo          = request.form.get('tipo', 'admin')

        if tipo == 'admin':
            usuario = verificar_usuario_hash(identificador, password)
            if usuario:
                login_user(usuario, es_cliente=False)
                flash(f'¡Bienvenido {usuario["nombre"]}!', 'success')
                rol = usuario['rol']
                if rol == 'ADMIN':
                    return redirect(url_for('admin_dashboard'))
                elif rol == 'FARMACEUTICO':
                    return redirect(url_for('farmaceutico_dashboard'))
                else:
                    return redirect(url_for('admin_ventas'))
            else:
                flash('Credenciales inválidas', 'danger')
        else:
            cliente = verificar_cliente_hash(identificador, password if password else None)
            if cliente:
                login_user(cliente, es_cliente=True)
                flash(f'¡Bienvenido {cliente["nombre"]}!', 'success')
                return redirect(url_for('cliente_dashboard'))
            else:
                flash('Cliente no encontrado o contraseña incorrecta', 'danger')

    return render_template('login.html')


@app.route('/logout')
def logout():
    logout_user()
    return redirect(url_for('index'))


@app.route('/registro', methods=['GET', 'POST'])
def registro_cliente():
    if request.method == 'POST':
        ci         = request.form.get('ci', '').strip()
        nombres    = request.form.get('nombre', '').strip()
        apellidos  = request.form.get('apellido_paterno', '').strip()
        email      = request.form.get('email', '').strip()
        telefono   = request.form.get('telefono', '').strip()
        direccion  = request.form.get('direccion', '').strip()
        password   = request.form.get('password', '').strip()

        # Verificar duplicados
        existe = db.execute_query(
            "SELECT id_cliente FROM cliente WHERE ci = %s OR email = %s", (ci, email)
        )
        if existe:
            flash('Ya existe un cliente con esa CI o email', 'danger')
            return redirect(url_for('registro_cliente'))

        resultado = registrar_cliente(ci, nombres, apellidos, email, telefono, direccion, password or None)
        if resultado:
            flash('Registro exitoso. Ahora puedes iniciar sesión.', 'success')
            return redirect(url_for('login'))
        else:
            flash('Error al registrar. Intenta nuevamente.', 'danger')

    return render_template('registro_cliente.html')


# ======================================================
# RUTAS ADMIN — GENERAL
# ======================================================

@app.route('/admin/dashboard')
@login_required
def admin_dashboard():
    if session.get('tipo_usuario') != 'admin':
        return redirect(url_for('cliente_dashboard'))
    if session.get('rol') == 'FARMACEUTICO':
        return redirect(url_for('farmaceutico_dashboard'))

    hoy        = datetime.now().date()
    inicio_mes = hoy.replace(day=1)

    ventas_hoy    = db.execute_query(
        "SELECT COUNT(*) AS total_ventas, COALESCE(SUM(total),0) AS monto_total FROM venta WHERE DATE(fecha)=%s",
        (hoy,)
    ) or [{'total_ventas': 0, 'monto_total': 0}]

    stock_critico = db.execute_query("SELECT COUNT(*) AS total FROM vw_stock_critico") or [{'total': 0}]

    clientes_nuevos = db.execute_query(
        "SELECT COUNT(*) AS nuevos_clientes FROM cliente WHERE DATE(fecha_registro) >= %s",
        (inicio_mes,)
    ) or [{'nuevos_clientes': 0}]

    ganancias_mes = db.execute_query(
        "SELECT COALESCE(SUM(total),0) AS ganancia_mes FROM venta WHERE DATE(fecha) >= %s",
        (inicio_mes,)
    ) or [{'ganancia_mes': 0}]

    pedidos_pendientes = db.execute_query(
        "SELECT COUNT(*) AS total FROM pedido WHERE estado IN ('PENDIENTE','REVISION_RECETA')"
    ) or [{'total': 0}]

    total_proveedores = db.execute_query("SELECT COUNT(*) AS total FROM proveedor") or [{'total': 0}]
    total_sucursales  = db.execute_query("SELECT COUNT(*) AS total FROM sucursal") or [{'total': 0}]

    ventas_por_sucursal = db.execute_query("""
        SELECT s.nombre AS sucursal, COALESCE(SUM(v.total),0) AS total
        FROM sucursal s
        LEFT JOIN venta v ON s.id_sucursal = v.id_sucursal AND DATE(v.fecha) >= %s
        GROUP BY s.id_sucursal, s.nombre
        ORDER BY total DESC
    """, (inicio_mes,)) or []

    return render_template('admin/dashboard.html',
        ventas_hoy         = ventas_hoy[0],
        stock_critico      = stock_critico[0]['total'],
        clientes_nuevos    = clientes_nuevos[0]['nuevos_clientes'],
        ganancias_mes      = ganancias_mes[0]['ganancia_mes'],
        pedidos_pendientes = pedidos_pendientes[0]['total'],
        total_proveedores  = total_proveedores[0]['total'],
        total_sucursales   = total_sucursales[0]['total'],
        ventas_por_sucursal= ventas_por_sucursal,
        estructuras        = estructuras.estado_completo()
    )


# ======================================================
# DASHBOARD FARMACÉUTICO
# ======================================================

@app.route('/admin/farmaceutico')
@login_required
def farmaceutico_dashboard():
    if session.get('tipo_usuario') != 'admin':
        return redirect(url_for('cliente_dashboard'))
    if session.get('rol') not in ['ADMIN', 'FARMACEUTICO']:
        return redirect(url_for('admin_dashboard'))

    sucursal_id = session.get('sucursal_id')

    # Pedidos que requieren revisión de receta
    recetas_pendientes = db.execute_query("""
        SELECT p.id_pedido, p.numero_pedido, p.total, p.fecha, p.receta_medica_url,
               CONCAT(c.nombres,' ',c.apellidos) AS cliente_nombre, c.telefono
        FROM pedido p
        JOIN cliente c ON p.id_cliente = c.id_cliente
        WHERE p.estado = 'REVISION_RECETA'
        ORDER BY p.fecha ASC
    """) or []

    # Pedidos activos (CONFIRMADO, PREPARANDO, EN_CAMINO)
    pedidos_activos = db.execute_query("""
        SELECT p.id_pedido, p.numero_pedido, p.total, p.estado, p.fecha,
               CONCAT(c.nombres,' ',c.apellidos) AS cliente_nombre
        FROM pedido p
        JOIN cliente c ON p.id_cliente = c.id_cliente
        WHERE p.estado IN ('CONFIRMADO','PREPARANDO','EN_CAMINO')
        ORDER BY p.fecha ASC
    """) or []

    # Stock crítico de la sucursal del farmacéutico (o todas si es ADMIN)
    if sucursal_id:
        stock_critico = db.execute_query("""
            SELECT i.stock_actual, i.stock_minimo, m.nombre_comercial, s.nombre AS sucursal
            FROM inventario i
            JOIN medicamento m ON i.id_medicamento = m.id_medicamento
            JOIN sucursal s ON i.id_sucursal = s.id_sucursal
            WHERE i.stock_actual <= i.stock_minimo AND i.id_sucursal = %s
            ORDER BY i.stock_actual ASC
        """, (sucursal_id,)) or []
    else:
        stock_critico = db.execute_query("""
            SELECT i.stock_actual, i.stock_minimo, m.nombre_comercial, s.nombre AS sucursal
            FROM inventario i
            JOIN medicamento m ON i.id_medicamento = m.id_medicamento
            JOIN sucursal s ON i.id_sucursal = s.id_sucursal
            WHERE i.stock_actual <= i.stock_minimo
            ORDER BY i.stock_actual ASC
        """) or []

    # Últimos movimientos de inventario
    movimientos = db.execute_query("""
        SELECT mi.tipo, mi.cantidad, mi.motivo, mi.fecha,
               m.nombre_comercial, s.nombre AS sucursal
        FROM movimiento_inventario mi
        JOIN medicamento m ON mi.id_medicamento = m.id_medicamento
        JOIN sucursal s ON mi.id_sucursal = s.id_sucursal
        ORDER BY mi.fecha DESC LIMIT 10
    """) or []

    return render_template('admin/farmaceutico_dashboard.html',
        recetas_pendientes = recetas_pendientes,
        pedidos_activos    = pedidos_activos,
        stock_critico      = stock_critico,
        movimientos        = movimientos
    )


# ======================================================
# VENTAS
# ======================================================

@app.route('/admin/ventas')
@login_required
def admin_ventas():
    if session.get('tipo_usuario') != 'admin':
        return redirect(url_for('cliente_dashboard'))
    if session.get('rol') not in ['ADMIN', 'CAJERO']:
        flash('No tienes permisos para acceder a ventas', 'danger')
        return redirect(url_for('admin_dashboard'))

    ventas = db.execute_query("""
        SELECT v.*, s.nombre AS sucursal_nombre,
               CONCAT(c.nombres,' ',c.apellidos) AS cliente_nombre
        FROM venta v
        JOIN sucursal s ON v.id_sucursal = s.id_sucursal
        LEFT JOIN cliente c ON v.id_cliente = c.id_cliente
        ORDER BY v.fecha DESC LIMIT 200
    """) or []

    sucursales = db.execute_query("SELECT * FROM sucursal ORDER BY nombre") or []
    medicamentos = db.execute_query("""
        SELECT m.id_medicamento, m.nombre_comercial, m.precio_actual,
               COALESCE(SUM(i.stock_actual),0) AS stock_total
        FROM medicamento m
        LEFT JOIN inventario i ON m.id_medicamento = i.id_medicamento
        GROUP BY m.id_medicamento
        ORDER BY m.nombre_comercial
    """) or []

    return render_template('admin/ventas.html', ventas=ventas,
                           sucursales=sucursales, medicamentos=medicamentos)


# ======================================================
# INVENTARIO
# ======================================================

@app.route('/admin/inventario')
@login_required
def admin_inventario():
    if session.get('tipo_usuario') != 'admin':
        return redirect(url_for('cliente_dashboard'))
    if session.get('rol') not in ['ADMIN', 'FARMACEUTICO']:
        flash('No tienes permisos para acceder a inventario', 'danger')
        return redirect(url_for('admin_dashboard'))

    sucursal_id = session.get('sucursal_id')

    if sucursal_id and session.get('rol') == 'FARMACEUTICO':
        inventario = db.execute_query("""
            SELECT i.*, m.nombre_comercial, m.nombre_generico, m.precio_actual,
                   s.nombre AS sucursal_nombre
            FROM inventario i
            JOIN medicamento m ON i.id_medicamento = m.id_medicamento
            JOIN sucursal s ON i.id_sucursal = s.id_sucursal
            WHERE i.id_sucursal = %s
            ORDER BY m.nombre_comercial
        """, (sucursal_id,)) or []
    else:
        inventario = db.execute_query("""
            SELECT i.*, m.nombre_comercial, m.nombre_generico, m.precio_actual,
                   s.nombre AS sucursal_nombre
            FROM inventario i
            JOIN medicamento m ON i.id_medicamento = m.id_medicamento
            JOIN sucursal s ON i.id_sucursal = s.id_sucursal
            ORDER BY s.nombre, m.nombre_comercial
        """) or []

    stock_critico  = db.execute_query("SELECT * FROM vw_stock_critico") or []
    sucursales     = db.execute_query("SELECT * FROM sucursal ORDER BY nombre") or []
    medicamentos   = db.execute_query("SELECT id_medicamento, nombre_comercial FROM medicamento ORDER BY nombre_comercial") or []

    return render_template('admin/inventario.html',
                           inventario=inventario,
                           stock_critico=stock_critico,
                           sucursales=sucursales,
                           medicamentos=medicamentos)


# ======================================================
# PEDIDOS
# ======================================================

@app.route('/admin/pedidos')
@login_required
def admin_pedidos():
    if session.get('tipo_usuario') != 'admin':
        return redirect(url_for('cliente_dashboard'))
    if session.get('rol') not in ['ADMIN', 'FARMACEUTICO']:
        flash('No tienes permisos para acceder a pedidos', 'danger')
        return redirect(url_for('admin_dashboard'))

    pedidos = db.execute_query("""
        SELECT p.*,
               CONCAT(c.nombres,' ',c.apellidos) AS cliente_nombre,
               c.telefono AS cliente_telefono,
               s.nombre AS sucursal_nombre
        FROM pedido p
        JOIN cliente c ON p.id_cliente = c.id_cliente
        LEFT JOIN sucursal s ON p.id_sucursal_despacho = s.id_sucursal
        ORDER BY
            FIELD(p.estado,'REVISION_RECETA','PENDIENTE','CONFIRMADO','PREPARANDO','EN_CAMINO','ENTREGADO','CANCELADO'),
            p.fecha DESC
    """) or []

    return render_template('admin/pedidos.html',
                           pedidos=pedidos,
                           cola_pedidos=estructuras.cola_pedidos)


# ======================================================
# CLIENTES (solo ADMIN)
# ======================================================

@app.route('/admin/clientes')
@login_required
def admin_clientes():
    if session.get('tipo_usuario') != 'admin' or session.get('rol') != 'ADMIN':
        flash('Acceso denegado', 'danger')
        return redirect(url_for('admin_dashboard'))

    clientes = db.execute_query("""
        SELECT *, CONCAT(nombres,' ',apellidos) AS nombre_completo
        FROM cliente ORDER BY fecha_registro DESC
    """) or []
    return render_template('admin/clientes.html', clientes=clientes)


# ======================================================
# MEDICAMENTOS (solo ADMIN)
# ======================================================

@app.route('/admin/medicamentos')
@login_required
def admin_medicamentos():
    if session.get('tipo_usuario') != 'admin' or session.get('rol') != 'ADMIN':
        flash('Acceso denegado', 'danger')
        return redirect(url_for('admin_dashboard'))

    medicamentos = db.execute_query("""
        SELECT m.*, m.precio_actual AS precio_venta,
               COALESCE((SELECT SUM(stock_actual) FROM inventario WHERE id_medicamento=m.id_medicamento),0) AS stock_total,
               COALESCE((SELECT MIN(stock_minimo) FROM inventario WHERE id_medicamento=m.id_medicamento), 10) AS stock_minimo
        FROM medicamento m
        ORDER BY m.nombre_comercial
    """) or []
    medicamentos = [_map_medicine_image(m) for m in medicamentos]
    return render_template('admin/medicamentos.html', medicamentos=medicamentos)


# ======================================================
# REPORTES (solo ADMIN)
# ======================================================

@app.route('/admin/reportes')
@login_required
def admin_reportes():
    if session.get('tipo_usuario') != 'admin' or session.get('rol') != 'ADMIN':
        flash('Acceso denegado', 'danger')
        return redirect(url_for('admin_dashboard'))

    top_productos = db.execute_query("""
        SELECT m.nombre_comercial, m.nombre_generico,
               SUM(dv.cantidad) AS total_vendido,
               COUNT(DISTINCT dv.id_venta) AS num_ventas,
               SUM(dv.subtotal) AS ingreso_total
        FROM detalle_venta dv
        JOIN medicamento m ON dv.id_medicamento = m.id_medicamento
        GROUP BY m.id_medicamento, m.nombre_comercial, m.nombre_generico
        ORDER BY total_vendido DESC LIMIT 10
    """) or []

    clientes_frecuentes = db.execute_query("""
        SELECT CONCAT(c.nombres,' ',c.apellidos) AS nombre_completo, c.ci,
               COUNT(p.id_pedido) AS total_compras,
               COALESCE(SUM(p.total),0) AS monto_total_gastado,
               COALESCE(AVG(p.total),0) AS ticket_promedio
        FROM cliente c
        JOIN pedido p ON c.id_cliente = p.id_cliente
        WHERE p.estado = 'ENTREGADO'
        GROUP BY c.id_cliente, c.nombres, c.apellidos, c.ci
        ORDER BY total_compras DESC LIMIT 10
    """) or []

    valorizacion = db.execute_query("""
        SELECT s.nombre AS sucursal,
               COUNT(DISTINCT i.id_medicamento) AS total_productos,
               SUM(i.stock_actual) AS total_unidades,
               SUM(i.stock_actual * m.precio_actual) AS valor_venta,
               0 AS valor_costo,
               SUM(i.stock_actual * m.precio_actual) AS ganancia_potencial
        FROM inventario i
        JOIN sucursal s ON i.id_sucursal = s.id_sucursal
        JOIN medicamento m ON i.id_medicamento = m.id_medicamento
        GROUP BY s.id_sucursal, s.nombre
        ORDER BY valor_venta DESC
    """) or []

    ventas_mes = db.execute_query("""
        SELECT s.nombre AS sucursal, MONTH(v.fecha) AS mes,
               SUM(v.total) AS total_ventas, COUNT(*) AS num_ventas
        FROM venta v
        JOIN sucursal s ON v.id_sucursal = s.id_sucursal
        WHERE YEAR(v.fecha) = YEAR(NOW())
        GROUP BY s.id_sucursal, s.nombre, MONTH(v.fecha)
        ORDER BY mes, s.nombre
    """) or []

    pedidos_por_estado = db.execute_query("""
        SELECT estado, COUNT(*) AS total
        FROM pedido
        GROUP BY estado
    """) or []

    return render_template('admin/reportes.html',
                           top_productos=top_productos,
                           clientes_frecuentes=clientes_frecuentes,
                           valorizacion=valorizacion,
                           ventas_mes=ventas_mes,
                           pedidos_por_estado=pedidos_por_estado)


# ======================================================
# SUCURSALES (solo ADMIN)
# ======================================================

@app.route('/admin/sucursales')
@login_required
def admin_sucursales():
    if session.get('tipo_usuario') != 'admin' or session.get('rol') != 'ADMIN':
        flash('Acceso denegado', 'danger')
        return redirect(url_for('admin_dashboard'))

    sucursales = db.execute_query("""
        SELECT s.*,
               (SELECT COUNT(*) FROM inventario WHERE id_sucursal=s.id_sucursal) AS num_productos,
               (SELECT COUNT(*) FROM venta WHERE id_sucursal=s.id_sucursal) AS num_ventas
        FROM sucursal s ORDER BY s.nombre
    """) or []
    return render_template('admin/sucursales.html', sucursales=sucursales)


# ======================================================
# PROVEEDORES (solo ADMIN)
# ======================================================

@app.route('/admin/proveedores')
@login_required
def admin_proveedores():
    if session.get('tipo_usuario') != 'admin' or session.get('rol') != 'ADMIN':
        flash('Acceso denegado', 'danger')
        return redirect(url_for('admin_dashboard'))

    proveedores = db.execute_query("""
        SELECT p.*,
               COUNT(DISTINCT c.id_compra) AS total_compras,
               COALESCE(SUM(c.total),0) AS monto_total
        FROM proveedor p
        LEFT JOIN compra c ON p.id_proveedor = c.id_proveedor
        GROUP BY p.id_proveedor
        ORDER BY p.razon_social
    """) or []
    return render_template('admin/proveedores.html', proveedores=proveedores)


# ======================================================
# RUTAS CLIENTE
# ======================================================

@app.route('/cliente/dashboard')
@login_required
def cliente_dashboard():
    if session.get('tipo_usuario') != 'cliente':
        return redirect(url_for('login'))

    cliente_id = session['cliente_id']

    pedidos = db.execute_query("""
        SELECT p.id_pedido, p.numero_pedido, p.total, p.estado, p.fecha,
               p.receta_medica_url
        FROM pedido p
        WHERE p.id_cliente = %s
        ORDER BY p.fecha DESC LIMIT 5
    """, (cliente_id,)) or []

    total_gastado_row = db.execute_query("""
        SELECT COALESCE(SUM(total),0) AS total_gastado
        FROM pedido
        WHERE id_cliente=%s AND estado IN ('ENTREGADO','CONFIRMADO','PREPARANDO','EN_CAMINO')
    """, (cliente_id,))
    total_gastado = total_gastado_row[0]['total_gastado'] if total_gastado_row else 0

    pendientes_row = db.execute_query("""
        SELECT COUNT(*) AS pendientes
        FROM pedido WHERE id_cliente=%s AND estado IN ('PENDIENTE','REVISION_RECETA')
    """, (cliente_id,))
    pendientes = pendientes_row[0]['pendientes'] if pendientes_row else 0

    recomendaciones = db.execute_query("""
        SELECT *, precio_actual AS precio_venta
        FROM medicamento ORDER BY RAND() LIMIT 4
    """) or []

    return render_template('cliente/dashboard.html',
                           pedidos=pedidos,
                           recomendaciones=recomendaciones,
                           total_gastado=total_gastado,
                           pedidos_pendientes=pendientes)


def _map_medicine_image(med):
    img = med.get('imagen_url')
    if not img or img == 'default_medicamento.png' or img == 'placeholder.svg':
        name = med.get('nombre_comercial', '').lower()
        if 'paracetamol' in name:
            img = 'para.png'
        elif 'ibuprofeno' in name:
            img = 'ibu.png'
        elif 'amoxicilina' in name and 'clavul' in name:
            img = 'amclav.png'
        elif 'amoxicilina' in name:
            img = 'amox.png'
        elif 'aspirina' in name:
            img = 'aspi.png'
        elif 'loratadina' in name:
            img = 'lora.png'
        elif 'omeprazol' in name:
            img = 'ome.png'
        elif 'diclofenaco' in name:
            img = 'diclo.png'
        elif 'azitromicina' in name:
            img = 'azitro.png'
        elif 'metformina' in name:
            img = 'meta.png'
        elif 'losartan' in name or 'losartán' in name:
            img = 'losa.png'
        elif 'salbutamol' in name:
            img = 'salbu.png'
        elif 'vitamina c' in name or 'vitc' in name:
            img = 'vitc.png'
        elif 'clonazepam' in name:
            img = 'clona.png'
        elif 'insulina' in name:
            img = 'insu.png'
        else:
            img = 'placeholder.svg'
    med['imagen_url'] = img
    return med


@app.route('/cliente/catalogo')
def cliente_catalogo():
    search   = request.args.get('search', '')
    categoria = request.args.get('categoria', '')
    orden    = request.args.get('orden', '')

    query_base = """
        SELECT m.*, m.precio_actual AS precio_venta,
               COALESCE(SUM(i.stock_actual),0) AS stock
        FROM medicamento m
        LEFT JOIN inventario i ON m.id_medicamento = i.id_medicamento
    """
    where_clauses, params = [], []

    if search:
        where_clauses.append("(LOWER(m.nombre_comercial) LIKE %s OR LOWER(m.nombre_generico) LIKE %s)")
        params.extend([f"%{search.lower()}%", f"%{search.lower()}%"])
    if categoria == 'receta':
        where_clauses.append("m.requiere_receta = 1")
    elif categoria == 'libre':
        where_clauses.append("m.requiere_receta = 0")

    if where_clauses:
        query_base += " WHERE " + " AND ".join(where_clauses)
    query_base += " GROUP BY m.id_medicamento"

    order_map = {
        'precio_asc':  ' ORDER BY m.precio_actual ASC',
        'precio_desc': ' ORDER BY m.precio_actual DESC',
        'az':          ' ORDER BY m.nombre_comercial ASC',
        'za':          ' ORDER BY m.nombre_comercial DESC',
    }
    query_base += order_map.get(orden, ' ORDER BY m.nombre_comercial')

    medicamentos = db.execute_query(query_base, tuple(params)) or []
    # Map images dynamically in-memory
    medicamentos = [_map_medicine_image(m) for m in medicamentos]

    favoritos_ids = []
    if session.get('tipo_usuario') == 'cliente' and 'cliente_id' in session:
        cli_id = session['cliente_id']
        favs = db.execute_query("SELECT id_medicamento FROM favoritos WHERE id_cliente = %s", (cli_id,)) or []
        favoritos_ids = [int(f['id_medicamento']) for f in favs]

    return render_template('cliente/catalogo.html', medicamentos=medicamentos,
                           search=search, categoria=categoria, orden=orden,
                           favoritos_ids=favoritos_ids)


@app.route('/cliente/carrito')
@login_required
def cliente_carrito():
    if session.get('tipo_usuario') != 'cliente':
        return redirect(url_for('login'))
    items = estructuras.carrito.obtener_todos()
    total = estructuras.carrito.obtener_total()
    return render_template('cliente/carrito.html', items=items, total=total)


@app.route('/cliente/checkout', methods=['GET', 'POST'])
@login_required
def cliente_checkout():
    if session.get('tipo_usuario') != 'cliente':
        return redirect(url_for('login'))
    items    = estructuras.carrito.obtener_todos()
    subtotal = estructuras.carrito.obtener_total()
    iva      = subtotal * 0.13
    total    = subtotal + iva

    if not items:
        flash('No hay productos en el carrito', 'warning')
        return redirect(url_for('cliente_carrito'))

    requiere_receta = any(item.get('requiere_receta') for item in items)
    sucursales = db.execute_query("SELECT * FROM sucursal ORDER BY nombre") or []

    return render_template('cliente/checkout.html',
                           items=items, subtotal=subtotal, iva=iva, total=total,
                           requiere_receta=requiere_receta, sucursales=sucursales)


@app.route('/cliente/mis-pedidos')
@login_required
def cliente_mis_pedidos():
    if session.get('tipo_usuario') != 'cliente':
        return redirect(url_for('login'))

    pedidos = db.execute_query("""
        SELECT p.*,
               (SELECT COUNT(*) FROM detalle_pedido WHERE id_pedido=p.id_pedido) AS total_productos,
               s.nombre AS sucursal_nombre
        FROM pedido p
        LEFT JOIN sucursal s ON p.id_sucursal_despacho = s.id_sucursal
        WHERE p.id_cliente = %s
        ORDER BY p.fecha DESC
    """, (session['cliente_id'],)) or []

    return render_template('cliente/mis_pedidos.html', pedidos=pedidos)


@app.route('/cliente/perfil', methods=['GET', 'POST'])
@login_required
def cliente_perfil():
    if session.get('tipo_usuario') != 'cliente':
        return redirect(url_for('login'))

    cliente_id = session['cliente_id']
    if request.method == 'POST':
        telefono  = request.form.get('telefono')
        direccion = request.form.get('direccion')
        db.execute_update(
            "UPDATE cliente SET telefono=%s, direccion=%s WHERE id_cliente=%s",
            (telefono, direccion, cliente_id)
        )
        flash('Perfil actualizado correctamente', 'success')

    cliente_raw = db.execute_query("SELECT * FROM cliente WHERE id_cliente=%s", (cliente_id,))
    from utils.auth import _normalize_cliente
    cliente = _normalize_cliente(cliente_raw[0]) if cliente_raw else None
    return render_template('cliente/perfil.html', cliente=cliente)


@app.route('/cliente/favoritos')
@login_required
def cliente_favoritos():
    if session.get('tipo_usuario') != 'cliente':
        return redirect(url_for('login'))

    favoritos = db.execute_query("""
        SELECT m.*, m.precio_actual AS precio_venta, f.id_favorito,
               COALESCE((SELECT SUM(stock_actual) FROM inventario WHERE id_medicamento = m.id_medicamento), 0) AS stock
        FROM favoritos f
        JOIN medicamento m ON f.id_medicamento = m.id_medicamento
        WHERE f.id_cliente = %s
    """, (session['cliente_id'],)) or []
    favoritos = [_map_medicine_image(f) for f in favoritos]
    return render_template('cliente/favoritos.html', favoritos=favoritos)


# ======================================================
# API — CARRITO
# ======================================================

@app.route('/api/carrito/count')
def api_carrito_count():
    return jsonify({'count': len(estructuras.carrito)})


@app.route('/api/carrito/agregar', methods=['POST'])
@login_required
def api_agregar_carrito():
    try:
        data = request.get_json() or {}
        producto_id     = data.get('producto_id')
        nombre          = data.get('nombre')
        cantidad        = int(data.get('cantidad', 1))
        precio          = data.get('precio')
        requiere_receta = bool(data.get('requiere_receta', False))

        if not all([producto_id, nombre, precio]):
            return jsonify({'success': False, 'error': 'Faltan datos'}), 400

        estructuras.carrito.agregar(producto_id, nombre, cantidad, float(precio), requiere_receta)
        return jsonify({
            'success': True,
            'carrito_items': len(estructuras.carrito),
            'carrito_total': estructuras.carrito.obtener_total()
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/carrito/actualizar', methods=['POST'])
@login_required
def api_actualizar_carrito():
    try:
        data = request.get_json() or {}
        producto_id = data.get('producto_id')
        cantidad    = data.get('cantidad')
        if not producto_id or not cantidad:
            return jsonify({'success': False, 'error': 'Faltan datos'}), 400
        estructuras.carrito.actualizar_cantidad(producto_id, cantidad)
        return jsonify({
            'success': True,
            'carrito_items': len(estructuras.carrito),
            'carrito_total': estructuras.carrito.obtener_total()
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/carrito/eliminar', methods=['POST'])
@login_required
def api_eliminar_carrito():
    try:
        data = request.get_json() or {}
        producto_id = data.get('producto_id')
        if not producto_id:
            return jsonify({'success': False, 'error': 'Faltan datos'}), 400
        estructuras.carrito.eliminar(producto_id)
        return jsonify({
            'success': True,
            'carrito_items': len(estructuras.carrito),
            'carrito_total': estructuras.carrito.obtener_total()
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


# ======================================================
# API — PEDIDOS
# ======================================================

@app.route('/api/pedidos/crear', methods=['POST'])
@login_required
def api_crear_pedido():
    try:
        if session.get('tipo_usuario') != 'cliente':
            return jsonify({'success': False, 'error': 'Acceso no autorizado'}), 401

        items = estructuras.carrito.obtener_todos()
        if not items:
            return jsonify({'success': False, 'error': 'El carrito está vacío'}), 400

        # Leer datos del formulario multipart o JSON
        if request.content_type and 'multipart' in request.content_type:
            direccion    = request.form.get('direccion', '').strip()
            metodo_pago  = request.form.get('metodo_pago', 'EFECTIVO')
            telefono     = request.form.get('telefono', '').strip()
            sucursal_id  = request.form.get('sucursal_id') or None
            receta_file  = request.files.get('receta')
        else:
            data        = request.get_json() or {}
            direccion   = data.get('direccion', '').strip()
            metodo_pago = data.get('metodo_pago', 'EFECTIVO')
            telefono    = data.get('telefono', '').strip()
            sucursal_id = data.get('sucursal_id') or None
            receta_file = None

        if not direccion:
            return jsonify({'success': False, 'error': 'Falta dirección de entrega'}), 400
        if metodo_pago not in Config.METODOS_PAGO:
            return jsonify({'success': False, 'error': 'Método de pago inválido'}), 400
        if not telefono:
            telefono = session.get('cliente_telefono', '0000000')

        # Determinar si requiere receta
        requiere_receta = any(item.get('requiere_receta') for item in items)
        receta_url = None

        if requiere_receta:
            if receta_file and archivo_permitido(receta_file.filename):
                ext       = receta_file.filename.rsplit('.', 1)[1].lower()
                filename  = f"receta_{session['cliente_id']}_{uuid.uuid4().hex[:8]}.{ext}"
                save_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
                receta_file.save(save_path)
                receta_url = filename
            # Si no se subió archivo, el pedido igual entra en REVISION_RECETA
            estado_inicial = 'REVISION_RECETA'
        else:
            estado_inicial = 'PENDIENTE'

        subtotal = estructuras.carrito.obtener_total()
        iva      = subtotal * 0.13
        total    = subtotal + iva
        num_pedido = f"PED-{datetime.now().strftime('%Y%m%d%H%M%S')}-{session['cliente_id']}"

        # Insertar pedido
        pedido_id = db.execute_insert("""
            INSERT INTO pedido
                (id_cliente, id_sucursal_despacho, numero_pedido, subtotal, iva, total,
                 metodo_pago, direccion_entrega, telefono_contacto, estado, receta_medica_url)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """, (session['cliente_id'], sucursal_id, num_pedido,
              subtotal, iva, total, metodo_pago, direccion, telefono,
              estado_inicial, receta_url))

        if not pedido_id:
            return jsonify({'success': False, 'error': 'Error al guardar el pedido'}), 500

        # Insertar detalles
        for item in items:
            db.execute_insert("""
                INSERT INTO detalle_pedido (id_pedido, id_medicamento, cantidad, precio_unitario, subtotal)
                VALUES (%s, %s, %s, %s, %s)
            """, (pedido_id, item['producto_id'], item['cantidad'],
                  item['precio'], item['subtotal']))

            # Descontar stock si el pedido no requiere revisión
            if estado_inicial == 'PENDIENTE':
                stock_a_descontar = int(item['cantidad'])
                inv = db.execute_query("""
                    SELECT id_inventario, stock_actual FROM inventario
                    WHERE id_medicamento=%s AND stock_actual>0
                    ORDER BY stock_actual DESC
                """, (item['producto_id'],)) or []
                for row in inv:
                    if stock_a_descontar <= 0:
                        break
                    descuento = min(stock_a_descontar, row['stock_actual'])
                    db.execute_update(
                        "UPDATE inventario SET stock_actual=stock_actual-%s WHERE id_inventario=%s",
                        (descuento, row['id_inventario'])
                    )
                    stock_a_descontar -= descuento

        estructuras.cola_pedidos.encolar({
            'id_pedido': pedido_id, 'numero_pedido': num_pedido,
            'total': total, 'estado': estado_inicial
        })
        estructuras.carrito.vaciar()

        return jsonify({
            'success': True,
            'pedido_id': pedido_id,
            'numero_pedido': num_pedido,
            'total': total,
            'estado': estado_inicial,
            'requiere_receta': requiere_receta
        })

    except Exception as e:
        import traceback; traceback.print_exc()
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/pedidos/detalle/<int:pedido_id>')
@login_required
def api_pedido_detalle(pedido_id):
    try:
        if session.get('tipo_usuario') == 'cliente':
            check = db.execute_query("SELECT id_cliente FROM pedido WHERE id_pedido=%s", (pedido_id,))
            if not check or check[0]['id_cliente'] != session.get('cliente_id'):
                return jsonify({'success': False, 'error': 'Acceso denegado'}), 403

        productos = db.execute_query("""
            SELECT dp.*, m.nombre_comercial, m.nombre_generico
            FROM detalle_pedido dp
            JOIN medicamento m ON dp.id_medicamento = m.id_medicamento
            WHERE dp.id_pedido = %s
        """, (pedido_id,)) or []
        return jsonify({'success': True, 'productos': productos})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/pedidos/detalle-admin/<int:pedido_id>')
@login_required
def api_pedido_detalle_admin(pedido_id):
    try:
        if session.get('tipo_usuario') != 'admin':
            return jsonify({'success': False, 'error': 'Acceso no autorizado'}), 401

        pedido = db.execute_query("""
            SELECT p.*,
                   CONCAT(c.nombres,' ',c.apellidos) AS nombre,
                   c.ci, c.email, c.telefono
            FROM pedido p
            JOIN cliente c ON p.id_cliente = c.id_cliente
            WHERE p.id_pedido = %s
        """, (pedido_id,))
        if not pedido:
            return jsonify({'success': False, 'error': 'Pedido no encontrado'}), 404

        productos = db.execute_query("""
            SELECT dp.*, m.nombre_comercial, m.nombre_generico
            FROM detalle_pedido dp
            JOIN medicamento m ON dp.id_medicamento = m.id_medicamento
            WHERE dp.id_pedido = %s
        """, (pedido_id,)) or []

        pedido_data = dict(pedido[0])
        # Convertir datetime a string para JSON
        for k, v in pedido_data.items():
            if hasattr(v, 'isoformat'):
                pedido_data[k] = v.isoformat()

        return jsonify({'success': True, 'pedido': pedido_data, 'productos': productos})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/pedidos/cambiar-estado', methods=['POST'])
@login_required
def api_cambiar_estado_pedido():
    try:
        if session.get('tipo_usuario') != 'admin':
            return jsonify({'success': False, 'error': 'Acceso no autorizado'}), 401
        if session.get('rol') not in ['ADMIN', 'FARMACEUTICO']:
            return jsonify({'success': False, 'error': 'No tienes permisos'}), 403

        data        = request.get_json() or {}
        pedido_id   = data.get('pedido_id')
        nuevo_estado = data.get('estado')

        if not pedido_id or not nuevo_estado:
            return jsonify({'success': False, 'error': 'Faltan datos'}), 400

        estados_validos = Config.ESTADOS_PEDIDO
        if nuevo_estado not in estados_validos:
            return jsonify({'success': False, 'error': 'Estado no válido'}), 400

        actual_row = db.execute_query("SELECT estado FROM pedido WHERE id_pedido=%s", (pedido_id,))
        if not actual_row:
            return jsonify({'success': False, 'error': 'Pedido no encontrado'}), 404

        estado_actual = actual_row[0]['estado']

        transiciones = {
            'PENDIENTE':       ['CONFIRMADO', 'CANCELADO'],
            'REVISION_RECETA': ['CONFIRMADO', 'CANCELADO'],
            'CONFIRMADO':      ['PREPARANDO', 'CANCELADO'],
            'PREPARANDO':      ['EN_CAMINO', 'CANCELADO'],
            'EN_CAMINO':       ['ENTREGADO'],
            'ENTREGADO':       [],
            'CANCELADO':       []
        }
        if nuevo_estado not in transiciones.get(estado_actual, []):
            return jsonify({
                'success': False,
                'error': f'No se puede cambiar de {estado_actual} a {nuevo_estado}'
            }), 400

        update_params = [nuevo_estado]
        update_query  = "UPDATE pedido SET estado=%s"

        # Si un farmacéutico aprueba la receta, guardar auditor
        if estado_actual == 'REVISION_RECETA' and nuevo_estado == 'CONFIRMADO':
            update_query  += ", id_farmaceutico_auditor=%s"
            update_params.append(session.get('user_id'))

        update_query  += " WHERE id_pedido=%s"
        update_params.append(pedido_id)
        db.execute_update(update_query, tuple(update_params))

        return jsonify({'success': True, 'mensaje': 'Estado actualizado'})

    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/recetas/ver/<path:filename>')
@login_required
def ver_receta(filename):
    """Sirve la imagen de una receta médica"""
    try:
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], secure_filename(filename))
        if not os.path.exists(filepath):
            return jsonify({'error': 'Archivo no encontrado'}), 404
        return send_file(filepath)
    except Exception as e:
        return jsonify({'error': str(e)}), 500


# ======================================================
# API — SUCURSALES
# ======================================================

@app.route('/api/sucursales/inventario/<int:sucursal_id>')
@login_required
def api_sucursal_inventario(sucursal_id):
    try:
        inventario = db.execute_query("""
            SELECT m.nombre_comercial, m.nombre_generico, m.precio_actual,
                   i.stock_actual, i.stock_minimo,
                   CASE WHEN i.stock_actual <= i.stock_minimo THEN 'CRITICO'
                        WHEN i.stock_actual <= i.stock_minimo*2 THEN 'BAJO'
                        ELSE 'NORMAL' END AS estado_stock
            FROM inventario i
            JOIN medicamento m ON i.id_medicamento = m.id_medicamento
            WHERE i.id_sucursal = %s
            ORDER BY m.nombre_comercial
        """, (sucursal_id,)) or []
        return jsonify({'success': True, 'inventario': inventario})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/sucursales/pedidos/<int:sucursal_id>')
@login_required
def api_sucursal_pedidos(sucursal_id):
    try:
        pedidos = db.execute_query("""
            SELECT p.id_pedido, p.numero_pedido, p.estado, p.total, p.fecha,
                   CONCAT(c.nombres,' ',c.apellidos) AS cliente_nombre
            FROM pedido p
            JOIN cliente c ON p.id_cliente = c.id_cliente
            WHERE p.id_sucursal_despacho = %s
            ORDER BY p.fecha DESC LIMIT 50
        """, (sucursal_id,)) or []
        for p in pedidos:
            for k, v in p.items():
                if hasattr(v, 'isoformat'):
                    p[k] = v.isoformat()
        return jsonify({'success': True, 'pedidos': pedidos})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/sucursales/ventas/<int:sucursal_id>')
@login_required
def api_sucursal_ventas(sucursal_id):
    try:
        ventas = db.execute_query("""
            SELECT v.id_venta, v.fecha, v.total,
                   CONCAT(c.nombres,' ',c.apellidos) AS cliente_nombre
            FROM venta v
            LEFT JOIN cliente c ON v.id_cliente = c.id_cliente
            WHERE v.id_sucursal = %s
            ORDER BY v.fecha DESC LIMIT 50
        """, (sucursal_id,)) or []
        for v in ventas:
            for k, val in v.items():
                if hasattr(val, 'isoformat'):
                    v[k] = val.isoformat()
        return jsonify({'success': True, 'ventas': ventas})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/sucursales/crear', methods=['POST'])
@login_required
def api_sucursal_crear():
    try:
        if session.get('rol') != 'ADMIN':
            return jsonify({'success': False, 'error': 'Acceso denegado'}), 403
        nombre    = request.form.get('nombre', '').strip()
        direccion = request.form.get('direccion', '').strip()
        telefono  = request.form.get('telefono', '').strip()
        encargado = request.form.get('encargado', '').strip()
        ciudad    = request.form.get('ciudad', '').strip()

        if not nombre or not direccion or not ciudad:
            return jsonify({'success': False, 'error': 'Nombre, dirección y ciudad son requeridos'}), 400

        new_id = db.execute_insert(
            "INSERT INTO sucursal (nombre, direccion, telefono, encargado, ciudad) VALUES (%s,%s,%s,%s,%s)",
            (nombre, direccion, telefono, encargado, ciudad)
        )
        return jsonify({'success': True, 'id': new_id})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/sucursales/actualizar', methods=['POST'])
@login_required
def api_sucursal_actualizar():
    try:
        if session.get('rol') != 'ADMIN':
            return jsonify({'success': False, 'error': 'Acceso denegado'}), 403
        id_sucursal = request.form.get('id_sucursal')
        nombre      = request.form.get('nombre', '').strip()
        direccion   = request.form.get('direccion', '').strip()
        telefono    = request.form.get('telefono', '').strip()
        encargado   = request.form.get('encargado', '').strip()
        ciudad      = request.form.get('ciudad', '').strip()

        db.execute_update("""
            UPDATE sucursal SET nombre=%s, direccion=%s, telefono=%s, encargado=%s, ciudad=%s
            WHERE id_sucursal=%s
        """, (nombre, direccion, telefono, encargado, ciudad, id_sucursal))
        return jsonify({'success': True})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/sucursales/eliminar', methods=['POST'])
@login_required
def api_sucursal_eliminar():
    try:
        if session.get('rol') != 'ADMIN':
            return jsonify({'success': False, 'error': 'Acceso denegado'}), 403
        data        = request.get_json() or {}
        id_sucursal = data.get('id_sucursal')
        # Verificar que no tenga ventas
        ventas = db.execute_query("SELECT COUNT(*) AS c FROM venta WHERE id_sucursal=%s", (id_sucursal,))
        if ventas and ventas[0]['c'] > 0:
            return jsonify({'success': False, 'error': 'No se puede eliminar: tiene ventas asociadas'}), 400
        db.execute_delete("DELETE FROM sucursal WHERE id_sucursal=%s", (id_sucursal,))
        return jsonify({'success': True})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


# ======================================================
# API — PROVEEDORES
# ======================================================

@app.route('/api/proveedores/crear', methods=['POST'])
@login_required
def api_proveedor_crear():
    try:
        if session.get('rol') != 'ADMIN':
            return jsonify({'success': False, 'error': 'Acceso denegado'}), 403
        data = request.get_json() or {}
        nit          = data.get('nit', '').strip()
        razon_social = data.get('razon_social', '').strip()
        direccion    = data.get('direccion', '').strip()
        telefono     = data.get('telefono', '').strip()
        contacto     = data.get('contacto', '').strip()

        if not nit or not razon_social:
            return jsonify({'success': False, 'error': 'NIT y razón social son requeridos'}), 400

        new_id = db.execute_insert(
            "INSERT INTO proveedor (nit, razon_social, direccion, telefono, contacto) VALUES (%s,%s,%s,%s,%s)",
            (nit, razon_social, direccion, telefono, contacto)
        )
        return jsonify({'success': True, 'id': new_id})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/proveedores/actualizar', methods=['POST'])
@login_required
def api_proveedor_actualizar():
    try:
        if session.get('rol') != 'ADMIN':
            return jsonify({'success': False, 'error': 'Acceso denegado'}), 403
        data = request.get_json() or {}
        db.execute_update("""
            UPDATE proveedor SET nit=%s, razon_social=%s, direccion=%s, telefono=%s, contacto=%s
            WHERE id_proveedor=%s
        """, (data.get('nit'), data.get('razon_social'), data.get('direccion'),
              data.get('telefono'), data.get('contacto'), data.get('id_proveedor')))
        return jsonify({'success': True})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/proveedores/eliminar', methods=['POST'])
@login_required
def api_proveedor_eliminar():
    try:
        if session.get('rol') != 'ADMIN':
            return jsonify({'success': False, 'error': 'Acceso denegado'}), 403
        data = request.get_json() or {}
        id_prov = data.get('id_proveedor')
        compras = db.execute_query("SELECT COUNT(*) AS c FROM compra WHERE id_proveedor=%s", (id_prov,))
        if compras and compras[0]['c'] > 0:
            return jsonify({'success': False, 'error': 'No se puede eliminar: tiene compras asociadas'}), 400
        db.execute_delete("DELETE FROM proveedor WHERE id_proveedor=%s", (id_prov,))
        return jsonify({'success': True})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/proveedores/compras/<int:proveedor_id>')
@login_required
def api_proveedor_compras(proveedor_id):
    try:
        compras = db.execute_query("""
            SELECT c.id_compra, c.fecha, c.factura_numero, c.total,
                   s.nombre AS sucursal_nombre,
                   COUNT(dc.id_detalle_compra) AS num_productos
            FROM compra c
            JOIN sucursal s ON c.id_sucursal = s.id_sucursal
            LEFT JOIN detalle_compra dc ON c.id_compra = dc.id_compra
            WHERE c.id_proveedor = %s
            GROUP BY c.id_compra, c.fecha, c.factura_numero, c.total, s.nombre
            ORDER BY c.fecha DESC
        """, (proveedor_id,)) or []
        for c in compras:
            for k, v in c.items():
                if hasattr(v, 'isoformat'):
                    c[k] = v.isoformat()
        return jsonify({'success': True, 'compras': compras})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


# ======================================================
# API — REPORTES
# ======================================================

@app.route('/api/reportes/generar')
@login_required
def api_generar_reporte():
    try:
        if session.get('rol') != 'ADMIN':
            return jsonify({'success': False, 'error': 'Acceso denegado'}), 403

        fecha_inicio = request.args.get('fecha_inicio')
        fecha_fin    = request.args.get('fecha_fin')
        tipo         = request.args.get('tipo', 'ventas')

        if not fecha_inicio or not fecha_fin:
            return jsonify({'success': False, 'error': 'Falta rango de fechas'}), 400

        datos = []

        if tipo == 'ventas':
            datos = db.execute_query("""
                SELECT DATE(v.fecha) AS fecha, s.nombre AS sucursal,
                       COUNT(*) AS num_ventas, SUM(v.total) AS total_ventas
                FROM venta v
                JOIN sucursal s ON v.id_sucursal = s.id_sucursal
                WHERE DATE(v.fecha) BETWEEN %s AND %s
                GROUP BY DATE(v.fecha), s.id_sucursal, s.nombre
                ORDER BY fecha, s.nombre
            """, (fecha_inicio, fecha_fin)) or []
            for r in datos:
                for k, v in r.items():
                    if hasattr(v, 'isoformat'):
                        r[k] = v.isoformat()

        elif tipo == 'ganancias':
            datos = db.execute_query("""
                SELECT s.nombre AS sucursal,
                       YEAR(v.fecha) AS anio, MONTH(v.fecha) AS mes,
                       SUM(v.total) AS ingresos,
                       COUNT(*) AS num_ventas,
                       AVG(v.total) AS ticket_promedio
                FROM venta v
                JOIN sucursal s ON v.id_sucursal = s.id_sucursal
                WHERE DATE(v.fecha) BETWEEN %s AND %s
                GROUP BY s.id_sucursal, s.nombre, YEAR(v.fecha), MONTH(v.fecha)
                ORDER BY anio, mes, s.nombre
            """, (fecha_inicio, fecha_fin)) or []

        elif tipo == 'inventario':
            datos = db.execute_query("""
                SELECT s.nombre AS sucursal, m.nombre_comercial AS medicamento,
                       m.presentacion, m.concentracion,
                       i.stock_actual, i.stock_minimo, m.precio_actual,
                       (i.stock_actual * m.precio_actual) AS valor_total,
                       CASE WHEN i.stock_actual <= i.stock_minimo THEN 'CRITICO'
                            WHEN i.stock_actual <= i.stock_minimo*2 THEN 'BAJO'
                            ELSE 'NORMAL' END AS estado
                FROM inventario i
                JOIN sucursal s ON i.id_sucursal = s.id_sucursal
                JOIN medicamento m ON i.id_medicamento = m.id_medicamento
                ORDER BY s.nombre, estado, m.nombre_comercial
            """) or []

        elif tipo == 'pedidos':
            datos = db.execute_query("""
                SELECT DATE(p.fecha) AS fecha, p.estado, p.metodo_pago,
                       COUNT(*) AS total_pedidos,
                       SUM(p.total) AS monto_total
                FROM pedido p
                WHERE DATE(p.fecha) BETWEEN %s AND %s
                GROUP BY DATE(p.fecha), p.estado, p.metodo_pago
                ORDER BY fecha, p.estado
            """, (fecha_inicio, fecha_fin)) or []
            for r in datos:
                for k, v in r.items():
                    if hasattr(v, 'isoformat'):
                        r[k] = v.isoformat()

        elif tipo == 'proveedores':
            datos = db.execute_query("""
                SELECT pr.razon_social AS proveedor,
                       COUNT(c.id_compra) AS num_compras,
                       SUM(c.total) AS monto_total,
                       MIN(c.fecha) AS primera_compra,
                       MAX(c.fecha) AS ultima_compra
                FROM proveedor pr
                JOIN compra c ON pr.id_proveedor = c.id_proveedor
                WHERE c.fecha BETWEEN %s AND %s
                GROUP BY pr.id_proveedor, pr.razon_social
                ORDER BY monto_total DESC
            """, (fecha_inicio, fecha_fin)) or []
            for r in datos:
                for k, v in r.items():
                    if hasattr(v, 'isoformat'):
                        r[k] = v.isoformat()

        return jsonify({'success': True, 'datos': datos, 'tipo': tipo,
                        'fecha_inicio': fecha_inicio, 'fecha_fin': fecha_fin})
    except Exception as e:
        import traceback; traceback.print_exc()
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/reportes/exportar/csv')
@login_required
def api_exportar_csv():
    try:
        if session.get('rol') != 'ADMIN':
            return jsonify({'success': False, 'error': 'Acceso denegado'}), 403

        fecha_inicio = request.args.get('fecha_inicio')
        fecha_fin    = request.args.get('fecha_fin')
        tipo         = request.args.get('tipo', 'ventas')

        # Reusar la misma lógica de generar reporte
        with app.test_request_context(
            f'/api/reportes/generar?fecha_inicio={fecha_inicio}&fecha_fin={fecha_fin}&tipo={tipo}'
        ):
            pass

        # Obtener datos directamente
        response = api_generar_reporte()
        import json as _json
        resp_data = _json.loads(response.get_data(as_text=True))
        datos = resp_data.get('datos', [])

        output = io.StringIO()
        if datos:
            writer = csv.DictWriter(output, fieldnames=datos[0].keys())
            writer.writeheader()
            writer.writerows(datos)

        output.seek(0)
        return send_file(
            io.BytesIO(output.getvalue().encode('utf-8-sig')),
            mimetype='text/csv',
            as_attachment=True,
            download_name=f"reporte_{tipo}_{fecha_inicio}_{fecha_fin}.csv"
        )
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


# ======================================================
# API — MEDICAMENTOS
# ======================================================

@app.route('/api/medicamentos/buscar/<nombre>')
@login_required
def api_buscar_medicamento(nombre):
    # Recargar el árbol para asegurar sincronización en caliente ante cualquier inserción externa
    recargar_arbol_medicamentos()
    resultados = estructuras.arbol_medicamentos.buscar_por_prefijo(nombre)
    return jsonify({'resultados': resultados})


@app.route('/api/medicamentos/crear', methods=['POST'])
@login_required
def api_medicamento_crear():
    try:
        if session.get('rol') != 'ADMIN':
            return jsonify({'success': False, 'error': 'Acceso denegado'}), 403
        data = request.get_json(silent=True) or request.form or {}
        
        imagen_file = request.files.get('imagen')
        imagen_url = 'default_medicamento.png'
        if imagen_file and archivo_permitido(imagen_file.filename):
            ext = imagen_file.filename.rsplit('.', 1)[1].lower()
            filename = f"med_{uuid.uuid4().hex[:8]}.{ext}"
            save_path = os.path.join(app.root_path, 'static', 'img', filename)
            imagen_file.save(save_path)
            imagen_url = filename

        new_id = db.execute_insert("""
            INSERT INTO medicamento (codigo_barras, nombre_comercial, nombre_generico,
                descripcion, presentacion, concentracion, requiere_receta, precio_actual,
                principio_activo, forma_farmaceutica, precio_compra, requiere_refrigeracion, imagen_url, categoria)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
        """, (data.get('codigo_barras'), data.get('nombre_comercial'), data.get('nombre_generico'),
              data.get('descripcion'), data.get('presentacion'), data.get('concentracion'),
              1 if data.get('requiere_receta') else 0, float(data.get('precio_venta') or 0),
              data.get('principio_activo'), data.get('forma_farmaceutica'), float(data.get('precio_compra') or 0),
              1 if data.get('requiere_refrigeracion') else 0, imagen_url, data.get('categoria')))
        
        # Sincronizar árbol en memoria
        recargar_arbol_medicamentos()
        return jsonify({'success': True, 'id': new_id})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/medicamentos/actualizar', methods=['POST'])
@login_required
def api_medicamento_actualizar():
    try:
        if session.get('rol') != 'ADMIN':
            return jsonify({'success': False, 'error': 'Acceso denegado'}), 403
        data = request.get_json(silent=True) or request.form or {}
        
        id_med = data.get('id_medicamento')
        if not id_med:
            return jsonify({'success': False, 'error': 'ID de medicamento faltante'}), 400

        imagen_file = request.files.get('imagen')
        imagen_url = None
        if imagen_file and archivo_permitido(imagen_file.filename):
            ext = imagen_file.filename.rsplit('.', 1)[1].lower()
            filename = f"med_{uuid.uuid4().hex[:8]}.{ext}"
            save_path = os.path.join(app.root_path, 'static', 'img', filename)
            imagen_file.save(save_path)
            imagen_url = filename

        if imagen_url:
            db.execute_update("""
                UPDATE medicamento SET codigo_barras=%s, nombre_comercial=%s, nombre_generico=%s,
                    descripcion=%s, presentacion=%s, concentracion=%s,
                    requiere_receta=%s, precio_actual=%s, principio_activo=%s,
                    forma_farmaceutica=%s, precio_compra=%s, requiere_refrigeracion=%s, imagen_url=%s, categoria=%s
                WHERE id_medicamento=%s
            """, (data.get('codigo_barras'), data.get('nombre_comercial'), data.get('nombre_generico'),
                  data.get('descripcion'), data.get('presentacion'), data.get('concentracion'),
                  1 if data.get('requiere_receta') else 0, float(data.get('precio_venta') or 0),
                  data.get('principio_activo'), data.get('forma_farmaceutica'), float(data.get('precio_compra') or 0),
                  1 if data.get('requiere_refrigeracion') else 0, imagen_url, data.get('categoria'), id_med))
        else:
            db.execute_update("""
                UPDATE medicamento SET codigo_barras=%s, nombre_comercial=%s, nombre_generico=%s,
                    descripcion=%s, presentacion=%s, concentracion=%s,
                    requiere_receta=%s, precio_actual=%s, principio_activo=%s,
                    forma_farmaceutica=%s, precio_compra=%s, requiere_refrigeracion=%s, categoria=%s
                WHERE id_medicamento=%s
            """, (data.get('codigo_barras'), data.get('nombre_comercial'), data.get('nombre_generico'),
                  data.get('descripcion'), data.get('presentacion'), data.get('concentracion'),
                  1 if data.get('requiere_receta') else 0, float(data.get('precio_venta') or 0),
                  data.get('principio_activo'), data.get('forma_farmaceutica'), float(data.get('precio_compra') or 0),
                  1 if data.get('requiere_refrigeracion') else 0, data.get('categoria'), id_med))
        
        # Sincronizar árbol en memoria
        recargar_arbol_medicamentos()
        return jsonify({'success': True})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/medicamentos/eliminar', methods=['POST'])
@login_required
def api_medicamento_eliminar():
    try:
        if session.get('rol') != 'ADMIN':
            return jsonify({'success': False, 'error': 'Acceso denegado'}), 403
        data = request.get_json(silent=True) or request.form or {}
        db.execute_delete("DELETE FROM medicamento WHERE id_medicamento=%s",
                          (data.get('id_medicamento'),))
        
        # Sincronizar árbol en memoria
        recargar_arbol_medicamentos()
        return jsonify({'success': True})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/medicamentos/cambiar-estado', methods=['POST'])
@login_required
def api_medicamento_cambiar_estado():
    try:
        if session.get('rol') != 'ADMIN':
            return jsonify({'success': False, 'error': 'Acceso denegado'}), 403
        data = request.get_json(silent=True) or request.form or {}
        id_med = data.get('id_medicamento')
        activo = 1 if data.get('activo') else 0
        db.execute_update("UPDATE medicamento SET activo=%s WHERE id_medicamento=%s", (activo, id_med))
        
        # Sincronizar árbol en memoria
        recargar_arbol_medicamentos()
        return jsonify({'success': True})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/medicamentos/stock/<int:id_med>')
@login_required
def api_medicamento_stock(id_med):
    try:
        stock = db.execute_query("""
            SELECT s.id_sucursal, s.nombre AS sucursal, 
                   COALESCE(i.stock_actual, 0) AS cantidad, 
                   COALESCE(i.stock_minimo, 5) AS stock_minimo, 
                   i.ubicacion_almacen AS ubicacion
            FROM sucursal s
            LEFT JOIN inventario i ON s.id_sucursal = i.id_sucursal AND i.id_medicamento = %s
            ORDER BY s.nombre
        """, (id_med,)) or []
        return jsonify({'success': True, 'stock': stock})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/medicamentos/guardar-stock', methods=['POST'])
@login_required
def api_medicamento_guardar_stock():
    try:
        if session.get('rol') != 'ADMIN':
            return jsonify({'success': False, 'error': 'Acceso denegado'}), 403
        data = request.get_json() or {}
        id_med = data.get('id_medicamento')
        stocks = data.get('stocks', [])
        
        if not id_med:
            return jsonify({'success': False, 'error': 'ID de medicamento es requerido'}), 400
            
        for s in stocks:
            id_sucursal = s.get('id_sucursal')
            stock_actual = s.get('stock_actual', 0)
            stock_minimo = s.get('stock_minimo', 5)
            ubicacion = s.get('ubicacion', '')
            
            db.execute_update("""
                INSERT INTO inventario (id_sucursal, id_medicamento, stock_actual, stock_minimo, ubicacion_almacen)
                VALUES (%s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE stock_actual = %s, stock_minimo = %s, ubicacion_almacen = %s
            """, (id_sucursal, id_med, stock_actual, stock_minimo, ubicacion,
                  stock_actual, stock_minimo, ubicacion))
                  
        recargar_arbol_medicamentos()
        return jsonify({'success': True})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


# ======================================================
# API — INVENTARIO (ajustes manuales)
# ======================================================

@app.route('/api/inventario/ajustar', methods=['POST'])
@login_required
def api_inventario_ajustar():
    try:
        if session.get('rol') not in ['ADMIN', 'FARMACEUTICO']:
            return jsonify({'success': False, 'error': 'Acceso denegado'}), 403
        data        = request.get_json() or {}
        id_sucursal = data.get('id_sucursal')
        id_med      = data.get('id_medicamento')
        cantidad    = int(data.get('cantidad', 0))
        tipo        = data.get('tipo', 'AJUSTE')  # ENTRADA | SALIDA | AJUSTE
        motivo      = data.get('motivo', 'Ajuste manual')

        if tipo == 'ENTRADA':
            db.execute_update("""
                INSERT INTO inventario (id_sucursal, id_medicamento, stock_actual, stock_minimo)
                VALUES (%s, %s, %s, 5)
                ON DUPLICATE KEY UPDATE stock_actual = stock_actual + %s
            """, (id_sucursal, id_med, cantidad, cantidad))
        elif tipo == 'SALIDA':
            db.execute_update("""
                UPDATE inventario SET stock_actual = GREATEST(0, stock_actual - %s)
                WHERE id_sucursal=%s AND id_medicamento=%s
            """, (cantidad, id_sucursal, id_med))
        elif tipo == 'AJUSTE':
            db.execute_update("""
                INSERT INTO inventario (id_sucursal, id_medicamento, stock_actual, stock_minimo)
                VALUES (%s, %s, %s, 5)
                ON DUPLICATE KEY UPDATE stock_actual = %s
            """, (id_sucursal, id_med, cantidad, cantidad))

        # Registrar en movimiento_inventario
        db.execute_insert("""
            INSERT INTO movimiento_inventario (id_sucursal, id_medicamento, tipo, cantidad, motivo, id_usuario)
            VALUES (%s, %s, %s, %s, %s, %s)
        """, (id_sucursal, id_med, tipo, abs(cantidad), motivo, session.get('user_id')))

        recargar_arbol_medicamentos()
        return jsonify({'success': True})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/inventario/transferir', methods=['POST'])
@login_required
def api_inventario_transferir():
    try:
        if session.get('rol') not in ['ADMIN', 'FARMACEUTICO']:
            return jsonify({'success': False, 'error': 'Acceso denegado'}), 403
            
        data = request.get_json() or {}
        id_med = data.get('id_medicamento')
        id_origen = data.get('id_sucursal_origen')
        id_destino = data.get('id_sucursal_destino')
        cantidad = int(data.get('cantidad', 0))
        motivo = data.get('motivo', 'Transferencia de stock')
        
        if not all([id_med, id_origen, id_destino]) or cantidad <= 0:
            return jsonify({'success': False, 'error': 'Datos inválidos o cantidad menor a 1'}), 400
            
        # Verificar stock origen
        origen_row = db.execute_query("""
            SELECT stock_actual FROM inventario 
            WHERE id_sucursal = %s AND id_medicamento = %s
        """, (id_origen, id_med))
        
        if not origen_row or origen_row[0]['stock_actual'] < cantidad:
            return jsonify({'success': False, 'error': 'Stock insuficiente en la sucursal de origen'}), 400
            
        # Descontar stock origen
        db.execute_update("""
            UPDATE inventario SET stock_actual = stock_actual - %s 
            WHERE id_sucursal = %s AND id_medicamento = %s
        """, (cantidad, id_origen, id_med))
        
        # Aumentar stock destino
        db.execute_update("""
            INSERT INTO inventario (id_sucursal, id_medicamento, stock_actual, stock_minimo)
            VALUES (%s, %s, %s, 5)
            ON DUPLICATE KEY UPDATE stock_actual = stock_actual + %s
        """, (id_destino, id_med, cantidad, cantidad))
        
        # Registrar movimientos
        db.execute_insert("""
            INSERT INTO movimiento_inventario (id_sucursal, id_medicamento, tipo, cantidad, motivo, id_usuario)
            VALUES (%s, %s, 'SALIDA', %s, %s, %s)
        """, (id_origen, id_med, cantidad, f"Transferencia a sucursal {id_destino}: {motivo}", session.get('user_id')))
        
        db.execute_insert("""
            INSERT INTO movimiento_inventario (id_sucursal, id_medicamento, tipo, cantidad, motivo, id_usuario)
            VALUES (%s, %s, 'ENTRADA', %s, %s, %s)
        """, (id_destino, id_med, cantidad, f"Transferencia desde sucursal {id_origen}: {motivo}", session.get('user_id')))
        
        recargar_arbol_medicamentos()
        return jsonify({'success': True})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


# ======================================================
# API — VENTAS (registro manual)
# ======================================================

@app.route('/api/ventas/crear', methods=['POST'])
@login_required
def api_venta_crear():
    try:
        if session.get('rol') not in ['ADMIN', 'CAJERO']:
            return jsonify({'success': False, 'error': 'Acceso denegado'}), 403
        data        = request.get_json() or {}
        id_sucursal = data.get('id_sucursal')
        id_cliente  = data.get('id_cliente') or None
        productos   = data.get('productos', [])

        if not id_sucursal or not productos:
            return jsonify({'success': False, 'error': 'Faltan datos requeridos'}), 400

        total = sum(float(p['precio_unitario']) * int(p['cantidad']) for p in productos)
        venta_id = db.execute_insert("""
            INSERT INTO venta (id_sucursal, id_cliente, id_usuario, total)
            VALUES (%s, %s, %s, %s)
        """, (id_sucursal, id_cliente, session.get('user_id'), total))

        for p in productos:
            sub = float(p['precio_unitario']) * int(p['cantidad'])
            db.execute_insert("""
                INSERT INTO detalle_venta (id_venta, id_medicamento, cantidad, precio_unitario, subtotal)
                VALUES (%s, %s, %s, %s, %s)
            """, (venta_id, p['id_medicamento'], p['cantidad'], p['precio_unitario'], sub))

        return jsonify({'success': True, 'id_venta': venta_id, 'total': total})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


# ======================================================
# API — FAVORITOS
# ======================================================

@app.route('/api/favoritos/toggle', methods=['POST'])
@login_required
def api_favorito_toggle():
    try:
        if session.get('tipo_usuario') != 'cliente':
            return jsonify({'success': False, 'error': 'Solo clientes'}), 403
        data   = request.get_json() or {}
        id_med = data.get('id_medicamento')
        cli_id = session['cliente_id']

        existe = db.execute_query(
            "SELECT id_favorito FROM favoritos WHERE id_cliente=%s AND id_medicamento=%s",
            (cli_id, id_med)
        )
        if existe:
            db.execute_delete("DELETE FROM favoritos WHERE id_cliente=%s AND id_medicamento=%s",
                              (cli_id, id_med))
            return jsonify({'success': True, 'estado': 'eliminado'})
        else:
            db.execute_insert("INSERT INTO favoritos (id_cliente, id_medicamento) VALUES (%s,%s)",
                              (cli_id, id_med))
            return jsonify({'success': True, 'estado': 'agregado'})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/favoritos/eliminar', methods=['POST'])
@login_required
def api_favorito_eliminar():
    try:
        if session.get('tipo_usuario') != 'cliente':
            return jsonify({'success': False, 'error': 'Solo clientes'}), 403
        data   = request.get_json(silent=True) or {}
        id_med = data.get('producto_id')
        cli_id = session['cliente_id']

        db.execute_delete("DELETE FROM favoritos WHERE id_cliente=%s AND id_medicamento=%s",
                          (cli_id, id_med))
        return jsonify({'success': True})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


# ======================================================
# EJECUCIÓN
# ======================================================

if __name__ == '__main__':
    print("""
    ╔══════════════════════════════════════════════════════════════╗
    ║   🏥 FARMACIAS BOLIVIA v2.0 — SISTEMA DE GESTIÓN INTEGRAL   ║
    ║   📍 http://localhost:5000                                   ║
    ║   🔐 ADMIN001 | FARM001 (contraseña en BD)                  ║
    ╚══════════════════════════════════════════════════════════════╝
    """)
    app.run(debug=True, host='0.0.0.0', port=5000)