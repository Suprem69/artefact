import cv2
import numpy as np
import math
import time
from collections import deque

# test branch main 5

class get_camera:
    def __init__(self):
        self.x = 0    
        self.y = 0    
        self.alpha = 0
        self.current_sector = 0
        self.dist = 0

        self.FOCAL_PX = 1100.0
        self.SLIDING_WINDOW = 30

        self.camera = None
        self.last_frame = []

        # buffers for sliding average (will keep up to SLIDING_WINDOW most recent values)
        self.x_buffer = deque(maxlen=self.SLIDING_WINDOW)
        self.y_buffer = deque(maxlen=self.SLIDING_WINDOW)
        # buffer for horizontal angle (degrees) sliding average
        self.horiz_buffer = deque(maxlen=self.SLIDING_WINDOW)
        self.angle_deg_buffer = deque(maxlen=self.SLIDING_WINDOW)
        self.dist_buffer = deque(maxlen=self.SLIDING_WINDOW)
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

#testeezfze

    def camera_open(self, name=0):
        capture = cv2.VideoCapture("/dev/video0", cv2.CAP_V4L2)
        print("isOpened:", capture.isOpened())
        if not capture.isOpened():
            raise RuntimeError("Cannot open /dev/video0")
        capture.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
        capture.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        capture.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        capture.set(cv2.CAP_PROP_FPS, 30)
        width = capture.get(cv2.CAP_PROP_FRAME_WIDTH)
        height = capture.get(cv2.CAP_PROP_FRAME_HEIGHT)
        fps = capture.get(cv2.CAP_PROP_FPS)
        print(f"Camera {name} opened {width}x{height}@{fps}")
        self.camera = capture


    def camera_close(self):
        if self.camera is not None:
            self.camera.release()
            self.camera = None



    def camera_show_frame(self):
        global last_frame
        if len(self.last_frame) > 0:
            cv2.imshow("Live", self.last_frame)
            self.last_frame = []


    def nettoyer_flush(self, flush_count: int = 3, decode_last: bool = False):
        """Vide rapidement le tampon de la capture vidéo.

        - Utilise `VideoCapture.grab()` flush_count fois (très rapide, pas de décodage),
          puis optionnellement appelle `self.grab()` pour décoder et stocker
          la dernière image dans `self.last_frame` si `decode_last` est True.
        - Utile pour s'assurer que les méthodes qui utilisent `self.last_frame`
          travaillent sur une image fraîche.
        """
        if self.camera is None:
            return
        for _ in range(flush_count):
            try:
                self.camera.grab()
            except Exception:
                break


    def grab(self):
        if self.camera is None:
            return False
        ret, frame = self.camera.read()
        if not ret:
            self.last_frame = []
            return False
        self.last_frame = frame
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
    # apply correction requested by user
        corrected = 180.0 - measured_deg
        # normalize to [-180, 180)
        corrected = ((corrected + 180.0) % 360.0) - 180.0
        return corrected
  

    def distance_to_flag(self):
        marker_id = -1
        # Quick flush using helper to ensure fresh frames
        self.nettoyer_flush()

        for _ in range(self.SLIDING_WINDOW):
            # grab a new frame for this iteration (use latest image)
            if not self.grab():
                # no new frame available, skip this iteration
                continue
            # get frame dimensions from the newly grabbed frame
            h, w = self.last_frame.shape[:2]
            corners_list, ids, _ = cv2.aruco.detectMarkers(self.last_frame, self.arucoDict, parameters=self.arucoParams)

            if ids is not None:
                print("detectee")
                for corners, marker_id in zip(corners_list, ids.flatten()):
                    print("marker_id =",marker_id)
                    marker_id = int(marker_id)
                    if marker_id > 4:
                        corners = corners.reshape((4, 2)).astype(np.float32)

                        W_cm = self.get_marker_size(marker_id)

                    # Calcul de la matrice
                    
                        camera_matrix = np.array([[self.FOCAL_PX, 0.0, w / 2.0],
                                                [0.0, self.FOCAL_PX, h / 2.0],
                                                [0.0, 0.0, 1.0]], dtype=np.float64)
                        dist_coeffs = np.zeros((5, 1))

                    #Calcul de tvec pour les coordonnées puis la distance
                    
                        rvecs, tvecs, _ = cv2.aruco.estimatePoseSingleMarkers(np.array([corners]), W_cm, camera_matrix, dist_coeffs)
                        if rvecs is not None and len(rvecs) > 0:
                            rvec = rvecs[0][0]
                            # rotation matrix from Rodrigues
                            R_mat, _ = cv2.Rodrigues(rvec)
                            tx, ty, tz = tvecs[0][0]
                            self.dist = math.sqrt(tx*tx+tz*tz)
                            self.dist_buffer.append(self.dist)
                            if len(self.dist_buffer)>0:
                                self.dist = sum(self.dist_buffer)/len(self.dist_buffer)
                            else:
                                self.dist = 0                       

        return(marker_id, self.dist) # id=-1 si aucune balise détectée



      


    def detect_position(self):
        marker_id = -1
        # Quick flush using helper to ensure fresh frames
        self.nettoyer_flush()
        
        d=0

        for _ in range(self.SLIDING_WINDOW):
            # grab a new frame for this iteration (use latest image)
            if not self.grab():
                # no new frame available, skip this iteration
                continue
            # get frame dimensions from the newly grabbed frame
            h, w = self.last_frame.shape[:2]
            corners_list, ids, _ = cv2.aruco.detectMarkers(self.last_frame, self.arucoDict, parameters=self.arucoParams)

            if ids is not None:
                for corners, marker_id in zip(corners_list, ids.flatten()):
                    corners = corners.reshape((4, 2)).astype(np.float32)

                    W_cm = self.get_marker_size(marker_id)
                    W_px = self.edge_length_px(corners)


                    # horizontal view angle (marker center vs image center)
                    angle_deg = self.view_angle_deg(corners, w, self.FOCAL_PX)
                    self.angle_deg_buffer.append(angle_deg)
                    if len(self.angle_deg_buffer) > 0:
                        angle_deg_avg = sum(self.angle_deg_buffer) / len(self.angle_deg_buffer)
                    else:
                        angle_deg_avg = 0.0
                    
                    if abs(angle_deg_avg) <= 1 and marker_id in (1,2,3):
                        print("angle de vue supérieur à 1 en valeur abs")
                        marker_id = -1

                        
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
                        horiz_deg = self.horizontal_inclination_from_rvec(rvec)
                        # append to sliding buffer and compute average for horiz_deg
                        self.horiz_buffer.append(horiz_deg)
                        if len(self.horiz_buffer) > 0:
                            horiz_avg = sum(self.horiz_buffer) / len(self.horiz_buffer)
                        else:
                            horiz_avg = 0.0

                        dx, _ , dy = tvecs[0][0]

                        d = math.sqrt(dx*dx+dy*dy)

                        # use averaged horiz angle for theta calculation
                        theta_deg = horiz_avg - angle_deg_avg
                        theta_rad = math.radians(theta_deg)
                        
                        t = tvecs.reshape(3,1)
                        R_inv= R_mat.T
                        t_inv = -R_inv @ t

                        x_b = float(t_inv[0])
                        y_b = float(t_inv[2])
                        if marker_id==1:
                            self.x = x_b
                            self.y = 150 - y_b
                            self.alpha = (math.pi / 2) - math.radians(horiz_avg)

                        if marker_id==2:
                            self.x = 150 - y_b
                            self.y = -x_b  
                            self.alpha = - math.radians(horiz_avg)                 

                        if marker_id==3:
                            self.x = -x_b 
                            self.y = y_b - 150
                            self.alpha = - (math.pi / 2) - math.radians(horiz_avg)
                        
                        if marker_id==4:
                            self.x = y_b-150
                            self.y = x_b
                            self.alpha = math.pi - math.radians(horiz_avg)   # ou -math.pi - ...
                        # append raw values to buffers and compute sliding averages
                        
                        self.x_buffer.append(self.x)
                        self.y_buffer.append(self.y)
                        
                        if len(self.x_buffer) > 0:
                            self.x = sum(self.x_buffer) / len(self.x_buffer)
                        else:
                            self.x = 0.0
                        if len(self.y_buffer) > 0:
                            self.y = sum(self.y_buffer) / len(self.y_buffer)
                        else:
                            self.y = 0.0



                        current_sector = 0
                        if self.y>0 and self.x>0 and self.x<self.y:
                            current_sector = "A"
                        elif self.y>0 and self.x>0 and self.x>self.y:
                            current_sector = "B"
                        elif self.y<0 and self.x>0 and abs(self.y)<self.x:
                            current_sector = "C"
                        elif self.y<0 and self.x>0 and abs(self.y)>self.x:
                            current_sector = "D"   
                        elif self.y<0 and abs(self.y)>abs(self.x):
                            current_sector = "E"
                        elif self.y<0 and abs(self.y)<abs(self.x):
                            current_sector = "F"
                        elif self.y>0 and abs(self.x)>self.y:
                            current_sector = "G" 
                        elif self.y>0 and abs(self.x)<self.y:
                            current_sector = "H"    
                        self.current_sector = current_sector

        return(marker_id, self.x, self.y, self.alpha, self.current_sector, d) # id=-1 si aucune balise détectée



    def position_flag(self):
        marker_id = -1
        xw = 0
        yw = 0

        mesurex=[]
        mesurey=[]
        # Quick flush using helper to ensure fresh frames
        self.nettoyer_flush()

        for _ in range(self.SLIDING_WINDOW):
            # grab a new frame for this iteration (use latest image)
            if not self.grab():
                # no new frame available, skip this iteration
                print('no new frame available')
                continue
            # get frame dimensions from the newly grabbed frame
            h, w = self.last_frame.shape[:2]
            corners_list, ids, _ = cv2.aruco.detectMarkers(self.last_frame, self.arucoDict, parameters=self.arucoParams)

            if ids is not None:
                print("detectee")
                for corners, marker_id in zip(corners_list, ids.flatten()):
                    print("marker_id =",marker_id)
                    if marker_id > 4:
                        marker_id = int(marker_id)
                        corners = corners.reshape((4, 2)).astype(np.float32)
                        W_cm = self.get_marker_size(marker_id)

                        # Calcul de la matrice
                        
                        camera_matrix = np.array([[self.FOCAL_PX, 0.0, w / 2.0],
                                                [0.0, self.FOCAL_PX, h / 2.0],
                                                [0.0, 0.0, 1.0]], dtype=np.float64)
                        dist_coeffs = np.zeros((5, 1))
                        x_r = float(self.x)
                        y_r = float(self.y)
                        alpha = float(self.alpha)
                        ca = math.cos(alpha)
                        sa = math.sin(alpha)
                    #Calcul de tvec pour les coordonnées puis la distance
                    
                        rvecs, tvecs, _ = cv2.aruco.estimatePoseSingleMarkers(np.array([corners]), W_cm, camera_matrix, dist_coeffs)
                        if rvecs is not None and len(rvecs) > 0:
                            rvec = rvecs[0][0]
                            # rotation matrix from Rodrigues
                            R_mat, _ = cv2.Rodrigues(rvec)
                                        # tvec dans repère caméra
                            tx, ty, tz = map(float, tvecs[0][0])

            # Repère robot (approx au sol)

                            forward = tz
                            left = -tx

            # Robot -> Monde (rotation + translation)

                            dx = ca * forward - sa * left
                            dy = sa * forward + ca * left
                            xw = x_r + dx
                            yw = y_r + dy

                            mesurex.append(xw)
                            mesurey.append(yw)
                            if len(mesurex) > 0:
                                xw = sum(mesurex) / len(mesurex)
                            else:
                                xw = 0.0
                            if len(mesurey) > 0:
                                yw = sum(mesurey) / len(mesurey)
                            else:
                                yw = 0.0
        return(marker_id, xw, yw) # id=-1 si aucune balise détectée