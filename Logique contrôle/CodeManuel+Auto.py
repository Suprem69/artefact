import http.server
from urllib.parse import urlparse, parse_qs
import threading
import time
import json
import requests
import math
import os

# ==============================================================================
# 1. CONFIGURATION & CONSTANTES
# ==============================================================================

SERVER_PORT = 8000
API_URL = "http://proj103.r2.enst.fr/api"

# Coordonnées des Balises fixes
LANDMARKS = {
    2: (150, 0),   # Droite (0°)
    1: (0, 150),   # Haut (90°)
    3: (0, -150)   # Gauche (-90°)
}

# Tes points de passage
Points = { 
    "A": (50, 80), 
    "B": (80, 50), 
    "C": (80, -50), 
    "D": (50, -80) 
}
# L'ordre de patrouille
PATROL_ORDER = ["A", "B", "C", "D"]

# Position globale estimée
x = 0
y = 0
alpha = 0

# État du mode (Sécurité)
current_mode = "manuel" # 'manuel' ou 'auto'
current_targets = []    # Liste des drapeaux à trouver

# --- INITIALISATION MOTEURS & CAMÉRA ---
cam = None
try:
    import controller
    import controle_deplacement
    # On essaie d'importer ta classe de position si elle existe
    try:
        import position_class
    except ImportError:
        position_class = None

    print("[Init] Chargement des drivers...")
    try:
        i2c_bus = 8
        ctrl = controller.Controller(i2c_bus)
        robot_motors = controle_deplacement.Controle_deplacement(ctrl)
        robot_motors.stop()
        
        if position_class:
            cam = position_class.get_camera()
            
        print("[Init] Moteurs prêts.")
    except Exception as e:
        print(f"[Init] Erreur connexion I2C: {e}")
        robot_motors = None
except ImportError:
    print("[Init] Drivers moteurs absents. Mode Simulation.")
    robot_motors = None

# Vitesses
DEFAULT_MOTOR_SPEED_MOVE = 30 
DEFAULT_MOTOR_SPEED_TURN = 20

# ==============================================================================
# 2. FONCTIONS DE NAVIGATION (Tes fonctions corrigées)
# ==============================================================================

def send_post(url):
    try:
        # Timeout court pour ne pas bloquer le robot
        r = requests.post(url, timeout=0.5) 
        return r
    except Exception as e:
        print(f"Erreur requête: {e}")
        return None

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

def pos(x_new, y_new, alpha_new):
    global x, y, alpha
    
    # Logique de fusion: Caméra vs Odométrie
    detected = False
    if cam:
        try:
            # On suppose que detect_position renvoie (id, x, y, angle, zone) ou None
            res = cam.detect_position()
            if res:
                id_balise, x_balise, y_balise, alpha_balise, zone = res
                if id_balise in LANDMARKS:
                    x = x_balise
                    y = y_balise
                    alpha = alpha_balise
                    detected = True
                    print(f"[Vision] Recalage sur Balise {id_balise}")
        except: pass

    if not detected:
        x = x_new
        y = y_new
        alpha = alpha_new

    # Envoi à l'API centrale
    send_post(f"{API_URL}/pos?x={int(x)}&y={int(y)}&angle={int(math.degrees(alpha))}")

def turn_to_angle(target_angle):
    """ Tourne vers un angle absolu (radians) """
    global x, y, alpha
    theta = target_angle - alpha
    # Normalisation -pi à pi
    theta = (theta + math.pi) % (2 * math.pi) - math.pi
    
    if not robot_motors: return # Simulation
    
    nb_ticks = robot_motors._ticks_par_angle(math.degrees(theta))
    rel = robot_motors._reset_encoders()
    
    if theta > 0:
        robot_motors.tourner_gauche(20)
        d_angle = math.pi/10 # Estimation vitesse rad/step
    else:
        robot_motors.tourner_droite(20)
        d_angle = -math.pi/10
    
    c_t = 0
    while True:
        # Mise à jour position théorique pendant la rotation
        if c_t >= 1:
            pos(x, y, alpha + d_angle)
            c_t = 0
            
        gauche, droite = robot_motors._get_relative_ticks(rel)
        if abs(gauche) >= abs(nb_ticks) or abs(droite) >= abs(nb_ticks):
            break
        time.sleep(0.05)
        c_t += 0.05
        
    robot_motors.stop()

def goto(a, b):
    global x, y, alpha
    
    if not robot_motors:
        print(f"[Simu] Goto {a},{b}")
        x, y = a, b
        time.sleep(1)
        return

    d = math.sqrt((a-x)**2 + (b-y)**2)
    
    # Calcul angle cible
    target_angle = math.atan2(b-y, a-x)
        
    # 1. Rotation
    turn_to_angle(target_angle)
    time.sleep(0.2)
    
    # 2. Avance
    nb_ticks = robot_motors._ticks_par_distance(d/100.0) # d en cm
    rel = robot_motors._reset_encoders()
    robot_motors.avancer(20)
    
    dx = 0.05 * math.cos(alpha) # Estimation m/step
    dy = 0.05 * math.sin(alpha)
    
    c_t = 0
    while True:
        if c_t >= 1:
            pos(x + dx*100, y + dy*100, alpha) 
            c_t = 0
            
        gauche, droite = robot_motors._get_relative_ticks(rel)
        if abs(gauche) >= abs(nb_ticks) or abs(droite) >= abs(nb_ticks):
            break
        time.sleep(0.05)
        c_t += 0.05
        
    robot_motors.stop()

