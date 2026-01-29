import http.server
from urllib.parse import urlparse, parse_qs
import threading
import time
import json
import requests
import math
import os
from urllib import request, error
import control_deplacement.controller
import control_deplacement.controle_deplacement
import Caméra.position_class
from wattmetre.charge_repos import BatteryChargeEstimator

# ==============================================================================
# 1. CONFIGURATION & ETAT
# ==============================================================================

SERVER_PORT = 8000
API_URL = "http://proj103.r2.enst.fr/api"

SERVER_URL = "http://137.194.173.54:8000/status/robot"
TIMEOUT = 3

# État du mode (Sécurité)
current_mode = "manuel" # 'manuel' ou 'auto'
current_targets = []    # Liste des drapeaux à trouver

# État batterie (SoC)
battery_estimator = None
soc_pourcent = None

# --- INITIALISATION MOTEURS & CAMÉRA ---

i2c_bus = 8
c = control_deplacement.controller.Controller(i2c_bus)
ctrl = control_deplacement.controle_deplacement.Controle_deplacement(c)
cam = Caméra.position_class.get_camera()

################################INITIALISATION POSITION DEPART
x=0
y=0
alpha=0

Dico_com = {"coo" : (x,y), "balises_reperees" : {}, "balise_valide" : False, "cycle_fini": False, "Chef" : False}

# Vitesses
DEFAULT_MOTOR_SPEED_MOVE = 30
DEFAULT_MOTOR_SPEED_TURN = 30

# Tes points de passage
Points = { "A": (40, 90), "B": (90, 40), "C": (90, -40), "D": (40, -90), "E": (-40, -90), "F": (-90, -40), "G": (-90, 40), "H": (-40, 90)}

# Balises (pour recalage éventuel)
LANDMARKS = { 2: (150, 0), 1: (0, 150), 3: (0, -150), 4: (-150, 0) }

# ==============================================================================
# 2. FONCTIONS DE NAVIGATION
# ==============================================================================

# send_post() fonctionne bien mais le serveur n'est pas encore ouvert
def send_post(url):
    try:
        # Timeout court pour ne pas bloquer le robot
        requests.post(url, timeout=0.2)
    except Exception as e:
        print(f"Erreur requête: {e}")

# envoyer_requette() fonctionne bien
def envoyer_requette(x_new, y_new):
    print(f"j'envoie requette : http://proj103.r2.enst.fr/api/pos?x={x_new}&y={y_new}")
    send_post(f"http://proj103.r2.enst.fr/api/pos?x={x_new}&y={y_new}")

def update_targets():
    """ Récupère la liste des drapeaux à trouver """
    global current_targets
    try:
        r = requests.get(f"{API_URL}/list", timeout=1)
        if r.status_code == 200:
            current_targets = r.json().get('markers', [])
            print(f"[API] Cibles : {current_targets}")
            return True
    except Exception as e:
        print(f"Erreur API List: {e}")
    return False



def goto(a,b):
    global x, y, alpha

    while a - 5 < x < a + 5 and b - 5 < y < b + 5:
        d = math.sqrt((a-x)**2 + (b-y)**2)

        if b - y < 0 :
            target_angle = -(math.acos((a-x)/d))
        else :  
            target_angle = math.acos((a-x)/d)

        if target_angle != alpha:
            t = threading.Thread(target = ctrl.tourner, args = (target_angle - alpha, DEFAULT_MOTOR_SPEED_TURN))
            t.start()
            while t.is_alive():
                envoyer_requette(x, y)
                time.sleep(1)
            alpha = target_angle

        dx = 7.5 * math.cos(alpha)
        dy = 7.5 * math.sin(alpha)

        t = threading.Thread(target = ctrl.deplacer, args = (d, 100))
        t.start()

        while t.is_alive():
            envoyer_requette(x, y)
            time.sleep(1)
            x = x + dx
            y = y + dy

        
    
