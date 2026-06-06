import sys
import os
import random

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from utils.conexion import get_db

def update_db():
    db = get_db()
    if not db.connection:
        print("Error: No connection")
        return

    try:
        # Check if column exists
        check_query = """
            SELECT COUNT(*) as count 
            FROM INFORMATION_SCHEMA.COLUMNS 
            WHERE TABLE_SCHEMA = DATABASE() 
              AND TABLE_NAME = 'medicamentos' 
              AND COLUMN_NAME = 'categoria'
        """
        result = db.execute_query(check_query)
        if result and result[0]['count'] == 0:
            print("Adding categoria and en_oferta columns...")
            alter_query = """
                ALTER TABLE medicamentos
                ADD COLUMN categoria varchar(100) DEFAULT 'Medicamentos',
                ADD COLUMN en_oferta tinyint(1) DEFAULT 0
            """
            db.execute_update(alter_query)
            print("Columns added successfully.")
            
            # Randomly assign categories and offers to simulate a real DB
            print("Assigning categories and offers to existing products...")
            medicamentos_list = db.execute_query("SELECT id_medicamento, nombre_comercial FROM medicamentos")
            
            categorias = ['Medicamentos', 'Bebés', 'Belleza', 'Higiene', 'Suplementos']
            
            for m in medicamentos_list:
                cat = 'Medicamentos'
                nombre = m['nombre_comercial'].lower()
                if 'crema' in nombre or 'protector' in nombre:
                    cat = 'Belleza'
                elif 'vitamina' in nombre or 'suplemento' in nombre:
                    cat = 'Suplementos'
                elif 'pañal' in nombre or 'bebé' in nombre:
                    cat = 'Bebés'
                elif 'shampoo' in nombre or 'jabón' in nombre:
                    cat = 'Higiene'
                else:
                    cat = random.choice(categorias)
                
                en_oferta = 1 if random.random() < 0.2 else 0
                
                db.execute_update(
                    "UPDATE medicamentos SET categoria = %s, en_oferta = %s WHERE id_medicamento = %s",
                    (cat, en_oferta, m['id_medicamento'])
                )
            
            print("Categorization complete.")
        else:
            print("Columns already exist.")

    except Exception as e:
        print(f"Error updating DB: {e}")

if __name__ == "__main__":
    update_db()
