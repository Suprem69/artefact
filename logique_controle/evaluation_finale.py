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
import Caméra.position_class_tvec
from wattmetre.charge_repos import BatteryChargeEstimator

# ==============================================================================
# 1. CONFIGURATION & ETAT
# ==============================================================================

################################INITIALISATION POSITION DEPART
x=0
y=0
alpha=0
secteur="None"

SERVER_PORT = 8000
API_URL = "http://proj103.r2.enst.fr/api/"
URL_R = API_URL + "udta?idx=1&t=4"

SERVER_URL = "http://137.194.173.54:8000/status/robot"
TIMEOUT = 3

# État du mode (Sécurité)
current_mode = "manuel" # 'manuel' ou 'auto'
current_targets = []    # Liste des drapeaux à trouver

ROBOT_ID = 4          # c'est nous 
CHEF_ID = 1           # robot maître
UDTA_PERIOD_S = 0.7
CHEF_POLL_S = 0.5


# État batterie (SoC)
battery_estimator = None
soc_pourcent = None

# --- INITIALISATION MOTEURS & CAMÉRA ---
current_mode = "manuel"   # 'manuel' | 'auto'
i2c_bus = 8
c = control_deplacement.controller.Controller(i2c_bus)
ctrl = control_deplacement.controle_deplacement.Controle_deplacement(c)
cam = Caméra.position_class_tvec.get_camera()



Dico_com = {
    "coo": (x, y),
    "balises_reperees": {},
    "balise_validee": False,
    "cycle_fini": False,
    "chef": False
}


# Vitesses
DEFAULT_MOTOR_SPEED_MOVE = 30
DEFAULT_MOTOR_SPEED_TURN = 40

# Tes points de passage
Points = {
    "A": (40, 90), "B": (90, 40), "C": (90, -40), "D": (40, -90), "E": (-40, -90), "F": (-90, -40), "G": (-90, 40), "H": (-40, 90)
}

# Balises (pour recalage éventuel)
LANDMARKS = { 2: (150, 0), 1: (0, 150), 3: (0, -150), 4: (-150, 0) }

# ==============================================================================
# 2. FONCTIONS DE NAVIGATION
# ==============================================================================

def normalize_angle_deg(angle):
    """Ramène un angle en degrés dans l'intervalle [-180, 180]."""
    return ((angle + 180) % 360) - 180

class APIClient:
    def __init__(self):
        self.session = requests.Session()

    def udta_post(self, idx, text):
        try:
            self.session.post(
                f"{API_URL}udta",
                params={"idx": idx},
                data=text.encode("utf-8"),
                timeout=1.0
            )
        except:
            pass

    def udta_get(self, idx):
        try:
            r = self.session.get(
                f"{API_URL}udta",
                params={"idx": idx},
                timeout=1.0
            )
            if r.status_code == 200:
                return r.text
        except:
            pass
        return ""

    def send_capture(self, mid, sector, inner):
        print(f"[SEND CAPTURE id={mid}]")
        try:
            self.session.post(
                f"{API_URL}marker",
                params={"id": mid, "sector": sector, "inner": inner},
                timeout=1.0
            )
        except:
            pass

api = APIClient()

