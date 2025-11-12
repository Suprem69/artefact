
import controller
import time

class MotionController:
    def __init__(self, ctrl):
        self.ctrl = ctrl

        # paramètres à ajuster plus tard sur le robot réel
        self.wheel_radius = 0.0325          # en mètres
        self.wheel_base = 0.18            # distance entre roues
        self.ticks_per_revolution = 360   # à ajuster
        self.max_speed = 100              # PWM max

    # API de mouvement
    def forward(self, speed):
        ...
    def backward(self, speed):
        ...
    def turn_left(self, speed):
        ...
    def turn_right(self, speed):
        ...
    def stop(self):
        ...

    def move(self, distance):
        ...
    def rotate(self, angle):
        ...

    # Fonctions utilitaires internes
    def _ticks_for_distance(self, d):
        ...
    def _ticks_for_angle(self, angle):
        ...
    def _reset_encoders(self):
        ...
    def _get_relative_ticks(self, rel):
        ...
