import cv2
import numpy as np
import math
from collections import deque
import time



def get_marker_size(marker_id: int) -> float:
    if 1 <= marker_id <= 4:
        return 10.0
    return 2.0

FOCAL_PX = 1100.0

# Number of samples used for the sliding (moving) average
# Change this value to adjust smoothing window
SLIDING_WINDOW = 30

camera = None
last_frame = []

# buffers for sliding average (will keep up to SLIDING_WINDOW most recent values)
x_buffer = deque(maxlen=SLIDING_WINDOW)
y_buffer = deque(maxlen=SLIDING_WINDOW)
# buffer for horizontal angle (degrees) sliding average
horiz_buffer = deque(maxlen=SLIDING_WINDOW)
arucoDict = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_6X6_50)
arucoParams = cv2.aruco.DetectorParameters()
arucoDetector = cv2.aruco.ArucoDetector(arucoDict, arucoParams)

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


def horizontal_inclination_from_rvec(rvec) -> float:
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


def draw_arena_map(x,y, alpha, map_size=400, arena_radius=150.0):
    """Draw a simple top-down map of the arena and the robot pose."""
    # canvas
    img = np.ones((map_size, map_size, 3), dtype=np.uint8) * 40
    # map center corresponds to world (0,0)
    cx = map_size // 2
    cy = map_size // 2

    # scale: pixels per world unit
    scale = (map_size * 0.9) / (2.0 * arena_radius)  # leave margin
    r_px = int(arena_radius * scale)

    # draw arena circle
    cv2.circle(img, (cx, cy), r_px, (0, 200, 0), 2)

    # Draw sector boundaries and labels for the right semicircle (x>0)
    # Right semicircle spans angles from -90..+90 degrees (atan2(y,x) for x>0)
    # We'll split it into 4 equal angular sectors (45 deg each) and label them A,B,C,D from top->bottom.
    boundary_angles_deg = [45.0, 0.0, -45.0]
    for ang_deg in boundary_angles_deg:
        ang = math.radians(ang_deg)
        ex = int(cx + r_px * math.cos(ang))
        ey = int(cy - r_px * math.sin(ang))
        cv2.line(img, (cx, cy), (ex, ey), (180, 180, 180), 1)

    # place sector labels at the mid-angle of each sector
    mid_angles_deg = [67.5, 22.5, -22.5, -67.5]
    labels = ["A", "B", "C", "D"]
    for ang_deg, lab in zip(mid_angles_deg, labels):
        ang = math.radians(ang_deg)
        lx = int(cx + (r_px * 0.6) * math.cos(ang))
        ly = int(cy - (r_px * 0.6) * math.sin(ang))
        cv2.putText(img, lab, (lx - 8, ly + 6), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (200, 200, 200), 2)

    # draw known markers
    MARKER_WORLD = {
        1: (0.0, 150.0, -90.0),
        2: (150.0, 0.0, 180.0),
        3: (0.0, -150.0, 90.0)
    }
    for mid, (mx, my, _) in MARKER_WORLD.items():
        px = int(cx + mx * scale)
        py = int(cy - my * scale)
        cv2.rectangle(img, (px - 6, py - 6), (px + 6, py + 6), (0, 255, 255), -1)
        cv2.putText(img, str(mid), (px + 8, py + 4), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)

    rpx = int(cx + x * scale)
    rpy = int(cy - y * scale)
    
    cv2.circle(img, (rpx, rpy), 4, (0, 0, 255), -1)

    # Draw a blue arrow indicating camera direction.
    # alpha is expected as angle relative to +X (right) measured counter-clockwise.
    # Accept either radians or degrees: if alpha magnitude looks large (> 2*pi) assume degrees.
    try:
        a = float(alpha)
    except Exception:
        a = 0.0
    if abs(a) > 2.0 * math.pi:
        a = math.radians(a)

    # arrow length in pixels (scaled so it's visible regardless of map scale)
    arrow_len = max(10, int(30 * scale))
    ex = int(rpx + arrow_len * math.cos(a))
    ey = int(rpy - arrow_len * math.sin(a))
    # blue color in BGR, tipLength gives head size
    cv2.arrowedLine(img, (rpx, rpy), (ex, ey), (0, 0, 255), 2, tipLength=0.3)

    cv2.imshow("Map", img)
    # determine current sector for (x,y) in world coords
    current_sector = None
    try:
        # only meaningful for the right half of the arena
        if x > 0:
            ang_deg = math.degrees(math.atan2(y, x))
            if ang_deg > 45.0:
                current_sector = "A"
            elif ang_deg > 0.0:
                current_sector = "B"
            elif ang_deg > -45.0:
                current_sector = "C"
            else:
                current_sector = "D"
        else:
            current_sector = None
    except Exception:
        current_sector = None

    print(current_sector)



