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

SERVER_PORT = 8000
API_URL = "http://proj103.r2.enst.fr/api"

ROBOT_ID = 4          # c'est nous 
CHEF_ID = 1           # robot maître
UDTA_PERIOD_S = 0.7
CHEF_POLL_S = 0.5

TIMEOUT = 3

current_mode = "manuel"   # 'manuel' | 'auto'

i2c_bus = 8
c = control_deplacement.controller.Controller(i2c_bus)
ctrl = control_deplacement.controle_deplacement.Controle_deplacement(c)
cam = Caméra.position_class.get_camera()

battery_estimator = BatteryChargeEstimator()
soc_pourcent = battery_estimator.estimation_charge()

x = 0.0
y = 0.0
alpha = 0.0

Dico_com = {
    "coo": (x, y),
    "balises_reperees": {},
    "balise_valide": False,
    "cycle_fini": True,
    "Chef": False
}

DEFAULT_MOTOR_SPEED_MOVE = 30
DEFAULT_MOTOR_SPEED_TURN = 30

Points = {
    "A": (40, 90), "B": (90, 40), "C": (90, -40), "D": (40, -90), "E": (-40, -90), "F": (-90, -40), "G": (-90, 40), "H": (-40, 90)
}


class APIClient:
    def __init__(self):
        self.session = requests.Session()

    def udta_post(self, idx, text):
        try:
            self.session.post(
                f"{API_URL}/udta",
                params={"idx": idx},
                data=text.encode("utf-8"),
                timeout=1.0
            )
        except:
            pass

    def udta_get(self, idx):
        try:
            r = self.session.get(
                f"{API_URL}/udta",
                params={"idx": idx},
                timeout=1.0
            )
            if r.status_code == 200:
                return r.text
        except:
            pass
        return ""

    def send_capture(self, mid, sector, inner):
        try:
            self.session.post(
                f"{API_URL}/marker",
                params={"id": mid, "sector": sector, "inner": inner},
                timeout=1.0
            )
        except:
            pass

api = APIClient()

def publish_state(current_target=(-1, 0), err=""):
    Dico_com["coo"] = (x, y)
    payload = {
        "coo": [x, y],
        "cycle_fini": Dico_com["cycle_fini"],
        "current_target": list(current_target),
        "err": err
    }
    api.udta_post(ROBOT_ID, json.dumps(payload))

def read_chef_orders():
    txt = api.udta_get(CHEF_ID)
    if not txt:
        return None, False

    try:
        data = json.loads(txt)
    except:
        return None, False

    reset = data.get("reinitialisez_vous", False)
    attrib = data.get("attribution", {})

    if str(ROBOT_ID) in attrib:
        return tuple(attrib[str(ROBOT_ID)]), reset

    return None, reset

def site_to_sector_inner(site):
    inner = 1 if site % 2 == 0 else 0
    base = site - (site % 2)
    mapping = {
        0:"A", 2:"B", 4:"C", 6:"D",
        8:"E", 10:"F", 12:"G", 14:"H"
    }
    return mapping.get(base, "A"), inner

def goto(a, b):
    global x, y, alpha

    while not (a - 5 < x < a + 5 and b - 5 < y < b + 5):
        d = math.sqrt((a-x)**2 + (b-y)**2)
        if d < 5:
            return

        target_angle = math.atan2(b - y, a - x)
        ctrl.tourner(target_angle - alpha, DEFAULT_MOTOR_SPEED_TURN)
        alpha = target_angle

        dx = 7.5 * math.cos(alpha)
        dy = 7.5 * math.sin(alpha)

        t = threading.Thread(target=ctrl.deplacer, args=(d/100, DEFAULT_MOTOR_SPEED_MOVE))
        t.start()

        while t.is_alive():
            x += dx
            y += dy
            time.sleep(0.5)

def reperage():
    global x, y, alpha
    start = time.time()
    ctrl.tourner_droite(20)

    while time.time() - start < 50:
        mid, cx, cy, calpha, _ = cam.detect_position()
        if mid in [1,2,3,4]:
            ctrl.stop()
            x, y, alpha = cx, cy, calpha
            return True

    ctrl.stop()
    return False

def Capture_drapeau(dist, id, zone, inner):
    ctrl.deplacer((dist - 25)/100, DEFAULT_MOTOR_SPEED_MOVE)
    ctrl.danser(DEFAULT_MOTOR_SPEED_TURN)
    api.send_capture(id, zone, inner)
    ctrl.deplacer((25 - dist)/100, DEFAULT_MOTOR_SPEED_MOVE)

def execute_mission(dest):
    global x, y, alpha

    flag_id, site = dest
    sector, inner = site_to_sector_inner(site)

    goto(*Points[sector])
    reperage()

    if inner == 1:
        d_alpha = math.atan2(-y, -x) - alpha
    else:
        d_alpha = math.atan2(y, x) - alpha

    ctrl.tourner(d_alpha, DEFAULT_MOTOR_SPEED_TURN)
    alpha += d_alpha

    dist, seen = cam.distance_and_id_balise()
    if dist >= 0 and seen == flag_id:
        Capture_drapeau(dist, seen, sector, inner)
        return True

    return False

def code_auto():
    global current_mode

    reperage()

    while current_mode == "auto":
        Dico_com["cycle_fini"] = False
        publish_state()

        dest, reset = read_chef_orders()
        if reset or not dest or dest[0] == -1:
            time.sleep(CHEF_POLL_S)
            continue

        ok = execute_mission(dest)

        Dico_com["cycle_fini"] = True
        publish_state(current_target=dest, err="" if ok else "mission failed")

        goto(0, 0)
        reperage()

def thread_auto_loop():
    global current_mode
    last = "manuel"

    while True:
        time.sleep(0.5)
        if current_mode == "auto" and last == "manuel":
            try:
                code_auto()
            except Exception as e:
                print("[AUTO ERROR]", e)
                current_mode = "manuel"
        last = current_mode

class GestionnaireRequetes(http.server.SimpleHTTPRequestHandler):
    def do_GET(self):
        if self.path.startswith("/status/robot"):
            status = {
                "mode": current_mode,
                "pos": {"x": int(x), "y": int(y), "angle": int(math.degrees(alpha)) % 360},
                "soc": soc_pourcent
            }
            self.send_response(200)
            self.send_header("Content-Type","application/json")
            self.end_headers()
            self.wfile.write(json.dumps(status).encode())
            return
        self.send_error(404)

    def do_POST(self):
        global current_mode
        if self.path.startswith("/commandes"):
            query = parse_qs(urlparse(self.path).query)
            cmd = query.get("type", [""])[0]

            if cmd == "auto":
                current_mode = "auto"
            elif cmd == "manuel":
                current_mode = "manuel"
                ctrl.stop()

<<<<<<< HEAD
            self.send_response(200)
            self.end_headers()
            return
        self.send_error(404)
=======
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
                try: speed = 100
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
>>>>>>> 01f6cd2c7e6e0e37626ca461a361673d862aee1a

if __name__ == "__main__":
    t = threading.Thread(target=thread_auto_loop, daemon=True)
    t.start()

    server = http.server.HTTPServer(("", SERVER_PORT), GestionnaireRequetes)
    print(f"[Robot {ROBOT_ID}] prêt")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        ctrl.stop()
        cam.camera_close()
        server.server_close()
