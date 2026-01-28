import sys
import json
import urllib.request
import urllib.error
import http.server
import os
import math
from urllib.parse import urlparse, parse_qs




x=0
y=0
alpha=0

class GestionnaireRequetes(http.server.SimpleHTTPRequestHandler):
    def _set_headers(self, code):
        self.send_response(code)
        self.end_headers()

    def do_GET(self):
        global x,y,alpha
        if self.path == '/' or self.path.startswith('/index'):
            try:
                fname = 'index.html' if os.path.exists('index.html') else 'html_manuel_seul.html'
                with open(fname, 'rb') as file:
                    self._set_headers(200)
                    self.wfile.write(file.read())
            except: self.send_error(404)

        # API STATUS (C'est ici que l'interface récupère X et Y)
        elif self.path.startswith('/status/robot'):
            status = {
                "mode": "/",
                # On envoie la position actuelle (mise à jour par le thread odométrie)
                "pos": {"x": int(x), "y": int(y), "angle": int(math.degrees(alpha))%360},
            }
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(status).encode('utf-8'))
        else:
            self.send_error(404)

    def do_POST(self):
        global x,y,alpha
        if self.path.startswith('/status/robot'):

            try:
                # 1️⃣ Lire la taille du body
                content_length = int(self.headers.get('Content-Length', 0))

                # 2️⃣ Lire le body
                body = self.rfile.read(content_length)

                # 3️⃣ Décoder le JSON
                data = json.loads(body.decode('utf-8'))

                # 4️⃣ Récupérer les champs
                x = data.get("x")
                y = data.get("y")
                alpha = data.get("alpha")
                
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(b'{"status":"ok"}')

            except Exception as e:
                print(f"Erreur POST: {e}")
                self.send_error(500)
        else:
            self.send_error(404)

    
        


    



mon_gestionnaire = GestionnaireRequetes
server = http.server.HTTPServer(("", 8000), GestionnaireRequetes)
print(f"Serveur prêt sur port {8000}")

try:
    server.serve_forever()
except KeyboardInterrupt:
    print("Arrêt.")
    server.server_close()