import controle_deplacement
import time
import controller

if __name__ == "__main__":
    c = controller.Controller()
    ctrl = controle_deplacement.Controle_deplacement(c)
    ctrl.deplacer(0.1, 50)
    ctrl.tourner(180, 50)
    ctrl.tourner(-180, 50)
    ctrl.deplacer(-0.1, 50)