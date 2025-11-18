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

SERVER_PORT = 8080
API_URL = "http://proj103.r2.enst.fr/api"

# Vitesses
SPEED_MANUAL = 80
SPEED_PATROL = 40   # Vitesse modérée pour patrouiller
SPEED_APPROACH = 30 # Vitesse lente pour l'approche finale
SPEED_TURN = 30

# Configuration Géométrique (cm)
# Waypoints : Arc de cercle au milieu de la zone (R ~ 85cm)
# On part de droite (Pres de ID 2) vers la gauche (Pres de ID 3)
# P0: Entrée zone, P1: 45°, P2: 90° (Milieu), P3: 135°, P4: Sortie
WAYPOINTS = [
    {"x": 120, "y": 0},    # P0: Juste après l'entrée
    {"x": 85,  "y": 40},   # P1: Début courbe
    {"x": 0,   "y": 85},   # P2: Milieu (Face à ID 1)
    {"x": -85, "y": 40},   # P3: Fin courbe
    {"x": -120,"y": 0}     # P4: Côté opposé
]

# Coordonnées des Balises fixes (pour le recalage absolu)
LANDMARKS = {
    2: (150, 0),   # Droite (0°)
    1: (0, 150),   # Haut (90°)
    3: (0, -150)   # Gauche (-90°) - Note: En bas sur ton schéma, à vérifier selon repère
}

# --- INITIALISATION MOTEURS ---
try:
    import controller
    import controle_deplacement
    print("[Init] Chargement des drivers moteurs...")
    try:
        i2c_bus = 8
        ctrl = controller.Controller(i2c_bus)
        robot_motors = controle_deplacement.Controle_deplacement(ctrl)
        robot_motors.stop()
        print("[Init] Moteurs prêts.")
    except Exception as e:
        print(f"[Init] Erreur connexion I2C: {e}")
        robot_motors = None
except ImportError:
    print("[Init] Drivers moteurs absents. Mode Simulation.")
    robot_motors = None

# ==============================================================================
# 2. ÉTAT PARTAGÉ (Le Cerveau)
# ==============================================================================

class RobotState:
    def __init__(self):
        self.mode = "manuel"
        self.race_status = "inconnu"
        self.current_targets = [] 
        self.last_message = "Prêt"
        
        # Position estimée (Robot commence dehors près de balise 2)
        # X=160, Y=0, Angle=180 (Regarde vers le centre/gauche)
        self.x = 160
        self.y = 0
        self.angle = 180 
        
        # Odométrie
        self.last_action_time = 0
        self.current_action = "stop"
        self.current_speed = 0

state = RobotState()
state_lock = threading.Lock()

# ==============================================================================
# 3. VISION & LOCALISATION
# ==============================================================================

def get_vision_data():
    """
    SIMULATION / INTERFACE VISION
    Retourne une liste d'objets vus : [{'id': 5, 'dist': 40, 'angle': -5}, ...]
    """
    # --- INSERER CODE VISION ICI ---
    # return camera.detect_all()
    return [] 
    # -------------------------------

def update_odometry():
    """ Met à jour X,Y,Angle en fonction de la dernière action moteur """
    now = time.time()
    dt = now - state.last_action_time
    state.last_action_time = now
    
    if state.current_action == "stop" or dt > 0.5: return

    # Calibrage (cm/s et deg/s à vitesse 100) -> A MESURER REELLEMENT
    CM_PER_SEC = 20.0 
    DEG_PER_SEC = 45.0
    
    speed_ratio = state.current_speed / 100.0
    dist = CM_PER_SEC * speed_ratio * dt
    rot = DEG_PER_SEC * speed_ratio * dt
    
    with state_lock:
        rad = math.radians(state.angle)
        if state.current_action == "avancer":
            state.x += math.cos(rad) * dist
            state.y += math.sin(rad) * dist
        elif state.current_action == "reculer":
            state.x -= math.cos(rad) * dist
            state.y -= math.sin(rad) * dist
        elif state.current_action == "gauche":
            state.angle += rot
        elif state.current_action == "droite":
            state.angle -= rot
        
        state.angle %= 360

