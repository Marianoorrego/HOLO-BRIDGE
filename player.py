import math
import time
import threading
import cv2
import numpy as np
import mediapipe as mp
import pygame
import pygame.gfxdraw

try:
    import comtypes
    from pygrabber.dshow_graph import FilterGraph
    HAS_PYGRABBER = True
except Exception:
    HAS_PYGRABBER = False


HAND_BONES = (
    (0, 1), (1, 2), (2, 3), (3, 4),
    (0, 5), (5, 6), (6, 7), (7, 8),
    (5, 9), (9, 10), (10, 11), (11, 12),
    (9, 13), (13, 14), (14, 15), (15, 16),
    (13, 17), (0, 17), (17, 18), (18, 19), (19, 20),
)

AR_OPACITY_MODES = [
    (102, "Media"),
    (158, "Alta"),
    (56, "Sutil"),
    (0, "Oculta"),
]


class _LowPassFilter:
    def __init__(self):
        self.y = None
        self.s = None

    def reset(self, val=None):
        self.y = val
        self.s = val

    def filter(self, value, alpha):
        alpha = max(1e-4, min(1.0, float(alpha)))
        if self.y is None:
            self.s = float(value)
        else:
            self.s = alpha * float(value) + (1.0 - alpha) * self.y
        self.y = self.s
        return self.s


class OneEuroFilter1D:
    def __init__(self, min_cutoff=1.35, beta=0.018, dcutoff=1.0):
        self.min_cutoff = float(min_cutoff)
        self.beta = float(beta)
        self.dcutoff = float(dcutoff)
        self._x_filter = _LowPassFilter()
        self._dx_filter = _LowPassFilter()
        self._x_prev = None

    @staticmethod
    def _alpha(dt, cutoff):
        tau = 1.0 / (2.0 * math.pi * max(0.01, cutoff))
        return 1.0 / (1.0 + tau / max(1e-4, dt))

    def reset(self, val=None):
        self._x_prev = float(val) if val is not None else None
        self._x_filter.reset(val)
        self._dx_filter.reset(0.0 if val is not None else None)

    def __call__(self, x, dt):
        x = float(x)
        dt = max(1e-4, min(0.2, float(dt)))
        if self._x_prev is None:
            self.reset(x)
            return x
        dx = (x - self._x_prev) / dt
        edx = self._dx_filter.filter(dx, self._alpha(dt, self.dcutoff))
        cutoff = self.min_cutoff + self.beta * abs(edx)
        filtered = self._x_filter.filter(x, self._alpha(dt, cutoff))
        self._x_prev = filtered
        return filtered


class TwoDOneEuroFilter:
    def __init__(self, min_cutoff=1.35, beta=0.018, dcutoff=1.0):
        self.fx = OneEuroFilter1D(min_cutoff, beta, dcutoff)
        self.fy = OneEuroFilter1D(min_cutoff, beta, dcutoff)

    def reset(self, x=None, y=None):
        self.fx.reset(x)
        self.fy.reset(y)

    def __call__(self, x, y, dt):
        return self.fx(x, dt), self.fy(y, dt)


def classify_finger_curls_3d(lm):
    finger_defs = (
        ("index", 5, 6, 8),
        ("middle", 9, 10, 12),
        ("ring", 13, 14, 16),
        ("pinky", 17, 18, 20),
    )
    w = lm[0]
    flags = {}
    curled_count = 0

    for name, mcp_id, pip_id, tip_id in finger_defs:
        mcp, pip, tip = lm[mcp_id], lm[pip_id], lm[tip_id]

        v1x, v1y, v1z = pip.x - mcp.x, pip.y - mcp.y, (pip.z - mcp.z) * 0.65
        v2x, v2y, v2z = tip.x - pip.x, tip.y - pip.y, (tip.z - pip.z) * 0.65
        n1 = max(1e-5, math.sqrt(v1x * v1x + v1y * v1y + v1z * v1z))
        n2 = max(1e-5, math.sqrt(v2x * v2x + v2y * v2y + v2z * v2z))
        cos_bend = (v1x * v2x + v1y * v2y + v1z * v2z) / (n1 * n2)

        d_tip_w = math.hypot(tip.x - w.x, tip.y - w.y)
        d_pip_w = max(1e-5, math.hypot(pip.x - w.x, pip.y - w.y))
        ratio_w = d_tip_w / d_pip_w

        is_curled = (cos_bend < 0.25 and ratio_w < 1.06) or (ratio_w < 0.88)
        flags[name] = is_curled
        if is_curled:
            curled_count += 1

    is_firm_fist = (curled_count == 4) and flags["index"]
    return flags, curled_count, is_firm_fist


class _FistHysteresis:
    def __init__(self, hold_sec=0.16, open_rearm_sec=0.14, cooldown_sec=0.48):
        self.hold_sec = float(hold_sec)
        self.open_rearm_sec = float(open_rearm_sec)
        self.cooldown_sec = float(cooldown_sec)
        self.hold_timer = 0.0
        self.open_timer = 0.0
        self.cooldown = 0.0
        self.armed = True
        self.active = False

    def reset(self, require_reopen=False):
        self.hold_timer = 0.0
        self.open_timer = 0.0
        self.active = False
        if require_reopen:
            self.armed = False

    def update(self, dt, is_firm_fist, curled_count):
        if self.cooldown > 0.0:
            self.cooldown = max(0.0, self.cooldown - dt)

        triggered = False
        if is_firm_fist:
            self.open_timer = 0.0
            self.hold_timer += dt
            if self.armed and self.cooldown <= 0.0 and self.hold_timer >= self.hold_sec:
                self.armed = False
                self.active = True
                self.cooldown = self.cooldown_sec
                triggered = True
        else:
            self.hold_timer = 0.0
            self.active = False
            if curled_count <= 1:
                self.open_timer += dt
                if self.open_timer >= self.open_rearm_sec:
                    self.armed = True
            else:
                self.open_timer = 0.0

        progress = min(1.0, self.hold_timer / max(0.01, self.hold_sec)) if (self.armed and is_firm_fist) else 0.0
        return triggered, progress


def trampoline_properties_from_length(length):
    if length < 168.0:
        return "TURBO", 1.34, (255, 198, 38), (255, 250, 195)
    if length < 278.0:
        return "NORMAL", 1.06, (46, 218, 140), (225, 255, 240)
    return "SUAVE", 0.78, (60, 175, 248), (225, 245, 255)


