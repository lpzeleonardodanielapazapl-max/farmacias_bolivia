# scratch/update_all_dbs.py
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils.conexion import db

updates = {
    "Paracetamol": "para.png",
    "Ibuprofeno": "ibu.png",
    "Amoxicilina": "amox.png",
    "Aspirina": "aspi.png",
    "Amoxicilina + Ácido Clavulánico": "amclav.png",
    "Loratadina": "lora.png",
    "Omeprazol": "ome.png",
    "Diclofenaco": "diclo.png",
    "Azitromicina": "azitro.png",
    "Metformina": "meta.png",
    "Losartan": "losa.png",
    "Salbutamol": "salbu.png",
    "Vitamina C": "vitc.png",
    "Clonazepam": "clona.png",
    "Insulina NPH": "insu.png"
}

databases = ["farmacias_bolivia", "farmacias_bolivia_corregida"]
tables = ["medicamento", "medicamentos"]

for db_name in databases:
    print(f"\n======== PROCESANDO BASE DE DATOS: {db_name} ========")
    try:
        db.execute_update(f"USE {db_name}")
    except Exception as e:
        print(f"❌ No se pudo usar {db_name}: {e}")
        continue
    
    for table_name in tables:
        # Check if table exists
        exists = db.execute_query(f"SHOW TABLES LIKE '{table_name}'")
        if not exists:
            print(f"➖ La tabla '{table_name}' no existe en '{db_name}'.")
            continue
            
        print(f"🔍 Actualizando tabla '{table_name}' en '{db_name}'...")
        for nombre, img_name in updates.items():
            try:
                db.execute_update(
                    f"UPDATE {table_name} SET imagen_url = %s WHERE nombre_comercial = %s",
                    (img_name, nombre)
                )
                print(f"   ✅ {nombre} -> {img_name}")
            except Exception as e:
                print(f"   ❌ Error al actualizar {nombre} en '{table_name}': {e}")

print("\n¡Proceso de actualización universal terminado!")
