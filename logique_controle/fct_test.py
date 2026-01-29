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

SERVER_PORT = 8000
API_URL = "http://proj103.r2.enst.fr/api"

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


################################INITIALISATION POSITION DEPART
x=0
y=0
alpha=0

Dico_com = {
    "coo": (x, y),
    "balises_reperees": {},
    "balise_valide": False,
    "cycle_fini": True,
    "Chef": False
}


# Vitesses
DEFAULT_MOTOR_SPEED_MOVE = 30
DEFAULT_MOTOR_SPEED_TURN = 30

# Tes points de passage
Points = {
    "A": (40, 90), "B": (90, 40), "C": (90, -40), "D": (40, -90), "E": (-40, -90), "F": (-90, -40), "G": (-90, 40), "H": (-40, 90)
}

# Balises (pour recalage éventuel)
LANDMARKS = { 2: (150, 0), 1: (0, 150), 3: (0, -150), 4: (-150, 0) }

# ==============================================================================
# 2. FONCTIONS DE NAVIGATION
# ==============================================================================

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
        print(f'drapeau {mid} capturé')
        '''
        try:
            self.session.post(
                f"{API_URL}/marker",
                params={"id": mid, "sector": sector, "inner": inner},
                timeout=1.0
            )
        except:
            pass
        '''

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


def site_to_sector_inner(site):
    inner = 1 if site % 2 == 0 else 0
    base = site - (site % 2)
    mapping = {
        0:"A", 2:"B", 4:"C", 6:"D",
        8:"E", 10:"F", 12:"G", 14:"H"
    }
    print(f'[Site_to_sector] : {mapping.get(base, "A")}, {inner}')
    return mapping.get(base, "A"), inner


def goto(a,b):
    print(f'[GOTO] je goto {a},{b}')
    global x, y, alpha
    while not (a - 20 < x < a + 20 and b - 20 < y < b + 20):
        d = math.sqrt((a-x)**2 + (b-y)**2)
        if d < 5:
            return

        if b - y < 0 :
            target_angle = math.degrees(-(math.acos((a-x)/d)))
        else :  
            target_angle = math.degrees(math.acos((a-x)/d))

        if target_angle - alpha < -180:
            target_angle += 360
        elif target_angle - alpha > 180:
            target_angle -= 360

        print(f"[GOTO] tourner de {target_angle - alpha} deg")
        ctrl.tourner(target_angle - alpha, DEFAULT_MOTOR_SPEED_TURN)
        alpha = target_angle

        dx = 7.5 * math.cos(alpha)
        dy = 7.5 * math.sin(alpha)
        print("[GOTO] lancement de deplacer() par thread")
        t = threading.Thread(target=ctrl.deplacer, args=(d/100, DEFAULT_MOTOR_SPEED_MOVE))
        t.start()
        while t.is_alive():
            x += dx
            y += dy
            #envoyer_requette(x, y)
            time.sleep(0.5)
        reperage()

        
    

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
        ctrl.tourner(15,30)
    
    
    ctrl.stop()
    print(f"REPERAGE] dict = {dict_reperages}")
    position = min(dict_reperages.values(), key=lambda t: t[3])
    best_id = position[4]
    print(f"best id ={best_id}")
    mid, cx1, cy1, calpha1, _, distance = cam.detect_position() # (id, x, y, alpha, zone)
    while mid != best_id:
        ctrl.tourner(15,30)
        mid, cx1, cy1, calpha1, _, distance = cam.detect_position() # (id, x, y, alpha, zone)
        print(f"[REPERAGE pour retourner vers best id] id detecte : {mid}") # id=-1 si aucune balise detectee

    x = (position[0]+cx1)/2
    y = (position[1]+cy1)/2
    alpha = calpha1
    
    print(f"[REPERAGE] x={x:.1f} y={y:.1f} alpha={math.degrees(alpha):.1f}")
    
    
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
        
    return x,y,alpha


def cartographie():
    global x,y,alpha
    for _ in range (24):
        mid, mx, my = cam.position_flag()
        print(f"mid={mid}, mx={mx}, my={my}")
        ctrl.tourner(15,30)
        alpha += 15
        time.sleep(1)
    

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
        d_alpha = math.degrees(math.atan2(y, x)) - alpha  
    else:
        d_alpha = math.degrees(math.atan2(y, x)) - alpha
    ctrl.tourner(d_alpha, DEFAULT_MOTOR_SPEED_TURN)
    alpha += d_alpha
    seen, dist = cam.distance_to_flag()
    if dist >= 0 and seen == flag_id:
        Capture_drapeau(dist, seen, sector, inner)
        return True
    return False

def code_auto():
    global current_mode

    ctrl.deplacer(0.75, DEFAULT_MOTOR_SPEED_MOVE)
    reperage()  # Il faudra aussi que l'on repère les balises à cette étapes pour les envoyers au robot maître
    cartographie()
    
    '''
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

        reperage()
    '''

    #execute_mission((10,7))
    



if __name__ == "__main__":
    code_auto()