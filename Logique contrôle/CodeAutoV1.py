import http.server
from urllib.parse import urlparse, parse_qs
import threading
import time
import json
import requests
import os

# ==============================================================================
# 1. CONFIGURATION & MATÉRIEL
# ==============================================================================

SERVER_PORT = 8000
API_URL = "http://proj103.r2.enst.fr/api"

# Vitesses
SPEED_MANUAL = 80
SPEED_AUTO_MOVE = 40
SPEED_AUTO_TURN = 30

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
        self.mode = "manuel"  # 'manuel' ou 'autonome'
        self.race_status = "inconnu"
        self.current_targets = [] # Liste des drapeaux à trouver [5, 9...]
        self.last_message = "Prêt"
        
        # Position estimée (mise à jour par la vision)
        self.x = 0
        self.y = 0
        self.angle = 0

state = RobotState()

# ==============================================================================
# 3. FONCTIONS VISION (À REMPLIR)
# ==============================================================================

def get_vision_data():
    """
    C'EST ICI QUE TU DOIS BRANCHER LE CODE DE TA CAMÉRA.
    Cette fonction est appelée en boucle par le mode autonome.
    
    Doit retourner : (id_trouve, distance_cm, angle_degres)
    Si rien n'est vu : retourner (None, 0, 0)
    """
    # --- Simulation pour test (A REMPLACER) ---
    # import camera_module
    # return camera_module.detect()
    return (None, 0, 0)
    # ------------------------------------------

# ==============================================================================
# 4. LOGIQUE AUTONOME (STRATÉGIE "VISUAL SERVOING")
# ==============================================================================

def autonomy_loop():
    print("[Auto] Thread IA démarré.")
    
    last_pos_sent = 0
    last_list_check = 0
    
    while True:
        time.sleep(0.1) # Pause pour ne pas surcharger le CPU
        
        # Si on est en manuel, on ne fait rien
        if state.mode != "autonome":
            continue

        now = time.time()

        # --- A. ENVOI POSITION (1x / seconde - Exigence) ---
        if now - last_pos_sent > 1.0:
            try:
                # On utilise la dernière position connue
                requests.post(f"{API_URL}/pos", params={'x': int(state.x), 'y': int(state.y), 'angle': int(state.angle)}, timeout=0.5)
                last_pos_sent = now
            except: pass # On ignore les erreurs réseau pour ne pas planter

        # --- B. RÉCUPÉRATION DES CIBLES ---
        # Si on n'a pas de cibles, on demande au serveur
        if not state.current_targets:
            if now - last_list_check > 2.0:
                last_list_check = now
                try:
                    r = requests.get(f"{API_URL}/list", timeout=1)
                    if r.status_code == 200:
                        data = r.json()
                        state.current_targets = data.get('markers', [])
                        print(f"[Auto] Cibles reçues: {state.current_targets}")
                except: pass

        # Si toujours pas de cible, on attend (ou on scanne)
        if not state.current_targets:
            continue

        target_id = state.current_targets[0] # On chasse le premier de la liste

        # --- C. STRATÉGIE VISUELLE ---
        seen_id, dist, angle = get_vision_data()

        # Si on voit le BON drapeau
        if seen_id == target_id:
            
            # 1. ALIGNEMENT (Si l'angle est mauvais)
            if abs(angle) > 8: # Tolérance de 8 degrés
                print(f"[Auto] Alignement (Angle: {angle})")
                if robot_motors:
                    if angle > 0: robot_motors.tourner_droite(SPEED_AUTO_TURN)
                    else: robot_motors.tourner_gauche(SPEED_AUTO_TURN)
                    time.sleep(0.1)
                    robot_motors.stop()
            
            # 2. APPROCHE (Si on est loin)
            elif dist > 25: # On s'arrête à 25cm
                print(f"[Auto] Approche (Dist: {dist})")
                if robot_motors:
                    robot_motors.avancer(SPEED_AUTO_MOVE)
                    time.sleep(0.2)
                    robot_motors.stop()

            # 3. CAPTURE (On est proche et aligné)
            else:
                print(f"[Auto] Tentative capture drapeau {target_id}...")
                if robot_motors: robot_motors.stop()
                
                try:
                    # On envoie la capture (secteur 'A' par défaut, à améliorer si possible)
                    r = requests.post(f"{API_URL}/marker", params={'id': target_id, 'sector': 'A', 'inner': 0}, timeout=1)
                    
                    if r.status_code == 200:
                        print("[Auto] CAPTURE OK !")
                        
                        # EXIGENCE : Rotation 360°
                        print("[Auto] Rotation 360°...")
                        if robot_motors: robot_motors.tourner(360, SPEED_AUTO_TURN)
                        
                        # On enlève la cible locale pour forcer le rafraîchissement
                        state.current_targets.pop(0)
                        
                        # Petit recul pour dégager la vue
                        if robot_motors:
                            robot_motors.reculer(SPEED_AUTO_MOVE)
                            time.sleep(1.0)
                            robot_motors.stop()
                    else:
                        print(f"[Auto] Capture refusée: {r.status_code}")
                        time.sleep(1) # On attend un peu avant de réessayer
                except Exception as e:
                    print(f"[Auto] Erreur API: {e}")

        # Si on ne voit PAS le bon drapeau -> SCAN
        else:
            # On tourne doucement pour chercher
            if robot_motors:
                robot_motors.tourner_gauche(SPEED_AUTO_TURN)
                time.sleep(0.15)
                robot_motors.stop()
                time.sleep(0.3) # Pause pour laisser la caméra faire le point

