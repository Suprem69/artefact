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

# Coordonnées des Balises fixes (pour le recalage absolu)
LANDMARKS = {
    2: (150, 0),   # Droite (0°)
    1: (0, 150),   # Haut (90°)
    3: (0, -150)   # Gauche (-90°) - Note: En bas sur ton schéma, à vérifier selon repère
}

Points = { "A" :(50,80), "B" :(80,50), "C" :(80,-50), "D" :(50,-80) }

x = 0
y = 0
alpha = 0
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
        cam = position_class.get_camera()
        print("[Init] Moteurs prêts.")
    except Exception as e:
        print(f"[Init] Erreur connexion I2C: {e}")
        robot_motors = None
except ImportError:
    print("[Init] Drivers moteurs absents. Mode Simulation.")
    robot_motors = None


# --- INITIALISATION CAMERA ---
try:
    import position_class
    print("importation position_class")
    try:
        cam = position_class.get_camera()
        print("camera initialisee")
    except Exception as e:
        print(f"[Init] Erreur intitialisation cam: {e}")
except ImportError:
    print("erreur importation position_class")
    

# ==============================================================================
# PARTIE 0: INITIALISATION MATÉRIELLE
# ==============================================================================

DEFAULT_MOTOR_SPEED_MOVE = 30 # (sur 100)
DEFAULT_MOTOR_SPEED_TURN = 20

robot_controller = None
robot_motors = None

print("Initialisation du contrôleur moteur...")
try:
    i2c_bus = 8 # Bus I2C par défaut de la RPi
    robot_controller = controller.Controller(i2c_bus)
    # IMPORTANT: Assurez-vous d'utiliser la version CORRIGÉE
    # de controle_deplacement.py que je vous ai donnée (avec l'indentation).
    robot_motors = controle_deplacement.Controle_deplacement(robot_controller)
    robot_motors.stop() # S'assurer que tout est arrêté au démarrage
    print("Contrôleur moteur initialisé avec succès.")
except Exception as e:
    print(f"ERREUR FATALE: Impossible d'initialiser le contrôleur moteur sur le bus I2C {i2c_bus}.")
    print(f"Erreur: {e}")
    robot_motors = None

# ==============================================================================
# PARTIE 2: SERVEUR HTTP (Basé sur votre code)
# ==============================================================================

#Classe permettant de gérer les requêtes HTTP
class GestionnaireRequetes(http.server.SimpleHTTPRequestHandler):

    def _set_headers(self, code):
        self.send_response(code)
        self.end_headers()

    # Traitement d'une requete GET
    def do_GET(self):
        # On sert le fichier HTML simplifié (manuel uniquement)
        if self.path == '/' or self.path == '' or self.path.startswith('index'):
            try:
                self.send_response(200)
                self.send_header('Content-type', 'text/html')
                self.end_headers()
                # Lire le contenu du fichier html_manuel_seul.html
                with open('index.html', 'rb') as file:
                    html_content = file.read()
                # Mettre le fichier lu comme corps de la réponse
                self.wfile.write(html_content)
            except FileNotFoundError:
                 print("ERREUR: Fichier 'html_manuel_seul.html' non trouvé.")
                 self.send_error(404, "Fichier non trouvé: html_manuel_seul.html")
            except:
                self.send_error(500, "Erreur interne du serveur")


        else:
            self.send_error(404, "Fichier non trouvé")

    # Traitement d'une requete POST
    def do_POST(self):
        # On s'attend à recevoir une requete POST dont l'URL est "/commandes?type=..."
        if self.path.startswith('/commandes'):

            # --- AJOUT DE LA LOGIQUE MOTEUR ---
            if not robot_motors:
                print("Commande reçue, mais le contrôleur moteur n'est pas initialisé.")
                self.send_error(500, "Contrôleur moteur non initialisé")
                return

            try:
                parsed_url = urlparse(self.path)
                cmd_type = parse_qs(parsed_url.query)['type'][0]

                print(f"[Serveur HTTP] Commande manuelle reçue: {cmd_type}")

                # --- C'est ici qu'on appelle les moteurs ---
                if cmd_type == "avancer":
                    robot_motors.avancer(DEFAULT_MOTOR_SPEED_MOVE)
                elif cmd_type == "reculer":
                    robot_motors.reculer(DEFAULT_MOTOR_SPEED_MOVE)
                elif cmd_type == "gauche":
                    robot_motors.tourner_gauche(DEFAULT_MOTOR_SPEED_TURN)
                elif cmd_type == "droite":
                    robot_motors.tourner_droite(DEFAULT_MOTOR_SPEED_TURN)
                elif cmd_type == "stop":
                    robot_motors.stop()
                else:
                    print(f"Commande inconnue: {cmd_type}")
                    self.send_error(400, "Commande inconnue")
                    return

                self._set_headers(200) # C'est bon, on renvoie 200 OK

            except Exception as e:
                print(f'Erreur lors du traitement du POST : {e}' )
                self.send_error(400, "Erreur dans la requête POST")
        else:
            print('Requête POST inconnue ' + str(self.path) )
            self.send_error(404, "Route POST inconnue")

def send_post(url):
    try:
        response = requests.post(url, timeout=0.2)
        if response.status_code != 200:
            print(f"Erreur communication: {response.status_code}")   
        data = respons.json()
        markers = data["markers"]
        return markers[0]
    except requests.RequestException as e:
        print(f"Erreur lors de la requête: {e}")


#Fonction principale du mode automatique

def pos(x_new, y_new, alpha_new):
    id_balise, x_balise, y_balise, alpha_balise, zone = cam.detect_position()
    if id_balise in LANDMARKS:
        x = x_balise
        y = y_balise
        alpha = alpha_balise
    else :
        x = x_new
        y = y_new
        alpha = alpha_new
    send_post(f"http://proj103.r2.enst.fr/api/pos?x={x}&y={y}&angle={alpha}")