def recalibrate_position(vision_objs):
    """ Si on voit une balise (1,2,3), on écrase la position estimée """
    for obj in vision_objs:
        lid = obj['id']
        if lid in LANDMARKS:
            lx, ly = LANDMARKS[lid]
            dist = obj['dist']
            ang = obj['angle']
            
            # Trigonométrie simplifiée (A faire valider par l'équipe Vision)
            # Si je vois la Balise 2 (150,0) à 50cm devant moi (angle 0)
            # Alors je suis à (150-50, 0) = (100,0) si je regarde vers elle (Angle 0)
            # C'est complexe car ça dépend de l'orientation de la balise ET du robot.
            
            # Pour l'instant, on fait confiance à l'équipe vision pour donner
            # directement X,Y du robot si possible, sinon on ne touche pas.
            pass 

# ==============================================================================
# 4. LOGIQUE MOTEUR
# ==============================================================================

def move(action, speed):
    """ Wrapper central pour contrôler les moteurs ET l'odométrie """
    update_odometry() # On met à jour l'étape précédente avant de changer
    
    with state_lock:
        state.current_action = action
        state.current_speed = speed
        state.last_action_time = time.time()
    
    if robot_motors:
        if action == "avancer": robot_motors.avancer(speed)
        elif action == "reculer": robot_motors.reculer(speed)
        elif action == "gauche": robot_motors.tourner_gauche(speed)
        elif action == "droite": robot_motors.tourner_droite(speed)
        elif action == "stop": robot_motors.stop()

def turn_to_angle(target_angle):
    """ Tourne sur place pour atteindre un angle absolu (cap) """
    # Version simple non-bloquante pour la state machine
    diff = (target_angle - state.angle + 180) % 360 - 180
    if abs(diff) < 10:
        move("stop", 0)
        return True # Aligné
    
    if diff > 0: move("gauche", SPEED_TURN)
    else: move("droite", SPEED_TURN)
    return False

# ==============================================================================
# 5. CERVEAU AUTONOME (State Machine)
# ==============================================================================

def autonomy_loop():
    print("[Auto] Cerveau démarré.")
    
    step = "INIT"
    wp_index = 0
    last_pos_sent = 0
    last_list_check = 0
    
    while True:
        time.sleep(0.05) # Boucle rapide (20Hz)
        update_odometry()
        
        # 1. Vérification Mode
        if state.mode != "autonome":
            step = "INIT"
            continue

        # 2. Vision & Position
        vision_objs = get_vision_data()
        recalibrate_position(vision_objs)
        
        now = time.time()
        
        # 3. Envoi Position API (1Hz)
        if now - last_pos_sent > 1.0:
            try:
                requests.post(f"{API_URL}/pos", params={'x': int(state.x), 'y': int(state.y), 'angle': int(state.angle)}, timeout=0.1)
                last_pos_sent = now
            except: pass

        # 4. Récupération Cibles API
        if not state.current_targets and (now - last_list_check > 3.0):
            last_list_check = now
            try:
                r = requests.get(f"{API_URL}/list", timeout=1)
                if r.status_code == 200:
                    state.current_targets = r.json().get('markers', [])
            except: pass

        # --- STRATÉGIE : PATROUILLE + INTERCEPTION ---
        
        target_id = state.current_targets[0] if state.current_targets else None
        
        # A. Vérification Visuelle Cible (PRIORITÉ ABSOLUE)
        target_seen = None
        if target_id:
            for obj in vision_objs:
                if obj['id'] == target_id:
                    target_seen = obj
                    break
        
        # B. Machine à États
        
        if target_seen:
            # SI ON VOIT LA CIBLE -> ON L'ATTAQUE (On écrase le mode Patrouille)
            state.last_message = f"CIBLE {target_id} VUE ! ASSERVISSEMENT."
            step = "ATTACK"
            
            dist = target_seen['dist']
            angle = target_seen['angle']
            
            # Logique Asservissement (Visual Servoing)
            if abs(angle) > 6: # Alignement grossier
                if angle > 0: move("droite", 25)
                else: move("gauche", 25)
            elif dist > 25: # Approche
                move("avancer", SPEED_APPROACH)
            else: # Capture
                move("stop", 0)
                print("[Strat] Capture...")
                try:
                    r = requests.post(f"{API_URL}/marker", params={'id': target_id, 'sector': 'A', 'inner': 0}, timeout=1)
                    if r.status_code == 200:
                        print("[Strat] SUCCESS ! Rotation 360.")
                        if robot_motors: robot_motors.tourner(360, 50) # Bloquant
                        state.current_targets.pop(0) # Cible suivante
                        step = "BACKOFF"
                    else:
                        print("[Strat] Echec API capture.")
                        time.sleep(1)
                except: pass

        elif step == "BACKOFF":
            # Après capture, on recule pour dégager la vue
            move("reculer", SPEED_APPROACH)
            time.sleep(1.5)
            move("stop", 0)
            step = "PATROL" # On reprend la ronde

        elif step == "INIT":
            # Démarrage : On s'assure d'être dans la liste des waypoints
            wp_index = 0
            step = "PATROL"
            
        elif step == "PATROL":
            # Mode Croisière : On va au prochain waypoint
            if not target_id:
                move("stop", 0) # Pas de cible, on attend
                continue
                
            if wp_index >= len(WAYPOINTS):
                wp_index = 0 # On boucle
                
            target_wp = WAYPOINTS[wp_index]
            
            # Calcul Cap & Distance vers le Waypoint
            dx = target_wp['x'] - state.x
            dy = target_wp['y'] - state.y
            dist_to_wp = math.sqrt(dx*dx + dy*dy)
            target_angle = math.degrees(math.atan2(dy, dx))
            
            state.last_message = f"Patrouille vers P{wp_index} ({int(dist_to_wp)}cm)"
            
            # Navigation vers Waypoint
            if dist_to_wp < 15: # On est arrivé (tolérance 15cm)
                wp_index += 1
            else:
                # On s'oriente
                aligned = turn_to_angle(target_angle)
                if aligned:
                    move("avancer", SPEED_PATROL)

