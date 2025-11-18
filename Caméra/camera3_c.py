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


def camera_open(name=0):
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

                # horizontal view angle (marker center vs image center)
                angle_deg = view_angle_deg(corners, w, FOCAL_PX)
                cv2.putText(last_frame, f"{angle_deg:.1f} deg", (cX + 8, cY + 38),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 100, 0), 2)

                # Estimate pose to get marker orientation (tilt between marker normal and camera axis)
                # Build an approximate camera matrix from focal length and image center
                camera_matrix = np.array([[FOCAL_PX, 0.0, w / 2.0],
                                          [0.0, FOCAL_PX, h / 2.0],
                                          [0.0, 0.0, 1.0]], dtype=np.float64)
                dist_coeffs = np.zeros((5, 1))

                # estimatePoseSingleMarkers accepts a list/array of corners and a marker length
                rvecs, tvecs, _ = cv2.aruco.estimatePoseSingleMarkers(np.array([corners]), W_cm, camera_matrix, dist_coeffs)
                if rvecs is not None and len(rvecs) > 0:
                    rvec = rvecs[0][0]
                    # rotation matrix from Rodrigues
                    R_mat, _ = cv2.Rodrigues(rvec)
                    # marker normal in marker coords is [0,0,1]; express it in camera coords
                    normal_cam = R_mat @ np.array([0.0, 0.0, 1.0])
                    nz = float(normal_cam[2])
                    n_norm = float(np.linalg.norm(normal_cam))
                    if n_norm > 1e-6:
                        # Compute horizontal inclination (azimuth) only: project normal on X-Z plane
                        nx = float(normal_cam[0])
                        nz = float(normal_cam[2])
                        # atan2(nx, nz) gives angle around camera Y axis (positive => to the right)
                        horiz_rad = math.atan2(nx, nz)
                        horiz_deg = math.degrees(horiz_rad)
                        # show signed horizontal angle (e.g. +45.0 deg means marker rotated to the right)
                        cv2.putText(last_frame, f"horiz {horiz_deg:+.1f} deg", (cX + 8, cY + 58),
                                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (200, 150, 20), 2)
                        
                    # draw axis for visual verification (length in same units as marker length)
                    if tvecs is not None and len(tvecs) > 0:
                        tvec = tvecs[0][0]
                        axis_len = float(W_cm) * 0.5
                        # prefer cv2.drawFrameAxes if available, fallback to aruco.drawAxis
                        if hasattr(cv2, 'drawFrameAxes'):
                            try:
                                cv2.drawFrameAxes(last_frame, camera_matrix, dist_coeffs, rvec, tvec, axis_len)
                            except Exception:
                                pass
                        else:
                            try:
                                cv2.aruco.drawAxis(last_frame, camera_matrix, dist_coeffs, rvec, tvec, axis_len)
                            except Exception:
                                pass
        camera_show_frame()

        key = cv2.waitKey(1) & 0xFF
        if key == ord("q"):
            break

    camera_close()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
