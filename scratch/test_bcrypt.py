# scratch/test_bcrypt.py
import sys
import os
import bcrypt

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from utils.conexion import db

def test():
    users = db.execute_query("SELECT nombre_usuario, contrasena FROM usuario")
    for u in users:
        print(f"User: {u['nombre_usuario']}")
        print(f"  Contrasena: {u['contrasena']}")
        try:
            # Let's see if checkpw accepts it
            res = bcrypt.checkpw(b"admin123", u['contrasena'].encode('utf-8'))
            print(f"  Check with 'admin123': {res}")
        except Exception as e:
            print(f"  Check failed: {e}")

if __name__ == "__main__":
    test()