def reperage():
    global x,y,alpha
    """ Tourne sur soi-même pour se recaler sur une balise connue """
    print("[REPERAGE1] Recalage vers 1...")
    if not ctrl: 
        return 
    start = time.time()

    mid, cx, cy, calpha, _ = cam.detect_position() # (id, x, y, alpha, zone)
    ctrl.tourner_droite(20)
    while time.time() - start < 50: # Max 50s de recherche
        print(f"[REPERAGE1] id detecte : {mid}") # id=-1 si aucune balise detectee
        if mid in [1,2,3,4]:
            print(f"[REPERAGE1] Recalé sur balise {mid}")
            print(f"[REPERAGE1] x={cx} y={cy} alpha={calpha}")
            envoyer_requette(cx, cy) # Mise à jour officielle
            break

    ctrl.stop()
    x = cx
    y = cy
    alpha = calpha
    #envoi de la position au serveur

    payload = {
        "x": x,
        "y": y,
        "alpha": alpha
    }

    data = json.dumps(payload).encode("utf-8")

    req = request.Request(
        SERVER_URL,
        data=data,
        headers={
            "Content-Type": "application/json",
            "Content-Length": str(len(data))
        },
        method="POST"
    )

    try:
        with request.urlopen(req, timeout=TIMEOUT) as response:
            pass
    except error.HTTPError as e:
        pass
    except error.URLError as e:
        pass
        
    return cx,cy,calpha


def code_auto():
    global x, y, alpha, current_mode

    ctrl.deplacer(0.75, DEFAULT_MOTOR_SPEED_MOVE)
    reperage()  # Il faudra aussi que l'on repère les balises à cette étapes pour les envoyers au robot maître
    Dico_com["coo"] = (x, y)
    Dico_com["cycle_fini"] = True

    while current_mode == "auto":
        dest = []# Une valeur entre 0 et 15 donnant la zone où se trouve la balise à capturer
        Dico_com["cycle_fini"] = False

        zone = dest[1] // 2
        i_o = dest[1] % 2

        if zone == 0:
            goto(Points["A"])
            zone = "A"
        elif zone == 1:
            goto(Points["B"])
            zone = "B"
        elif zone == 2:
            goto(Points["C"])
            zone = "C"
        elif zone == 3:
            goto(Points["D"])
            zone = "D"
        elif zone == 4:
            goto(Points["E"])
            zone = "E"
        elif zone == 5:
            goto(Points["F"]) 
            zone = "F" 
        elif zone == 6:
            goto(Points["G"])  
            zone = "G"
        elif zone == 7:
            goto(Points["H"])
            zone = "H"

        if i_o == 0:
            if y*x > 0:
                d_alpha = math.atan2(y, x) - math.pi - alpha
            if y*x < 0:
                d_alpha = math.atan2(y, x) + math.pi - alpha
        else : 
            d_alpha = math.atan2(y, x) - alpha
        ctrl.tourner(d_alpha, DEFAULT_MOTOR_SPEED_TURN)
        alpha = math.atan2(y, x)

        distance, seen_id = cam.distance_and_id_balise()
        if distance >= 0 and seen_id == dest[0]:
            Capture_drapeau(distance, seen_id, zone, i_o)
            Dico_com["balise_valide"] = True
        Dico_com["cycle_fini"] = True


def Capture_drapeau(dist, id, zone, i_o):
    ctrl.deplacer(dist - 25, DEFAULT_MOTOR_SPEED_MOVE)
    ctrl.danser(DEFAULT_MOTOR_SPEED_TURN)
    print(f"[Auto] Capture drapeau {id}")
    send_post(f"{API_URL}/marker?id={id}&sector={zone}&inner={i_o}")
    ctrl.deplacer(25 - dist, DEFAULT_MOTOR_SPEED_MOVE)

def race_mode():
    r = threading.Thread(target = ctrl.avancer, args = (100))  # avancer a vitesse 100
    r.start()



