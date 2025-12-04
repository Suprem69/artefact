# main.py (exemple simplifié)

from wattmeter import (
    init_wattmeter,
    lire_tension,
    lire_courant,
    lire_puissance,
    WattmeterError,
)

def main():
    # Initialisation globale du robot
    try:
        init_wattmeter()
        print("Wattmètre initialisé.")
    except WattmeterError as e:
        print(f"Erreur wattmètre : {e}")
        # Ici, au choix :
        # - arrêter le robot,
        # - ou continuer sans mesure de batterie.
        # Pour l'instant on continue :
        return

    # Boucle principale (exemple)
    while True:
        try:
            tension = lire_tension()      # en V
            courant = lire_courant()      # en mA
            puissance = lire_puissance()  # en mW

            print(f"U = {tension:.3f} V, I = {courant:.1f} mA, P = {puissance:.0f} mW")

        except WattmeterError as e:
            print(f"Erreur lecture wattmètre : {e}")

        # Délai de 1 seconde entre deux mesures (à adapter)
        import time
        time.sleep(1)


if __name__ == "__main__":
    main()
