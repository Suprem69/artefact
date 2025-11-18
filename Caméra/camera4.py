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


def view_inclinaison(frame: np.ndarray, corners4x2: np.ndarray, marker_length_cm: float,
                     frame_w: int, frame_h: int, focal_px: float):
    """
    Estimate marker pose, draw axes and display only the horizontal inclination (azimuth).
    Returns the horizontal angle in degrees (signed, + to the right, - to the left) or None.
    """
    # compute image center for text placement
    cX, cY = corners4x2.mean(axis=0).astype(int)

    # Build an approximate camera matrix from focal length and image center
    camera_matrix = np.array([[focal_px, 0.0, frame_w / 2.0],
                              [0.0, focal_px, frame_h / 2.0],
                              [0.0, 0.0, 1.0]], dtype=np.float64)
    dist_coeffs = np.zeros((5, 1))

    # estimatePoseSingleMarkers accepts a list/array of corners and a marker length
    try:
        rvecs, tvecs, _ = cv2.aruco.estimatePoseSingleMarkers(np.array([corners4x2]), marker_length_cm, camera_matrix, dist_coeffs)
    except Exception:
        return None

    if rvecs is None or len(rvecs) == 0:
        return None

    rvec = rvecs[0][0]
    # use helper to compute horizontal inclination (and apply any correction there)
    horiz_deg = horizontal_inclination_from_rvec(rvec)

    # display the horizontal inclination
    cv2.putText(frame, f"horiz {horiz_deg:+.1f} deg", (cX + 8, cY + 58),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (200, 150, 20), 2)

    # draw axis for visual verification (length in same units as marker length)
    if tvecs is not None and len(tvecs) > 0:
        tvec = tvecs[0][0]
        axis_len = float(marker_length_cm) * 0.5
        if hasattr(cv2, 'drawFrameAxes'):
            try:
                cv2.drawFrameAxes(frame, camera_matrix, dist_coeffs, rvec, tvec, axis_len)
            except Exception:
                pass
        else:
            try:
                cv2.aruco.drawAxis(frame, camera_matrix, dist_coeffs, rvec, tvec, axis_len)
            except Exception:
                pass

    return horiz_deg


def horizontal_inclination_from_rvec(rvec) -> float:
    """Return the horizontal inclination (azimuth) in degrees from rvec.

    Positive = marker rotated to the right from camera perspective.
    Applies user-specified correction: corrected = 180 - measured, normalized to [-180,180).
    """
    r = np.asarray(rvec).reshape(3)
    R_mat, _ = cv2.Rodrigues(r)
    normal_cam = R_mat @ np.array([0.0, 0.0, 1.0])
    nx = float(normal_cam[0])
    nz = float(normal_cam[2])
    measured_deg = math.degrees(math.atan2(nx, nz))
    # apply correction requested by user
    corrected = 180.0 - measured_deg
    # normalize to [-180, 180)
    corrected = ((corrected + 180.0) % 360.0) - 180.0
    return corrected


def camera_pose_from_marker(rvec, tvec, marker_world_pose):
        """
        Compute camera (robot) pose in world coordinates from a marker pose.

        Inputs:
            - rvec: rotation vector (marker -> camera) as returned by OpenCV (shape (3,) or (3,1)).
            - tvec: translation vector (marker -> camera) as returned by OpenCV (shape (3,) or (3,1)).
            - marker_world_pose: tuple (mx, my, mtheta_deg) giving marker position and
                orientation in world coordinates. mtheta_deg is the orientation of the marker frame
                in world radians (degrees are accepted; they are converted internally).

        Returns: (cam_x, cam_y, cam_yaw_deg)
            - cam_x, cam_y: camera position in world coordinates (same units as tvec/marker_length)
            - cam_yaw_deg: camera yaw in degrees in world frame

        Notes:
            - Uses the relation X_cam = R * X_marker + tvec (OpenCV convention).
            - Computes camera position in marker frame as X_marker_cam = -R.T @ tvec, then
                rotates/translates into world using marker_world_pose.
        """
        # normalize inputs
        r = np.asarray(rvec).reshape(3)
        t = np.asarray(tvec).reshape(3)
        mx, my, mtheta_deg = marker_world_pose
        # convert marker angle to radians
        mtheta = math.radians(mtheta_deg)

        R_mat, _ = cv2.Rodrigues(r)
        # camera position in marker coordinates
        p_cam_in_marker = - R_mat.T @ t

        # rotate to world XY plane
        cos_t = math.cos(mtheta)
        sin_t = math.sin(mtheta)
        x_world = mx + (cos_t * float(p_cam_in_marker[0]) - sin_t * float(p_cam_in_marker[1]))
        y_world = my + (sin_t * float(p_cam_in_marker[0]) + cos_t * float(p_cam_in_marker[1]))

        # camera yaw: rotation around Z. For R (marker->camera) yaw_cam_in_marker = atan2(R[1,0], R[0,0])
        yaw_cam_in_marker = math.atan2(R_mat[1, 0], R_mat[0, 0])
        yaw_world = mtheta + yaw_cam_in_marker
        yaw_world_deg = math.degrees(yaw_world)

        return float(x_world), float(y_world), float(yaw_world_deg)

def main():
    global last_frame
    camera_open()
    while True:
        if not grab():
            print("No frame")
            break
        h, w = last_frame.shape[:2]
        corners_list, ids, _ = cv2.aruco.detectMarkers(last_frame, arucoDict, parameters=arucoParams)

        # approximate camera matrix (replace with calibration for greater accuracy)
        camera_matrix = np.array([[FOCAL_PX, 0.0, w / 2.0],
                                  [0.0, FOCAL_PX, h / 2.0],
                                  [0.0, 0.0, 1.0]], dtype=np.float64)
        dist_coeffs = np.zeros((5, 1))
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

                # estimatePoseSingleMarkers accepts a list/array of corners and a marker length
                rvecs, tvecs, _ = cv2.aruco.estimatePoseSingleMarkers(np.array([corners]), W_cm, camera_matrix, dist_coeffs)
                if rvecs is not None and len(rvecs) > 0:
                    rvec = rvecs[0][0]
                    # compute corrected horizontal inclination using helper
                    horiz_deg = horizontal_inclination_from_rvec(rvec)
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
                        # If multiple markers are visible, choose the one most face-on (min abs horizontal inclinaison)


if __name__ == "__main__":
    main()
