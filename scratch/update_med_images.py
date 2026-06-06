# scratch/update_med_images.py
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

print("Actualizando imagen_url de medicamentos en la base de datos...")
for nombre, img_name in updates.items():
    db.execute_update(
        "UPDATE medicamentos SET imagen_url = %s WHERE nombre_comercial = %s",
        (img_name, nombre)
    )
    print(f"✅ {nombre} -> {img_name}")

print("\n¡Actualización completada!")
