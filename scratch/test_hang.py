import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app import app, db
from flask import session as flask_session

with app.test_client() as client:
    with client.session_transaction() as sess:
        sess['logged_in'] = True
        sess['tipo_usuario'] = 'cliente'
        sess['rol'] = 'CLIENTE'
        sess['user_id'] = 2
        sess['cliente_nombre'] = 'Cliente Test'

    # Request catalogo
    response = client.get('/cliente/catalogo')
    print("Status code:", response.status_code)
    # Check if it returns HTML successfully
    if response.status_code == 200:
        print("Success! HTML length:", len(response.data))
    else:
        print("Error/Redirect:", response.status_code)
        if response.status_code == 302:
            print("Redirect to:", response.headers.get('Location'))
