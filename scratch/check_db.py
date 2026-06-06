import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from utils.conexion import get_db

def check_db():
    db = get_db()
    if not db.connection:
        print("Error: No connection")
        return

    tables = db.execute_query("SHOW TABLES")
    print("Tables in DB:", tables)

if __name__ == "__main__":
    check_db()
