# scratch/list_meds.py
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils.conexion import db

meds = db.execute_query("SELECT id_medicamento, nombre_comercial, nombre_generico, imagen_url FROM medicamentos")
print(f"{'ID':<4} | {'Nombre Comercial':<30} | {'Nombre Genérico':<25} | {'Imagen URL':<20}")
print("-" * 90)
for m in meds:
    print(f"{m['id_medicamento']:<4} | {m['nombre_comercial']:<30} | {m['nombre_generico'] or '':<25} | {m['imagen_url'] or '':<20}")