def main():
    global last_frame
    camera_open()
    x=0
    y=0
    alpha = 0
    last_print_time = time.time()

    while True:
        if not grab():
            print("No frame")
            break
        h, w = last_frame.shape[:2]
        corners_list, ids, _ = arucoDetector.detectMarkers(last_frame)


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

                    horiz_deg = horizontal_inclination_from_rvec(rvec)
                    # append to sliding buffer and compute average for horiz_deg
                    horiz_buffer.append(horiz_deg)
                    if len(horiz_buffer) > 0:
                        horiz_avg = sum(horiz_buffer) / len(horiz_buffer)
                    else:
                        horiz_avg = 0.0

                    if n_norm > 1e-6:
                        cosang = max(-1.0, min(1.0, nz / n_norm))
                        # display averaged horizontal inclination
                        cv2.putText(last_frame, f"horiz {horiz_avg:.1f} deg", (cX + 8, cY + 58),
                                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (200, 150, 20), 2)
                    
                    t = tvecs.reshape(3,1)
                    R_inv= R_mat.T
                    t_inv = -R_inv @ t

                    # use averaged horiz angle for theta calculation
                    theta_deg = horiz_avg - angle_deg
                    theta_rad = math.radians(theta_deg)
                    x_b = float(t_inv[0])
                    y_b = float(t_inv[2])
                    
                    if marker_id==1:
                        x = -x_b
                        y = 150 - y_b
                        alpha = (math.pi / 2) - math.radians(horiz_avg)

                    if marker_id==2:
                        x = 150 - y_b
                        y = x_b  
                        alpha = - math.radians(horiz_avg)                 

                    if marker_id==3:
                        x = x_b 
                        y = y_b - 150
                        alpha = - (math.pi / 2) - math.radians(horiz_avg)
                        
                    if marker_id==4:
                        x = y_b-150
                        y = -x_b
                        alpha = math.pi - math.radians(horiz_avg)   # ou -math.pi - ...

                    # append raw values to buffers and compute sliding averages
                    x_buffer.append(x)
                    y_buffer.append(y)
                    if len(x_buffer) > 0:
                        x_avg = sum(x_buffer) / len(x_buffer)
                    else:
                        x_avg = 0.0
                    if len(y_buffer) > 0:
                        y_avg = sum(y_buffer) / len(y_buffer)
                    else:
                        y_avg = 0.0
                    now = time.time()
                    if now - last_print_time >= 2.0:
                        print(f"[POS] x = {x_avg:.1f} cm | y = {y_avg:.1f} cm | alpha = {math.degrees(alpha):.1f} deg")
                        last_print_time = now

                    
"""
                    current_sector = draw_arena_map(x_avg,y_avg, alpha)
                    # show current sector on camera frame (top-right)
                    sector_text = f"sector = {current_sector if current_sector is not None else 'None'}"
                    cv2.putText(last_frame, sector_text, (w - 180, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)


                    # display theta (degrees) above averaged x,y in bottom-left of the frame
                    text0 = f"theta = {theta_deg:.1f} deg"
                    # display averaged x,y in bottom-left of the frame instead of printing to console
                    text1 = f"x = {x_avg:.1f}"
                    text2 = f"y = {y_avg:.1f}"
                    text3 = f"alpha = {math.degrees(alpha):.1f} deg"
                    font = cv2.FONT_HERSHEY_SIMPLEX
                    scale = 0.7
                    thickness = 2
                    margin = 10
                    # draw three lines stacked in the bottom-left corner
                    y_text0 = int(h - 100)
                    y_text1 = int(h - 70)
                    y_text2 = int(h - 40)
                    y_text3 = int(h - 10)
                    # outline for better readability on any background
                    cv2.putText(last_frame, text0, (margin, y_text0), font, scale, (0, 0, 0), thickness + 2, cv2.LINE_AA)
                    cv2.putText(last_frame, text0, (margin, y_text0), font, scale, (200, 200, 50), thickness, cv2.LINE_AA)
                    cv2.putText(last_frame, text1, (margin, y_text1), font, scale, (0, 0, 0), thickness + 2, cv2.LINE_AA)
                    cv2.putText(last_frame, text1, (margin, y_text1), font, scale, (0, 255, 255), thickness, cv2.LINE_AA)
                    cv2.putText(last_frame, text2, (margin, y_text2), font, scale, (0, 0, 0), thickness + 2, cv2.LINE_AA)
                    cv2.putText(last_frame, text2, (margin, y_text2), font, scale, (0, 255, 255), thickness, cv2.LINE_AA)
                    cv2.putText(last_frame, text3, (margin, y_text3), font, scale, (0, 0, 0), thickness + 2, cv2.LINE_AA)
                    cv2.putText(last_frame, text3, (margin, y_text3), font, scale, (0, 255, 255), thickness, cv2.LINE_AA)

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
"""
        camera_show_frame()

        key = cv2.waitKey(1) & 0xFF
        if key == ord("q"):
            break

    camera_close()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
