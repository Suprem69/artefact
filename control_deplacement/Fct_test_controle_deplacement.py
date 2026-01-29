import control_deplacement.controller
import time
import math
from numbers import Real
from typing import Optional
import control_deplacement.controle_deplacement

if __name__ == "__main__":
    c = control_deplacement.controller.Controller()
    ctrl = control_deplacement.controle_deplacement.Controle_deplacement(c)
    dist = 1.5
    ang = 60
    #ctrl.deplacer(dist, 30)   # Tester une commande pour avancer de dist m
    time.sleep(2)
    ctrl.tourner(ang, 30)    # Tester une commande pour tourner de ang degré
    time.sleep(0.5)
    ctrl.tourner(ang, 30)    # Tester une commande pour tourner de ang degré
    time.sleep(0.5)
    ctrl.tourner(ang, 30)    # Tester une commande pour tourner de ang degré
    time.sleep(0.5)
    ctrl.tourner(ang, 30)    # Tester une commande pour tourner de ang degré
    time.sleep(0.5)
    ctrl.tourner(ang, 30)    # Tester une commande pour tourner de ang degré
    time.sleep(0.5)
    ctrl.tourner(ang, 30)    # Tester une commande pour tourner de ang degré
    time.sleep(0.5)
    #ctrl.tourner(-180, 30)    # Tester une commande pour tourner de ang degré
    time.sleep(0.5)
    #ctrl.tourner(-ang, 50)   # Tester un commande pour tourner de ang degré mais dans l'autre sens
    time.sleep(2)
    #ctrl.deplacer(-dist, 50)  # Tester une commande pour reculer de dist cm