# ==============================================================================
# 5. SERVEUR WEB (MANUEL + RELAIS COMMANDES)
# ==============================================================================

class RobotRequestHandler(http.server.SimpleHTTPRequestHandler):
    
    def do_GET(self):
        # Sert les fichiers HTML/CSS
        if self.path == '/' or self.path == '/index.html':
            self.path = 'html_artefact_fixe.html' # On force ton fichier HTML
        
        # API : État du robot (pour l'interface)
        if self.path == '/status/robot':
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            status = {
                "mode": state.mode,
                "targets": state.current_targets,
                "msg": state.last_message
            }
            self.wfile.write(json.dumps(status).encode('utf-8'))
            return

        return http.server.SimpleHTTPRequestHandler.do_GET(self)

    def do_POST(self):
        # Gestion du changement de MODE
        if self.path == '/control/set_mode':
            length = int(self.headers.get('content-length'))
            data = json.loads(self.rfile.read(length))
            new_mode = data.get('mode')
            
            if new_mode in ["manuel", "autonome"]:
                state.mode = new_mode
                print(f"[Web] Mode changé : {state.mode}")
                if state.mode == "manuel" and robot_motors:
                    robot_motors.stop()
                
                self.send_response(200)
                self.send_header('Content-type', 'application/json')
                self.end_headers()
                self.wfile.write(json.dumps({"status": "ok"}).encode('utf-8'))
            return

        # Gestion du Pilotage MANUEL (Boutons)
        if self.path.startswith('/commandes'):
            if state.mode != "manuel":
                self.send_error(403, "Robot en mode autonome")
                return

            if not robot_motors:
                self.send_response(200); self.end_headers(); return

            query = parse_qs(urlparse(self.path).query)
            cmd = query.get('type', ['stop'])[0]
            speed = int(query.get('val', [SPEED_MANUAL])[0])
            
            # Protection vitesse max
            speed = min(100, max(0, speed))

            if cmd == "avancer": robot_motors.avancer(speed)
            elif cmd == "reculer": robot_motors.reculer(speed)
            elif cmd == "gauche": robot_motors.tourner_gauche(speed)
            elif cmd == "droite": robot_motors.tourner_droite(speed)
            elif cmd == "stop": robot_motors.stop()
            
            self.send_response(200)
            self.end_headers()
            return

        # Gestion du Pilotage MANUEL (Joystick)
        if self.path == '/control/drive':
            if state.mode != "manuel": return
            length = int(self.headers.get('content-length'))
            data = json.loads(self.rfile.read(length))
            
            if robot_motors:
                left = int(data.get('left', 0))
                right = int(data.get('right', 0))
                # Appel direct au controleur bas niveau pour le joystick
                try: robot_motors.ctrl.set_raw_motor_speed(left, right)
                except: pass
            
            self.send_response(200)
            self.end_headers()
            return

        self.send_error(404)

# ==============================================================================
# 6. DÉMARRAGE
# ==============================================================================

if __name__ == "__main__":
    print("--- DÉMARRAGE DU ROBOT COMPLET ---")
    print(f"Serveur Web : http://137.194.173.54:{SERVER_PORT}")
    
    # 1. Lancer la logique autonome dans un thread séparé
    t_ai = threading.Thread(target=autonomy_loop, daemon=True)
    t_ai.start()

    # 2. Lancer le serveur Web (Bloquant)
    server = http.server.HTTPServer(('137.194.173.54', SERVER_PORT), RobotRequestHandler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("Arrêt demandé.")
        if robot_motors: robot_motors.stop()
        server.server_close()