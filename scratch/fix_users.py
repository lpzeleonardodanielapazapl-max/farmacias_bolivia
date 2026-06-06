# scratch/fix_users.py
import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from utils.conexion import db

def run_fixes():
    # Let's inspect the users first
    users = db.execute_query("SELECT * FROM usuario")
    print("Before update:")
    for u in users:
        print(u)
        
    print("\nUpdating table...")
    # Perform update unconditionally to fill missing values
    rows_affected = db.execute_update("""
        UPDATE usuario 
        SET ci = nombre_usuario,
            nombre = nombre_usuario,
            apellido_paterno = '',
            password_hash = contrasena
    """)
    print(f"Rows affected: {rows_affected}")
    
    # Check after update
    users = db.execute_query("SELECT * FROM usuario")
    print("\nAfter update:")
    for u in users:
        print(u)

if __name__ == "__main__":
    run_fixes()