def _point_to_segment_dist(px, py, p1, p2):
    dx, dy = p2[0] - p1[0], p2[1] - p1[1]
    l2 = dx * dx + dy * dy
    if l2 < 1e-6:
        return math.hypot(px - p1[0], py - p1[1])
    t = max(0.0, min(1.0, ((px - p1[0]) * dx + (py - p1[1]) * dy) / l2))
    return math.hypot(px - (p1[0] + t * dx), py - (p1[1] + t * dy))


class DirectShowGrabberCapture:
    def __init__(self, device_index, max_w=640):
        self.device_index = device_index
        self.max_w = max_w
        self.fg = FilterGraph()
        self._frame_lock = threading.Lock()
        self._latest_frame = None
        self.opened = False

        try:
            self.fg.add_video_input_device(device_index)
            self.fg.add_sample_grabber(self._on_frame)
            self.fg.add_null_render()
            self.fg.prepare_preview_graph()
            self.fg.run()
            self.opened = True

            for _ in range(18):
                try:
                    self.fg.grab_frame()
                except Exception:
                    pass
                time.sleep(0.032)
                with self._frame_lock:
                    fr = self._latest_frame
                if fr is not None and fr.size > 0 and float(np.mean(fr[::16, ::16])) > 1.5:
                    break
        except Exception:
            self.opened = False

    def _on_frame(self, image):
        if image is not None:
            with self._frame_lock:
                self._latest_frame = image

    def isOpened(self):
        return self.opened

    def read(self):
        if not self.opened:
            return False, None
        try:
            self.fg.grab_frame()
        except Exception:
            return False, None

        with self._frame_lock:
            frame = self._latest_frame

        if frame is not None and frame.size > 0:
            h, w = frame.shape[:2]
            if w > self.max_w:
                new_h = max(1, int(h * (self.max_w / float(w))))
                out = cv2.resize(frame, (self.max_w, new_h), interpolation=cv2.INTER_AREA)
            else:
                out = frame.copy()
            return True, out
        return False, None

    def release(self):
        if self.opened:
            self.opened = False
            try:
                self.fg.stop()
            except Exception:
                pass
            with self._frame_lock:
                self._latest_frame = None


