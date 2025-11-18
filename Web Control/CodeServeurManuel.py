"""
Version SIMPLIFIÉE - Mode MANUEL UNIQUEMENT
Basé sur le 'http.server' de l'équipe Web.

Ce fichier fait le minimum vital pour le pilotage manuel :
1. Initialise le vrai contrôleur moteur (controller.py + controle_deplacement.py).
2. Lance un serveur HTTP (http.server) qui :
   - Sert le fichier `html_manuel_seul.html` (corrigé, sans boutons auto).
   - Sert le fichier `css_artefact.css`.
   - Reçoit les ordres de l'UI (Avancer, Gauche, etc.) sur `/commandes`.
   - Appelle directement les fonctions des moteurs.
"""

import http.server
from urllib.parse import urlparse, parse_qs
import time

# --- VRAI IMPORTS MOTEURS ---
# Assurez-vous que controller.py et controle_deplacement.py (corrigé!)
# se trouvent dans le même dossier.
try:
    import controller
    import controle_deplacement
except ImportError:
    print("ERREUR: Impossible d'importer 'controller' ou 'controle_deplacement'.")
    print("Assurez-vous que les fichiers sont dans le même dossier.")
    exit()

# ==============================================================================
# PARTIE 0: INITIALISATION MATÉRIELLE
# ==============================================================================

DEFAULT_MOTOR_SPEED = 80 # (sur 100)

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
        if self.path == '/' or self.path == '' or self.path.startswith('/html_manuel_seul.html'):
            try:
                self.send_response(200)
                self.send_header('Content-type', 'text/html')
                self.end_headers()
                # Lire le contenu du fichier html_manuel_seul.html
                with open('html_manuel_seul.html', 'rb') as file:
                    html_content = file.read()
                # Mettre le fichier lu comme corps de la réponse
                self.wfile.write(html_content)
            except FileNotFoundError:
                 print("ERREUR: Fichier 'html_manuel_seul.html' non trouvé.")
                 self.send_error(404, "Fichier non trouvé: html_manuel_seul.html")
            except:
                self.send_error(500, "Erreur interne du serveur")
        
        # On sert le fichier CSS
        elif self.path.startswith('/css_artefact.css'):
            try:
                self.send_response(200)
                self.send_header('Content-type', 'text/css')
                self.end_headers()
                with open('css_artefact.css', 'rb') as file:
                    css_content = file.read()
                self.wfile.write(css_content)
            except FileNotFoundError:
                 print("ERREUR: Fichier 'css_artefact.css' non trouvé.")
                 self.send_error(404, "Fichier non trouvé: css_artefact.css")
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
                    robot_motors.avancer(DEFAULT_MOTOR_SPEED)
                elif cmd_type == "reculer":
                    robot_motors.reculer(DEFAULT_MOTOR_SPEED)
                elif cmd_type == "gauche":
                    robot_motors.tourner_gauche(DEFAULT_MOTOR_SPEED)
                elif cmd_type == "droite":
                    robot_motors.tourner_droite(DEFAULT_MOTOR_SPEED)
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
    
    print(f"Serveur démarré sur http://0.0.0.0:{PORT}")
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