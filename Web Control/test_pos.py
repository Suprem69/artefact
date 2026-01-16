

import sys
import json
from urllib import request, error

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

    req = request.Request(
        SERVER_URL,
        data=data,
        headers={
            "Content-Type": "application/json",
            "Content-Length": str(len(data))
        },
        method="POST"
    )

    try:
        with request.urlopen(req, timeout=TIMEOUT) as response:
            print("Réponse serveur:", response.read().decode())
            sys.exit(0 if response.status == 200 else 1)

    except error.HTTPError as e:
        print(f"Erreur HTTP {e.code}: {e.read().decode()}")
        sys.exit(1)

    except error.URLError as e:
        print(f"Erreur connexion: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()

