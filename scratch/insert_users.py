# scratch/insert_users.py
import sys
import os
import bcrypt

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from utils.conexion import db

def hash_pw(password):
    return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')

def run():
    print("Connecting to database...")
    
    # 1. Update existing users with valid password hashes
    print("Updating existing users...")
    admin_central_hash = hash_pw("admin123")
    db.execute_update("""
        UPDATE usuario 
        SET contrasena = %s, password_hash = %s, ci = 'admin_central', nombre = 'Admin Central', apellido_paterno = 'Central', activo = 1
        WHERE nombre_usuario = 'admin_central'
    """, (admin_central_hash, admin_central_hash))
    
    farmacia_sopocachi_hash = hash_pw("admin123")
    db.execute_update("""
        UPDATE usuario 
        SET contrasena = %s, password_hash = %s, ci = 'farm_sopocachi', nombre = 'Farmacia Sopocachi', apellido_paterno = 'Sopocachi', activo = 1
        WHERE nombre_usuario = 'farmacia_sopocachi'
    """, (farmacia_sopocachi_hash, farmacia_sopocachi_hash))
    
    admin_plano_hash = hash_pw("Admin2026!")
    db.execute_update("""
        UPDATE usuario 
        SET contrasena = %s, password_hash = %s, ci = 'admin_plano', nombre = 'Admin Plano', apellido_paterno = 'Plano', activo = 1
        WHERE nombre_usuario = 'admin_plano'
    """, (admin_plano_hash, admin_plano_hash))
    
    farma_plano_hash = hash_pw("Farma2026!")
    db.execute_update("""
        UPDATE usuario 
        SET contrasena = %s, password_hash = %s, ci = 'farma_plano', nombre = 'Farma Plano', apellido_paterno = 'Plano', activo = 1
        WHERE nombre_usuario = 'farma_plano'
    """, (farma_plano_hash, farma_plano_hash))

    # 2. Insert missing expected users from the banner
    default_users = [
        {
            'nombre_usuario': 'ADMIN001',
            'rol': 'ADMIN',
            'password': 'admin123',
            'ci': 'ADMIN001',
            'nombre': 'Administrador',
            'apellido_paterno': 'Central',
            'id_sucursal': None
        },
        {
            'nombre_usuario': 'FARM001',
            'rol': 'FARMACEUTICO',
            'password': 'admin123',
            'ci': 'FARM001',
            'nombre': 'Ana',
            'apellido_paterno': 'Flores',
            'id_sucursal': 1
        },
        {
            'nombre_usuario': 'FARM002',
            'rol': 'FARMACEUTICO',
            'password': 'admin123',
            'ci': 'FARM002',
            'nombre': 'Pedro',
            'apellido_paterno': 'Torrez',
            'id_sucursal': 2
        },
        {
            'nombre_usuario': 'CAJA001',
            'rol': 'CAJERO',
            'password': 'admin123',
            'ci': 'CAJA001',
            'nombre': 'Laura',
            'apellido_paterno': 'Quispe',
            'id_sucursal': 1
        },
        {
            'nombre_usuario': '1234567890',
            'rol': 'ADMIN',
            'password': '12345',
            'ci': '1234567890',
            'nombre': 'Leonardo',
            'apellido_paterno': 'Admin',
            'id_sucursal': None
        }
    ]
    
    print("Inserting default users...")
    for u in default_users:
        # Check if already exists
        exists = db.execute_query("SELECT id_usuario FROM usuario WHERE nombre_usuario = %s", (u['nombre_usuario'],))
        h = hash_pw(u['password'])
        if exists:
            db.execute_update("""
                UPDATE usuario 
                SET contrasena = %s, password_hash = %s, rol = %s, ci = %s, nombre = %s, apellido_paterno = %s, id_sucursal = %s, activo = 1
                WHERE nombre_usuario = %s
            """, (h, h, u['rol'], u['ci'], u['nombre'], u['apellido_paterno'], u['id_sucursal'], u['nombre_usuario']))
            print(f"Updated user: {u['nombre_usuario']}")
        else:
            db.execute_insert("""
                INSERT INTO usuario (nombre_usuario, contrasena, rol, id_sucursal, ci, nombre, apellido_paterno, password_hash, activo)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 1)
            """, (u['nombre_usuario'], h, u['rol'], u['id_sucursal'], u['ci'], u['nombre'], u['apellido_paterno'], h))
            print(f"Inserted user: {u['nombre_usuario']}")

    print("Checking current users on database...")
    users = db.execute_query("SELECT id_usuario, nombre_usuario, rol, ci, nombre, contrasena FROM usuario")
    for u in users:
        print(u)
    print("Done!")

if __name__ == "__main__":
    run()