class AsyncVisionWorker:
    def __init__(self, screen_w, screen_h, ar_size=(640, 360), pip_size=(220, 140), auto_start_camera=True):
        self.W = screen_w
        self.H = screen_h
        self.ar_size = ar_size
        self.pip_size = pip_size

        self.lock = threading.Lock()
        self.running = True
        self.available_cameras = []
        self.current_cam_info = None
        self.camera_active = False
        self.camera_has_signal = False
        self.mirror_x = False
        self.flip_y = False

        self._cmd_lock = threading.Lock()
        self._pending_cmd = ("AUTO", None) if auto_start_camera else None

        self.latest_hands = []
        self.latest_ar_rgb = None
        self.latest_pip_rgb = None
        self.frame_seq = 0
        self.vision_fps = 0.0

        self._cap = None
        self._thread = threading.Thread(target=self._worker_loop, daemon=True)
        self._thread.start()

    def request_auto_camera(self):
        with self._cmd_lock:
            self._pending_cmd = ("AUTO", None)

    def request_rescan(self):
        with self._cmd_lock:
            self._pending_cmd = ("RESCAN", None)

    def request_select_index(self, list_idx):
        with self._cmd_lock:
            self._pending_cmd = ("SELECT", list_idx)

    def request_off(self):
        with self._cmd_lock:
            self._pending_cmd = ("OFF", None)

    def request_toggle_next(self):
        with self._cmd_lock:
            self._pending_cmd = ("NEXT", None)

    def _scan_devices(self):
        devices = []
        dshow_names = []
        if HAS_PYGRABBER:
            try:
                dshow_names = FilterGraph().get_input_devices()
            except Exception:
                dshow_names = []

        for idx, name in enumerate(dshow_names):
            devices.append({"index": idx, "name": str(name), "backend": "DirectShow", "has_signal": True})

        if not devices:
            for idx in range(3):
                try:
                    c = cv2.VideoCapture(idx, cv2.CAP_ANY)
                    if c.isOpened():
                        devices.append({"index": idx, "name": f"Cámara #{idx}", "backend": "OpenCV-AUTO", "has_signal": True})
                    c.release()
                except Exception:
                    pass

        with self.lock:
            self.available_cameras = devices
        return devices

    def _close_cap(self):
        if self._cap is not None:
            try:
                self._cap.release()
            except Exception:
                pass
            self._cap = None
        with self.lock:
            self.camera_active = False
            self.camera_has_signal = False
            self.current_cam_info = None
            self.latest_hands = []
            self.latest_ar_rgb = None
            self.latest_pip_rgb = None
            self.vision_fps = 0.0

    def _open_cam(self, cam_info):
        self._close_cap()
        if cam_info is None:
            return False

        idx = cam_info["index"]
        backend = cam_info["backend"]
        cap = None

        try:
            if backend == "DirectShow" and HAS_PYGRABBER:
                c = DirectShowGrabberCapture(idx, max_w=640)
                if c.isOpened():
                    cap = c
            if cap is None:
                flag = cv2.CAP_DSHOW if backend == "OpenCV-DSHOW" else cv2.CAP_ANY
                c = cv2.VideoCapture(idx, flag)
                if c.isOpened():
                    ret, _ = c.read()
                    if ret:
                        cap = c
                    else:
                        c.release()
                if cap is None and HAS_PYGRABBER:
                    c = DirectShowGrabberCapture(idx, max_w=640)
                    if c.isOpened():
                        cap = c
                        cam_info["backend"] = "DirectShow"
        except Exception:
            cap = None

        if cap is not None:
            self._cap = cap
            is_droidcam = "droidcam" in cam_info.get("name", "").lower()
            with self.lock:
                self.current_cam_info = cam_info
                self.camera_active = True
                self.mirror_x = False if is_droidcam else True
            return True
        return False

    def _handle_command(self, cmd, arg):
        if cmd == "OFF":
            self._close_cap()
        elif cmd == "RESCAN":
            devs = self._scan_devices()
            if devs:
                self._open_cam(devs[0])
        elif cmd == "AUTO":
            devs = self.available_cameras if self.available_cameras else self._scan_devices()
            if not devs:
                self._close_cap()
                return
            for cam in devs:
                if self._open_cam(cam):
                    ret, fr = self._cap.read()
                    sig = bool(ret and fr is not None and fr.size > 0 and float(np.mean(fr[::16, ::16])) > 1.5)
                    cam["has_signal"] = sig
                    if sig or len(devs) == 1:
                        return
        elif cmd == "SELECT":
            devs = self.available_cameras
            if 0 <= arg < len(devs):
                self._open_cam(devs[arg])
        elif cmd == "NEXT":
            devs = self.available_cameras if self.available_cameras else self._scan_devices()
            if not devs:
                self._close_cap()
                return
            if not self.camera_active or self.current_cam_info is None:
                self._open_cam(devs[0])
                return
            curr_idx = self.current_cam_info["index"]
            pos = next((i for i, d in enumerate(devs) if d["index"] == curr_idx), -1)
            if pos + 1 < len(devs):
                self._open_cam(devs[pos + 1])
            else:
                self._close_cap()

    def _map_ar_direct(self, nx, ny):
        ux = max(0.0, min(1.0, float(nx)))
        uy = max(0.0, min(1.0, float(ny)))
        return ux * self.W, uy * self.H

    def _extract_hand_info(self, hand_lms, mp_label, score=1.0):
        lm = hand_lms.landmark
        lms_screen = [self._map_ar_direct(p.x, p.y) for p in lm]

        ix, iy = lms_screen[8]
        tx, ty = lms_screen[4]
        wx, wy = lms_screen[0]
        px, py = lms_screen[9]

        curl_flags, curled_count, is_firm_fist = classify_finger_curls_3d(lm)
        palm_len = max(0.035, math.hypot(lm[9].x - lm[0].x, lm[9].y - lm[0].y))
        open_ratio = math.hypot(lm[8].x - lm[4].x, lm[8].y - lm[4].y) / palm_len

        return {
            "mp_label": mp_label,
            "side": "RIGHT" if mp_label == "Right" else "LEFT",
            "index_pos": (ix, iy),
            "thumb_pos": (tx, ty),
            "palm_pos": (px, py),
            "center_pos": (px, py),
            "wrist_pos": (wx, wy),
            "landmarks_screen": lms_screen,
            "raw_x": float(lm[9].x),
            "open_ratio": float(open_ratio),
            "index_curled": bool(curl_flags["index"]),
            "is_fist": bool(is_firm_fist),
            "curled_count": int(curled_count),
            "confidence": float(score),
        }

    def _worker_loop(self):
        if HAS_PYGRABBER:
            try:
                comtypes.CoInitialize()
            except Exception:
                pass

        mp_hands = mp.solutions.hands
        mp_drawing = mp.solutions.drawing_utils

        detector = mp_hands.Hands(
            static_image_mode=False,
            max_num_hands=2,
            model_complexity=1,
            min_detection_confidence=0.65,
            min_tracking_confidence=0.60,
        )

        last_t = time.perf_counter()

        try:
            while self.running:
                cmd_item = None
                with self._cmd_lock:
                    if self._pending_cmd is not None:
                        cmd_item = self._pending_cmd
                        self._pending_cmd = None

                if cmd_item is not None:
                    try:
                        self._handle_command(cmd_item[0], cmd_item[1])
                    except Exception:
                        pass

                if self._cap is not None and self._cap.isOpened():
                    try:
                        ret, frame = self._cap.read()
                    except Exception:
                        ret, frame = False, None

                    if ret and frame is not None and frame.size > 0:
                        with self.lock:
                            mx = self.mirror_x
                            fy = self.flip_y
                        if mx:
                            frame = cv2.flip(frame, 1)
                        if fy:
                            frame = cv2.flip(frame, 0)

                        mean_br = float(np.mean(frame[::16, ::16]))
                        has_sig = mean_br > 1.5
                        hands_out = []

                        ar_bgr = cv2.resize(frame, self.ar_size, interpolation=cv2.INTER_AREA)
                        proc = cv2.resize(ar_bgr, (480, 270), interpolation=cv2.INTER_AREA)

                        if has_sig:
                            proc_mp = cv2.convertScaleAbs(proc, alpha=1.26, beta=16) if mean_br < 68.0 else proc
                            rgb_proc = cv2.cvtColor(proc_mp, cv2.COLOR_BGR2RGB)
                            results = detector.process(rgb_proc)

                            if results.multi_hand_landmarks:
                                raw_list = []
                                for idx, hand_lms in enumerate(results.multi_hand_landmarks):
                                    mp_label = "Right"
                                    score = 1.0
                                    if results.multi_handedness and idx < len(results.multi_handedness):
                                        cls = results.multi_handedness[idx].classification[0]
                                        mp_label = cls.label
                                        score = cls.score
                                    info = self._extract_hand_info(hand_lms, mp_label, score)
                                    raw_list.append((hand_lms, info))

                                if len(raw_list) == 2:
                                    raw_list.sort(key=lambda item: item[1]["raw_x"])
                                    raw_list[0][1]["side"] = "LEFT"
                                    raw_list[1][1]["side"] = "RIGHT"

                                for hand_lms, info in raw_list:
                                    hands_out.append(info)
                                    is_right = (info["side"] == "RIGHT")
                                    col_bgr = (255, 225, 65) if is_right else (55, 190, 255)
                                    mp_drawing.draw_landmarks(
                                        proc, hand_lms, mp_hands.HAND_CONNECTIONS,
                                        mp_drawing.DrawingSpec(color=col_bgr, thickness=2, circle_radius=2),
                                        mp_drawing.DrawingSpec(color=(255, 255, 255), thickness=2, circle_radius=1),
                                    )

                        ar_rgb = cv2.cvtColor(ar_bgr, cv2.COLOR_BGR2RGB)
                        pip_bgr = cv2.resize(proc, self.pip_size, interpolation=cv2.INTER_AREA)
                        pip_rgb = cv2.cvtColor(pip_bgr, cv2.COLOR_BGR2RGB)

                        now = time.perf_counter()
                        dt_cv = max(0.001, now - last_t)
                        last_t = now

                        with self.lock:
                            self.camera_has_signal = has_sig
                            self.latest_hands = hands_out
                            self.latest_ar_rgb = ar_rgb.tobytes()
                            self.latest_pip_rgb = pip_rgb.tobytes()
                            self.frame_seq += 1
                            self.vision_fps = 0.85 * self.vision_fps + 0.15 * (1.0 / dt_cv)
                    else:
                        time.sleep(0.015)
                else:
                    time.sleep(0.04)
        finally:
            try:
                detector.close()
            except Exception:
                pass
            self._close_cap()
            if HAS_PYGRABBER:
                try:
                    comtypes.CoUninitialize()
                except Exception:
                    pass

    def stop(self):
        self.running = False
        if self._thread.is_alive():
            self._thread.join(timeout=1.5)