# ==============================================================================
# 6. SERVEUR WEB
# ==============================================================================

class RequestHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format, *args): pass 

    def do_GET(self):
        if self.path == '/' or self.path == '/index.html': self.path = 'html_artefact_fixe.html'
        
        if self.path == '/status/robot':
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            status = {
                "mode": state.mode, "targets": state.current_targets,
                "pos": {"x": int(state.x), "y": int(state.y), "angle": int(state.angle)},
                "msg": state.last_message
            }
            self.wfile.write(json.dumps(status).encode('utf-8'))
            return
        return http.server.SimpleHTTPRequestHandler.do_GET(self)

    def do_POST(self):
        if self.path == '/control/set_mode':
            length = int(self.headers.get('content-length'))
            data = json.loads(self.rfile.read(length))
            state.mode = data.get('mode', 'manuel')
            if state.mode == "manuel": move("stop", 0)
            self.send_response(200); self.end_headers()
            return

        if self.path.startswith('/commandes') and state.mode == "manuel":
            query = parse_qs(urlparse(self.path).query)
            cmd = query.get('type', ['stop'])[0]
            speed = int(query.get('val', [80])[0])
            move(cmd, min(100, max(0, speed)))
            self.send_response(200); self.end_headers()
            return
            
        if self.path == '/control/drive' and state.mode == "manuel":
            length = int(self.headers.get('content-length'))
            data = json.loads(self.rfile.read(length))
            if robot_motors:
                try: robot_motors.ctrl.set_raw_motor_speed(int(data.get('left', 0)), int(data.get('right', 0)))
                except: pass
            self.send_response(200); self.end_headers()
            return
        self.send_error(404)

# ==============================================================================
# 7. LANCEMENT
# ==============================================================================

if __name__ == "__main__":
    print("--- ROBOT PRÊT ---")
    t_ai = threading.Thread(target=autonomy_loop, daemon=True)
    t_ai.start()
    server = http.server.HTTPServer(('0.0.0.0', SERVER_PORT), RequestHandler)
    try: server.serve_forever()
    except KeyboardInterrupt:
        move("stop", 0)
        server.server_close()