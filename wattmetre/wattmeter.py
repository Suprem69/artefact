# wattmeter.py
#
# Interface simple pour le wattmètre INA219 de DFRobot.
#   - Initialisation une seule fois au démarrage du robot
#   - Fonctions de lecture simples : tension, courant, puissance
#
# Unités :
#   - tension  : volts (V)
#   - courant  : milliampères (mA)
#   - puissance: milliwatts (mW)

import time
from wattmetre.DFRobot_INA219 import INA219

# Bus I2C utilisé sur ce robot.
# Remarque: sur votre configuration, le bus 1 (I2C matériel) peut tomber après
# démarrage des moteurs (undervoltage/bruit), alors que le bus 8 (i2c-gpio)
# continue de répondre. On choisit donc 8 par défaut.
_DEFAULT_BUS = 8

# Adresse I2C vue par i2cdetect (dans ton cas : 0x45)
_DEFAULT_ADDR = 0x45


class WattmeterError(Exception):
    """Erreur liée au wattmètre (initialisation ou lecture)."""
    pass


# Instance globale de l'INA219, initialisée une seule fois
_ina = None


def init_wattmeter(bus: int = _DEFAULT_BUS,
                   addr: int = _DEFAULT_ADDR,
                   max_tries: int = 5,
                   delay_s: float = 0.5) -> None:
    """
    Initialise le wattmètre INA219.

    À appeler une seule fois au démarrage du robot, avant toute lecture.

    :param bus: numéro de bus I2C (défaut: 8 sur ce robot)
    :param addr: adresse I2C de la carte (0x40, 0x41, 0x44 ou 0x45)
    :param max_tries: nombre de tentatives d'initialisation
    :param delay_s: délai en secondes entre deux tentatives
    :raises WattmeterError: si l'initialisation échoue
    """
    global _ina

    ina = INA219(bus=bus, addr=addr)

    for attempt in range(max_tries):
        if ina.begin():
            _ina = ina
            return
        time.sleep(delay_s)

    raise WattmeterError(
        f"I2C init fail après {max_tries} tentatives (bus={bus}, addr=0x{addr:02X})"
    )


def _ensure_initialized() -> None:
    """Vérifie que le wattmètre a bien été initialisé."""
    if _ina is None:
        raise WattmeterError(
            "Wattmètre non initialisé. Appeler init_wattmeter() au démarrage."
        )


def lire_tension() -> float:
    """
    Retourne la tension bus en volts (V).

    :raises WattmeterError: si le wattmètre n'est pas initialisé
    """
    _ensure_initialized()
    # Méthode DFRobot : nommée getBusVoltage_V() dans leur exemple
    return _ina.get_bus_voltage_V()


def lire_courant() -> float:
    """
    Retourne le courant instantané en milliampères (mA).

    :raises WattmeterError: si le wattmètre n'est pas initialisé
    """
    _ensure_initialized()
    # Méthode DFRobot : getCurrent_mA() dans leur exemple
    return _ina.get_current_mA()


def lire_puissance() -> float:
    """
    Retourne la puissance estimée en milliwatts (mW).

    :raises WattmeterError: si le wattmètre n'est pas initialisé
    """
    _ensure_initialized()
    # Méthode DFRobot : getPower_mW() dans leur exemple
    return _ina.get_power_mW()