class HandBridgePlayer:
    def __init__(self, screen_w=1280, screen_h=720, auto_start_camera=True):
        self.W = screen_w
        self.H = screen_h
        self.ar_size = (640, 360)
        self.pip_size = (220, 140)

        self.vision = AsyncVisionWorker(
            self.W, self.H, ar_size=self.ar_size, pip_size=self.pip_size,
            auto_start_camera=auto_start_camera,
        )

        self.camera_active = False
        self.camera_has_signal = False
        self.ar_surface = None
        self.camera_surface = None
        self._last_frame_seq = -1
        self.ar_mode_idx = 0
        self.vision_fps = 0.0

        self.hands_data = []
        self.num_hands = 0
        self.right_hand_visible = False
        self.left_hand_visible = False

        self._cursor_filter = TwoDOneEuroFilter(min_cutoff=1.45, beta=0.025, dcutoff=1.0)
        self._left_cursor_filter = TwoDOneEuroFilter(min_cutoff=1.55, beta=0.030, dcutoff=1.0)

        self.primary_cursor = [float(self.W // 2), float(self.H // 2)]
        self.left_cursor = [float(self.W * 0.30), float(self.H * 0.55)]
        self._last_mouse_pos = None

        self.draw_mode = "DRAW_1H"

        self.placed_trampolines = []
        self.max_trampolines = 3
        self._next_tramp_id = 1
        self.trampolines_version = 0

        self.draft_active = False
        self.draft_source = None
        self.draft_start = [0.0, 0.0]
        self.draft_end = [0.0, 0.0]
        self.draft_valid = True
        self.draft_reason = ""
        self._hand_draw_hold = 0.0
        self._hand_release_grace = 0.0
        self._mouse_dragging = False
        self._mouse_down_pos = None

        self.just_pinched = False
        self.is_pinching = False
        self.just_stamped_trampoline = None
        self.just_erased_trampoline = None
        self.just_denied_reason = ""
        self.click_pulse = 0.0

        self._right_click_hyst = _FistHysteresis(hold_sec=0.14, open_rearm_sec=0.14, cooldown_sec=0.42)
        self._left_action_hyst = _FistHysteresis(hold_sec=0.18, open_rearm_sec=0.15, cooldown_sec=0.50)
        self.right_fist_progress = 0.0
        self.left_fist_progress = 0.0

        self.hover_button_id = None
        self.hover_timer = 0.0
        self.hover_duration = 0.75
        self.hover_progress = 0.0

        self.control_mode = "ARQUITECTO"
        self.is_fist = False


    @property
    def ar_alpha(self):
        return AR_OPACITY_MODES[self.ar_mode_idx][0]

    @property
    def ar_mode_label(self):
        return AR_OPACITY_MODES[self.ar_mode_idx][1]

    def cycle_ar_opacity(self):
        self.ar_mode_idx = (self.ar_mode_idx + 1) % len(AR_OPACITY_MODES)
        if self.ar_surface is not None:
            self.ar_surface.set_alpha(self.ar_alpha)
        return self.ar_mode_label

    def toggle_draw_mode(self):
        self.draw_mode = "RULER_2H" if self.draw_mode == "DRAW_1H" else "DRAW_1H"
        self.cancel_draft()
        return self.draw_mode

    @property
    def mirror_x(self):
        with self.vision.lock:
            return self.vision.mirror_x

    def toggle_mirror_x(self):
        with self.vision.lock:
            self.vision.mirror_x = not self.vision.mirror_x

    def toggle_flip_y(self):
        with self.vision.lock:
            self.vision.flip_y = not self.vision.flip_y

    def get_available_cameras(self):
        with self.vision.lock:
            return list(self.vision.available_cameras)

    def get_camera_display_name(self):
        with self.vision.lock:
            if not self.vision.camera_active or self.vision.current_cam_info is None:
                return "Desactivada"
            info = self.vision.current_cam_info
            return str(info["name"])

    def select_camera_by_index(self, list_idx):
        self.vision.request_select_index(list_idx)

    def auto_detect_camera(self):
        self.vision.request_auto_camera()

    def rescan_cameras(self):
        self.vision.request_rescan()

    def disable_camera(self):
        self.vision.request_off()

    def toggle_camera(self):
        self.vision.request_toggle_next()


    def set_level_budget(self, budget, clear_existing=True):
        self.max_trampolines = max(1, int(budget))
        self.cancel_draft()
        if clear_existing:
            self.placed_trampolines.clear()
        else:
            self.placed_trampolines = self.placed_trampolines[:self.max_trampolines]
            for tr in self.placed_trampolines:
                tr["bounce_flex"] = 0.0
        self.trampolines_version += 1

    def remaining_trampolines(self):
        return max(0, self.max_trampolines - len(self.placed_trampolines))

    def clear_trampolines(self):
        if self.placed_trampolines:
            self.placed_trampolines.clear()
            self.trampolines_version += 1
        self.cancel_draft()

    def cancel_draft(self):
        self.draft_active = False
        self.draft_source = None
        self._hand_draw_hold = 0.0
        self._hand_release_grace = 0.0
        self._mouse_dragging = False
        self._mouse_down_pos = None

    def reset_input_state(self):
        self.just_pinched = False
        self.just_stamped_trampoline = None
        self.just_erased_trampoline = None
        self.just_denied_reason = ""
        self.hover_button_id = None
        self.hover_timer = 0.0
        self.hover_progress = 0.0
        self.cancel_draft()
        self._right_click_hyst.reset(require_reopen=True)
        self._left_action_hyst.reset(require_reopen=False)

    def _clamp_arena(self, pt):
        x = max(22.0, min(self.W - 22.0, float(pt[0])))
        y = max(76.0, min(self.H - 44.0, float(pt[1])))
        return [x, y]

    def _validate_segment(self, p1, p2, level):
        if len(self.placed_trampolines) >= self.max_trampolines:
            return False, "Sin puentes"
        length = math.hypot(p2[0] - p1[0], p2[1] - p1[1])
        if length < 62.0:
            return False, "Muy corto"
        if level is not None:
            mx = (p1[0] + p2[0]) * 0.5
            my = (p1[1] + p2[1]) * 0.5
            for sp in level.spawners:
                if _point_to_segment_dist(sp["x"], sp["y"], p1, p2) < 42.0:
                    return False, "Muy cerca del inicio"
            gx, gy = level.goal_pos
            if _point_to_segment_dist(gx, gy, p1, p2) < 38.0:
                return False, "Tapa la salida"
            for plat in level.platforms:
                if plat["rect"].collidepoint(mx, my):
                    return False, "Zona bloqueada"
        return True, ""

    def stamp_trampoline(self, p1, p2, level=None):
        a = self._clamp_arena(p1)
        b = self._clamp_arena(p2)
        dx, dy = b[0] - a[0], b[1] - a[1]
        length = math.hypot(dx, dy)
        if length > 410.0:
            scale = 410.0 / length
            b = [a[0] + dx * scale, a[1] + dy * scale]
            length = 410.0
        if a[0] > b[0]:
            a, b = b, a

        ok, reason = self._validate_segment(a, b, level)
        if not ok:
            self.just_denied_reason = reason
            return None

        tier, rest, _, _ = trampoline_properties_from_length(length)
        tr = {
            "id": self._next_tramp_id,
            "p1": (float(a[0]), float(a[1])),
            "p2": (float(b[0]), float(b[1])),
            "length": float(length),
            "tier": tier,
            "restitution": float(rest),
            "bounce_flex": 0.0,
            "stamp_anim": 1.0,
        }
        self._next_tramp_id += 1
        self.placed_trampolines.append(tr)
        self.trampolines_version += 1
        self.just_stamped_trampoline = tr
        return tr

    def erase_trampoline_near(self, pos=None):
        if not self.placed_trampolines:
            return None
        target_idx = len(self.placed_trampolines) - 1
        if pos is not None:
            best_d = 56.0
            for idx, tr in enumerate(self.placed_trampolines):
                d = _point_to_segment_dist(pos[0], pos[1], tr["p1"], tr["p2"])
                if d < best_d:
                    best_d = d
                    target_idx = idx
        removed = self.placed_trampolines.pop(target_idx)
        self.trampolines_version += 1
        self.just_erased_trampoline = removed
        return removed

    def trigger_bounce_flex(self, bridge_id=None, strength=28.0):
        for tr in self.placed_trampolines:
            if bridge_id is None or tr["id"] == bridge_id:
                tr["bounce_flex"] = min(40.0, max(tr["bounce_flex"], strength))
                if bridge_id is not None:
                    break

    def get_active_bridges(self, include_draft=False):
        out = []
        for tr in self.placed_trampolines:
            out.append({
                "id": tr["id"],
                "p1": tr["p1"],
                "p2": tr["p2"],
                "restitution": tr["restitution"],
                "tier": tr["tier"],
                "vel_y": 0.0,
                "is_draft": False,
            })
        if include_draft and self.draft_active and self.draft_valid:
            a, b = self.draft_start, self.draft_end
            length = math.hypot(b[0] - a[0], b[1] - a[1])
            if length >= 62.0:
                p1, p2 = (tuple(a), tuple(b)) if a[0] <= b[0] else (tuple(b), tuple(a))
                tier, rest, _, _ = trampoline_properties_from_length(min(410.0, length))
                out.append({
                    "id": -1,
                    "p1": p1,
                    "p2": p2,
                    "restitution": rest,
                    "tier": tier,
                    "vel_y": 0.0,
                    "is_draft": True,
                })
        return out


    def _smooth_cursor(self, target_x, target_y, dt):
        fx, fy = self._cursor_filter(target_x, target_y, dt)
        if math.hypot(fx - self.primary_cursor[0], fy - self.primary_cursor[1]) < 2.6:
            return
        self.primary_cursor[0] = max(0.0, min(float(self.W), fx))
        self.primary_cursor[1] = max(0.0, min(float(self.H), fy))

    def update_dwell_click(self, dt, hovered_id):
        if hovered_id is None or not self.right_hand_visible or self.draft_active:
            self.hover_button_id = None
            self.hover_timer = 0.0
            self.hover_progress = 0.0
            return False

        if hovered_id == self.hover_button_id:
            self.hover_timer += dt
            self.hover_progress = min(1.0, self.hover_timer / self.hover_duration)
            if self.hover_timer >= self.hover_duration:
                self.hover_timer = 0.0
                self.hover_progress = 0.0
                self.hover_button_id = None
                self.click_pulse = 1.0
                return True
        else:
            self.hover_button_id = hovered_id
            self.hover_timer = 0.0
            self.hover_progress = 0.0
        return False

    def update(self, dt, events, can_draw=False, ui_hover_block=False, level=None, synthetic_hands=None):
        dt = max(1e-4, min(0.05, float(dt)))
        self.just_pinched = False
        self.just_stamped_trampoline = None
        self.just_erased_trampoline = None
        self.just_denied_reason = ""

        if self.click_pulse > 0:
            self.click_pulse = max(0.0, self.click_pulse - 3.8 * dt)
        for tr in self.placed_trampolines:
            if tr["bounce_flex"] > 0:
                tr["bounce_flex"] = max(0.0, tr["bounce_flex"] - 110.0 * dt)
            if tr["stamp_anim"] > 0:
                tr["stamp_anim"] = max(0.0, tr["stamp_anim"] - 3.2 * dt)

        if synthetic_hands is not None:
            self.hands_data = list(synthetic_hands)
        else:
            with self.vision.lock:
                self.camera_active = self.vision.camera_active
                self.camera_has_signal = self.vision.camera_has_signal
                self.vision_fps = self.vision.vision_fps
                self.hands_data = list(self.vision.latest_hands)
                seq = self.vision.frame_seq
                ar_bytes = self.vision.latest_ar_rgb if seq != self._last_frame_seq else None
                pip_bytes = self.vision.latest_pip_rgb if seq != self._last_frame_seq else None

            if seq != self._last_frame_seq and ar_bytes is not None:
                self._last_frame_seq = seq
                try:
                    raw_ar = pygame.image.frombuffer(ar_bytes, self.ar_size, "RGB").convert()
                    scaled_ar = pygame.transform.scale(raw_ar, (self.W, self.H))
                    scaled_ar.set_alpha(self.ar_alpha)
                    self.ar_surface = scaled_ar
                except Exception:
                    self.ar_surface = None
                try:
                    if pip_bytes is not None:
                        self.camera_surface = pygame.image.frombuffer(pip_bytes, self.pip_size, "RGB").convert()
                except Exception:
                    self.camera_surface = None
            elif not self.camera_active:
                self.ar_surface = None
                self.camera_surface = None

        self.num_hands = len(self.hands_data)
        right_hand = next((h for h in self.hands_data if h.get("side") == "RIGHT"), None)
        left_hand = next((h for h in self.hands_data if h.get("side") == "LEFT"), None)
        self.right_hand_visible = right_hand is not None
        self.left_hand_visible = left_hand is not None

        mouse_click_ui = False
        for e in events:
            if e.type == pygame.KEYDOWN:
                if e.key in (pygame.K_z, pygame.K_BACKSPACE) and can_draw:
                    self.erase_trampoline_near(None)
                elif e.key == pygame.K_x and can_draw:
                    self.clear_trampolines()
                elif e.key == pygame.K_g:
                    self.toggle_draw_mode()
                elif e.key == pygame.K_o:
                    self.cycle_ar_opacity()
            elif e.type == pygame.MOUSEBUTTONDOWN:
                self.primary_cursor = [float(e.pos[0]), float(e.pos[1])]
                if e.button == 3 and can_draw:
                    self.erase_trampoline_near(e.pos)
                elif e.button == 1:
                    if ui_hover_block or not can_draw:
                        mouse_click_ui = True
                    else:
                        self._mouse_dragging = True
                        self._mouse_down_pos = list(e.pos)
                        self.draft_active = True
                        self.draft_source = "MOUSE"
                        self.draft_start = self._clamp_arena(e.pos)
                        self.draft_end = list(self.draft_start)
            elif e.type == pygame.MOUSEMOTION:
                if self._mouse_dragging and self.draft_source == "MOUSE":
                    self.primary_cursor = [float(e.pos[0]), float(e.pos[1])]
                    self.draft_end = self._clamp_arena(e.pos)
            elif e.type == pygame.MOUSEBUTTONUP and e.button == 1:
                if self._mouse_dragging and self.draft_source == "MOUSE":
                    self._mouse_dragging = False
                    end_pt = self._clamp_arena(e.pos)
                    self.draft_end = end_pt
                    dist = math.hypot(end_pt[0] - self.draft_start[0], end_pt[1] - self.draft_start[1])
                    self.draft_active = False
                    self.draft_source = None
                    if dist >= 62.0 and can_draw:
                        self.stamp_trampoline(self.draft_start, end_pt, level=level)
                    elif dist < 35.0:
                        mouse_click_ui = True

        if self.num_hands > 0:
            if right_hand is not None:
                r_fist = bool(right_hand.get("is_fist", False))
                r_curled = int(right_hand.get("curled_count", 4 if r_fist else 0))
                r_index_curled = bool(right_hand.get("index_curled", r_fist))
                idx_pos = right_hand.get("index_pos", self.primary_cursor)
                palm_pos = right_hand.get("palm_pos") or right_hand.get("center_pos") or idx_pos

                if self.draft_active and self.draft_source == "HAND":
                    self._smooth_cursor(palm_pos[0], palm_pos[1], dt)
                elif not r_fist and not r_index_curled:
                    self._smooth_cursor(idx_pos[0], idx_pos[1], dt)

                self.is_fist = r_fist

                if can_draw and self.draw_mode == "DRAW_1H" and self.draft_source != "MOUSE":
                    if not self.draft_active:
                        if r_fist and not ui_hover_block:
                            self._hand_draw_hold += dt
                            if self._hand_draw_hold >= 0.12:
                                self.draft_active = True
                                self.draft_source = "HAND"
                                self.draft_start = self._clamp_arena(self.primary_cursor)
                                self.draft_end = list(self.draft_start)
                                self._hand_release_grace = 0.0
                        else:
                            self._hand_draw_hold = 0.0
                            r_trig, self.right_fist_progress = self._right_click_hyst.update(dt, r_fist and ui_hover_block, r_curled)
                            self.just_pinched = r_trig or mouse_click_ui
                    else:
                        self.draft_end = self._clamp_arena(self.primary_cursor)
                        self.right_fist_progress = 0.0
                        if not r_fist and r_curled <= 1:
                            self._hand_release_grace += dt
                            if self._hand_release_grace >= 0.16:
                                dist = math.hypot(self.draft_end[0] - self.draft_start[0], self.draft_end[1] - self.draft_start[1])
                                self.draft_active = False
                                self.draft_source = None
                                self._hand_draw_hold = 0.0
                                self._hand_release_grace = 0.0
                                if dist >= 62.0:
                                    self.stamp_trampoline(self.draft_start, self.draft_end, level=level)
                        else:
                            self._hand_release_grace = 0.0
                        self.just_pinched = mouse_click_ui
                else:
                    r_trig, self.right_fist_progress = self._right_click_hyst.update(dt, r_fist, r_curled)
                    self.just_pinched = r_trig or mouse_click_ui

                self.is_pinching = r_fist or self.draft_active or mouse_click_ui
            else:
                self._right_click_hyst.reset(require_reopen=False)
                self.right_fist_progress = 0.0
                self.just_pinched = mouse_click_ui
                self.is_pinching = mouse_click_ui
                self.is_fist = False
                if self.draft_source == "HAND":
                    self.cancel_draft()

            if left_hand is not None:
                l_fist = bool(left_hand.get("is_fist", False))
                l_curled = int(left_hand.get("curled_count", 4 if l_fist else 0))
                l_idx = left_hand.get("index_pos", self.left_cursor)
                lx, ly = self._left_cursor_filter(l_idx[0], l_idx[1], dt)
                self.left_cursor = [max(0.0, min(float(self.W), lx)), max(0.0, min(float(self.H), ly))]

                if can_draw and self.draw_mode == "RULER_2H" and right_hand is not None and self.draft_source != "MOUSE":
                    if not l_fist:
                        self.draft_active = True
                        self.draft_source = "RULER"
                        self.draft_start = self._clamp_arena(self.left_cursor)
                        self.draft_end = self._clamp_arena(self.primary_cursor)
                    l_trig, self.left_fist_progress = self._left_action_hyst.update(dt, l_fist, l_curled)
                    if l_trig and self.draft_active:
                        self.stamp_trampoline(self.draft_start, self.draft_end, level=level)
                        self.draft_active = False
                        self.draft_source = None
                else:
                    if self.draft_source == "RULER":
                        self.cancel_draft()
                    l_trig, self.left_fist_progress = self._left_action_hyst.update(dt, l_fist and can_draw, l_curled)
                    if l_trig and can_draw:
                        self.erase_trampoline_near(self.left_cursor)
            else:
                self._left_action_hyst.reset(require_reopen=False)
                self.left_fist_progress = 0.0
                if self.draft_source == "RULER":
                    self.cancel_draft()

            self.control_mode = (
                "DIBUJAR: PUÑO DER + ARRASTRA | PUÑO IZQ: BORRAR"
                if self.draw_mode == "DRAW_1H"
                else "REGLA 2 MANOS: 2 ÍNDICES | PUÑO IZQ: FIJAR"
            )
        else:
            self._right_click_hyst.reset(require_reopen=False)
            self._left_action_hyst.reset(require_reopen=False)
            self.right_fist_progress = 0.0
            self.left_fist_progress = 0.0
            if self.draft_source in ("HAND", "RULER"):
                self.cancel_draft()
            mx, my = pygame.mouse.get_pos()
            self.primary_cursor = [float(mx), float(my)]
            self.just_pinched = mouse_click_ui
            self.is_pinching = self._mouse_dragging or mouse_click_ui
            self.is_fist = False
            self.control_mode = "MOUSE: ARRASTRA PARA DIBUJAR | CLIC DER: BORRAR"

        if self.just_pinched:
            self.click_pulse = 1.0

        if self.draft_active:
            dx = self.draft_end[0] - self.draft_start[0]
            dy = self.draft_end[1] - self.draft_start[1]
            ln = math.hypot(dx, dy)
            if ln > 410.0:
                sc = 410.0 / ln
                self.draft_end = [self.draft_start[0] + dx * sc, self.draft_start[1] + dy * sc]
            self.draft_valid, self.draft_reason = self._validate_segment(self.draft_start, self.draft_end, level)
        else:
            self.draft_valid = False
            self.draft_reason = ""


    def draw_ar_backdrop(self, screen, biome_key="bg_meadow"):
        if self.ar_alpha <= 0 or not self.camera_active or not self.camera_has_signal or self.ar_surface is None:
            return
        screen.blit(self.ar_surface, (0, 0))
        tints = {
            "bg_meadow": (180, 232, 255, 28),
            "bg_desert": (255, 212, 165, 30),
            "bg_snow": (200, 238, 255, 34),
            "bg_twilight": (48, 42, 105, 48),
        }
        glaze = pygame.Surface((self.W, self.H), pygame.SRCALPHA)
        glaze.fill(tints.get(biome_key, (180, 225, 255, 24)))
        screen.blit(glaze, (0, 0))

    def draw_ar_hands_overlay(self, screen):
        if not self.hands_data:
            return
        layer = pygame.Surface((self.W, self.H), pygame.SRCALPHA)
        for h in self.hands_data:
            lms = h.get("landmarks_screen")
            if not lms or len(lms) < 21:
                continue
            is_right = (h.get("side") == "RIGHT")
            is_f = h.get("is_fist", False)
            bone_col = (80, 255, 190, 145) if is_right else (255, 200, 75, 145)
            if is_f:
                bone_col = (255, 225, 65, 200) if is_right else (255, 115, 95, 200)
            for a, b in HAND_BONES:
                p1 = (int(lms[a][0]), int(lms[a][1]))
                p2 = (int(lms[b][0]), int(lms[b][1]))
                pygame.draw.line(layer, bone_col, p1, p2, 3)
            for idx_pt in (0, 4, 8, 9, 12, 16, 20):
                px, py = int(lms[idx_pt][0]), int(lms[idx_pt][1])
                r = 6 if idx_pt in (8, 9) else 4
                pygame.draw.circle(layer, (255, 255, 255, 210), (px, py), r)
        screen.blit(layer, (0, 0))

    def _draw_single_trampoline(self, screen, p1, p2, sprites, tier="NORMAL", bounce_flex=0.0,
                                stamp_anim=0.0, is_draft=False, valid=True, idx_num=None, font_small=None):
        t = time.time()
        dx, dy = p2[0] - p1[0], p2[1] - p1[1]
        length = max(1.0, math.hypot(dx, dy))
        angle_deg = -math.degrees(math.atan2(dy, dx))
        nx, ny = -dy / length, dx / length
        if ny < 0:
            nx, ny = -nx, -ny

        _, _, beam_col, core_col = trampoline_properties_from_length(length)
        if is_draft and not valid:
            beam_col = (242, 72, 88)
            core_col = (255, 215, 220)

        steps = max(3, min(14, int(length // 28)))
        curve_pts = []
        flex = 0.0 if is_draft else bounce_flex * math.cos(t * 28.0)

        for i in range(steps + 1):
            u = i / steps
            bx = p1[0] + dx * u
            by = p1[1] + dy * u
            sag = math.sin(u * math.pi) * (flex + (0.0 if is_draft else 1.5 * math.sin(t * 7.0 + u * 5.0)))
            curve_pts.append((int(bx + nx * sag), int(by + ny * sag)))

        if is_draft:
            if len(curve_pts) > 1:
                pygame.draw.lines(screen, (36, 46, 66), False, curve_pts, 12)
                pygame.draw.lines(screen, beam_col, False, curve_pts, 6)
                pygame.draw.aalines(screen, core_col, False, curve_pts)
            for pt in (p1, p2):
                pygame.gfxdraw.filled_circle(screen, int(pt[0]), int(pt[1]), 12, (36, 46, 66))
                pygame.gfxdraw.filled_circle(screen, int(pt[0]), int(pt[1]), 8, beam_col)
                pygame.gfxdraw.filled_circle(screen, int(pt[0]), int(pt[1]), 4, (255, 255, 255))
            if font_small:
                mx, my = int((p1[0] + p2[0]) * 0.5), int((p1[1] + p2[1]) * 0.5)
                if not valid and self.draft_reason:
                    lbl_txt = self.draft_reason
                    col = (255, 110, 120)
                else:
                    tier_names = {"TURBO": "Fuerte", "NORMAL": "Normal", "SUAVE": "Suave"}
                    lbl_txt = tier_names.get(tier, "Normal")
                    col = beam_col
                s_out = font_small.render(lbl_txt, True, (36, 46, 66))
                s_fg = font_small.render(lbl_txt, True, col)
                for ox, oy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                    screen.blit(s_out, (mx - s_fg.get_width() // 2 + ox, my - 34 + oy))
                screen.blit(s_fg, (mx - s_fg.get_width() // 2, my - 34))
            return

        if len(curve_pts) > 1:
            pygame.draw.lines(screen, (36, 46, 66), False, curve_pts, 13)
            pygame.draw.lines(screen, beam_col, False, curve_pts, 8)
            pygame.draw.aalines(screen, core_col, False, curve_pts)

        plank_spr = sprites.get("bridge_plank")
        spring_spr = sprites.get("spring_pad")
        if plank_spr and len(curve_pts) > 1:
            scale = 1.0 + 0.18 * stamp_anim
            rot_plank = pygame.transform.rotozoom(plank_spr, angle_deg, scale)
            pw2, ph2 = rot_plank.get_width() // 2, rot_plank.get_height() // 2
            for i in range(len(curve_pts) - 1):
                mx = (curve_pts[i][0] + curve_pts[i + 1][0]) // 2
                my = (curve_pts[i][1] + curve_pts[i + 1][1]) // 2
                screen.blit(rot_plank, (mx - pw2, my - ph2))

        if spring_spr and len(curve_pts) >= 2:
            mid_pt = curve_pts[len(curve_pts) // 2]
            if tier == "TURBO" and sprites.get("glow_gold"):
                g = sprites["glow_gold"]
                screen.blit(g, (mid_pt[0] - g.get_width() // 2, mid_pt[1] - g.get_height() // 2), special_flags=pygame.BLEND_ADD)
            rot_spring = pygame.transform.rotozoom(spring_spr, angle_deg, 1.0)
            screen.blit(rot_spring, (mid_pt[0] - rot_spring.get_width() // 2, mid_pt[1] - rot_spring.get_height() // 2 - 4))

        for pt in (p1, p2):
            ix, iy = int(pt[0]), int(pt[1])
            pygame.gfxdraw.filled_circle(screen, ix, iy, 12, (36, 46, 66))
            pygame.gfxdraw.aacircle(screen, ix, iy, 12, (36, 46, 66))
            pygame.gfxdraw.filled_circle(screen, ix, iy, 8, beam_col)
            pygame.gfxdraw.filled_circle(screen, ix, iy, 3, (255, 255, 255))

        if idx_num is not None and font_small:
            mx, my = int((p1[0] + p2[0]) * 0.5), int((p1[1] + p2[1]) * 0.5) + 22
            pygame.gfxdraw.filled_circle(screen, mx, my, 11, (36, 46, 66))
            pygame.gfxdraw.filled_circle(screen, mx, my, 9, beam_col)
            ns = font_small.render(str(idx_num), True, (255, 255, 255))
            screen.blit(ns, (mx - ns.get_width() // 2, my - ns.get_height() // 2))

    def draw(self, screen, sprites, font_small=None):
        for idx, tr in enumerate(self.placed_trampolines, start=1):
            self._draw_single_trampoline(
                screen, tr["p1"], tr["p2"], sprites,
                tier=tr["tier"], bounce_flex=tr["bounce_flex"], stamp_anim=tr["stamp_anim"],
                is_draft=False, valid=True, idx_num=idx, font_small=font_small,
            )

        if self.draft_active:
            length = math.hypot(self.draft_end[0] - self.draft_start[0], self.draft_end[1] - self.draft_start[1])
            tier, _, _, _ = trampoline_properties_from_length(length)
            self._draw_single_trampoline(
                screen, self.draft_start, self.draft_end, sprites,
                tier=tier, is_draft=True, valid=self.draft_valid, font_small=font_small,
            )

        if self.left_hand_visible:
            lx, ly = int(self.left_cursor[0]), int(self.left_cursor[1])
            er_spr = sprites.get("cursor_eraser") if self.draw_mode == "DRAW_1H" else sprites.get("cursor_hand_open")
            if er_spr:
                screen.blit(er_spr, (lx - er_spr.get_width() // 2, ly - er_spr.get_height() // 2))
            if self.left_fist_progress > 0.05:
                rect = pygame.Rect(lx - 26, ly - 26, 52, 52)
                start_ang = math.pi / 2
                end_ang = start_ang + (2 * math.pi * self.left_fist_progress)
                ring_col = (255, 110, 95) if self.draw_mode == "DRAW_1H" else (255, 215, 55)
                pygame.draw.arc(screen, (36, 46, 66), rect.inflate(4, 4), start_ang, end_ang, 7)
                pygame.draw.arc(screen, ring_col, rect, start_ang, end_ang, 4)

        self.draw_cursor_only(screen, sprites, in_playfield=True)

    def draw_cursor_only(self, screen, sprites=None, in_playfield=False):
        cx, cy = int(self.primary_cursor[0]), int(self.primary_cursor[1])

        if self.click_pulse > 0.05:
            rad = int(15 + (1.0 - self.click_pulse) * 26)
            pygame.gfxdraw.aacircle(screen, cx, cy, rad, (255, 225, 70))
            pygame.gfxdraw.aacircle(screen, cx, cy, max(1, rad - 1), (255, 225, 70))

        cur_spr = None
        if sprites:
            if self.draft_active or self.is_pinching:
                cur_spr = sprites.get("cursor_hand_closed") or sprites.get("crosshair_pinch")
            elif in_playfield:
                cur_spr = sprites.get("cursor_pencil") or sprites.get("crosshair_normal")
            else:
                cur_spr = sprites.get("cursor_hand_point") or sprites.get("crosshair_normal")

        if cur_spr:
            screen.blit(cur_spr, (cx - cur_spr.get_width() // 2, cy - cur_spr.get_height() // 2))
        else:
            pygame.gfxdraw.filled_circle(screen, cx, cy, 8, (60, 210, 255))

        prog = max(self.hover_progress, self.right_fist_progress)
        if prog > 0.04:
            ring_col = (255, 215, 55) if self.right_fist_progress > self.hover_progress else (75, 245, 145)
            rect = pygame.Rect(cx - 27, cy - 27, 54, 54)
            start_ang = math.pi / 2
            end_ang = start_ang + (2 * math.pi * prog)
            pygame.draw.arc(screen, (36, 46, 66), rect.inflate(4, 4), start_ang, end_ang, 7)
            pygame.draw.arc(screen, ring_col, rect, start_ang, end_ang, 4)

    def release(self):
        self.vision.stop()
