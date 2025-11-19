import http.server
from urllib.parse import urlparse, parse_qs
import threading
import time
import json
import requests
import math
import os

# ==============================================================================
# 1. CONFIGURATION & ETAT
# ==============================================================================

SERVER_PORT = 8000
API_URL = "http://proj103.r2.enst.fr/api"

# Tes points de passage
Points = { "A": (50, 80), "B": (80, 50), "C": (80, -50), "D": (50, -80) }

# Balises (pour recalage éventuel)
LANDMARKS = { 2: (150, 0), 1: (0, 150), 3: (0, -150) }

# Position globale estimée
x = 0
y = 0
alpha = 0

# État du mode (Sécurité)
current_mode = "manuel" # 'manuel' ou 'auto'
current_targets = []    # Liste des drapeaux à trouver

# --- INITIALISATION MOTEURS & CAMÉRA ---
cam = None
robot_motors = None
robot_controller = None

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
        robot_controller = controller.Controller(i2c_bus)
        robot_motors = controle_deplacement.Controle_deplacement(robot_controller)
        robot_motors.stop()

        if position_class:
            cam = position_class.get_camera()

        print("[Init] Moteurs prêts.")
    except Exception as e:
        print(f"[Init] Erreur Matériel: {e}")
        robot_motors = None
except ImportError:
    print("[Init] Drivers moteurs absents. Mode Simulation.")
    robot_motors = None

# Vitesses
DEFAULT_MOTOR_SPEED_MOVE = 30
DEFAULT_MOTOR_SPEED_TURN = 20

# ==============================================================================
# 2. FONCTIONS DE NAVIGATION
# ==============================================================================

def send_post(url):
    try:
        # Timeout court pour ne pas bloquer le robot
        requests.post(url, timeout=0.2)
    except Exception as e:
        print(f"Erreur requête: {e}")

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

def envoyer_requette(x_new, y_new, alpha_new):
    send_post(f"http://proj103.r2.enst.fr/api/pos?x={x_new}&y={y_new}&angle={alpha_new}")

def turn_to_angle(target_angle):
    """ Tourne vers un angle absolu (radians) """
    global x, y, alpha
    theta = target_angle - alpha

    if not robot_motors: return # Simulation

    nb_ticks = robot_motors._ticks_par_angle(math.degrees(theta))
    rel = robot_motors._reset_encoders()

    if theta > 0:
        robot_motors.tourner_gauche(20)
        d_angle = 0.48
    else:
        robot_motors.tourner_droite(20)
        d_angle = -0.48

    c_t = 0
    while True:
        if c_t >= 1:
            envoyer_requette(x, y, alpha + d_angle)
            alpha = alpha + d_angle
            print("alpha =", alpha)
            c_t = 0

        gauche, droite = robot_motors._get_relative_ticks(rel)
        if abs(gauche) >= abs(nb_ticks) or abs(droite) >= abs(nb_ticks):
            break
        time.sleep(0.05)
        c_t += 0.05

    robot_motors.stop()

def deplacer(distance, vitesse):
        nb_ticks = robot_motors._ticks_par_distance(abs(distance)/100)
        rel = robot_motors._reset_encoders()

        if distance > 0:
            robot_motors.avancer(vitesse)
        else :
            robot_motors.reculer(vitesse)
        
        dx = 5.2 * math.cos(alpha)
        dy = 5.2 * math.sin(alpha)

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


def goto(a, b):
    global x, y, alpha
    
    if not robot_motors:
        print(f"[Simu] Goto {a},{b}")
        x, y = a, b
        time.sleep(1)
        return

    d = math.sqrt((a-x)**2 + (b-y)**2)
    print("d =",d)
    
    # Calcul angle cible
    if b - y < 0 :
        target_angle = -(math.acos((a-x)/d))
    else :  
        target_angle = math.acos((a-x)/d)
    print("target_angle =",target_angle)
        
    # 1. Rotation
    if target_angle != alpha:
        turn_to_angle(target_angle)
    
    time.sleep(0.2)
    
    # 2. Avance
    nb_ticks = robot_motors._ticks_par_distance(d/100.0) # d en cm
    print("nb_ticks =",nb_ticks)
    rel = robot_motors._reset_encoders()
    print("appel de avancer()")
    robot_motors.avancer(20)

    dx = math.cos(alpha) * 5.2
    dy =  math.sin(alpha) * 5.2

    c_t = 0
    while True:
        print("c_t =", c_t)
        if c_t >= 1:
            x = x + dx
            y = y + dy
            print("x=",x, "y=",y)
            c_t = 0
            envoyer_requette(x,y,alpha)

        gauche, droite = robot_motors._get_relative_ticks(rel)
        if abs(gauche) >= abs(nb_ticks) or abs(droite) >= abs(nb_ticks):
            break
        time.sleep(0.05)
        c_t += 0.05

    robot_motors.stop()
    reperage()
    x_arriv, y_arriv = x,y 
    d=sqrt((a-x_arriv)**2 + (b-y_arriv)**2)
    if d>15:
        goto(a,b)

def thread_manual_odometry():
    """
    Met à jour x, y, alpha en temps réel quand on pilote en manuel.
    """
    global x, y, alpha

    dt = 0.1 # 10 Hz

    while True:
        time.sleep(dt)

        # On ne fait ça qu'en mode manuel et si on bouge
        if current_mode == "manuel" and current_manual_action != "stop":

            dist_step = CM_PER_SECOND * dt
            angle_step = math.radians(DEG_PER_SECOND * dt)

            if current_manual_action == "avancer":
                x += math.cos(alpha) * dist_step
                y += math.sin(alpha) * dist_step

            elif current_manual_action == "reculer":
                x -= math.cos(alpha) * dist_step
                y -= math.sin(alpha) * dist_step

            elif current_manual_action == "gauche":
                alpha += angle_step

            elif current_manual_action == "droite":
                alpha -= angle_step

            # Normalisation angle (-pi à pi)
            alpha = (alpha + math.pi) % (2 * math.pi) - math.pi

