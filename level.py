import math
import time
import pygame
from ball import crear_orbe, spawn_particles, FloatingText, Shockwave
from ui import draw_aa_circle

LEVEL_METADATA = [
    {"num": 1, "short": "El Salto de la Torre", "biome": "Pradera Solar", "budget": 2, "style": "green"},
    {"num": 2, "short": "Circuito del Láser", "biome": "Pradera Solar", "budget": 3, "style": "green"},
    {"num": 3, "short": "Cajas TNT y Viento", "biome": "Cañón Dorado", "budget": 3, "style": "blue"},
    {"num": 4, "short": "Parkour de Resortes", "biome": "Cañón Dorado", "budget": 3, "style": "blue"},
    {"num": 5, "short": "El Puente Doble", "biome": "Glaciar Cristalino", "budget": 3, "style": "blue"},
    {"num": 6, "short": "Portales y Llave Dorada", "biome": "Glaciar Cristalino", "budget": 3, "style": "blue"},
    {"num": 7, "short": "Barrera Explosiva Móvil", "biome": "Fortaleza Crepuscular", "budget": 3, "style": "blue"},
    {"num": 8, "short": "La Fortaleza Final", "biome": "Fortaleza Crepuscular", "budget": 4, "style": "red"},
]


class Level:
    def __init__(self, level_num, W=1280, H=720):
        self.level_num = max(1, min(8, int(level_num)))
        self.W = W
        self.H = H
        self._init_fields()
        self._build_level(self.level_num)

    def _init_fields(self):
        self.title = ""
        self.objective = ""
        self.bg_key = "bg_meadow"
        self.hazard_floor = "water"
        self.trampoline_budget = 2
        self.plan_time = 35.0
        self.target_saved = 4
        self.max_lives = 5
        self.spawn_interval = 3.2
        self.spawn_timer = 0.45
        self.max_active_bots = 3
        self.gravity_scale = 1.0

        self.spawners = []
        self.goal_pos = (1120, 412)
        self.platforms = []
        self.moving_platforms = []
        self.spike_rects = []
        self.flipped_spike_indices = set()
        self.saws = []
        self.enemies = []
        self.switches = []
        self.keys = []
        self.laser_gates = []
        self.circuit_wires = []
        self.crates = []
        self.world_springs = []
        self.teleporters = []
        self.wind_zones = []
        self.gems = []
        self.collected_gems = 0

        self._spawner_index = 0
        self._elapsed = 0.0

    def reset_for_planning(self):
        self._init_fields()
        self._build_level(self.level_num)

    def _build_level(self, num):
        if num == 1:
            self.title = "1 · El Salto de la Torre"
            self.objective = "Cruza la torre hasta la salida"
            self.bg_key = "bg_meadow"
            self.hazard_floor = "water"
            self.trampoline_budget = 2
            self.plan_time = 35.0
            self.target_saved = 4
            self.max_lives = 5
            self.spawn_interval = 3.0
            self.max_active_bots = 3
            self.spawners = [
                {"x": 125, "y": 155, "vx": 145.0, "vy": 0.0, "types": ["energy", "plasma"]}
            ]
            self.goal_pos = (1135, 410)
            self.platforms = [
                {"rect": pygame.Rect(0, 240, 240, 96), "style": "grass", "kind": "block", "decors": [("decor_bush", 26), ("decor_grass", 165)]},
                {"rect": pygame.Rect(576, 384, 96, 336), "style": "stone", "kind": "block", "decors": []},
                {"rect": pygame.Rect(960, 456, 320, 264), "style": "grass", "kind": "block", "decors": [("decor_bush", 235)]},
            ]
            self.spike_rects = [
                pygame.Rect(576, 358, 96, 26)
            ]
            self.gems = [
                {"x": 455, "y": 295, "color": "blue", "collected": False},
                {"x": 624, "y": 195, "color": "yellow", "collected": False},
                {"x": 815, "y": 285, "color": "green", "collected": False},
            ]

        elif num == 2:
            self.title = "2 · Circuito del Láser"
            self.objective = "Activa el botón rojo para abrir el paso"
            self.bg_key = "bg_meadow"
            self.hazard_floor = "water"
            self.trampoline_budget = 3
            self.plan_time = 40.0
            self.target_saved = 5
            self.max_lives = 5
            self.spawn_interval = 3.0
            self.max_active_bots = 3
            self.spawners = [
                {"x": 125, "y": 155, "vx": 150.0, "vy": 0.0, "types": ["energy", "plasma"]}
            ]
            self.goal_pos = (1145, 506)
            self.platforms = [
                {"rect": pygame.Rect(0, 240, 240, 96), "style": "grass", "kind": "block", "decors": [("decor_bush", 24)]},
                {"rect": pygame.Rect(912, 276, 368, 48), "style": "stone", "kind": "block", "decors": []},
                {"rect": pygame.Rect(912, 552, 368, 168), "style": "grass", "kind": "block", "decors": [("decor_bush", 290)]},
            ]
            self.switches = [
                {"id": 0, "x": 585, "y": 290, "r": 28, "active": False, "color": "red", "pedestal": False}
            ]
            self.laser_gates = [
                {"rect": pygame.Rect(924, 324, 18, 228), "req_switches": [0], "req_keys": []}
            ]
            self.circuit_wires = [
                {"points": [(585, 290), (585, 250), (933, 250), (933, 324)], "switch_id": 0, "key_id": None}
            ]
            self.saws = [
                {"x": 585, "y": 575, "base_x": 585, "base_y": 575, "r": 25, "angle": 0.0, "patrol_dx": 0, "patrol_dy": 38, "speed": 1.6}
            ]
            self.gems = [
                {"x": 455, "y": 325, "color": "blue", "collected": False},
                {"x": 585, "y": 225, "color": "yellow", "collected": False},
                {"x": 795, "y": 420, "color": "green", "collected": False},
            ]

        elif num == 3:
            self.title = "3 · Cajas TNT y Viento"
            self.objective = "Rompe la TNT con un puente corto y sube por el viento"
            self.bg_key = "bg_desert"
            self.hazard_floor = "lava"
            self.trampoline_budget = 3
            self.plan_time = 42.0
            self.target_saved = 5
            self.max_lives = 5
            self.spawn_interval = 3.0
            self.max_active_bots = 3
            self.spawners = [
                {"x": 120, "y": 155, "vx": 140.0, "vy": 0.0, "types": ["heavy", "energy", "plasma"]}
            ]
            self.goal_pos = (1140, 240)
            self.platforms = [
                {"rect": pygame.Rect(0, 240, 240, 96), "style": "sand", "kind": "block", "decors": [("decor_cactus", 28)]},
                {"rect": pygame.Rect(432, 576, 144, 144), "style": "sand", "kind": "block", "decors": []},
                {"rect": pygame.Rect(768, 336, 96, 192), "style": "stone", "kind": "block", "decors": []},
                {"rect": pygame.Rect(960, 288, 320, 96), "style": "sand", "kind": "block", "decors": [("decor_cactus", 240)]},
            ]
            self.crates = [
                {"rect": pygame.Rect(480, 528, 48, 48), "broken": False, "kind": "wood"},
                {"rect": pygame.Rect(480, 480, 48, 48), "broken": False, "kind": "tnt"},
                {"rect": pygame.Rect(480, 432, 48, 48), "broken": False, "kind": "wood"},
            ]
            self.wind_zones = [
                {"rect": pygame.Rect(580, 130, 185, 535), "ax": 55.0, "ay": -480.0, "drag": 0.94}
            ]
            self.enemies = [
                {"type": "bee", "x": 910, "y": 465, "base_x": 910, "base_y": 465, "r": 24, "dx": 45, "dy": 0, "speed": 1.8},
            ]
            self.gems = [
                {"x": 420, "y": 465, "color": "blue", "collected": False},
                {"x": 670, "y": 295, "color": "yellow", "collected": False},
                {"x": 875, "y": 190, "color": "green", "collected": False},
            ]

        elif num == 4:
            self.title = "4 · Parkour de Resortes"
            self.objective = "Rebota en los resortes y esquiva las sierras"
            self.bg_key = "bg_desert"
            self.hazard_floor = "lava"
            self.trampoline_budget = 3
            self.plan_time = 42.0
            self.target_saved = 5
            self.max_lives = 5
            self.spawn_interval = 3.0
            self.max_active_bots = 3
            self.spawners = [
                {"x": 115, "y": 155, "vx": 150.0, "vy": 0.0, "types": ["energy", "plasma"]}
            ]
            self.goal_pos = (1155, 240)
            self.platforms = [
                {"rect": pygame.Rect(0, 240, 240, 96), "style": "sand", "kind": "block", "decors": [("decor_cactus", 24)]},
                {"rect": pygame.Rect(408, 528, 144, 42), "style": "stone", "kind": "cloud", "decors": []},
                {"rect": pygame.Rect(768, 432, 144, 42), "style": "stone", "kind": "cloud", "decors": []},
                {"rect": pygame.Rect(1040, 288, 240, 96), "style": "sand", "kind": "block", "decors": [("decor_rock", 172)]},
            ]
            self.world_springs = [
                {"rect": pygame.Rect(456, 492, 48, 36), "launch_vx": 240.0, "launch_vy": -760.0, "anim": 0.0},
                {"rect": pygame.Rect(816, 396, 48, 36), "launch_vx": 240.0, "launch_vy": -740.0, "anim": 0.0},
            ]
            self.saws = [
                {"x": 325, "y": 515, "base_x": 325, "base_y": 515, "r": 25, "angle": 0.0, "patrol_dx": 0, "patrol_dy": 42, "speed": 1.75},
                {"x": 660, "y": 465, "base_x": 660, "base_y": 465, "r": 25, "angle": 0.0, "patrol_dx": 0, "patrol_dy": -48, "speed": 1.85},
            ]
            self.gems = [
                {"x": 480, "y": 340, "color": "blue", "collected": False},
                {"x": 660, "y": 215, "color": "yellow", "collected": False},
                {"x": 935, "y": 205, "color": "green", "collected": False},
            ]

        elif num == 5:
            self.title = "5 · El Puente Doble"
            self.objective = "Pasa bajo las espinas y sube por el viento"
            self.bg_key = "bg_snow"
            self.hazard_floor = "water"
            self.trampoline_budget = 3
            self.plan_time = 45.0
            self.target_saved = 5
            self.max_lives = 5
            self.spawn_interval = 3.1
            self.max_active_bots = 3
            self.spawners = [
                {"x": 115, "y": 145, "vx": 155.0, "vy": 0.0, "types": ["energy", "plasma"]}
            ]
            self.goal_pos = (1145, 218)
            self.platforms = [
                {"rect": pygame.Rect(0, 230, 240, 96), "style": "snow", "kind": "block", "decors": [("decor_snow", 28)]},
                {"rect": pygame.Rect(528, 72, 144, 192), "style": "stone", "kind": "block", "decors": []},
                {"rect": pygame.Rect(984, 264, 296, 96), "style": "snow", "kind": "block", "decors": [("decor_snow", 215)]},
            ]
            self.spike_rects = [
                pygame.Rect(528, 264, 144, 24)
            ]
            self.flipped_spike_indices = {0}
            self.wind_zones = [
                {"rect": pygame.Rect(790, 220, 155, 420), "ax": 20.0, "ay": -345.0, "drag": 0.95}
            ]
            self.gems = [
                {"x": 455, "y": 465, "color": "blue", "collected": False},
                {"x": 695, "y": 455, "color": "yellow", "collected": False},
                {"x": 875, "y": 270, "color": "green", "collected": False},
            ]

        elif num == 6:
            self.title = "6 · Portales y Llave Dorada"
            self.objective = "Entra al portal azul y toma la llave"
            self.bg_key = "bg_snow"
            self.hazard_floor = "water"
            self.trampoline_budget = 3
            self.plan_time = 48.0
            self.target_saved = 5
            self.max_lives = 5
            self.spawn_interval = 3.2
            self.max_active_bots = 3
            self.spawners = [
                {"x": 120, "y": 145, "vx": 145.0, "vy": 0.0, "types": ["energy", "plasma", "heavy"]}
            ]
            self.goal_pos = (1155, 482)
            self.platforms = [
                {"rect": pygame.Rect(0, 230, 240, 96), "style": "snow", "kind": "block", "decors": [("decor_snow", 26)]},
                {"rect": pygame.Rect(576, 120, 96, 480), "style": "stone", "kind": "block", "decors": []},
                {"rect": pygame.Rect(944, 528, 336, 192), "style": "snow", "kind": "block", "decors": [("decor_snow", 240)]},
            ]
            self.teleporters = [
                {"in": (480, 540), "out": (765, 175), "out_vx": 215.0, "out_vy": -35.0}
            ]
            self.keys = [
                {"id": 0, "x": 885, "y": 225, "collected": False, "being_dragged": False, "lock_pos": (972, 410)}
            ]
            self.laser_gates = [
                {"rect": pygame.Rect(964, 312, 18, 216), "req_switches": [], "req_keys": [0]}
            ]
            self.circuit_wires = [
                {"points": [(885, 225), (973, 225), (973, 312)], "switch_id": None, "key_id": 0}
            ]
            self.enemies = [
                {"type": "bee", "x": 420, "y": 300, "base_x": 420, "base_y": 300, "r": 24, "dx": 55, "dy": 0, "speed": 1.8},
            ]
            self.gems = [
                {"x": 395, "y": 518, "color": "blue", "collected": False},
                {"x": 850, "y": 210, "color": "yellow", "collected": False},
                {"x": 875, "y": 425, "color": "green", "collected": False},
            ]

        elif num == 7:
            self.title = "7 · Barrera Explosiva"
            self.objective = "Detona la TNT para activar el botón azul"
            self.bg_key = "bg_twilight"
            self.hazard_floor = "lava"
            self.trampoline_budget = 3
            self.plan_time = 50.0
            self.target_saved = 6
            self.max_lives = 6
            self.spawn_interval = 3.1
            self.max_active_bots = 3
            self.spawners = [
                {"x": 120, "y": 150, "vx": 155.0, "vy": 0.0, "types": ["heavy", "energy", "plasma"]}
            ]
            self.goal_pos = (1145, 240)
            self.platforms = [
                {"rect": pygame.Rect(0, 240, 240, 96), "style": "purple", "kind": "block", "decors": [("decor_mushroom", 26)]},
                {"rect": pygame.Rect(432, 336, 192, 42), "style": "stone", "kind": "cloud", "decors": []},
                {"rect": pygame.Rect(944, 288, 336, 96), "style": "purple", "kind": "block", "decors": [("decor_mushroom", 250)]},
                {"rect": pygame.Rect(944, 96, 336, 48), "style": "stone", "kind": "block", "decors": []},
                {"rect": pygame.Rect(864, 468, 96, 42), "style": "stone", "kind": "cloud", "decors": []},
            ]
            self.moving_platforms = [
                {
                    "rect": pygame.Rect(610, 555, 144, 42),
                    "base_x": 610.0, "base_y": 555.0,
                    "dx": 82.0, "dy": 0.0, "speed": 1.35, "vx": 0.0, "style": "stone",
                }
            ]
            self.crates = [
                {"rect": pygame.Rect(452, 288, 48, 48), "broken": False, "kind": "tnt"},
                {"rect": pygame.Rect(500, 288, 48, 48), "broken": False, "kind": "wood"},
            ]
            self.switches = [
                {"id": 0, "x": 584, "y": 312, "r": 25, "active": False, "color": "blue", "pedestal": False}
            ]
            self.laser_gates = [
                {"rect": pygame.Rect(964, 144, 18, 144), "req_switches": [0], "req_keys": []}
            ]
            self.circuit_wires = [
                {"points": [(584, 312), (584, 118), (973, 118), (973, 144)], "switch_id": 0, "key_id": None}
            ]
            self.world_springs = [
                {"rect": pygame.Rect(888, 432, 48, 36), "launch_vx": 175.0, "launch_vy": -740.0, "anim": 0.0}
            ]
            self.saws = [
                {"x": 345, "y": 565, "base_x": 345, "base_y": 565, "r": 24, "angle": 0.0, "patrol_dx": 0, "patrol_dy": 38, "speed": 1.75}
            ]
            self.gems = [
                {"x": 455, "y": 250, "color": "blue", "collected": False},
                {"x": 755, "y": 370, "color": "yellow", "collected": False},
                {"x": 910, "y": 225, "color": "green", "collected": False},
            ]

        else:
            self.title = "8 · La Fortaleza Final"
            self.objective = "Activa ambos botones para llegar a la salida"
            self.bg_key = "bg_twilight"
            self.hazard_floor = "lava"
            self.trampoline_budget = 4
            self.plan_time = 55.0
            self.target_saved = 7
            self.max_lives = 6
            self.spawn_interval = 2.9
            self.max_active_bots = 4
            self.spawners = [
                {"x": 115, "y": 270, "vx": 155.0, "vy": -40.0, "types": ["energy", "heavy"]},
                {"x": 1165, "y": 270, "vx": -155.0, "vy": -40.0, "types": ["plasma", "energy"]},
            ]
            self.goal_pos = (640, 216)
            self.platforms = [
                {"rect": pygame.Rect(0, 360, 240, 360), "style": "purple", "kind": "block", "decors": [("decor_mushroom", 26)]},
                {"rect": pygame.Rect(1040, 360, 240, 360), "style": "purple", "kind": "block", "decors": [("decor_mushroom", 155)]},
                {"rect": pygame.Rect(520, 264, 240, 42), "style": "stone", "kind": "cloud", "decors": []},
                {"rect": pygame.Rect(568, 588, 144, 42), "style": "stone", "kind": "cloud", "decors": []},
            ]
            self.world_springs = [
                {"rect": pygame.Rect(616, 552, 48, 36), "launch_vx": 0.0, "launch_vy": -835.0, "anim": 0.0}
            ]
            self.switches = [
                {"id": 0, "x": 415, "y": 285, "r": 28, "active": False, "color": "red", "pedestal": False},
                {"id": 1, "x": 865, "y": 285, "r": 28, "active": False, "color": "blue", "pedestal": False},
            ]
            self.laser_gates = [
                {"rect": pygame.Rect(528, 120, 16, 144), "req_switches": [0], "req_keys": []},
                {"rect": pygame.Rect(736, 120, 16, 144), "req_switches": [1], "req_keys": []},
            ]
            self.circuit_wires = [
                {"points": [(415, 285), (415, 140), (528, 140)], "switch_id": 0, "key_id": None},
                {"points": [(865, 285), (865, 140), (752, 140)], "switch_id": 1, "key_id": None},
            ]
            self.crates = [
                {"rect": pygame.Rect(616, 480, 48, 48), "broken": False, "kind": "tnt"},
            ]
            self.enemies = [
                {"type": "bee", "x": 640, "y": 420, "base_x": 640, "base_y": 420, "r": 23, "dx": 110, "dy": 0, "speed": 1.75},
            ]
            self.gems = [
                {"x": 410, "y": 335, "color": "blue", "collected": False},
                {"x": 640, "y": 345, "color": "yellow", "collected": False},
                {"x": 870, "y": 335, "color": "green", "collected": False},
            ]

    def unlock_by_key(self, key_id):
        for k in self.keys:
            if k["id"] == key_id:
                k["collected"] = True

    def is_switch_active(self, sw_id):
        return any(sw["id"] == sw_id and sw["active"] for sw in self.switches)

    def is_key_collected(self, key_id):
        return any(k["id"] == key_id and k["collected"] for k in self.keys)

    def is_gate_open(self, gate):
        for req_id in gate.get("req_switches", []):
            if not self.is_switch_active(req_id):
                return False
        for req_k in gate.get("req_keys", []):
            if not self.is_key_collected(req_k):
                return False
        return True

    def are_all_gates_open(self):
        return all(self.is_gate_open(g) for g in self.laser_gates)

    def get_all_solid_rects_with_type(self):
        out = [{"rect": p["rect"], "bouncy": False, "vx": 0.0} for p in self.platforms]
        for mp in self.moving_platforms:
            out.append({"rect": mp["rect"], "bouncy": False, "vx": mp.get("vx", 0.0)})
        return out

    def update(self, dt, orbes, player, particles, audio, floating_texts=None, shockwaves=None, phase="ACTION"):
        if floating_texts is None:
            floating_texts = []
        if shockwaves is None:
            shockwaves = []

        if phase == "PLANNING":
            for saw in self.saws:
                saw["angle"] = (saw["angle"] + 90.0 * dt) % 360.0
            return

        self._elapsed += dt
        t = self._elapsed

        if len(orbes) < self.max_active_bots:
            self.spawn_timer -= dt
            if self.spawn_timer <= 0:
                self.spawn_timer = self.spawn_interval
                sp = self.spawners[self._spawner_index % len(self.spawners)]
                self._spawner_index += 1
                orb_type = sp["types"][self._spawner_index % len(sp["types"])]
                orbes.append(crear_orbe(sp["x"], sp["y"], sp["vx"], sp["vy"], tipo=orb_type))
                spawn_particles(particles, sp["x"], sp["y"] + 16, (255, 240, 150), count=10, speed=150.0)

        for sp_pad in self.world_springs:
            if sp_pad["anim"] > 0:
                sp_pad["anim"] = max(0.0, sp_pad["anim"] - dt)

        for mp in self.moving_platforms:
            old_x = mp["rect"].x
            osc = math.sin(t * mp["speed"])
            nx = int(mp["base_x"] + mp["dx"] * osc)
            ny = int(mp["base_y"] + mp["dy"] * osc)
            mp["rect"].topleft = (nx, ny)
            mp["vx"] = (nx - old_x) / max(1e-4, dt)

        for saw in self.saws:
            saw["angle"] = (saw["angle"] + 220.0 * dt) % 360.0
            if saw["patrol_dx"] != 0 or saw["patrol_dy"] != 0:
                osc = math.sin(t * saw["speed"])
                saw["x"] = saw["base_x"] + saw["patrol_dx"] * osc
                saw["y"] = saw["base_y"] + saw["patrol_dy"] * osc

        for en in self.enemies:
            osc = math.sin(t * en["speed"])
            en["x"] = en["base_x"] + en["dx"] * osc
            en["y"] = en["base_y"] + en["dy"] * osc

        cursors = [player.primary_cursor]
        for h in player.hands_data:
            ip = h.get("index_pos")
            if ip is not None:
                cursors.append(ip)

        px, py = player.primary_cursor

        for sw in self.switches:
            if not sw["active"]:
                for cx, cy in cursors:
                    if math.hypot(cx - sw["x"], cy - sw["y"]) < sw["r"] + 24:
                        sw["active"] = True
                        audio.play("door_open")
                        shockwaves.append(Shockwave(sw["x"], sw["y"], (80, 255, 165), max_r=88.0, life=0.35, width=4))
                        floating_texts.append(FloatingText(sw["x"], sw["y"] - 24, "¡PUERTA ABIERTA!", (75, 245, 145)))
                        spawn_particles(particles, sw["x"], sw["y"], (80, 255, 160), count=20, speed=250.0, kind="star")
                        break

        for k in self.keys:
            if not k["collected"]:
                near_hand = any(math.hypot(cx - k["x"], cy - k["y"]) < 44 for cx, cy in cursors)
                if near_hand or (k["being_dragged"] and player.num_hands > 0):
                    k["being_dragged"] = True
                    k["x"], k["y"] = float(px), float(py)
                    lx, ly = k["lock_pos"]
                    if math.hypot(k["x"] - lx, k["y"] - ly) < 88:
                        k["collected"] = True
                        k["being_dragged"] = False
                        audio.play("door_open")
                        shockwaves.append(Shockwave(lx, ly, (255, 220, 60), max_r=98.0, life=0.36, width=5))
                        floating_texts.append(FloatingText(lx, ly - 25, "¡CANDADO ABIERTO!", (255, 220, 55)))
                        spawn_particles(particles, lx, ly, (255, 220, 60), count=26, speed=290.0, kind="star")
                else:
                    k["being_dragged"] = False

    def _draw_platform(self, screen, plat_data, sprites):
        rect = plat_data["rect"]
        style = plat_data["style"]
        kind = plat_data.get("kind", "cloud")
        tw = 48

        cols = max(2, int(math.ceil(rect.width / float(tw))))
        rows = max(1, int(math.ceil(rect.height / float(tw))))

        old_clip = screen.get_clip()
        screen.set_clip(rect)
        try:
            if kind == "block" and rows >= 2 and sprites.get(f"blk_{style}_tl"):
                for r in range(rows):
                    for c in range(cols):
                        tx = (rect.right - tw) if c == cols - 1 else (rect.left + c * tw)
                        ty = (rect.bottom - tw) if r == rows - 1 else (rect.top + r * tw)
                        if r == 0:
                            k = "tl" if c == 0 else ("tr" if c == cols - 1 else "tm")
                        elif r == rows - 1:
                            k = "bl" if c == 0 else ("br" if c == cols - 1 else "bm")
                        else:
                            k = "ml" if c == 0 else ("mr" if c == cols - 1 else "mm")
                        spr = sprites.get(f"blk_{style}_{k}") or sprites.get(f"blk_{style}_mm")
                        if spr:
                            screen.blit(spr, (tx, ty))
            else:
                tile_l = sprites.get(f"cloud_{style}_left") or sprites.get("cloud_stone_left")
                tile_m = sprites.get(f"cloud_{style}_mid") or sprites.get("cloud_stone_mid")
                tile_r = sprites.get(f"cloud_{style}_right") or sprites.get("cloud_stone_right")
                if tile_l and tile_m and tile_r:
                    for c in range(cols):
                        tx = (rect.right - tw) if c == cols - 1 else (rect.left + c * tw)
                        ty = rect.top
                        spr = tile_l if c == 0 else (tile_r if c == cols - 1 else tile_m)
                        screen.blit(spr, (tx, ty))
        finally:
            screen.set_clip(old_clip)

        for dec_key, offset_x in plat_data.get("decors", []):
            dspr = sprites.get(dec_key)
            if dspr:
                screen.blit(dspr, (rect.left + offset_x, rect.top - dspr.get_height() + 2))

    def _draw_circuit_wires(self, screen, t):
        for wire in self.circuit_wires:
            pts = wire["points"]
            if len(pts) < 2:
                continue
            active = False
            if wire["switch_id"] is not None:
                active = self.is_switch_active(wire["switch_id"])
            elif wire["key_id"] is not None:
                active = self.is_key_collected(wire["key_id"])

            col_outer = (36, 46, 66)
            col_inner = (60, 235, 145) if active else (240, 75, 95)
            pygame.draw.lines(screen, col_outer, False, pts, 8)
            pygame.draw.lines(screen, col_inner, False, pts, 4)

            pulse_col = (220, 255, 235) if active else (255, 220, 100)
            for i in range(len(pts) - 1):
                x1, y1 = pts[i]
                x2, y2 = pts[i + 1]
                u = (t * 1.15 + i * 0.3) % 1.0
                px = x1 + (x2 - x1) * u
                py = y1 + (y2 - y1) * u
                draw_aa_circle(screen, px, py, 5, pulse_col, col_outer, 1)

    def draw(self, screen, sprites, font_small, phase="ACTION"):
        t = time.time()
        arrow_down = sprites.get("ui_arrow_down")

        self._draw_circuit_wires(screen, t)

        for mp in self.moving_platforms:
            r = mp["rect"]
            p1 = (int(mp["base_x"] - mp["dx"] + r.width // 2), int(mp["base_y"] - mp["dy"] + r.height // 2))
            p2 = (int(mp["base_x"] + mp["dx"] + r.width // 2), int(mp["base_y"] + mp["dy"] + r.height // 2))
            pygame.draw.line(screen, (36, 46, 66), p1, p2, 8)
            pygame.draw.line(screen, (150, 175, 210), p1, p2, 4)
            draw_aa_circle(screen, p1[0], p1[1], 7, (175, 200, 230), (36, 46, 66), 2)
            draw_aa_circle(screen, p2[0], p2[1], 7, (175, 200, 230), (36, 46, 66), 2)

        if phase == "PLANNING":
            for saw in self.saws:
                if saw["patrol_dx"] or saw["patrol_dy"]:
                    p1 = (int(saw["base_x"] - saw["patrol_dx"]), int(saw["base_y"] - saw["patrol_dy"]))
                    p2 = (int(saw["base_x"] + saw["patrol_dx"]), int(saw["base_y"] + saw["patrol_dy"]))
                    pygame.draw.line(screen, (235, 80, 95), p1, p2, 3)
                    draw_aa_circle(screen, p1[0], p1[1], 5, (235, 80, 95), (36, 46, 66), 1)
                    draw_aa_circle(screen, p2[0], p2[1], 5, (235, 80, 95), (36, 46, 66), 1)
            for en in self.enemies:
                if en["dx"] or en["dy"]:
                    p1 = (int(en["base_x"] - en["dx"]), int(en["base_y"] - en["dy"]))
                    p2 = (int(en["base_x"] + en["dx"]), int(en["base_y"] + en["dy"]))
                    pygame.draw.line(screen, (255, 195, 65), p1, p2, 3)
                    draw_aa_circle(screen, p1[0], p1[1], 5, (255, 195, 65), (36, 46, 66), 1)
                    draw_aa_circle(screen, p2[0], p2[1], 5, (255, 195, 65), (36, 46, 66), 1)

        for wz in self.wind_zones:
            rect = wz["rect"]
            s = pygame.Surface((rect.width, rect.height), pygame.SRCALPHA)
            pygame.draw.rect(s, (220, 245, 255, 50), s.get_rect(), border_radius=18)
            pygame.draw.rect(s, (255, 255, 255, 115), s.get_rect(), 2, border_radius=18)
            for i in range(5):
                lx = 24 + i * max(20, (rect.width - 48) // 4)
                ly = int((rect.height - ((t * 215 + i * 65) % rect.height)))
                pygame.draw.line(s, (255, 255, 255, 210), (lx, ly), (lx, max(10, ly - 38)), 3)
            screen.blit(s, rect.topleft)

        for plat in self.platforms:
            self._draw_platform(screen, plat, sprites)
        for mp in self.moving_platforms:
            self._draw_platform(screen, {"rect": mp["rect"], "style": mp["style"], "kind": "cloud"}, sprites)

        spk_up = sprites.get("spikes_tile")
        spk_dn = sprites.get("spikes_tile_down") or spk_up
        for idx_s, srect in enumerate(self.spike_rects):
            spk_spr = spk_dn if idx_s in self.flipped_spike_indices else spk_up
            if spk_spr:
                sw = spk_spr.get_width()
                for x in range(srect.left, srect.right, sw):
                    screen.blit(spk_spr, (x, srect.top))

        crate_spr = sprites.get("crate_box")
        tnt_spr = sprites.get("crate_tnt")
        glow_red = sprites.get("glow_red")
        for cr in self.crates:
            if cr["broken"]:
                continue
            if cr.get("kind") == "tnt":
                if glow_red and int(t * 5) % 2 == 0:
                    screen.blit(glow_red, (cr["rect"].centerx - glow_red.get_width() // 2, cr["rect"].centery - glow_red.get_height() // 2), special_flags=pygame.BLEND_ADD)
                if tnt_spr:
                    screen.blit(tnt_spr, cr["rect"].topleft)
            elif crate_spr:
                screen.blit(crate_spr, cr["rect"].topleft)

        sp_in = sprites.get("world_spring_in")
        sp_out = sprites.get("world_spring_out")
        for sp_pad in self.world_springs:
            spr = sp_out if sp_pad["anim"] > 0 else sp_in
            if spr:
                r = sp_pad["rect"]
                screen.blit(spr, (r.centerx - spr.get_width() // 2, r.bottom - spr.get_height()))

        tp_in = sprites.get("teleport_in")
        tp_out = sprites.get("teleport_out")
        glow_b = sprites.get("glow_blue")
        glow_g = sprites.get("glow_gold")
        for tp in self.teleporters:
            ix, iy = tp["in"]
            ox, oy = tp["out"]
            if glow_b:
                screen.blit(glow_b, (ix - glow_b.get_width() // 2, iy - glow_b.get_height() // 2), special_flags=pygame.BLEND_ADD)
            if glow_g:
                screen.blit(glow_g, (ox - glow_g.get_width() // 2, oy - glow_g.get_height() // 2), special_flags=pygame.BLEND_ADD)
            if tp_in and tp_out:
                screen.blit(tp_in, (ix - tp_in.get_width() // 2, iy - tp_in.get_height() // 2))
                screen.blit(tp_out, (ox - tp_out.get_width() // 2, oy - tp_out.get_height() // 2))

        for gem in self.gems:
            if not gem["collected"]:
                gx, gy = int(gem["x"]), int(gem["y"] + 4 * math.sin(t * 4.5 + gem["x"]))
                if glow_g:
                    screen.blit(glow_g, (gx - glow_g.get_width() // 2, gy - glow_g.get_height() // 2), special_flags=pygame.BLEND_ADD)
                spr = sprites.get(f"gem_{gem['color']}")
                if spr:
                    screen.blit(spr, (gx - spr.get_width() // 2, gy - spr.get_height() // 2))

        stone_mid = sprites.get("cloud_stone_mid")
        for sw in self.switches:
            sx, sy = int(sw["x"]), int(sw["y"])
            if stone_mid and sw.get("pedestal", True):
                screen.blit(stone_mid, (sx - 24, sy + 12))
            c_name = "green" if sw["active"] else sw.get("color", "red")
            state_suffix = "on" if sw["active"] else "off"
            spr = sprites.get(f"switch_{c_name}_{state_suffix}")
            if spr:
                screen.blit(spr, (sx - spr.get_width() // 2, sy - spr.get_height() // 2))
            if not sw["active"] and arrow_down:
                ay = sy - 40 + int(4 * math.sin(t * 6.0))
                screen.blit(arrow_down, (sx - arrow_down.get_width() // 2, ay))

        key_spr = sprites.get("key_yellow")
        lock_spr = sprites.get("lock_yellow")
        for k in self.keys:
            if not k["collected"]:
                kx, ky = int(k["x"]), int(k["y"] + (0 if k["being_dragged"] else 5 * math.sin(t * 5.0)))
                lx, ly = int(k["lock_pos"][0]), int(k["lock_pos"][1])
                if lock_spr:
                    screen.blit(lock_spr, (lx - lock_spr.get_width() // 2, ly - lock_spr.get_height() // 2))
                if key_spr:
                    screen.blit(key_spr, (kx - key_spr.get_width() // 2, ky - key_spr.get_height() // 2))
                if not k["being_dragged"] and arrow_down:
                    ay = ky - 38 + int(4 * math.sin(t * 6.0 + 1.0))
                    screen.blit(arrow_down, (kx - arrow_down.get_width() // 2, ay))

        for gate in self.laser_gates:
            rect = gate["rect"]
            is_open = self.is_gate_open(gate)
            draw_aa_circle(screen, rect.centerx, rect.top, 11, (110, 125, 148), (36, 46, 66), 3)
            draw_aa_circle(screen, rect.centerx, rect.bottom, 11, (110, 125, 148), (36, 46, 66), 3)
            if not is_open:
                pygame.draw.rect(screen, (36, 46, 66), rect.inflate(4, 0), border_radius=6)
                pygame.draw.rect(screen, (242, 62, 82), rect, border_radius=5)
                pygame.draw.line(screen, (255, 225, 230), (rect.centerx, rect.top + 6), (rect.centerx, rect.bottom - 6), 3)

        dome_spr = sprites.get("spawner_dome")
        prog = 1.0 if phase == "PLANNING" else max(0.0, min(1.0, 1.0 - (self.spawn_timer / max(0.1, self.spawn_interval))))
        for sp in self.spawners:
            sx, sy = int(sp["x"]), int(sp["y"] + 3 * math.sin(t * 4.0))
            if dome_spr:
                screen.blit(dome_spr, (sx - dome_spr.get_width() // 2, sy - dome_spr.get_height() // 2))
            bar_w = 52
            bar_col = (255, 215, 65) if phase == "PLANNING" else (80, 235, 170)
            pygame.draw.rect(screen, (36, 46, 66), (sx - bar_w // 2 - 2, sy + 30, bar_w + 4, 8), border_radius=4)
            pygame.draw.rect(screen, bar_col, (sx - bar_w // 2, sy + 32, int(bar_w * prog), 4), border_radius=2)

        gx, gy = int(self.goal_pos[0]), int(self.goal_pos[1])
        door_open = self.are_all_gates_open()
        if door_open and sprites.get("glow_green"):
            gg = sprites["glow_green"]
            screen.blit(gg, (gx - gg.get_width() // 2, gy - gg.get_height() // 2), special_flags=pygame.BLEND_ADD)
        door_spr = sprites.get("door_open" if door_open else "door_closed")
        flag_spr = sprites.get("flag_green_a" if int(t * 6) % 2 == 0 else "flag_green_b")
        sign_exit = sprites.get("sign_exit")
        if door_spr:
            screen.blit(door_spr, (gx - door_spr.get_width() // 2, gy - door_spr.get_height() // 2))
        if flag_spr:
            screen.blit(flag_spr, (gx + 28, gy - 6))
        if sign_exit:
            screen.blit(sign_exit, (gx - 62, gy + 2))

        saw_frames = sprites.get("saw_frames")
        for saw in self.saws:
            sx, sy = int(saw["x"]), int(saw["y"])
            if saw_frames:
                f_idx = int((saw["angle"] % 360.0) / (360.0 / len(saw_frames))) % len(saw_frames)
                rs = saw_frames[f_idx]
                screen.blit(rs, (sx - rs.get_width() // 2, sy - rs.get_height() // 2))

        for en in self.enemies:
            ex, ey = int(en["x"]), int(en["y"])
            frame = "a" if int(t * 10) % 2 == 0 else "b"
            spr = sprites.get(f"bee_{frame}")
            if spr:
                screen.blit(spr, (ex - spr.get_width() // 2, ey - spr.get_height() // 2))

        floor_spr = sprites.get("lava_tile" if self.hazard_floor == "lava" else "water_tile")
        abyss_y = self.H - 32
        if floor_spr:
            tw = floor_spr.get_width()
            wave_dx = int(math.sin(t * 3.0) * 6)
            for x in range(-tw, self.W + tw, tw):
                screen.blit(floor_spr, (x + wave_dx, abyss_y))
