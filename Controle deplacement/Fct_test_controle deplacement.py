import controller
import time
import math
from numbers import Real
from typing import Optional
import controle_deplacement

if __name__ == "__main__":
    c = controller.Controller()
    ctrl = controle_deplacement.Controle_deplacement(c)
    ctrl.deplacer(0.2, 50)
    time.sleep(0.5)
    ctrl.tourner(180, 50)
    time.sleep(0.5)
    ctrl.tourner(-180, 50)
    time.sleep(0.5)
    ctrl.deplacer(-0.2, 50)