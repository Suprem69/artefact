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
    print("debut importation position_class...")
    try:
        cam = position_class.get_camera()
        print("camera initialisee avec succes")
    except Exception as e:
        print(f"[Init] Erreur intitialisation cam: {e}")
except ImportError:
    print("erreur importation position_class")
    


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


# définir fonction pos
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


# tester fonction detetc_position() de la classe get_camera du fichier position_class
def test_detect_position():
    id_balise, x_balise, y_balise, alpha_balise, zone = cam.detect_position()
    if id_balise == -1:
        return("id=-1, aucune balise détectée")
    else:
        print('id =', id_balise)
        print("x =", x_balise)
        print("y =", y_balise)
        print("alpha =", alpha_balise)
        print("current_sector =", zone)


# tester l'envoi de requette au serveur
def send_post(url):
    try:
        response = requests.post(url)
        if response.status_code != 200:
            print(f"Erreur communication: {response.status_code}")
    except requests.RequestException as e:
        print(f"Erreur lors de la requête: {e}")


def envoyer_requette():
    send_post(f"https://proj103.r2.enst.fr/api/pos?x=100&y=50&angle=85")
    


test_detect_position()