"""
import controller
import time


class Controle_deplacement:
    def __init__(self, ctrl : controller.Controller):
        self.ctrl = ctrl

        # paramètres à ajuster plus tard sur le robot réel
        self.rayon = 0.0325          # en mètres
        self.ecart_roues = 0.305   # distance entre roues
        self.ticks_par_tour = 3800 # à ajuster
        self.vitesse_max = 100       # PWM max
        self.Kp = 0.3
        ctrl.set_motor_shutdown_timeout(5)

    # API de mouvement
    def avancer(self, vitesse):
        vitesse = max(0, min(vitesse, self.vitesse_max))
        self.ctrl.set_raw_motor_speed(vitesse,vitesse)
    def reculer(self, vitesse):
        vitesse = -max(0, min(vitesse, self.vitesse_max))
        self.ctrl.set_raw_motor_speed(vitesse,vitesse)
    def tourner_gauche(self, vitesse):
        self.ctrl.set_raw_motor_speed(-vitesse,vitesse)
    def tourner_droite(self, vitesse):
        self.ctrl.set_raw_motor_speed(vitesse,-vitesse)
    def stop(self):
        self.ctrl.standby()

    def deplacer(self, distance, vitesse):
        nb_ticks = self._ticks_par_distance(abs(distance))
        rel = self._reset_encoders()

        if distance > 0:
            self.avancer(vitesse)
        else :
            self.reculer(vitesse)
        

        while True:
            gauche, droite = self._get_relative_ticks(rel)
    
            erreur = gauche - droite
            correction = self.Kp * erreur

            vg = vitesse - correction
            vd = vitesse + correction
            
            vg = max(-100, min(100, vg))
            vd = max(-100, min(100, vd))

            self.ctrl.set_raw_motor_speed(vg,vd)

            if abs(gauche) >= abs(nb_ticks) or abs(droite) >= abs(nb_ticks):
                break
            time.sleep(0.01)


        
        self.stop()


    def tourner(self, angle,vitesse):
        nb_ticks = self._ticks_par_angle(angle)
        rel = self._reset_encoders()

        if angle > 0:
            self.tourner_gauche(vitesse)
        else :
            self.tourner_droite(vitesse)

        while True:
            gauche, droite = self._get_relative_ticks(rel)
            if abs(gauche) >= abs(nb_ticks) or abs(droite) >= abs(nb_ticks):
                break
            time.sleep(0.01)
        
        self.stop()

    def danser(self, vitesse):
        self.tourner(360, vitesse)
    # Fonctions utilitaires internes
    
    def _ticks_par_distance(self, d):
        ticks_par_metre = self.ticks_par_tour / (2 * 3.14159 * self.rayon)
        return int(d * ticks_par_metre)
    
    def _ticks_par_angle(self, angle):
        d = (3.14159 * self.ecart_roues * angle) / 360
        return self._ticks_par_distance(d/2)
    
    def _reset_encoders(self):
        return self.ctrl.new_relative()
    
    def _get_relative_ticks(self, rel):
        L = list(self.ctrl.get_relative_encoder_ticks(rel))
        return L[0], L[1]
"""



import controller
import time
import math
from numbers import Real
from typing import Optional


