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
        print("nb ticks=", nb_ticks)
        rel = self._reset_encoders()
        # get_relative_encoder_ticks() returns the delta since the last read,
        # so we must accumulate deltas to get the total travelled ticks.
        total_gauche = 0
        total_droite = 0

        # Determine movement direction from distance sign.
        # Treat `vitesse` as a magnitude; the sign is given by `distance`.
        direction = 1 if distance >= 0 else -1
        signed_vitesse = direction * abs(vitesse)

        # Call helper to set initial motor command (optional, loop will update).
        if direction > 0:
            self.avancer(abs(vitesse))
        else:
            self.reculer(abs(vitesse))

        while True:
            delta_g, delta_d = self._get_relative_ticks(rel)
            total_gauche += delta_g
            total_droite += delta_d
            print("gauche = ", total_gauche)

            # erreur = total_gauche - total_droite
            # correction = self.Kp * erreur
            correction = 0

            vg = signed_vitesse - correction
            vd = signed_vitesse + correction

            vg = max(-100, min(100, vg))
            vd = max(-100, min(100, vd))

            self.ctrl.set_raw_motor_speed(vg,vd)

            if abs(total_gauche) >= abs(nb_ticks) or abs(total_droite) >= abs(nb_ticks):
                break
            time.sleep(0.01)

        self.stop()


    def tourner(self, angle,vitesse):
        nb_ticks = self._ticks_par_angle(angle)
        rel = self._reset_encoders()
        # idem: accumulate deltas to obtain total ticks for rotation
        total_gauche = 0
        total_droite = 0

        if angle > 0:
            self.tourner_gauche(vitesse)
        else :
            self.tourner_droite(vitesse)

        while True:
            delta_g, delta_d = self._get_relative_ticks(rel)
            total_gauche += delta_g
            total_droite += delta_d
            if abs(total_gauche) >= abs(nb_ticks) or abs(total_droite) >= abs(nb_ticks):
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