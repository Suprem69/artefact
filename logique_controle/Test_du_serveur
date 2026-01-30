def test_communication():
    print("\n===== TEST COMMUNICATION =====")

    api = APIClient()
    xcal = 12
    ycal = -34

    # -----------------------------
    # 1. Test envoi position
    # -----------------------------
    print("[TEST] Envoi position...")
    try:
        api.session.post(
            f"{API_URL}/pos",
            params={"x": xcal, "y": ycal, "angle": 42},
            timeout=1.0
        )
        print("  ✔ /api/pos OK")
    except Exception as e:
        print("  ✘ /api/pos ERREUR :", e)

    time.sleep(0.5)

    # -----------------------------
    # 2. Test écriture registre robot (idx=4)
    # -----------------------------
    print("[TEST] Écriture registre robot 4...")
    test_payload = {
        "coo": [xcal, ycal],
        "cycle_fini": False,
        "test": True
    }

    ok = api.udta_post(ROBOT_ID, json.dumps(test_payload))
    print("  ✔ udta_post idx=4 envoyé" if ok else "  ✘ udta_post idx=4 échec")

    time.sleep(1)

    # -----------------------------
    # 3. Test lecture registre robot (idx=4)
    # -----------------------------
    print("[TEST] Lecture registre robot 4...")
    txt = api.udta_get(ROBOT_ID)
    if txt:
        print(" udta_get idx=4 :", txt)
    else:
        print(" udta_get idx=4 vide")

    time.sleep(0.5)

    # -----------------------------
    # 4. Test lecture registre chef (idx=1)
    # -----------------------------
    print("[TEST] Lecture registre chef (idx=1)...")
    chef_txt = api.udta_get(CHEF_ID)
    if chef_txt:
        print(" udta_get chef :", chef_txt)
    else:
        print(" registre chef vide ou inaccessible")

    time.sleep(0.5)

    # -----------------------------
    # 5. Test envoi capture (FAKE)
    # -----------------------------
    print("[TEST] Envoi capture fictive...")
    ok = api.send_capture(mid=99, sector="A", inner=1)
    print("  ✔ /api/marker envoyé (même si refusé côté serveur)")

    print("===== FIN TEST COMMUNICATION =====\n")