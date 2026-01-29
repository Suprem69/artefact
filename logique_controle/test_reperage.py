import threading
import time
import math
import control_deplacement.controller
import control_deplacement.controle_deplacement
import Caméra.position_class_tvec_copieV1

i2c_bus = 8
c = control_deplacement.controller.Controller(i2c_bus)
ctrl = control_deplacement.controle_deplacement.Controle_deplacement(c)
cam = Caméra.position_class_tvec_copieV1.get_camera()


# Vitesses
DEFAULT_MOTOR_SPEED_MOVE = 30
DEFAULT_MOTOR_SPEED_TURN = 30

# Tes points de passage
Points = { "A": (40, 90), "B": (90, 40), "C": (90, -40), "D": (40, -90) }

# Balises (pour recalage éventuel)
LANDMARKS = { 2: (150, 0), 1: (0, 150), 3: (0, -150), 4: (-150, 0) }


def reperage():
    global x,y,alpha
    """ Tourne sur soi-même pour se recaler sur une balise connue """
    if not ctrl: 
        return 
    start = time.time()

    #mid, cx, cy, calpha, _ = cam.detect_position() # (id, x, y, alpha, zone)
    t = threading.Thread(target = ctrl.tourner_droite, args = (30))
    t.start()
    while time.time() - start < 50: # Max 50s de recherche
        print(time.time() - start)
        '''
        print(f"[REPERAGE] id detecte : {mid}") # id=-1 si aucune balise detectee
        if mid in [1,2,3,4]:
            print(f"[REPERAGE] Recalé sur balise {mid}")
            print(f"[REPERAGE] x={cx} y={cy} alpha={calpha}")
            break

    ctrl.stop()
    x = cx
    y = cy
    alpha = calpha

    
    return cx,cy,calpha
    '''
    return 0


if __name__ == "__main__":
    reperage()