import cv2
import numpy as np
import math
import time

# test branch main 5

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
        self.x_buffer = []
        self.y_buffer = []
        # buffer for horizontal angle (degrees) sliding average
        self.horiz_buffer = []
        self.angle_deg_buffer = []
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

    def camera_open(self,name=0):
        # open capture on this instance
        self.camera = cv2.VideoCapture(name)
        try:
            # try to limit internal driver buffer to 1 frame (not supported by all backends)
            self.camera.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        except Exception:
            pass
        width = self.camera.get(cv2.CAP_PROP_FRAME_WIDTH)
        height = self.camera.get(cv2.CAP_PROP_FRAME_HEIGHT)
        fps = self.camera.get(cv2.CAP_PROP_FPS)
        print(f"Camera {name} opened {width}x{height}@{fps}")


    def camera_close(self):
        if self.camera is not None:
            self.camera.release()
            self.camera = None


    def camera_show_frame(self):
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
    


    def distance_and_id_balise_inner_1(self):
        # Ensure we work on a fresh frame
        self.nettoyer_flush()
        self.grab()
        h, w = self.last_frame.shape[:2]
        corners_list, ids, _ = cv2.aruco.detectMarkers(self.last_frame, self.arucoDict, parameters=self.arucoParams)
        if ids is None:
            return -1, -1, -1

        print("balise inner detectee")
        cv2.aruco.drawDetectedMarkers(self.last_frame, corners_list, ids)

        for corners, marker_id in zip(corners_list, ids.flatten()):
            marker_id = int(marker_id)
            print("id inner detectee : ", marker_id)
            if marker_id > 3:
                print("marker_id_inner =", marker_id)
                corners = corners.reshape((4, 2)).astype(np.float32)

                W_cm = self.get_marker_size(marker_id)
                W_px = self.edge_length_px(corners)
                D_cm = self.estimate_distance_cm(self.FOCAL_PX, W_cm, W_px)
                print("distance to balise inner =", D_cm)


                camera_matrix = np.array([[self.FOCAL_PX, 0.0, w / 2.0],
                                        [0.0, self.FOCAL_PX, h / 2.0],
                                        [0.0, 0.0, 1.0]], dtype=np.float64)
                dist_coeffs = np.zeros((5, 1))

                # estimatePoseSingleMarkers accepts a list/array of corners and a marker length
                rvecs, tvecs, _ = cv2.aruco.estimatePoseSingleMarkers(np.array([corners]), W_cm, camera_matrix, dist_coeffs)
                if rvecs is not None and len(rvecs) > 0:
                    rvec = rvecs[0][0]
                    # rotation matrix from Rodrigues

                    horiz_deg = self.horizontal_inclination_from_rvec(rvec)
                    print("horiz_deg =",horiz_deg)
                    # append to sliding buffer and compute average for horiz_deg
                    self.horiz_buffer.append(horiz_deg)
                    if len(self.horiz_buffer) > 0:
                        horiz_avg = sum(self.horiz_buffer) / len(self.horiz_buffer)
                    else:
                        horiz_avg = 0.0
                    print(f"balise {marker_id} detectee, horiz_avg={horiz_avg}")
                    
                print(f"D_cm={D_cm}")
                return D_cm, marker_id, horiz_avg

        return -1, -1, -1
    
    def distance_and_id_balise_inner(self):
        mesures = []
        angles = []
        for _ in range(5):
            d, seen_id, horiz = self.distance_and_id_balise_inner_1()
            if d != -1:
                mesures.append(d)
                angles.append(horiz)
                correct_seen_id = seen_id
        if not mesures:          # aucune mesure valide : renvoie distance=-1, seen_id=-1
            return -1, -1
        if abs(sum(angles)/len(angles)) > 30:
            print(f"innner balise {correct_seen_id} vue avec horiz trop grand ")
            return -1,-1
        return sum(mesures) / len(mesures) , correct_seen_id


    def distance_to_balise_id_1(self,id):
        # Ensure we work on a fresh frame
        self.nettoyer_flush()
        self.grab()
        h, w = self.last_frame.shape[:2]
        corners_list, ids, _ = cv2.aruco.detectMarkers(self.last_frame, self.arucoDict, parameters=self.arucoParams)
        if ids is None:
            return -1, -1

        print("balise detectee")
        cv2.aruco.drawDetectedMarkers(self.last_frame, corners_list, ids)

        for corners, marker_id in zip(corners_list, ids.flatten()):
            marker_id = int(marker_id)
            print("id outer detectee : ", marker_id)           
            if marker_id == int(id):
                print("marker_id_outer =", marker_id, "c'est bien celle qu'on cherchait")
                corners = corners.reshape((4, 2)).astype(np.float32)

                W_cm = self.get_marker_size(marker_id)
                W_px = self.edge_length_px(corners)
                D_cm = self.estimate_distance_cm(self.FOCAL_PX, W_cm, W_px)
                print("distance to balise outer =", D_cm)


                camera_matrix = np.array([[self.FOCAL_PX, 0.0, w / 2.0],
                                        [0.0, self.FOCAL_PX, h / 2.0],
                                        [0.0, 0.0, 1.0]], dtype=np.float64)
                dist_coeffs = np.zeros((5, 1))

                # estimatePoseSingleMarkers accepts a list/array of corners and a marker length
                rvecs, tvecs, _ = cv2.aruco.estimatePoseSingleMarkers(np.array([corners]), W_cm, camera_matrix, dist_coeffs)
                if rvecs is not None and len(rvecs) > 0:
                    rvec = rvecs[0][0]
                    # rotation matrix from Rodrigues

                    horiz_deg = self.horizontal_inclination_from_rvec(rvec)
                    print("horiz_deg =",horiz_deg)
                    # append to sliding buffer and compute average for horiz_deg
                    self.horiz_buffer.append(horiz_deg)
                    if len(self.horiz_buffer) > 0:
                        horiz_avg = sum(self.horiz_buffer) / len(self.horiz_buffer)
                    else:
                        horiz_avg = 0.0
                    print(f"balise {marker_id} detectee, horiz_avg={horiz_avg}")
                return D_cm, marker_id

        return -1, -1

    def distance_to_balise_id(self,id):
        mesures = []
        for _ in range(5):
            d, seen_id = self.distance_to_balise_id_1(id)
            if d != -1:
                mesures.append(d)
                correct_seen_id = seen_id
        if not mesures:          # aucune mesure valide : renvoie distance=-1, seen_id=-1
            return -1, -1
        return sum(mesures) / len(mesures) , correct_seen_id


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
        


    def detect_position(self):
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
                cv2.aruco.drawDetectedMarkers(self.last_frame, corners_list, ids)

                for corners, marker_id in zip(corners_list, ids.flatten()):
                    print("marker_id =",marker_id)
                    corners = corners.reshape((4, 2)).astype(np.float32)

                    W_cm = self.get_marker_size(marker_id)
                    W_px = self.edge_length_px(corners)
                    D_cm = self.estimate_distance_cm(self.FOCAL_PX, W_cm, W_px)


                    # horizontal view angle (marker center vs image center)
                    angle_deg = self.view_angle_deg(corners, w, self.FOCAL_PX)
                    self.angle_deg_buffer.append(angle_deg)
                    if len(self.angle_deg_buffer) > 0:
                        angle_deg_avg = sum(self.angle_deg_buffer) / len(self.angle_deg_buffer)
                    else:
                        angle_deg_avg = 0.0
                    print("angle_deg_avg =", angle_deg_avg)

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
                        print("horiz_deg =",horiz_deg)
                        # append to sliding buffer and compute average for horiz_deg
                        self.horiz_buffer.append(horiz_deg)
                        if len(self.horiz_buffer) > 0:
                            horiz_avg = sum(self.horiz_buffer) / len(self.horiz_buffer)
                        else:
                            horiz_avg = 0.0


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

                        if len(self.x_buffer) > 0:
                            self.x = sum(self.x_buffer) / len(self.x_buffer)
                        else:
                            self.x = 0.0
                        if len(self.y_buffer) > 0:
                            self.y = sum(self.y_buffer) / len(self.y_buffer)
                        else:
                            self.y = 0.0



                        # determine current sector for (x,y) in world coords
                        try:
                            # only meaningful for the right half of the arena
                            if self.x > 0:
                                ang_deg = math.degrees(math.atan2(self.y, self.x))
                                if ang_deg > 45.0:
                                    current_sector = "A"
                                elif ang_deg > 0.0:
                                    current_sector = "B"
                                elif ang_deg > -45.0:
                                    current_sector = "C"
                                else:
                                    current_sector = "D"
                            elif self.x<0 and self.y>0:
                                current_sector = "A"
                            elif self.x<0 and self.y<0:
                                current_sector = "D"                        
                            else:
                                current_sector = None
                            # store on instance for later use
                            self.current_sector = current_sector
                        except Exception:
                            current_sector = None
                            self.current_sector = None

        return(marker_id,self.x,self.y,self.alpha,self.current_sector) # id=-1 si aucune balise détectée




