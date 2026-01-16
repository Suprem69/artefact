#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import time
import sys

# Importation de votre interface existante
from wattmeter import (
    init_wattmeter,
    lire_tension,
    lire_courant,
    lire_puissance,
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

def main():
    print("--- Démarrage du moniteur de batterie ---")

    # 1. Initialisation du matériel via votre module wattmeter.py
    try:
        init_wattmeter()
        print("Wattmètre initialisé avec succès.")
    except WattmeterError as e:
        print(f"ERREUR CRITIQUE : Impossible d'initialiser le wattmètre.\n{e}")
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
        return

    # 3. Calcul du point de départ
    soc_pourcent = estimer_soc_initial(u_depart)
    
    # On convertit ce pourcentage en "mAh restants"
    # Ex: Si 50% de 2000mAh -> il reste 1000 mAh
    capacite_actuelle_mah = (soc_pourcent / 100.0) * CAPACITE_TOTALE_MAH

    print(f"Tension au repos : {u_depart:.3f} V")
    print(f"Estimation charge  : {soc_pourcent:.1f} %")
    print(f"Capacité estimée   : {capacite_actuelle_mah:.1f} mAh / {CAPACITE_TOTALE_MAH} mAh")
    print("-----------------------------------------")
    print("Début du suivi en temps réel (Comptage de Coulombs)...")
    
    last_time = time.time()

    # 4. Boucle principale
    while True:
        try:
            # Gestion du temps (dt en secondes)
            now = time.time()
            dt = now - last_time
            last_time = now

            # Lecture des capteurs
            u = lire_tension()      # Volts
            i = lire_courant()      # mA
            p = lire_puissance()    # mW

            # Intégration du courant (Coulomb Counting)
            # mAh consommés = courant(mA) * temps(h)
            # temps(h) = dt(s) / 3600
            mah_consommes = (i * dt) / 3600.0
            
            # Mise à jour de la capacité restante
            capacite_actuelle_mah -= mah_consommes
            
            # Bornage de sécurité (0 à Max)
            if capacite_actuelle_mah < 0:
                capacite_actuelle_mah = 0
            elif capacite_actuelle_mah > CAPACITE_TOTALE_MAH:
                capacite_actuelle_mah = CAPACITE_TOTALE_MAH

            # Recalcul du pourcentage basé sur les mAh restants
            soc_pourcent = (capacite_actuelle_mah / CAPACITE_TOTALE_MAH) * 100.0

            # Affichage console formaté
            # \r permet d'écrire sur la même ligne (optionnel, sinon enlevez le \r et end="")
            print(f"SoC: {soc_pourcent:5.1f}% | U: {u:5.2f}V | I: {i:6.1f}mA | P: {p:5.0f}mW", flush=True)

            # Pause (ajuster selon la réactivité voulue)
            time.sleep(1)

        except KeyboardInterrupt:
            print("\nArrêt du moniteur.")
            break
        except WattmeterError as e:
            print(f"\nErreur de lecture capteur : {e}")
            break

if __name__ == "__main__":
    main()