def capture_drapeau(id_balise, zone, val):
    print(f"[Auto] 🎯 Capture drapeau {id_balise}")
    send_post(f"{API_URL}/marker?id={id_balise}&sector={zone}&inner={val}")
    
    if robot_motors:
        # Exigence : Tour sur soi-même
        robot_motors.tourner_droite(40)
        time.sleep(2.0) 
        robot_motors.stop()

# ==============================================================================
# 3. SÉQUENCE AUTONOME (TA STRATÉGIE)
# ==============================================================================

def check_point(point_name, looking_inner):
    """
    Va au point, regarde dans la bonne direction, et capture si drapeau vu.
    """
    # 1. Aller au point
    target = Points[point_name]
    goto(target[0], target[1])
    
    # 2. Orienter le regard
    if looking_inner:
        # Regarder le centre (0,0) pour les drapeaux INTÉRIEURS
        angle_target = math.atan2(-y, -x)
        val_inner = 1 
    else:
        # Regarder l'extérieur pour les drapeaux EXTÉRIEURS
        angle_target = math.atan2(y, x)
        val_inner = 0 
        
    turn_to_angle(angle_target)
    time.sleep(0.5) # Stabilisation image
    
    # 3. Vérifier si on voit le bon drapeau
    if cam and current_targets:
        try:
            res = cam.detect_position()
            if res:
                seen_id = res[0]
                # Si c'est le drapeau qu'on cherche (le premier de la liste)
                if seen_id == current_targets[0]:
                    print(f"[Auto] Cible {seen_id} vue !")
                    capture_drapeau(seen_id, point_name, val_inner)
                    return True # Trouvé !
        except: pass
        
    return False # Rien trouvé ici

def code_auto():
    print("[Auto] Démarrage séquence...")
    
    # 1. Récupérer la liste initiale
    update_targets()
    if not current_targets:
        print("[Auto] Pas de cibles ! Fin.")
        return

    # Ordre de passage : A -> B -> C -> D
    path = ["A", "B", "C", "D"]

    # --- ETAPE 1 : INTÉRIEUR ---
    print("--- CHERCHER INTÉRIEUR ---")
    found = False
    for pt in path:
        if check_point(pt, looking_inner=True):
            found = True
            update_targets() # Recharge la liste après capture
            break 
    
    if not current_targets: return # Fini

    # --- ETAPE 2 : EXTÉRIEUR 1 ---
    print("--- CHERCHER EXTÉRIEUR 1 ---")
    found = False
    for pt in path: 
        if check_point(pt, looking_inner=False):
            found = True
            update_targets()
            break

    if not current_targets: return # Fini

    # --- ETAPE 3 : EXTÉRIEUR 2 ---
    print("--- CHERCHER EXTÉRIEUR 2 ---")
    found = False
    for pt in path:
        if check_point(pt, looking_inner=False):
            update_targets()
            break
            
    print("[Auto] Fin Séquence.")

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
# 4. SERVEUR HTTP (Sécurisé)
# ==============================================================================

class GestionnaireRequetes(http.server.SimpleHTTPRequestHandler):
    
    # --- C'EST ICI QUE J'AI CORRIGÉ ---
    def _set_headers(self, code, ctype='text/html'):
        self.send_response(code)
        self.send_header('Content-type', ctype)
        self.end_headers()
    # ----------------------------------

    def do_GET(self):
        if self.path == '/' or self.path.startswith('/index'):
            try:
                fname = 'index.html' if os.path.exists('index.html') else 'html_manuel_seul.html'
                with open(fname, 'rb') as file:
                    self._set_headers(200)
                    self.wfile.write(file.read())
            except: self.send_error(404)
        
        # API Status pour l'interface
        elif self.path == '/status/robot':
            # Ici on passe 'application/json', donc la fonction doit accepter 2 arguments
            self._set_headers(200, 'application/json') 
            status = {
                "mode": current_mode,
                "pos": {"x": int(x), "y": int(y), "angle": int(math.degrees(alpha))},
                "msg": "En cours" if current_mode == 'auto' else "Prêt"
            }
            self.wfile.write(json.dumps(status).encode('utf-8'))
        else: 
            self.send_error(404)

    def do_POST(self):
        global current_mode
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
                    if robot_motors: robot_motors.stop()
                    self._set_headers(200)
                    return

                # --- SECURITE : Si Auto actif, on ignore les commandes manuelles ---
                if current_mode == "auto":
                    self._set_headers(200) 
                    return

                # --- EXECUTION MOTEUR (Seulement en Manuel) ---
                if not robot_motors:
                    self._set_headers(200); return

                try: speed = int(query.get('val', [DEFAULT_MOTOR_SPEED_MOVE])[0])
                except: speed = DEFAULT_MOTOR_SPEED_MOVE

                if cmd_type == "avancer": robot_motors.avancer(speed)
                elif cmd_type == "reculer": robot_motors.reculer(speed)
                elif cmd_type == "gauche": robot_motors.tourner_gauche(DEFAULT_MOTOR_SPEED_TURN)
                elif cmd_type == "droite": robot_motors.tourner_droite(DEFAULT_MOTOR_SPEED_TURN)
                elif cmd_type == "stop": robot_motors.stop()
                
                self._set_headers(200)

            except Exception as e:
                print(f"Erreur POST: {e}")
                self.send_error(500)
        else:
            self.send_error(404)

if __name__ == "__main__":
    # 1. Lancer le thread Auto
    t = threading.Thread(target=thread_auto_loop, daemon=True)
    t.start()

    # 2. Lancer le serveur
    mon_gestionnaire = GestionnaireRequetes
    server = http.server.HTTPServer(("", SERVER_PORT), mon_gestionnaire)
    print(f"Serveur prêt sur port {SERVER_PORT}")
    
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("Arrêt.")
        if robot_motors: robot_motors.stop()
        if cam: cam.camera_close()
        server.server_close()