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
Points = { "A": (40, 90), "B": (90, 40), "C": (90, -40), "D": (40, -90) }

# Balises (pour recalage éventuel)
LANDMARKS = { 2: (150, 0), 1: (0, 150), 3: (0, -150) }

# Position globale estimée
x = 200
y = 40
alpha = math.pi

positions = []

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

# send_post() fonctionne bien mais le serveur n'est pas encore ouvert
def send_post(url):
    try:
        # Timeout court pour ne pas bloquer le robot
        requests.post(url, timeout=0.2)
    except Exception as e:
        print(f"Erreur requête: {e}")

# envoyer_requette() fonctionne bien
def envoyer_requette(x_new, y_new):
    global positions
    print(f"j'envoie requette : http://proj103.r2.enst.fr/api/pos?x={x_new}&y={y_new}")
    positions.append((x_new,y_new))
#    send_post(f"http://proj103.r2.enst.fr/api/pos?x={x_new}&y={y_new}")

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


# turn_to_angle() fonctionne bien
def turn_to_angle(target_angle):
    print("[TURN TO ANGLE] début turn to angle vers target =", target_angle)
    """ Tourne vers un angle absolu (radians) """
    global x, y, alpha
    theta = target_angle - alpha

    if not robot_motors: return # Simulation

    nb_ticks = robot_motors._ticks_par_angle(math.degrees(theta))
    rel = robot_motors._reset_encoders()

    if theta > 0:
        robot_motors.tourner_gauche(DEFAULT_MOTOR_SPEED_TURN)
    else:
        robot_motors.tourner_droite(DEFAULT_MOTOR_SPEED_TURN)

    c_t = 0
    while True:
        if c_t >= 1:
            envoyer_requette(x, y)
            c_t = 0

        gauche, droite = robot_motors._get_relative_ticks(rel)
        if abs(gauche) >= abs(nb_ticks) or abs(droite) >= abs(nb_ticks):
            break
        time.sleep(0.05)
        c_t += 0.05
    alpha = target_angle
    envoyer_requette(x, y)
    robot_motors.stop()

def deplacer(distance, vitesse):
    global x, y, alpha
    print("[DEPLACER] début deplacer de", distance, "cm")
    print(f"[DEPLACER] à partir de x={x} y={y}")
    
    nb_ticks = robot_motors._ticks_par_distance(abs(distance)/100)
    rel = robot_motors._reset_encoders()

    direction = 1 if distance > 0 else -1
    speed = max(0, min(abs(vitesse), robot_motors.vitesse_max))
    robot_motors.ctrl.set_raw_motor_speed(direction * speed, direction * speed)
        
    dx = 5.2 * math.cos(alpha)
    dy = 5.2 * math.sin(alpha)

    c_t = 0

    while True:
        if c_t >= 1:
            x = x + dx
            y = y + dy
            envoyer_requette(x, y)
            c_t = 0
        gauche, droite = robot_motors._get_relative_ticks(rel)
        if abs(gauche) >= abs(nb_ticks) or abs(droite) >= abs(nb_ticks):
            break
        time.sleep(0.05)
        c_t += 0.05
#    x = x + distance * math.cos(alpha)
#    y = y + distance * math.sin(alpha)
#    print(f"[DEPLACER] fin deplacement, x={x} y={y}")
#    envoyer_requette(x,y)
    robot_motors.stop()

    


# goto fonctionne bien
def goto(a, b):
    print(f"goto({a},{b})")
    global x, y, alpha
    
    if not robot_motors:
        print(f"[Simu] Goto {a},{b}")
        x, y = a, b
        time.sleep(1)
        return

    d = math.sqrt((a-x)**2 + (b-y)**2)
    print("[GOTO] d =",d)
    
    # Calcul angle cible
    if b - y < 0 :
        target_angle = -(math.acos((a-x)/d))
    else :  
        target_angle = math.acos((a-x)/d)
    print("[GOTO] target_angle =",target_angle)
        
    # 1. Rotation
    if target_angle != alpha:
        turn_to_angle(target_angle)
    
    time.sleep(0.2)
    
    # 2. Avance
    d_liste = [d]
    while d_liste[0]>100:
        d_liste[0] = d_liste[0] - 100
        d_liste.append(100)
    for l in d_liste :
        nb_ticks = robot_motors._ticks_par_distance(l/100.0) # d en cm
        
        rel = robot_motors._reset_encoders()
        print("[GOTO] appel de avancer()")
        robot_motors.avancer(DEFAULT_MOTOR_SPEED_MOVE)

        dx = 5.2 * math.cos(alpha)
        dy = 5.2 * math.sin(alpha)

        c_t = 0

        while True:
            if c_t >= 1:
                x = x + dx
                y = y + dy
                envoyer_requette(x, y)
                c_t = 0
            gauche, droite = robot_motors._get_relative_ticks(rel)
            if abs(gauche) >= abs(nb_ticks) or abs(droite) >= abs(nb_ticks):
                break
            time.sleep(0.05)
            c_t += 0.05
    x = a
    y = b
    envoyer_requette(x,y)
    print(f"je pense etre arrivé à {x} , {y} ")

    robot_motors.stop()
