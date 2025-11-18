import cv2
import numpy as np
import math

def get_marker_size(marker_id: int) -> float:
    if 1 <= marker_id <= 4:
        return 10.0
    return 2.0

FOCAL_PX = 1100.0

camera = None
last_frame = []
arucoDict = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_6X6_50)
arucoParams = cv2.aruco.DetectorParameters()


def camera_open(name=1):
    global camera
    camera = cv2.VideoCapture(name, cv2.CAP_DSHOW)
    width = camera.get(cv2.CAP_PROP_FRAME_WIDTH)
    height = camera.get(cv2.CAP_PROP_FRAME_HEIGHT)
    fps = camera.get(cv2.CAP_PROP_FPS)
    print(f"Camera {name} opened {width}x{height}@{fps}")


def camera_close():
    global camera
    if camera is not None:
        camera.release()


def camera_show_frame():
    global last_frame
    if len(last_frame) > 0:
        cv2.imshow("Live", last_frame)
        last_frame = []


def grab():
    global camera, last_frame
    ret, last_frame = camera.read()
    if not ret:
        last_frame = []
        return False
    return True


def edge_length_px(corners4x2: np.ndarray) -> float:
    (tl, tr, br, bl) = corners4x2
    top = np.linalg.norm(tr - tl)
    bottom = np.linalg.norm(br - bl)
    return 0.5 * (top + bottom)


def estimate_distance_cm(focal_px: float, rscm: float, pspx: float) -> float:
    return (rscm * focal_px) / pspx

def view_angle_deg(corners4x2: np.ndarray, frame_width: float, focal_px: float) -> float:

    cX = corners4x2[:, 0].mean()
    cx = frame_width / 2.0
    dx = cX - cx
    angle_rad = math.atan2(dx, focal_px)
    return math.degrees(angle_rad)

def main():
    global last_frame
    camera_open()
    while True:
        if not grab():
            print("No frame")
            break
        h, w = last_frame.shape[:2]
        corners_list, ids, _ = cv2.aruco.detectMarkers(last_frame, arucoDict, parameters=arucoParams)

        if ids is not None:
            cv2.aruco.drawDetectedMarkers(last_frame, corners_list, ids)

            for corners, marker_id in zip(corners_list, ids.flatten()):
                corners = corners.reshape((4, 2)).astype(np.float32)
                cX, cY = corners.mean(axis=0).astype(int)

                cv2.putText(last_frame, f"ID {marker_id}", (cX + 8, cY - 8),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)

                W_cm = get_marker_size(marker_id)
                W_px = edge_length_px(corners)
                D_cm = estimate_distance_cm(FOCAL_PX, W_cm, W_px)

                cv2.putText(last_frame, f"{D_cm:.1f} cm", (cX + 8, cY + 18),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)

                angle_deg = view_angle_deg(corners, w, FOCAL_PX)
                cv2.putText(last_frame, f"{angle_deg:.1f} deg", (cX + 8, cY + 38),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 100, 0), 2)
        camera_show_frame()

        key = cv2.waitKey(1) & 0xFF
        if key == ord("q"):
            break

    camera_close()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