class Controle_deplacement:
    def __init__(self, ctrl: controller.Controller):
        self.ctrl = ctrl

        # paramètres à ajuster plus tard sur le robot réel
        self.rayon = 0.0325          # en mètres
        self.ecart_roues = 0.305     # distance entre roues (m)
        self.ticks_par_tour = 3800   # encoder ticks par tour de roue
        self.vitesse_max = 100       # échelle utilisateur (0..100)
        self.Kp = 0.3                # gain proportionnel (à tuner)
        self.min_raw_abs = 8         # vitesse minimale en raw units pour éviter le stall
        ctrl.set_motor_shutdown_timeout(5)

    # -------------------------
    # Helpers : conversion d'échelle
    # -------------------------
    def _user_speed_to_raw(self, v: float, sens: int = 1) -> int:
        """
        Mappe une vitesse 'utilisateur' (0..self.vitesse_max) en unité raw (-127..127).
        sens = 1 pour avancer (raw >= 0), -1 pour reculer (raw <= 0).
        """
        # clamp input user speed
        v = max(0.0, min(float(v), float(self.vitesse_max)))
        raw = (v / float(self.vitesse_max)) * 127.0
        raw = round(raw) * sens
        # garantir au moins min_raw_abs en valeur absolue
        if abs(raw) < self.min_raw_abs:
            raw = self.min_raw_abs * sens
        # clamp hardware
        raw = int(max(-127, min(127, raw)))
        return raw

    # -------------------------
    # API de mouvement (haut-niveau)
    # -------------------------
    def avancer(self, vitesse: float):
        """Vitesse en user units (0..self.vitesse_max)."""
        raw = self._user_speed_to_raw(vitesse, sens=1)
        self.ctrl.set_raw_motor_speed(raw, raw)

    def reculer(self, vitesse: float):
        raw = self._user_speed_to_raw(vitesse, sens=-1)
        self.ctrl.set_raw_motor_speed(raw, raw)

    def tourner_gauche(self, vitesse: float):
        # tourner sur place : roue gauche recule, droite avance
        left = self._user_speed_to_raw(vitesse, sens=-1)
        right = self._user_speed_to_raw(vitesse, sens=1)
        self.ctrl.set_raw_motor_speed(left, right)

    def tourner_droite(self, vitesse: float):
        left = self._user_speed_to_raw(vitesse, sens=1)
        right = self._user_speed_to_raw(vitesse, sens=-1)
        self.ctrl.set_raw_motor_speed(left, right)

    def stop(self):
        self.ctrl.standby()

    # -------------------------
    # Déplacement avec correcteur P (corrige différence de ticks)
    # -------------------------
    def deplacer(self, distance: float, vitesse: float, Kp_raw: Optional[float] = None, timeout: Optional[float] = 10.0):
        """
        distance : en mètres (positif = avancer, négatif = reculer)
        vitesse : user speed 0..vitesse_max
        Kp_raw  : gain en unités 'raw' par tick (si None on calcule depuis self.Kp)
        timeout  : sécurité en secondes (None = pas de timeout)
        """
        if Kp_raw is None:
            # On convertit le Kp de ticks -> raw units en considérant une échelle pratique
            # (tu peux ajuster Kp_raw directement pour tuning fin)
            Kp_raw = self.Kp

        nb_ticks = self._ticks_par_distance(abs(distance))
        rel = self._reset_encoders()

        sens = 1 if distance > 0 else -1

        # base_raw positif si sens==1, negatif si sens==-1
        base_raw = self._user_speed_to_raw(vitesse, sens=sens)

        # démarre les moteurs en raw
        self.ctrl.set_raw_motor_speed(base_raw, base_raw)

        t0 = time.time()

        while True:
            # sécurité timeout
            if timeout is not None and (time.time() - t0) > timeout:
                self.ctrl.standby()
                raise TimeoutError("deplacer: timeout atteint")

            gauche, droite = self._get_relative_ticks(rel)

            # Condition d'arrêt : si l'une des roues atteint la cible
            if abs(gauche) >= abs(nb_ticks) or abs(droite) >= abs(nb_ticks):
                break

            # Correcteur proportionnel (erreur en ticks)
            erreur = gauche - droite  # positive si gauche > droite
            correction_raw = Kp_raw * erreur

            vg = base_raw - correction_raw
            vd = base_raw + correction_raw

            # Interdire l'inversion de sens :
            if sens == 1:
                vg = max(0, vg)
                vd = max(0, vd)
            else:
                vg = min(0, vg)
                vd = min(0, vd)

            # garantir vitesse minimale absolue (anti-stall)
            if abs(vg) < self.min_raw_abs:
                vg = self.min_raw_abs * sens
            if abs(vd) < self.min_raw_abs:
                vd = self.min_raw_abs * sens

            # saturation matérielle
            vg = int(max(-127, min(127, round(vg))))
            vd = int(max(-127, min(127, round(vd))))

            # Debug (décommenter pour tuning)
            # print(f"g:{gauche} d:{droite} err:{erreur} corr:{correction_raw:.2f} vg:{vg} vd:{vd}")

            self.ctrl.set_raw_motor_speed(vg, vd)

            time.sleep(0.01)

        # arrêt propre
        self.ctrl.standby()

    # -------------------------
    # Rotation (angle en degrés)
    # -------------------------
    def tourner(self, angle: float, vitesse: float, timeout: Optional[float] = 8.0):
        """
        angle en degrés : positif -> tourner_gauche (sens anti-horaire)
        """
        nb_ticks = self._ticks_par_angle(angle)
        rel = self._reset_encoders()

        if angle > 0:
            self.tourner_gauche(vitesse)
        else:
            self.tourner_droite(vitesse)

        t0 = time.time()
        while True:
            if timeout is not None and (time.time() - t0) > timeout:
                self.ctrl.standby()
                raise TimeoutError("tourner: timeout atteint")

            gauche, droite = self._get_relative_ticks(rel)
            if abs(gauche) >= abs(nb_ticks) or abs(droite) >= abs(nb_ticks):
                break
            time.sleep(0.01)

        self.stop()  # <-- parenthèses manquantes dans ta version

    def danser(self, vitesse: float):
        # faire une rotation complète (360°)
        self.tourner(360, vitesse)

    # -------------------------
    # Fonctions utilitaires internes
    # -------------------------
    def _ticks_par_distance(self, d: float) -> int:
        ticks_par_metre = self.ticks_par_tour / (2.0 * math.pi * self.rayon)
        return int(round(d * ticks_par_metre))

    def _ticks_par_angle(self, angle: float) -> int:
        # distance d parcourue par une roue pour tourner d'un angle (en radians):
        # arc = (pi * ecart_roues * angle) / 360
        arc = (math.pi * self.ecart_roues * angle) / 360.0
        # chaque roue parcourt 'arc' pour la rotation sur place
        return self._ticks_par_distance(abs(arc))

    def _reset_encoders(self):
        return self.ctrl.new_relative()

    def _get_relative_ticks(self, rel):
        return self.ctrl.get_relative_encoder_ticks(rel)