#    if d>15:
#        goto(a,b)


# ==============================================================================
# 3. REPÉRAGE & CAPTURE
# ==============================================================================

def reperage1():
    global x,y,alpha
    """ Tourne sur soi-même pour se recaler sur une balise connue """
    print("[REPERAGE1] Recalage vers 1...")
    if not robot_motors: return
    start = time.time()

    while time.time() - start < 50: # Max 10s de recherche
        mid, cx, cy, calpha, _ = cam.detect_position() # (id, x, y, alpha, zone)
        print(mid)
        if mid == 1:
            print(f"[REPERAGE1] Recalé sur balise {mid}")
            print(f"[REPERAGE1] x={cx} y={cy} alpha={calpha}")
            envoyer_requette(cx, cy) # Mise à jour officielle
            break
        robot_motors.tourner_droite(DEFAULT_MOTOR_SPEED_TURN)

    robot_motors.stop()
    x = cx
    y = cy
    alpha = calpha
    return cx,cy,calpha

def reperage2():
    global x,y,alpha
    """ Tourne sur soi-même pour se recaler sur une balise connue """
    print("[REPERAGE2] Recalage vers 2...")
    if not robot_motors: return
    start = time.time()

    while time.time() - start < 50: # Max 10s de recherche
        mid, cx, cy, calpha, _ = cam.detect_position() # (id, x, y, alpha, zone)
        print(mid)
        if mid == 2:
            print(f"[REPERAGE2] Recalé sur balise {mid}")
            print(f"[REPERAGE2] x={cx} y={cy} alpha={calpha}")
            envoyer_requette(cx, cy) # Mise à jour officielle
            break
        robot_motors.tourner_gauche(DEFAULT_MOTOR_SPEED_TURN)

    robot_motors.stop()
    x = cx
    y = cy
    alpha = calpha
    return cx,cy,calpha


def reperage3():
    global x,y,alpha
    """ Tourne sur soi-même pour se recaler sur une balise connue """
    print("[REPERAGE2] Recalage vers 3...")
    if not robot_motors: return
    start = time.time()

    while time.time() - start < 50: # Max 10s de recherche
        mid, cx, cy, calpha, _ = cam.detect_position() # (id, x, y, alpha, zone)
        print(mid)
        if mid == 3:
            print(f"[REPERAGE2] Recalé sur balise {mid}")
            print(f"[REPERAGE2] x={cx} y={cy} alpha={calpha}")
            envoyer_requette(cx, cy) # Mise à jour officielle
            break
        robot_motors.tourner_gauche(DEFAULT_MOTOR_SPEED_TURN)

    robot_motors.stop()
    x = cx
    y = cy
    alpha = calpha
    return cx,cy,calpha


def capture_drapeau(id_balise, zone, val):
    print(f"[Auto] Capture drapeau {id_balise}")
    send_post(f"{API_URL}/marker?id={id_balise}&sector={zone}&inner={val}")

    if robot_motors:
        # Danse 360° (Exigence)
        robot_motors.danser(DEFAULT_MOTOR_SPEED_TURN)

# ==============================================================================
# 4. SÉQUENCE AUTONOME SIMPLIFIÉE
# ==============================================================================


def check_point_inner(point_name):
    """
    Va au point, se repère, regarde dans la bonne direction,
    et capture si drapeau vu.
    """
    # 1. Aller au point
    target = Points[point_name]
    print("[CHECKPPOINT inner] target sector =", target)
    goto(target[0], target[1])
    """
    if point_name == "A":
        reperage1()
    if point_name=="B" or point_name=="C":
        reperage2()
    if point_name=="D":
        reperage3()
    """
    # 3. Orienter le regard
    # Regarder le centre (0,0) pour les drapeaux INTÉRIEURS
    if y*x<0:
        angle_target = math.atan2(y, x) + math.pi
    if y*x>0:
        angle_target = math.atan2(y, x) - math.pi
    print("target angle vers le centre :", angle_target)
    turn_to_angle(angle_target)

    # Calculer la distance à la balise
    distance, seen_id = cam.distance_and_id_balise_inner()
    if distance >= 0:
        print(f"[CHECKPPOINT inner] Cible inner {seen_id} vue à {distance} cm !")
        deplacer(distance - 25, DEFAULT_MOTOR_SPEED_MOVE)
        capture_drapeau(seen_id, point_name, 1)
        deplacer(- (distance - 25), DEFAULT_MOTOR_SPEED_MOVE)
        return True
    return False # Rien trouvé dans ce secteur


