# scratch/test_queries.py
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import app, db

print("=== PROBANDO TODAS LAS CONSULTAS DE LA APLICACIÓN ===")

with app.test_request_context('/'):
    # Esto disparará el hook before_request de inicializar_sistema
    print("\n1. Disparando inicialización del sistema...")
    app.preprocess_request()
    print("✅ Inicialización completada sin errores.")

    print("\n2. Probando consultas manuales para verificar que no haya referencias obsoletas...")
    
    # Probar consulta de medicamentos
    try:
        meds = db.execute_query("SELECT COUNT(*) AS c FROM medicamento")
        print(f"   - Medicamentos en la tabla: {meds[0]['c']}")
    except Exception as e:
        print(f"   ❌ Error al consultar medicamento: {e}")
        
    # Probar consulta de inventario
    try:
        inv = db.execute_query("SELECT COUNT(*) AS c FROM inventario")
        print(f"   - Inventarios en la tabla: {inv[0]['c']}")
    except Exception as e:
        print(f"   ❌ Error al consultar inventario: {e}")

    # Probar consulta de usuarios
    try:
        usr = db.execute_query("SELECT COUNT(*) AS c FROM usuario")
        print(f"   - Usuarios en la tabla: {usr[0]['c']}")
    except Exception as e:
        print(f"   ❌ Error al consultar usuario: {e}")

    # Probar consulta de clientes
    try:
        cli = db.execute_query("SELECT COUNT(*) AS c FROM cliente")
        print(f"   - Clientes en la tabla: {cli[0]['c']}")
    except Exception as e:
        print(f"   ❌ Error al consultar cliente: {e}")

    # Probar consulta de pedidos
    try:
        ped = db.execute_query("SELECT COUNT(*) AS c FROM pedido")
        print(f"   - Pedidos en la tabla: {ped[0]['c']}")
    except Exception as e:
        print(f"   ❌ Error al consultar pedido: {e}")

print("\n=== PRUEBA DE CONSULTAS COMPLETADA ===")
