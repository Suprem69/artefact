import time
import json
import math
import requests

# ==============================
# CONFIG
# ==============================

API_URL = "http://proj103.r2.enst.fr/api"
ROBOT_ID = 4
CHEF_ID = 1

session = requests.Session()

# ==============================
# API HELPERS
# ==============================

def udta_post(idx, payload: dict):
    txt = json.dumps(payload)
    print(f"\n[POST UDTA idx={idx}]")
    print(txt)
    r = session.post(
        f"{API_URL}/udta",
        params={"idx": idx},
        data=txt.encode("utf-8"),
        timeout=1.0
    )
    print("status:", r.status_code)

def udta_get(idx):
    r = session.get(
        f"{API_URL}/udta",
        params={"idx": idx},
        timeout=1.0
    )
    print(f"\n[GET UDTA idx={idx}]")
    print("status:", r.status_code)
    print("raw:", r.text)
    try:
        return json.loads(r.text)
    except:
        return None

def send_pos(x, y, theta_rad):
    print(f"\n[POST /pos] x={x} y={y} theta={theta_rad}")
    r = session.post(
        f"{API_URL}/pos",
        params={
            "x": int(round(x)),
            "y": int(round(y)),
            "angle": int(round(math.degrees(theta_rad)))
        },
        timeout=1.0
    )
    print("status:", r.status_code)

def send_capture(mid, sector, inner):
    print(f"\n[POST /marker] id={mid} sector={sector} inner={inner}")
    r = session.post(
        f"{API_URL}/marker",
        params={
            "id": mid,
            "sector": sector,
            "inner": inner
        },
        timeout=1.0
    )
    print("status:", r.status_code, r.text)

def test_publish_state():
    payload = {
        "coo": [12.3, -45.6],
        "cycle_fini": False,
        "current_target": [7, 6],
        "err": ""
    }
    udta_post(ROBOT_ID, payload)

def test_read_chef():
    data = udta_get(CHEF_ID)
    print("\n[CHEF PARSÉ]")
    print(data)

def test_pos_loop():
    for i in range(3):
        send_pos(10 + i*5, -20 + i*3, math.pi/4)
        time.sleep(0.5)

def test_capture():
    send_capture(mid=7, sector="C", inner=1)

if __name__ == "__main__":
    print("\n===== TEST COMMUNICATION ROBOT 4 =====")

    test_publish_state()
    time.sleep(1)

    test_read_chef()
    time.sleep(1)

    test_pos_loop()
    time.sleep(1)

    test_capture()

    print("\n===== FIN TEST =====")