def thread_auto_loop():
    """ Thread qui lance le code auto QUAND on passe en mode 'auto' """
    global current_mode
    last_run_mode = "manuel"

    while True:
        time.sleep(0.5)
        # On lance le code auto SEULEMENT si on passe en mode 'auto'
        if current_mode == "auto" and last_run_mode == "manuel":
            try:
                code_auto()
            except Exception as e:
                print(f"[Auto] Erreur : {e}")
                current_mode = "manuel" # Retour sécurité

        last_run_mode = current_mode



# ==============================================================================
# 5. SERVEUR HTTP (Sécurisé)
# ==============================================================================

class GestionnaireRequetes(http.server.SimpleHTTPRequestHandler):
    def _set_headers(self, code):
        self.send_response(code)
        self.end_headers()

    def do_GET(self):
        global x,y,alpha, soc_pourcent
        if self.path == '/' or self.path.startswith('/index'):
            try:
                fname = 'logique_controle/index.html' if os.path.exists('logique_controle/index.html') else 'html_manuel_seul.html'
                with open(fname, 'rb') as file:
                    self._set_headers(200)
                    self.wfile.write(file.read())
            except: self.send_error(404)

        # API STATUS (C'est ici que l'interface récupère X et Y)
        elif self.path.startswith('/status/robot'):
            status = {
                "mode": current_mode,
                # On envoie la position actuelle (mise à jour par le thread odométrie)
                "pos": {"x": int(x), "y": int(y), "angle": int(math.degrees(alpha))%360},
                "soc_pourcent": soc_pourcent,
            }
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(status).encode('utf-8'))
        else:
            self.send_error(404)

    def do_POST(self):
        global current_mode
        global x,y,alpha

        if self.path.startswith('/status/robot'):

            try:
                content_length = int(self.headers.get('Content-Length', 0))
                body = self.rfile.read(content_length)
                data = json.loads(body.decode('utf-8'))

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

        if self.path.startswith('/commandes'):
            try:
                query = parse_qs(urlparse(self.path).query)
                cmd_type = query.get('type', [''])[0]

                # --- CHANGEMENT DE MODE ---
                if cmd_type == "auto":
                    current_mode = "auto"
                    print(">>> PASSAGE AUTO <<<")
                    self._set_headers(200)
                    return

                if cmd_type == "manuel":
                    current_mode = "manuel"
                    print(">>> PASSAGE MANUEL <<<")
                    if ctrl: ctrl.stop()
                    self._set_headers(200)
                    return

                # --- SECURITE : Si Auto actif, on ignore les commandes manuelles ---
                if current_mode == "auto":
                    self._set_headers(200)
                    return

                # --- EXECUTION MOTEUR (Seulement en Manuel) ---
                if not ctrl:
                    self._set_headers(200); return

                # Lecture vitesse
                try: speed = 50
                except: speed = DEFAULT_MOTOR_SPEED_MOVE

                if cmd_type == "avancer": ctrl.avancer(speed)
                elif cmd_type == "reculer": ctrl.reculer(speed)
                elif cmd_type == "gauche": ctrl.tourner_gauche(DEFAULT_MOTOR_SPEED_TURN)
                elif cmd_type == "droite": ctrl.tourner_droite(DEFAULT_MOTOR_SPEED_TURN)
                elif cmd_type == "stop": ctrl.stop()

                self._set_headers(200)

            except Exception as e:
                print(f"Erreur POST: {e}")
                self.send_error(500)
        else:
            self.send_error(404)

if __name__ == "__main__":
    # 0. Initialisation SoC batterie
    battery_estimator = BatteryChargeEstimator()
    soc_pourcent = battery_estimator.estimation_charge()

    # 1. Lancer le thread Auto
    t = threading.Thread(target=thread_auto_loop, daemon=True)
    t.start()

    # 2. Lancer le serveur
    mon_gestionnaire = GestionnaireRequetes
    server = http.server.HTTPServer(("", SERVER_PORT), GestionnaireRequetes)
    print(f"Serveur prêt sur port {SERVER_PORT}")

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("Arrêt.")
        ctrl.stop()
        cam.camera_close()
        server.server_close()