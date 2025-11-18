import cv2
import numpy as np
import math
from collections import deque


class get_camera:
    def __init__(self):
        self.x = 0    
        self.y = 0    
        self.alpha = 0
        self.current_sector = 0

        self.FOCAL_PX = 1100.0
        self.SLIDING_WINDOW = 30

        self.camera = None
        self.last_frame = []

        # buffers for sliding average (will keep up to SLIDING_WINDOW most recent values)
        self.x_buffer = deque(maxlen=self.SLIDING_WINDOW)
        self.y_buffer = deque(maxlen=self.SLIDING_WINDOW)
        # buffer for horizontal angle (degrees) sliding average
        self.horiz_buffer = deque(maxlen=self.SLIDING_WINDOW)
        self.arucoDict = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_6X6_50)
        self.arucoParams = cv2.aruco.DetectorParameters_create()

        self.camera_open()
        if not self.grab():
            print("No frame")
            return 0


    def get_marker_size(self,marker_id: int) -> float:
        if 1 <= marker_id <= 4:
            return 10.0
        return 2.0



    def camera_open(self,name=0):
        global camera
        camera = cv2.VideoCapture(0, cv2.CAP_V4L2)
        width = camera.get(cv2.CAP_PROP_FRAME_WIDTH)
        height = camera.get(cv2.CAP_PROP_FRAME_HEIGHT)
        fps = camera.get(cv2.CAP_PROP_FPS)
        print(f"Camera {name} opened {width}x{height}@{fps}")


    def camera_close(self):
        global camera
        if camera is not None:
            camera.release()


    def camera_show_frame(self):
        global last_frame
        if len(last_frame) > 0:
            cv2.imshow("Live", last_frame)
            last_frame = []


    def grab(self):
        global camera, last_frame
        ret, last_frame = camera.read()
        if not ret:
            last_frame = []
            return False
        return True


    def edge_length_px(self,corners4x2: np.ndarray) -> float:
        (tl, tr, br, bl) = corners4x2
        top = np.linalg.norm(tr - tl)
        bottom = np.linalg.norm(br - bl)
        return 0.5 * (top + bottom)


    def estimate_distance_cm(self,focal_px: float, rscm: float, pspx: float) -> float:
        return (rscm * focal_px) / pspx

    def view_angle_deg(self,corners4x2: np.ndarray, frame_width: float, focal_px: float) -> float:

        cX = corners4x2[:, 0].mean()
        cx = frame_width / 2.0
        dx = cX - cx
        angle_rad = math.atan2(dx, focal_px)
        return math.degrees(angle_rad)


    def horizontal_inclination_from_rvec(self,rvec) -> float:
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

    def detect_position(self):
        h, w = last_frame.shape[:2]
        corners_list, ids, _ = cv2.aruco.detectMarkers(last_frame, self.arucoDict, parameters=self.arucoParams)


        if ids is not None:
            cv2.aruco.drawDetectedMarkers(last_frame, corners_list, ids)

            for corners, marker_id in zip(corners_list, ids.flatten()):
                corners = corners.reshape((4, 2)).astype(np.float32)
                cX, cY = corners.mean(axis=0).astype(int)

                cv2.putText(last_frame, f"ID {marker_id}", (cX + 8, cY - 8),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)

                W_cm = self.get_marker_size(marker_id)
                W_px = self.edge_length_px(corners)
                D_cm = self.estimate_distance_cm(self.FOCAL_PX, W_cm, W_px)

                cv2.putText(last_frame, f"{D_cm:.1f} cm", (cX + 8, cY + 18),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)

                # horizontal view angle (marker center vs image center)
                angle_deg = self.view_angle_deg(corners, w, self.FOCAL_PX)
                cv2.putText(last_frame, f"{angle_deg:.1f} deg", (cX + 8, cY + 38),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 100, 0), 2)

                # Estimate pose to get marker orientation (tilt between marker normal and camera axis)
                # Build an approximate camera matrix from focal length and image center
                camera_matrix = np.array([[self.FOCAL_PX, 0.0, w / 2.0],
                                          [0.0, self.FOCAL_PX, h / 2.0],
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

                    horiz_deg = self.horizontal_inclination_from_rvec(rvec)
                    # append to sliding buffer and compute average for horiz_deg
                    self.horiz_buffer.append(horiz_deg)
                    if len(self.horiz_buffer) > 0:
                        horiz_avg = sum(self.horiz_buffer) / len(self.horiz_buffer)
                    else:
                        horiz_avg = 0.0

                    if n_norm > 1e-6:
                        cosang = max(-1.0, min(1.0, nz / n_norm))
                        # display averaged horizontal inclination
                        cv2.putText(last_frame, f"horiz {horiz_avg:.1f} deg", (cX + 8, cY + 58),
                                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (200, 150, 20), 2)



                    # use averaged horiz angle for theta calculation
                    theta_deg = horiz_avg - angle_deg
                    theta_rad = math.radians(theta_deg)


                    if marker_id==1:
                        x = D_cm * math.sin(theta_rad)
                        y = 150 - D_cm * math.cos(theta_rad)
                        alpha = (math.pi / 2) - math.radians(horiz_avg)

                    if marker_id==2:
                        x = 150 - D_cm * math.cos(theta_rad)
                        y = D_cm * math.sin(theta_rad)
                        alpha = math.radians(horiz_avg)

                    if marker_id==3:
                        x = D_cm * math.sin(theta_rad)
                        y = D_cm * math.cos(theta_rad) - 150
                        alpha = - (math.pi / 2) - math.radians(horiz_avg)

                    # append raw values to buffers and compute sliding averages
                    self.x_buffer.append(x)
                    self.y_buffer.append(y)
                    if len(self.x_buffer) > 0:
                        x = sum(self.x_buffer) / len(self.x_buffer)
                    else:
                        x = 0.0
                    if len(self.y_buffer) > 0:
                        y = sum(self.y_buffer) / len(self.y_buffer)
                    else:
                        y = 0.0



                    # determine current sector for (x,y) in world coords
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


                print('id =', marker_id)
                print("x =", x)
                print("y =", y)
                print("alpha =", alpha)
                print("current_sector =", current_sector)

                return(marker_id,x,y,alpha,current_sector)
        else :
            return (-1,0,0,0,0)    # test id=-1 si aucune balise détectée
        self.camera_close()
        cv2.destroyAllWindows()



