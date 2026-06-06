# scratch/execute_sql.py
import mysql.connector
import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import Config

def execute_sql_file(filename):
    print(f"Connecting to database {Config.MYSQL_DATABASE}...")
    try:
        conn = mysql.connector.connect(
            host=Config.MYSQL_HOST,
            user=Config.MYSQL_USER,
            password=Config.MYSQL_PASSWORD,
            database=Config.MYSQL_DATABASE,
            port=Config.MYSQL_PORT,
            autocommit=True,
            use_pure=True
        )
        cursor = conn.cursor()
        print("Connected! Reading SQL file...")
        
        with open(filename, 'r', encoding='utf-8') as f:
            sql_content = f.read()
            
        # Split statements, handling basic comments and empty statements
        statements = []
        current_statement = []
        for line in sql_content.splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith('--') or stripped.startswith('#'):
                continue
            current_statement.append(line)
            if stripped.endswith(';'):
                statements.append('\n'.join(current_statement))
                current_statement = []
        
        print(f"Found {len(statements)} statements to execute.")
        for i, stmt in enumerate(statements, 1):
            print(f"Executing statement {i}/{len(statements)}...")
            try:
                cursor.execute(stmt)
                # If there are results (e.g. from SELECT or SHOW), consume them
                while cursor.nextset():
                    pass
                print(f"Statement {i} executed successfully.")
            except mysql.connector.Error as err:
                print(f"Error in statement {i}: {err}")
                print(f"Statement was:\n{stmt}\n")
                
        cursor.close()
        conn.close()
        print("Done!")
    except Exception as e:
        print(f"An error occurred: {e}")

if __name__ == "__main__":
    sql_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "database_corregida.sql")
    execute_sql_file(sql_path)
