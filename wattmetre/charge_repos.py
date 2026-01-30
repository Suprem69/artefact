#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import time
import sys

# Importation de votre interface existante
from wattmetre.wattmeter import (
    init_wattmeter,
    lire_tension,
    WattmeterError,
)

# --- CONFIGURATION DE LA BATTERIE (Li-ion 2S) ---

# Capacité estimée (à ajuster selon vos tests, 2000 mAh est un standard réaliste)
CAPACITE_TOTALE_MAH = 2000.0 

# Tableau de correspondance Tension (au repos) -> SoC (%) pour une batterie 2S (7.4V)
# Basé sur la chimie Lithium-Ion standard (4.2V/cellule max, 3.0V/cellule min)
TABLE_TENSION_SOC = [
    (8.40, 100),
    (8.15, 90),
    (7.95, 80),
    (7.75, 70),
    (7.55, 60),
    (7.40, 50),  # Tension nominale
    (7.30, 40),
    (7.20, 30),
    (7.10, 15),  # Chute rapide ici
    (6.80, 5),
    (6.00, 0)
]

def estimer_soc_initial(tension):
    """
    Estime le pourcentage de batterie (SoC) à partir de la tension.
    Utilise une interpolation linéaire entre les points du tableau.
    """
    # Cas limites (au-dessus de 100% ou en dessous de 0%)
    if tension >= TABLE_TENSION_SOC[0][0]:
        return 100.0
    if tension <= TABLE_TENSION_SOC[-1][0]:
        return 0.0

    # Recherche de l'intervalle correspondant dans le tableau
    for i in range(len(TABLE_TENSION_SOC) - 1):
        v_haut, p_haut = TABLE_TENSION_SOC[i]
        v_bas, p_bas = TABLE_TENSION_SOC[i+1]

        if v_bas <= tension <= v_haut:
            # Interpolation linéaire :
            # SoC = p_bas + (fraction de tension * écart de pourcentage)
            ratio = (tension - v_bas) / (v_haut - v_bas)
            soc = p_bas + (ratio * (p_haut - p_bas))
            return soc
            
    return 0.0


class BatteryChargeEstimator:
    def __init__(self):
        self.soc_pourcent = None

    def estimation_charge(self):
        # 1. Initialisation du matériel via votre module wattmeter.py
        try:
            init_wattmeter()
        except WattmeterError:
            sys.exit(1)

        # 2. Lecture initiale (ROBOT AU REPOS)
        # On fait une moyenne sur 3 lectures pour stabiliser la mesure initiale
        try:
            somme_u = 0
            for _ in range(3):
                somme_u += lire_tension()
                time.sleep(0.1)
            u_depart = somme_u / 3
        except WattmeterError as e:
            print(f"Erreur de lecture : {e}")
            return None

        # 3. Calcul du point de départ
        self.soc_pourcent = estimer_soc_initial(u_depart)

        #print(f"Estimation charge  : {self.soc_pourcent:.1f} %")
        return self.soc_pourcent
    