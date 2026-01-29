from math import *
import time 
import requests 


REG_ID = 1
TEAM_ID = 1
CHEF_ID = 1
url = "http://proj103.r2.enst.fr/api/"
ROBOTS_OP = [1] #liste des robots a prendes en compte
running = True
status = {
    "attribution":{
        1:(-1,0),
        2:(-1,0),
        3:(-1,0),
        4:(-1,0),
        5:(-1,0)
        },
    "reinitialisez_vous":False,
}

#status est la partie du dictionnaire que seul le robot chef a et
#qu'il faut append au dictionnaire du robot qui fait tourner le,
#programme avant de mettre ajour celui sur l'api. Pour fusionner
#les deux dictionnaires on peut faire dict.update(status) et
#après envoyer le truc a l'api. C'est pas clean mais j'ai pas 
#trouvé mieux pour pouvoir toujours séparer les deux programmes.
#"http://localhost:8080/api/"

bot_state = {"coo":(100,0), 
             "balises_reperees":{},
             "balise_validee":False,
             "cycle_fini":False,
             "chef":False}

def sendPos(x,y):
    requests.post(f"{url}pos?x={floor(x)}&y={floor(y)}")
    #print(f"sent position: {x}, {y} to url")
    return

def getList():
    x = requests.get(f"{url}list")
    liste = x.json()["markers"]
    print(f"recieved {liste} ")
    return liste

#envoie flag 
def sendFlag(id,sec,inner):
    requests.post(f"{url}marker?id={id}&sector={sec}&inner={inner}")
    #print(f"sent id: {id} sector: {sec} inner: {inner}")
    return

#returns a dict with game status

def getStatus():
    x = requests.get(f"{url}status")
    print("recieved status")
    return x.json()

def sendToStorage(data):
    requests.post(f"{url}udta?idx={REG_ID}&all=true&t={TEAM_ID}", json = data)
    #print(f" sent {data} to server")
    return

def getFromStorage(robot):
    x = requests.get(f"{url}udta?idx={REG_ID}&t={robot}")
    return x.json()






ROBOTS_OP = [1] #liste des robots a prendes en compte
running = True
status = {
    "attribution":{
        1:(-1,0),
        2:(-1,0),
        3:(-1,0),
        4:(-1,0),
        5:(-1,0)
        },
    "reinitialisez_vous":False,
}

#status est la partie du dictionnaire que seul le robot chef a et
#qu'il faut append au dictionnaire du robot qui fait tourner le,
#programme avant de mettre ajour celui sur l'api. Pour fusionner
#les deux dictionnaires on peut faire dict.update(status) et
#après envoyer le truc a l'api. C'est pas clean mais j'ai pas 
#trouvé mieux pour pouvoir toujours séparer les deux programmes.

robots_status = {}  

def updateStatus():
    global robots_status
    robots_status = {x:getFromStorage(x) for x in ROBOTS_OP}

     
def find_zone(x,y):
    """le programme renvoie la zone dans laquelle est la balise, il renvoie aussi si elle se situe sur le bord
    intérieur du cercle ou sur le bord extérieur
    on ne distingue pas le cas où on est sur le trait car on est pas assez précis"""
    r=sqrt(x*x+y*y)
    out = 0
    if r<75:
        out += 0
    if r>=75:
        out += 1
    if y<0:#on est dans C ou D
        if x>0:
            if -y<x:#on est dans C
                out += 4
            else : #on est dans D
                out += 6
        else:
            if -y>-x:#on est dans E
                out += 8
            else:#on est dans F
                out += 10
    if y>0:
        if x>0:
            if y<x:#on est dans B
                out += 2
            else:#on est dans A
                out += 0
        else:
            if y>-x:#on est dans H
                out += 14
            else:#on est dans G
                out += 12
    
    return out

#NB : Si on tombe sur un 0 en coordonnée x ou y ca casse tout, (et aussi pas sens horaire), Cf plus loin une v2

def distribuerDrapeaux(liste_vus):
    global status, robots_status
    a_trouver = list(set(getList()) - set(x["id"] for x in getStatus()["markers"]))
    liste_vus_deg = [atan(y/x) for (x,y) in liste_vus]
    deg_robots = [atan(robots_status[x]["coo"][1]/robots_status[x]["coo"][0]) for x in ROBOTS_OP]
    deja_pris = [False for _ in deg_robots]
    #bon dcp j'ai archi pas fait le sg horaire mais vsy
    for flag in a_trouver:
        best_bot = 0
        min_angle = 100
        for robot, angle in enumerate(deg_robots):
            if deja_pris[robot]:
                continue
            diff_angle = abs(liste_vus_deg[flag] - angle)
            if min_angle > diff_angle:
                min_angle = diff_angle
                best_bot = robot
        status["attribution"][best_bot] = (flag,find_zone(liste_vus[flag]))