def envoyer_pos_serveur_web():
    global x, y, alpha,secteur
    #envoi de la position au serveur
    secteur=secteur_robot()

    payload = {
        "x": x,
        "y": y,
        "alpha": alpha,
        "secteur":secteur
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
            #print("OK:", response.status)
    except error.HTTPError as e:
        print("HTTPError:", e.code, e.read())
    except error.URLError as e:
        print("URLError:", e.reason)
    

def publish_state():
    global x,y
    Dico_com["coo"] = (x,y)
    print(f"[PUBLISH STATE]")
    requests.post(URL_R, json=Dico_com)

def read_chef_orders():
    dictionnaire_status = requests.get(f"{API_URL}udta?idx=2&t=1").json()
    print(f"dictio : {dictionnaire_status}")
    attrib = dictionnaire_status.get("attribution", {})
    # Si la clé 4 n'existe pas, on attribue -1
    balise_attrib = attrib.get('4', (-1,0))
    reset = dictionnaire_status.get("reinitialisez_vous", False)
    if reset=="false" or reset=="False":
        reset = False
    if reset=="true" or reset=="True":
        reset = True
    print(f"[READ CHEF ORDERS] id attrib={balise_attrib}, reset={reset}")
    return balise_attrib, reset




# send_post() fonctionne bien mais le serveur n'est pas encore ouvert
def send_post(url):
    try:
        # Timeout court pour ne pas bloquer le robot
        requests.post(url, timeout=0.2)
    except Exception as e:
        print(f"Erreur requête: {e}")

# envoyer_requette() fonctionne bien
def envoyer_requette(x_new, y_new):
    envoyer_pos_serveur_web()
    print(f"j'envoie requette : http://proj103.r2.enst.fr/api/pos?x={x_new}&y={y_new}")
    send_post(f"http://proj103.r2.enst.fr/api/pos?x={x_new}&y={y_new}")

def update_targets():
    """ Récupère la liste des drapeaux à trouver """
    global current_targets
    try:
        r = requests.get(f"{API_URL}list", timeout=1)
        if r.status_code == 200:
            current_targets = r.json().get('markers', [])
            print(f"[API] Cibles : {current_targets}")
            return True
    except Exception as e:
        print(f"Erreur API List: {e}")
    return False

def site_to_sector_inner(site):
    inner = 1 if site % 2 == 0 else 0
    base = site - (site % 2)
    mapping = {
        0:"A", 2:"B", 4:"C", 6:"D",
        8:"E", 10:"F", 12:"G", 14:"H"
    }
    print(f"[site_to_sector_inner] secteur: {mapping.get(base, "A")}")
    return mapping.get(base, "A"), inner


def goto(a,b):
    print(f'[GOTO] je goto {a},{b}')
    global x, y, alpha
#    while not (a - 20 < x < a + 20 and b - 20 < y < b + 20):
    d = math.sqrt((a-x)**2 + (b-y)**2)
    if d < 5:
        return
    target_angle = math.degrees(math.atan2((b-y), (a-x)))

    if target_angle - alpha < -180:
        target_angle += 360
    elif target_angle - alpha > 180:
        target_angle -= 360

    print(f"[GOTO] tourner de {target_angle - alpha} deg")
    ctrl.tourner(target_angle - alpha, DEFAULT_MOTOR_SPEED_TURN)
    alpha = normalize_angle_deg(target_angle)

    dx = 7.5 * math.cos(math.radians(alpha))
    dy = 7.5 * math.sin(math.radians(alpha))
    print("[GOTO] lancement de deplacer() par thread")
    t = threading.Thread(target=ctrl.deplacer, args=(d/100, DEFAULT_MOTOR_SPEED_MOVE))
    t.start()
    while t.is_alive():
        x += dx
        y += dy
        envoyer_requette(x, y)
        time.sleep(0.5)
        #reperage()

        
    
def reperage():
    global x,y,alpha
    """ Tourne sur soi-même pour se recaler sur une balise connue """
    if not ctrl: 
        return 
    dict_reperages = {}


    for i in range(24): # Max 50s de recherche
        mid, cx, cy, calpha, _, distance = cam.detect_position() # (id, x, y, alpha, zone)
        print(f"[REPERAGE] id detecte : {mid}") # id=-1 si aucune balise detectee
        if mid in [1,2,3,4]:
            dict_reperages[i] = (cx,cy,calpha,distance,mid)
        ctrl.tourner(15,40)
        alpha = normalize_angle_deg(alpha + 15)
    
    ctrl.stop()
    position = min(dict_reperages.values(), key=lambda t: t[3])
    best_id = position[4]
    print(f"best id ={best_id}")
    mid, cx1, cy1, calpha1, _, distance = cam.detect_position() # (id, x, y, alpha, zone)
    while mid != best_id:
        ctrl.tourner(15,40)
        mid, cx1, cy1, calpha1, _, distance = cam.detect_position() # (id, x, y, alpha, zone)
        print(f"[REPERAGE] je repointer vers best id{best_id} ; id detecte : {mid}") # id=-1 si aucune balise detectee

    x = (position[0]+cx1)/2
    y = (position[1]+cy1)/2
    alpha = normalize_angle_deg(calpha1)
    ctrl.stop()
    envoyer_requette(x, y)
    envoyer_pos_serveur_web()
    publish_state()
    print(f"[REPERAGE termine] x={x:.1f} y={y:.1f} alpha={alpha:.1f}")
    
    return best_id # pour ensuite le reperage sachant id


def reperage_sachant_id(id):
    global x,y,alpha
    """ Tourne sur soi-même pour se recaler sur une balise connue """
    if not ctrl: 
        return 

    print(f"[REPERAGE SACHANT ID{id}] id recherche ={id}")
    mid, cx1, cy1, calpha1, _, distance = cam.detect_position() # (id, x, y, alpha, zone)
    while mid != id:
        ctrl.tourner(15,40)
        mid, cx1, cy1, calpha1, _, distance = cam.detect_position() # (id, x, y, alpha, zone)
        print(f"[REPERAGE SACHANT ID{id}] id detecte : {mid}") # id=-1 si aucune balise detectee

    x = cx1
    y = cy1
    alpha = normalize_angle_deg(calpha1)
    ctrl.stop()
    envoyer_requette(x, y)
    envoyer_pos_serveur_web()
    print(f"[REPERAGE SACHANT ID{id} termine] x={x:.1f} y={y:.1f} alpha={alpha:.1f}")
    

def cartographie():
    global x,y,alpha
    for _ in range (24):
        mid, mx, my = cam.position_flag()
        print(f"[CARTOGRAPHIE] mid={mid}, mx={mx}, my={my}")
        ctrl.tourner(15,40)
        alpha = normalize_angle_deg(alpha + 15)
        time.sleep(1)
        if mid > 4:
            print(f"[CARTOGRAPHIE] balise reperee : {mid} en x={mx} y={my}")
            Dico_com["balises_reperees"][mid] = (mx,my)


def Capture_drapeau(dist, id, zone, inner):
    print(f"[CAPTURE DRAPEAU] id={id}")
    ctrl.deplacer((dist - 25)/100, DEFAULT_MOTOR_SPEED_MOVE)
    ctrl.danser(DEFAULT_MOTOR_SPEED_TURN)
    Dico_com["balise_validee"] = True
    api.send_capture(id, zone, inner)
    ctrl.deplacer((25 - dist)/100, DEFAULT_MOTOR_SPEED_MOVE)
    Dico_com["cycle_fini"] = True

    
def execute_mission(dest):
    print(f"[EXECUTE MISSION] dest={dest}")
    global x, y, alpha
    Dico_com["cycle_fini"] = False
    publish_state()
    flag_id, site = dest
    sector, inner = site_to_sector_inner(site)
    goto(*Points[sector])

    seen, dist = cam.distance_to_flag()
    while seen != flag_id:
        print(f"[MISSION] seen = {seen}")
        seen, dist = cam.distance_to_flag()
        ctrl.tourner(10, DEFAULT_MOTOR_SPEED_TURN)
        alpha = normalize_angle_deg(alpha + 10)
    if dist > 0 and seen == flag_id:
        Capture_drapeau(dist, seen, sector, inner)
        return True
    return False

def code_auto():
    global current_mode
    Dico_com["cycle_fini"] = False
    publish_state()

    ctrl.deplacer(0.75, DEFAULT_MOTOR_SPEED_MOVE)
    best_id = reperage()  # Il faudra aussi que l'on repère les balises à cette étapes pour les envoyers au robot maître
    cartographie()
    reperage_sachant_id(best_id)
    Dico_com["cycle_fini"] = True
    publish_state()

    dest, reset = read_chef_orders()
    
    while reset != True:
        print("j'attends une destination")
        time.sleep(CHEF_POLL_S)
        dest, reset = read_chef_orders()
    

    print(f"destination reçue : {dest}")
    execute_mission(dest)
    print("cycle fini, je vais faire un dernier reperage")
    Dico_com["cycle_fini"] = True
    publish_state()

    reperage()
    
    dest2, reset = read_chef_orders()
    while not reset:
        print("cycle fini, j'attends reset")
        time.sleep(0.5)
        dest2, reset = read_chef_orders()
    
    print(f"vague 2 vers {dest2}")
    execute_mission(dest2)





def thread_auto_loop():
    """ Thread qui lance le code auto QUAND on passe en mode 'auto' """
    global current_mode
    last= "manuel"

    while True:
        time.sleep(0.5)
        # On lance le code auto SEULEMENT si on passe en mode 'auto'
        if current_mode == "auto" and last== "manuel":
            try:
                code_auto()
            except Exception as e:
                print(f"[Auto] Erreur : {e}")
                current_mode = "manuel" # Retour sécurité

        last= current_mode

def secteur_robot():
    global x,y
    if x==0 and y==0:
        return "None"
    elif y!=0:
        if x>=0:
            pos_angle=math.atan(x/y)
            if pos_angle>=math.pi/4:
                return "A"
            elif math.pi/4>=pos_angle>=0:
                return "B"
            elif 0>=pos_angle>=-math.pi/4:
                return "C"
            elif -math.pi/4>=pos_angle:
                return "D"
        elif x<=0:
            if y<0:
                pos_angle=-math.pi+math.atan(x/y)
            else:
                pos_angle=math.pi+math.atan(x/y)
            if math.pi*3/4>=pos_angle>=math.pi/2:
                return "H"
            elif math.pi>=pos_angle>=math.pi*3/4:
                return "G"
            elif -math.pi*3/4>=pos_angle>=-math.pi:
                return "F"
            elif -math.pi/2>=pos_angle>=-math.pi*3/4:
                return "E"
    return "None"

# ==============================================================================
# 5. SERVEUR HTTP (Sécurisé)
# ==============================================================================

class GestionnaireRequetes(http.server.SimpleHTTPRequestHandler):
    def _set_headers(self, code):
        self.send_response(code)
        self.end_headers()

    def log_message(self, format, *args):
        return

    def do_GET(self):
        global x,y,alpha, soc_pourcent, secteur
        if self.path == '/' or self.path.startswith('/index'):
            try:
                fname = 'logique_controle/index.html' if os.path.exists('logique_controle/index.html') else ''
                with open(fname, 'rb') as file:
                    self._set_headers(200)
                    self.wfile.write(file.read())
            except: self.send_error(404)

        # API STATUS (C'est ici que l'interface récupère X et Y)
        elif self.path.startswith('/status/robot'):
            status_moteur = c.get_status()
            if not status_moteur["moving"]:
                soc_pourcent=battery_estimator.estimation_charge()
            status = {
                "mode": current_mode,
                # On envoie la position actuelle (mise à jour par le thread odométrie)
                "pos": {"x": int(x), "y": int(y), "angle": int(alpha), "secteur":secteur},
                "batterie": int(soc_pourcent),
            }
            
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(status).encode('utf-8'))
        else:
            self.send_error(404)

    def do_POST(self):
        global current_mode
        global x,y,alpha,soc_pourcent, secteur

        if self.path.startswith('/status/robot'):

            try:
                content_length = int(self.headers.get('Content-Length', 0))
                body = self.rfile.read(content_length)
                data = json.loads(body.decode('utf-8'))

                x = data.get("x")
                y = data.get("y")
                alpha = normalize_angle_deg(data.get("alpha"))
                secteur= data.get("secteur")

                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                #self.wfile.write(b'{"status":"ok"}')

            except Exception as e:
                print(f"Erreur POST: {e}")
                self.send_error(500)
        

        elif self.path.startswith('/commandes'):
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

    mon_gestionnaire = GestionnaireRequetes
    server = http.server.HTTPServer(("", SERVER_PORT), GestionnaireRequetes)
    def run_server():
        print(f"Serveur prêt sur port {SERVER_PORT}")
        server.serve_forever()
    server_thread = threading.Thread(target=run_server, daemon=True)
    server_thread.start()

    # 1. Lancer le thread Auto
    t = threading.Thread(target=thread_auto_loop, daemon=True)
    t.start()

    
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("Arrêt.")
        ctrl.stop()
        cam.camera_close()
        server.server_close()