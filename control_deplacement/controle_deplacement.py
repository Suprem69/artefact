import control_deplacement.controller
import time


class Controle_deplacement:
    def __init__(self, ctrl : control_deplacement.controller.Controller):
        self.ctrl = ctrl

        # paramètres à ajuster plus tard sur le robot réel
        self.rayon = 0.0325             # en mètres
        self.ecart_roues = 0.305        # distance entre roues
        self.ticks_par_tour = 3800      # à ajuster
        self.vitesse_max = 100          # PWM max
        self.Kp = 0.3                   # gain de correction de la vitesse des roues
        ctrl.set_motor_shutdown_timeout(5)

    # API de mouvement
    def tourner_gauche(self, vitesse):
        self.ctrl.set_raw_motor_speed(-vitesse,vitesse)
    def tourner_droite(self, vitesse):
        self.ctrl.set_raw_motor_speed(vitesse,-vitesse)
    def avancer(self, vitesse):
        self.ctrl.set_raw_motor_speed(vitesse,vitesse)
    def reculer(self, vitesse):
        self.ctrl.set_raw_motor_speed(-vitesse,-vitesse)
    def stop(self):
        self.ctrl.standby()

    def deplacer(self, distance, vitesse):
        nb_ticks = self._ticks_par_distance(abs(distance))
        print(f"[DEPLACER] de {distance} cm")

        if nb_ticks == 0:
            self.stop()
            return

        rel = self._reset_encoders()

        # accumulate total ticks from relative deltas
        total_gauche = 0
        total_droite = 0

        direction = 1 if distance > 0 else -1
        base_speed = max(0, min(abs(vitesse), self.vitesse_max))
        self.ctrl.set_raw_motor_speed(direction * base_speed, direction * base_speed)
        

        while True:
            delta_g, delta_d = self._get_relative_ticks(rel)
            total_gauche += delta_g
            total_droite += delta_d

            erreur = total_gauche - total_droite
            correction = self.Kp * erreur
#            correction = 0

            vg = (direction * base_speed) - correction
            vd = (direction * base_speed) + correction

            vg = max(-self.vitesse_max, min(self.vitesse_max, vg))
            vd = max(-self.vitesse_max, min(self.vitesse_max, vd))

            self.ctrl.set_raw_motor_speed(vg,vd)

            if abs(total_gauche) >= abs(nb_ticks) or abs(total_droite) >= abs(nb_ticks):
                break
            time.sleep(0.01)

        self.stop()


    def tourner(self, angle, vitesse):

        n = int(abs(angle) // 60)
        reste = abs(angle) % 60 

        if angle > 0:
            s_vg = 1
            s_vd = -1
        else :
            s_vg = -1
            s_vd = 1

        for i in range(n):
            nb_ticks = self._ticks_par_angle(60)
            rel = self._reset_encoders()
            # idem: accumulate deltas to obtain total ticks for rotation
            total_gauche = 0
            total_droite = 0
            
            self.ctrl.set_raw_motor_speed(s_vg * vitesse, s_vd * vitesse)

            while True:
                delta_g, delta_d = self._get_relative_ticks(rel)
                total_gauche += delta_g
                total_droite += delta_d

                erreur = (s_vg * total_gauche) - (s_vd *total_droite)
                correction = self.Kp * erreur
                
                vg = vitesse - correction
                vd = vitesse + correction

                vg = s_vg * max(-self.vitesse_max, min(self.vitesse_max, vg))
                vd = s_vd * max(-self.vitesse_max, min(self.vitesse_max, vd))

                self.ctrl.set_raw_motor_speed(vg, vd)

                if abs(total_gauche) >= abs(nb_ticks) or abs(total_droite) >= abs(nb_ticks):
                    break
                time.sleep(0.01)

            self.stop()
            time.sleep(0.5)

        nb_ticks = self._ticks_par_angle(reste)
        rel = self._reset_encoders()
        # idem: accumulate deltas to obtain total ticks for rotation
        total_gauche = 0
        total_droite = 0
        
        self.ctrl.set_raw_motor_speed(s_vg * vitesse, s_vd * vitesse)

        while True:
            delta_g, delta_d = self._get_relative_ticks(rel)
            total_gauche += delta_g
            total_droite += delta_d

            erreur = (s_vg * total_gauche) - (s_vd *total_droite)
            correction = self.Kp * erreur
            
            vg = vitesse - correction
            vd = vitesse + correction

            vg = s_vg * max(-self.vitesse_max, min(self.vitesse_max, vg))
            vd = s_vd * max(-self.vitesse_max, min(self.vitesse_max, vd))

            self.ctrl.set_raw_motor_speed(vg, vd)

            if abs(total_gauche) >= abs(nb_ticks) or abs(total_droite) >= abs(nb_ticks):
                break
            time.sleep(0.01)

        self.stop()

    def danser(self, vitesse):
        ang = 60
        self.tourner(ang, vitesse)    # Tester une commande pour tourner de ang degré
        time.sleep(0.5)
        self.tourner(ang, vitesse)    # Tester une commande pour tourner de ang degré
        time.sleep(0.5)
        self.tourner(ang, vitesse)    # Tester une commande pour tourner de ang degré
        time.sleep(0.5)
        self.tourner(ang, vitesse)    # Tester une commande pour tourner de ang degré
        time.sleep(0.5)
        self.tourner(ang, vitesse)    # Tester une commande pour tourner de ang degré
        time.sleep(0.5)
        self.tourner(ang, vitesse)    # Tester une commande pour tourner de ang degré
        time.sleep(0.5)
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