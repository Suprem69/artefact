import threading
import time
import math
import control_deplacement.controller
import control_deplacement.controle_deplacement
import Caméra.position_class_tvec

i2c_bus = 8
c = control_deplacement.controller.Controller(i2c_bus)
ctrl = control_deplacement.controle_deplacement.Controle_deplacement(c)
cam = Caméra.position_class_tvec.get_camera()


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
    dict_reperages = {}

    for i in range(24): # Max 50s de recherche
        mid, cx, cy, calpha, _, distance = cam.detect_position() # (id, x, y, alpha, zone)
        print(f"[REPERAGE] id detecte : {mid}") # id=-1 si aucune balise detectee
        if mid in [1,2,3,4]:
            dict_reperages[i] = (cx,cy,calpha,distance,mid)
        ctrl.tourner(15,30)
    
    
    ctrl.stop()
    print(f"REPERAGE] dict = {dict_reperages}")
    position = min(dict_reperages.values(), key=lambda t: t[3])
    best_id = position[4]
    print(f"best id ={best_id}")
    mid, cx1, cy1, calpha1, _, distance = cam.detect_position() # (id, x, y, alpha, zone)
    while mid != best_id:
        ctrl.tourner(15,30)
        mid, cx1, cy1, calpha1, _, distance = cam.detect_position() # (id, x, y, alpha, zone)
        print(f"[REPERAGE pour retourner vers best id] id detecte : {mid}") # id=-1 si aucune balise detectee

    x = (position[0]+cx1)/2
    y = (position[1]+cy1)/2
    alpha = calpha1
    ctrl.stop()
    
    print(f"[REPERAGE] x={x:.1f} y={y:.1f} alpha={math.degrees(alpha):.1f}")
    
    
def cartographie():
    global x,y,alpha
    for _ in range (24):
        mid, mx, my = cam.position_flag()
        print(f"mid={mid}, mx={mx}, my={my}")
        ctrl.tourner(15,30)
        alpha += 15
        time.sleep(1)


if __name__ == "__main__":
    reperage()
    #cartographie()