def goto(a, b):
    d = sqrt((a-x)**2 + (b-y)**2)
    if b - y < 0 :
        angle = -(math.acos((a-x)/d))
    else :  
        angle = math.acos((a-x)/d)

    turn_to_angle(angle)

    nb_ticks = self._ticks_par_distance(abs(d)/100)
    rel = self._reset_encoders()

    robot_motors.avancer(20)
    dx = 0.055 * math.cos(alpha)
    dy = 0.055 * math.sin(alpha)

    while True:
        if c_t >= 1:
            pos(x + dx, y +dy, alpha)
            c_t = 0
        gauche, droite = self._get_relative_ticks(rel)
        if abs(gauche) >= abs(nb_ticks) or abs(droite) >= abs(nb_ticks):
            break
        time.sleep(0.01)
        c_t += 0.01
        dx = 0.055 * math.cos(alpha)
        dy = 0.055 * math.sin(alpha)
        
    ctrl.standby()    

def turn_to_angle(angle):
    theta = angle - alpha
    nb_ticks = robot_motors._ticks_par_angle(theta)
    rel = robot_motors._reset_encoders()

    if theta > 0:
        robot_motors.tourner_gauche(20)
        d_angle = math.pi/5
    else :
        robot_motors.tourner_droite(20)
        d_angle = -math.pi/5

    c_t = 0

    while True:
        if c_t >= 1:
            pos(x, y, alpha + d_angle )
            c_t = 0
        gauche, droite = self._get_relative_ticks(rel)
        if abs(gauche) >= abs(nb_ticks) or abs(droite) >= abs(nb_ticks):
            break
        time.sleep(0.01)
        c_t += 0.01

    ctrl.standby()

def capture_drapeau(id_balise, zone, val):
    next_balise = send_post(f"http://proj103.r2.enst.fr/api/marker?id={id_balise}&sector={zone}&inner={val}")
    robot_motors.danser(20)
    return next_balise
        
def code_auto():
    #code repérage de balise puis donc mise à jour de la position

    goto(Points["A"])
    #code repérage

    turn_to_angle(-(math.pi * 5)/8)
    if # balide détecter :
        
        next_balise = capture_drapeau(id_balise, "A", 1)
    else :
        goto(Points["B"])
        #code repérage

        turn_to_angle(-(math.pi * 7)/8)
        if # balise détecter:

            next_balise = capture_drapeau(id_balise, "B", 1)
        else :
            goto(Points["C"])
            #code repérage

            turn_to_angle((math.pi * 7)/8)
            if # balise détecter:

                next_balise = capture_drapeau(id_balise, "C", 1)
            else :
                goto(Points["D"])
                #code repérage

                turn_to_angle((math.pi * 5)/8)
                if # balide détecter :
        
                    next_balise = capture_drapeau(id_balise, "D", 1)

    id_balise = next_balise
    goto(Points["A"])
    #code repérage

    turn_to_angle((math.pi * 3) / 8)
    if # balide détecter :
        
        next_balise = capture_drapeau(id_balise, "A", 0)
    else :
        goto(Points["B"])
        #code repérage

        turn_to_angle(math.pi / 8)
        if # balise détecter:

            next_balise = capture_drapeau(id_balise, "B", 0)
        else :
            goto(Points["C"])
            #code repérage

            turn_to_angle(-(math.pi / 8))
            if # balise détecter:

                next_balise = capture_drapeau(id_balise, "C", 0)
            else :
                goto(Points["D"])
                #code repérage

                turn_to_angle(-(math.pi * 3)/8)
                if # balide détecter :
        
                    next_balise = capture_drapeau(id_balise, "D", 0)


    id_balise = next_balise
    goto(Points["A"])
    #code repérage

    turn_to_angle((math.pi * 3) / 8)
    if # balide détecter :
        
        next_balise = capture_drapeau(id_balise, "A", 0)
    else :
        goto(Points["B"])
        #code repérage

        turn_to_angle(math.pi / 8)
        if # balise détecter:

            next_balise = capture_drapeau(id_balise, "B", 0)
        else :
            goto(Points["C"])
            #code repérage

            turn_to_angle(-(math.pi / 8))
            if # balise détecter:

                next_balise = capture_drapeau(id_balise, "C", 0)
            else :
                goto(Points["D"])
                #code repérage

                turn_to_angle(-(math.pi * 3)/8)
                if # balide détecter :
        
                    next_balise = capture_drapeau(id_balise, "D", 0)
    




# ==============================================================================
# PARTIE 4: DÉMARRAGE
# ==============================================================================

if __name__ == "__main__":
    if not robot_motors:
        print("ATTENTION: Le contrôleur moteur n'est pas initialisé.")
        print("Le serveur démarre en mode dégradé.")

    print("--- Démarrage du contrôleur Robot (Mode MANUEL SEULEMENT) ---")

    # Créer un objet de la classe GestionnaireRequetes
    mon_gestionnaire = GestionnaireRequetes

    # Créer un serveur HTTP sur le port 8000
    PORT = 8000
    httpd = http.server.HTTPServer(("", PORT), mon_gestionnaire)

    print(f"Serveur démarré sur http://137.194.173.54:{PORT}")
    print("Utilisez Ctrl+C pour arrêter.")

    # On lance le serveur pour qu'il tourne jusqu'à l'arrêt du programme
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n[Main] Arrêt du robot (Ctrl+C).")
    finally:
        httpd.server_close()
        if robot_motors:
            print("[Main] Arrêt de sécurité des moteurs.")
            robot_motors.stop()
