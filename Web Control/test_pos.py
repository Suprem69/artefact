#!/usr/bin/env python3

import sys
import json
import os
import math
import urllib

SERVER_URL = "http://137.194.173.54:8000/status/robot"
TIMEOUT = 3


def main():
    # Vérification des arguments
    if len(sys.argv) != 4:
        print("Usage: python3 test_pos.py X Y alpha")
        sys.exit(1)

    try:
        x = float(sys.argv[1])
        y = float(sys.argv[2])
        alpha = float(sys.argv[3])
    except ValueError:
        print("Erreur: X, Y et alpha doivent être des nombres")
        sys.exit(1)

    payload = {
        "x": x,
        "y": y,
        "alpha": alpha
    }

    data = json.dumps(payload).encode("utf-8")

    req = urllib.request.Request(
        SERVER_URL,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST"
    )

    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as response:
            if response.status == 200:
                sys.exit(0)
            else:
                sys.exit(1)

    except urllib.error.URLError as e:
        print(f"Erreur connexion: {e}")
        sys.exit(1)

    


if __name__ == "__main__":
    main()