def distribuerDrapeaux_shotgun(liste_vus):
    global status, robots_status
    a_trouver = list(set(getList()) - set(m["id"] for m in getStatus()["markers"]))
    deg_robots = {i:atan2(robots_status[i]["coo"][1], robots_status[i]["coo"][0]) for i in ROBOTS_OP}
    #j'ai changé 0 1 en  1 0, beleck y avait un truc bizarre avant, possible source de bug
    deg_flags  = [atan2(pos[1], pos[0]) for pos in liste_vus if pos != None ]
    deja_pris_flag  = {}
    for i in a_trouver:
        deja_pris_flag[i]=False
    #on calcule la liste des (degré_drapeau,drapeau) triée selon la premiere coordonnée
    liste_degres_flag_a_trouver=[(deg_flags[flag],flag) for flag in a_trouver]
    liste_degres_flag_a_trouver.sort(key=lambda x:x[0])
    #on calcule le robot le plus proche de la balise avec le plus petit angle
    min_angle_robot_flag = min([abs(liste_degres_flag_a_trouver[0][0]-deg_robots[r]) for r in ROBOTS_OP])
    for r in ROBOTS_OP:
        if abs(liste_degres_flag_a_trouver[0][0]-deg_robots[r])==min_angle_robot_flag:
            flag=liste_degres_flag_a_trouver[0][1]
            status["attribution"][r] = (flag, find_zone(liste_vus[flag]))
            deja_pris_flag[flag] = True
            indice_premier_robot=r
    #on trie la liste des (deg_robots,robots)selon la premiere coordonnée et on trouve l'indice dans 
    #cette liste du robot qui a déjà été assigné
    liste_robots_tries_angle=[(deg_robots[robot],robot) for robot in ROBOTS_OP]
    liste_robots_tries_angle.sort(key=lambda x : x[0])
    for i in range(len(liste_robots_tries_angle)):
        if liste_robots_tries_angle[i][1]==indice_premier_robot:
            start=i
    #on part de l'indice du robot déjà assigné et on tourne dans l'ordre croissant(car la liste est triée
    #selon les degrés)
    for i in range(1,len(ROBOTS_OP)):
        robot=liste_robots_tries_angle[(start+i)%len(ROBOTS_OP)][1]
        flag=liste_degres_flag_a_trouver[i][1] 
        status["attribution"][robot] = (flag, find_zone(liste_vus[flag]))
        deja_pris_flag[flag] = True
def regrouperDrapeaux(flag_list):
    """
    Prends en argument la liste des listes de drapeaux trouvés et leur coordonnées associées par chaque robot
    Renvoie une liste des drapeaux trouvés où la coordonnée (x,y) est la moyenne des coordonnées relevées par chaque robot pour la balise i
    """
    drapeaux_fin = [None] * 16
    for i in range(4, 16):
        liste_trouvees = [x[i] for x in flag_list if x[i] is not None]
        if not liste_trouvees:
            drapeaux_fin[i] = None
            continue
        
        moy_x = sum(p[0] for p in liste_trouvees) / len(liste_trouvees)
        moy_y = sum(p[1] for p in liste_trouvees) / len(liste_trouvees)

        drapeaux_fin[i] = (moy_x, moy_y)

    return drapeaux_fin

    

def main():
    global robots_status #liste des bot_status de chaque robots
    print("[+] debut du serveur chef")
    updateStatus()
    while not all([robots_status[x]["cycle_fini"] for x in ROBOTS_OP]): #Tant que tt les robots ne sont pas prêts, on dort et met a jour
        print("[+] on attends que les robots soient prets.\n")
        time.sleep(1)
        updateStatus()
    flag_list = [robots_status[x]["balises_reperees"] for x in ROBOTS_OP] 
    liste_vus = regrouperDrapeaux(flag_list)
    while running:
        updateStatus()
        while not all([robots_status[x]["cycle_fini"] for x in ROBOTS_OP]):
            time.sleep(1)
            updateStatus()
        distribuerDrapeaux_shotgun(liste_vus)
        sendToStorage(status) 
        print("[CHEF] Attributions envoyées au registre.")

        
        
if __name__ == "__main__":
    main() 