def check_point_outer(point_name):
    """
    Va au point, se repère, regarde dans la bonne direction,
    et capture si drapeau vu.
    """
    # 1. Aller au point
    target = Points[point_name]
    print("[CHECKPPOINT outer] target sector =", target)
    goto(target[0], target[1])

   
    # 3. Orienter le regard
    angle_ext = math.atan2(y, x)
    # Regarder l'extérieur pour les drapeaux Extérieurs
    print("target angle vers l'exterieur :", angle_ext)
    turn_to_angle(angle_ext)
    # Calculer la distance à la balise
    distance, seen_id = cam.distance_to_balise_id(current_targets[0])
    if distance >= 0:
        print(f"[CHECKPPOINT outer] Cible inner {seen_id} vue à {distance} cm !")
        deplacer(distance - 25, DEFAULT_MOTOR_SPEED_MOVE)
        capture_drapeau(seen_id, point_name, 0)
        deplacer(-(distance - 25), DEFAULT_MOTOR_SPEED_MOVE)
        return True
    
    
    # Regarder un peu à gauche de l'extérieur pour les drapeaux Extérieurs
    angle_target_g = angle_ext - math.radians(10)
    print("target angle vers l'exterieur :", angle_target_g)
    turn_to_angle(angle_target_g)
    # Calculer la distance à la balise
    distance, seen_id = cam.distance_to_balise_id(current_targets[0])
    if distance >= 0:
        print(f"[CHECKPPOINT outer] Cible inner {seen_id} vue à {distance} cm !")
        deplacer(distance - 25, DEFAULT_MOTOR_SPEED_MOVE)
        capture_drapeau(seen_id, point_name, 0)
        deplacer(-(distance - 25), DEFAULT_MOTOR_SPEED_MOVE)
        return True
    
        # Regarder un peu à droite de l'extérieur pour les drapeaux Extérieurs
    angle_target_d = angle_ext + math.radians(10)
    print("target angle vers l'exterieur :", angle_target_d)
    turn_to_angle(angle_target_d)
    # Calculer la distance à la balise
    distance, seen_id = cam.distance_to_balise_id(current_targets[0])
    if distance >= 0:
        print(f"[CHECKPPOINT outer] Cible inner {seen_id} vue à {distance} cm !")
        deplacer(distance - 25, DEFAULT_MOTOR_SPEED_MOVE)
        capture_drapeau(seen_id, point_name, 0)
        deplacer(-(distance - 25), DEFAULT_MOTOR_SPEED_MOVE)
        return True
    
    return False # Rien trouvé dans ce secteur



def code_auto():
    print("[Auto] Séquence démarrée.")
    print(f"xdébut={x} ydébut={y} alphadébut={alpha}")
    
    # Au début, on ne demande PAS la liste car on ne sait pas quel drapeau il faut capturer
    
    
    path1 = ["A", "B", "C", "D"]
    path2 = ["D", "C", "B", "A"]
    
    # --- PHASE 1 : INTÉRIEUR (Premier Drapeau) ---
    # On cherche n'importe quel drapeau valide vers l'intérieur
    print("[Auto] Phase 1: Recherche Intérieur (Initiative)")
    for p in path1:
        print(f"[Auto] lance check_point_inner({p})")
        drapeau = check_point_inner(p)
        print("drapeau =", drapeau)
        if drapeau:
            # UNE FOIS CAPTURÉ, ON DEMANDE LA LISTE POUR LA SUITE
            print("[Auto] Premier drapeau fait. Demande du suivant...")
            time.sleep(1) # Petite pause
            update_targets()
            print("prochaine cible = ", current_targets[0])
            secteur = p
            break 
    
    # Si on n'a rien trouvé au premier tour, on arrête ou on continue ?
    # On continue vers la phase 2 au cas où.

    # --- PHASE 2 : EXTÉRIEUR ---
    # demande l'id de la balise à aller chercher
    print("[Auto] Phase 2: Recherche Extérieur")
    if secteur in ("A", "B"):
        for p in path1:
            if check_point_outer(p):
                update_targets(); break
                
        print("[Auto] Fin Séquence.")
    else :
        for p in path2:
            if check_point_outer(p):
                update_targets(); break
                
        print("[Auto] Fin Séquence.")
        print(positions)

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

                if cmd_type == "avancer":
                    s = max(0, min(abs(speed), robot_motors.vitesse_max))
                    robot_motors.ctrl.set_raw_motor_speed(s, s)
                elif cmd_type == "reculer":
                    s = max(0, min(abs(speed), robot_motors.vitesse_max))
                    robot_motors.ctrl.set_raw_motor_speed(-s, -s)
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
