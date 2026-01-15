import controller
import time
import math
from numbers import Real
from typing import Optional
import controle_deplacement

if __name__ == "__main__":
    c = controller.Controller()
    ctrl = controle_deplacement.Controle_deplacement(c)
    
    ctrl.deplacer(0.2, 50)   # Tester une commande pour avancer de 20 cm
    time.sleep(2)
    ctrl.tourner(360, 50)    # Tester une commande pour tourner de 360 degré
    time.sleep(2)
    ctrl.tourner(-360, 50)   # Tester un commande pour tourner de 360 degré mais dans l'autre sens
    time.sleep(2)
    ctrl.deplacer(-0.2, 50)  # Tester une commande pour reculer de 20 cm
