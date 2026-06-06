# scratch/test_catalogo.py
import sys
import os

# Add parent dir to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import app

client = app.test_client()

print("Enviando petición de prueba a /cliente/catalogo...")
try:
    response = client.get('/cliente/catalogo')
    print("Código de respuesta:", response.status_code)
    if response.status_code != 200:
        print("Error en el renderizado. Cuerpo de respuesta:")
        print(response.data.decode('utf-8')[:2000])
    else:
        print("✅ ¡El catálogo se renderizó perfectamente (200 OK)!")
        html = response.data.decode('utf-8')
        print("\nBuscando rutas de imágenes renderizadas en el HTML...")
        lines = html.split('\n')
        found = False
        for line in lines:
            if 'static/img/' in line or 'catalog-product-img' in line:
                print("Línea renderizada:", line.strip())
                found = True
        if not found:
            print("⚠️ No se encontró ninguna ruta de imagen con 'static/img/' en el HTML.")
except Exception as e:
    import traceback
    print("❌ Excepción capturada:")
    traceback.print_exc()