# ==============================================================================
# 3. REPÉRAGE & CAPTURE
# ==============================================================================

def reperage():
    """ Tourne sur soi-même pour se recaler sur une balise connue """
    print("[Auto] Recalage...")
    if not robot_motors: return

    robot_motors.tourner_gauche(15)
    start = time.time()
    found = False

    while time.time() - start < 20: # Max 10s de recherche
        if cam:
            try:
                mid, cx, cy, calpha, _ = cam.detect_position() # (id, x, y, alpha, zone)
                if mid in LANDMARKS:
                    robot_motors.stop()
                    print(f"[Auto] Recalé sur balise {mid}")
                    pos(cx, cy, calpha) # Mise à jour officielle
                    found = True
                    break
            except: pass
        time.sleep(0.05)

    robot_motors.stop()

def capture_drapeau(id_balise, zone, val):
    print(f"[Auto] Capture drapeau {id_balise}")
    send_post(f"{API_URL}/marker?id={id_balise}&sector={zone}&inner={val}")

    if robot_motors:
        # Danse 360° (Exigence)
        robot_motors.danser(20)

# ==============================================================================
# 4. SÉQUENCE AUTONOME SIMPLIFIÉE
# ==============================================================================

def check_point(point_name, looking_inner):
    """
    Va au point, se repère, regarde dans la bonne direction,
    et capture si drapeau vu.
    """
    # 1. Aller au point
    target = Points[point_name]
    goto(target[0], target[1])

    

    # 3. Orienter le regard
    if looking_inner:
        # Regarder le centre (0,0) pour les drapeaux INTÉRIEURS
        angle_target = math.atan2(-y, -x) + math.pi
        val_inner = 1 # C'est un drapeau intérieur
    else:
        # Regarder l'extérieur pour les drapeaux EXTÉRIEURS
        angle_target = math.atan2(y, x)
        val_inner = 0 # C'est un drapeau extérieur

    turn_to_angle(angle_target)
    time.sleep(0.1) # Stabilisation image

    # 4. Vérifier si on voit le bon drapeau
    if cam and current_targets:
        try:
            mid, cx, cy, calpha, _ = cam.detect_position() # (id, x, y, alpha, zone)
            if res:
                seen_id = mid
                # Si c'est le drapeau qu'on cherche (le premier de la liste)
                if seen_id == current_targets[0]:
                    distance_to_balise = cam.estimate_distance_cm(FOCAL_PX, W_cm, W_px)
                    print(f"[Auto] Cible {seen_id} vue !")
                    capture_drapeau(seen_id, point_name, val_inner)
                    return True # Trouvé !
        except: pass

    return False # Rien trouvé ici

def code_auto():
    print("[Auto] Séquence démarrée.")
    
    # Au début, on ne demande PAS forcement la liste (car tu as dit qu'il n'y en a pas)
    # Mais on essaye quand même au cas où.
    update_targets()
    
    path = ["A", "B", "C", "D"]
    
    # --- PHASE 1 : INTÉRIEUR (Premier Drapeau) ---
    # On cherche n'importe quel drapeau valide vers l'intérieur
    print("[Auto] Phase 1: Recherche Intérieur (Initiative)")
    found_p1 = False
    for p in path:
        if check_point(p, True):
            found_p1 = True
            # UNE FOIS CAPTURÉ, ON DEMANDE LA LISTE POUR LA SUITE
            print("[Auto] Premier drapeau fait. Demande des suivants...")
            time.sleep(1) # Petite pause
            update_targets() 
            break 
    
    # Si on n'a rien trouvé au premier tour, on arrête ou on continue ?
    # On continue vers la phase 2 au cas où.

    # --- PHASE 2 : EXTÉRIEUR 1 ---
    print("[Auto] Phase 2: Recherche Extérieur 1")
    for p in path: 
        if check_point(p, False):
            update_targets(); break

    # --- PHASE 3 : EXTÉRIEUR 2 ---
    print("[Auto] Phase 3: Recherche Extérieur 2")
    for p in path:
        if check_point(p, False):
            update_targets(); break
            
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
# 5. SERVEUR HTTP (Sécurisé)
# ==============================================================================

class GestionnaireRequetes(http.server.SimpleHTTPRequestHandler):
    def _set_headers(self, code):
        self.send_response(code)
        self.end_headers()

    def do_GET(self):
        if self.path == '/' or self.path.startswith('/index'):
            try:
                fname = 'index.html' if os.path.exists('index.html') else 'html_manuel_seul.html'
                with open(fname, 'rb') as file:
                    self._set_headers(200)
                    self.wfile.write(file.read())
            except: self.send_error(404)

        # API STATUS (C'est ici que l'interface récupère X et Y)
        elif self.path == '/status/robot':
            status = {
                "mode": current_mode,
                # On envoie la position actuelle (mise à jour par le thread odométrie)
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

                # Lecture vitesse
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
    server = http.server.HTTPServer(("", SERVER_PORT), GestionnaireRequetes)
    print(f"Serveur prêt sur port {SERVER_PORT}")

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("Arrêt.")
        if robot_motors: robot_motors.stop()
        if cam: cam.camera_close()
        server.server_close()
