import math
import random
import pygame
import pygame.gfxdraw
from ui import render_outlined_text, draw_aa_circle

GRAVEDAD_BASE = 840.0
RESTITUCION_PARED = 0.72
ROZAMIENTO_AIRE = 0.990
MAX_ORB_SPEED = 960.0


class FloatingText:
    def __init__(self, x, y, text, color=(255, 240, 100), life=1.0):
        self.x = float(x)
        self.y = float(y)
        self.text = str(text)
        self.color = color
        self.life = float(life)
        self.max_life = max(0.05, float(life))
        self._surf = None

    def update(self, dt):
        self.y -= 54.0 * dt
        self.life -= dt

    def draw(self, screen, font):
        if self.life > 0:
            if self._surf is None:
                self._surf = render_outlined_text(font, self.text, self.color, (36, 46, 66), outline_px=2)
            alpha = int(255 * max(0.0, min(1.0, self.life / 0.35)))
            self._surf.set_alpha(alpha)
            screen.blit(self._surf, (int(self.x) - self._surf.get_width() // 2, int(self.y)))


class Shockwave:
    def __init__(self, x, y, color=(255, 225, 85), max_r=95.0, life=0.38, width=5):
        self.x = float(x)
        self.y = float(y)
        self.color = color
        self.max_r = float(max_r)
        self.life = float(life)
        self.max_life = max(0.05, float(life))
        self.width = int(width)

    def update(self, dt):
        self.life -= dt

    def draw(self, screen, sprites=None):
        if self.life <= 0:
            return
        prog = 1.0 - (self.life / self.max_life)
        eased = 1.0 - (1.0 - prog) ** 2.4
        rad = max(4, int(12 + eased * (self.max_r - 12)))
        alpha = int(220 * (1.0 - prog))
        w = max(1, int(self.width * (1.0 - prog * 0.65)))
        s = pygame.Surface((rad * 2 + 4, rad * 2 + 4), pygame.SRCALPHA)
        pygame.draw.circle(s, (*self.color[:3], alpha), (rad + 2, rad + 2), rad, w)
        screen.blit(s, (int(self.x) - rad - 2, int(self.y) - rad - 2))


class ConfettiParticle:
    COLORS = [
        (255, 215, 55), (65, 225, 145), (55, 175, 250),
        (255, 95, 115), (195, 110, 255), (255, 155, 55),
    ]

    def __init__(self, x, y):
        self.x = float(x)
        self.y = float(y)
        self.vx = random.uniform(-220.0, 220.0)
        self.vy = random.uniform(-420.0, -140.0)
        self.color = random.choice(self.COLORS)
        self.w = random.randint(6, 11)
        self.h = random.randint(4, 7)
        self.phase = random.uniform(0.0, 6.28)
        self.spin = random.uniform(6.0, 14.0)
        self.life = random.uniform(2.0, 3.6)

    def update(self, dt):
        self.vy += 380.0 * dt
        self.vx *= (0.985 ** (dt * 60))
        self.vy = min(240.0, self.vy)
        self.x += (self.vx + math.sin(self.phase) * 45.0) * dt
        self.y += self.vy * dt
        self.phase += self.spin * dt
        self.life -= dt

    def draw(self, screen):
        if self.life <= 0:
            return
        scale_h = max(2, int(abs(math.cos(self.phase)) * self.h))
        rect = pygame.Rect(int(self.x), int(self.y), self.w, scale_h)
        pygame.draw.rect(screen, self.color, rect, border_radius=1)
        pygame.draw.rect(screen, (36, 46, 66), rect, 1, border_radius=1)


def spawn_confetti(confetti_list, cx, cy, count=55):
    for _ in range(count):
        confetti_list.append(ConfettiParticle(cx + random.uniform(-180, 180), cy + random.uniform(-40, 40)))


class Particle:
    def __init__(self, x, y, vx, vy, color, radius=6, life=0.55, kind="puff"):
        self.x = float(x)
        self.y = float(y)
        self.vx = float(vx)
        self.vy = float(vy)
        self.color = color
        self.radius = float(radius)
        self.life = float(life)
        self.max_life = max(0.05, float(life))
        self.kind = kind
        self.angle = random.uniform(0, 360)
        self.spin = random.uniform(-340.0, 340.0)
        self.variant = random.randint(1, 3)

    def update(self, dt):
        g = 560.0 if self.kind == "crate" else (180.0 if self.kind == "puff" else 320.0)
        self.vy += g * dt
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.angle = (self.angle + self.spin * dt) % 360.0
        self.life -= dt
        self.radius = max(1.5, self.radius * (0.96 ** (dt * 60)))

    def draw(self, screen, sprites=None):
        if self.life <= 0:
            return
        if self.kind == "crate":
            deb = sprites.get(f"debris_wood_{self.variant}") if sprites else None
            if deb:
                rot = pygame.transform.rotozoom(deb, self.angle, 0.85)
                screen.blit(rot, (int(self.x) - rot.get_width() // 2, int(self.y) - rot.get_height() // 2))
            else:
                sz = max(4, int(self.radius * 1.8))
                pygame.draw.rect(screen, (175, 118, 62), (int(self.x), int(self.y), sz, sz), border_radius=2)
                pygame.draw.rect(screen, (62, 42, 22), (int(self.x), int(self.y), sz, sz), 1, border_radius=2)
        elif self.kind == "star" and sprites and sprites.get("part_star"):
            spr = sprites["part_star"]
            screen.blit(spr, (int(self.x) - spr.get_width() // 2, int(self.y) - spr.get_height() // 2), special_flags=pygame.BLEND_ADD)
        else:
            draw_aa_circle(screen, self.x, self.y, self.radius, self.color, (36, 46, 66), 1)


def spawn_particles(particle_list, x, y, color, count=14, speed=260.0, kind="puff"):
    for _ in range(count):
        ang = random.uniform(0, 2 * math.pi)
        spd = random.uniform(55.0, speed)
        particle_list.append(
            Particle(
                x, y,
                math.cos(ang) * spd,
                math.sin(ang) * spd - 75.0,
                color,
                radius=random.uniform(3.5, 7.0),
                life=random.uniform(0.32, 0.72),
                kind=kind,
            )
        )


def crear_orbe(x, y, vx=145.0, vy=0.0, tipo="energy"):
    if tipo == "heavy":
        grav_mult, rest_mult, r = 1.18, 0.94, 21
        color, bot_prefix, name = (255, 200, 45), "bot_yellow", "Tank-Bot"
    elif tipo == "plasma":
        grav_mult, rest_mult, r = 0.86, 1.03, 20
        color, bot_prefix, name = (90, 255, 175), "bot_green", "Astro-Bot"
    else:
        grav_mult, rest_mult, r = 1.0, 1.0, 20
        color, bot_prefix, name = (60, 215, 255), "bot_blue", "Robo-Blue"

    return {
        "x": float(x),
        "y": float(y),
        "vx": float(vx),
        "vy": float(vy),
        "r": r,
        "tipo": tipo,
        "name": name,
        "grav_mult": grav_mult,
        "rest_mult": rest_mult,
        "color": color,
        "bot_prefix": bot_prefix,
        "anim_timer": random.uniform(0.0, 1.0),
        "squash": 0.0,
        "turbo_charged": False,
        "trail": [],
        "teleport_cooldown": 0.0,
        "bounce_cooldown": 0.0,
        "spring_cooldown": 0.0,
        "door_warn_cooldown": 0.0,
    }


def _closest_point_on_segment(px, py, x1, y1, x2, y2):
    dx = x2 - x1
    dy = y2 - y1
    seg_len_sq = dx * dx + dy * dy
    if seg_len_sq < 1e-6:
        return x1, y1, 0.0
    t = ((px - x1) * dx + (py - y1) * dy) / seg_len_sq
    t = max(0.0, min(1.0, t))
    return x1 + t * dx, y1 + t * dy, t


def compute_bridge_bounce_velocity(vx, vy, x1, y1, x2, y2, restitution, extra_vy=0.0, rest_mult=1.0):
    seg_dx = x2 - x1
    seg_dy = y2 - y1
    seg_len = max(1.0, math.hypot(seg_dx, seg_dy))
    nx = -seg_dy / seg_len
    ny = seg_dx / seg_len
    if ny > 0:
        nx, ny = -nx, -ny

    vn = vx * nx + vy * ny
    eff_rest = min(1.44, max(0.55, restitution * rest_mult))

    rvx = vx - (1.0 + eff_rest) * vn * nx
    rvy = vy - (1.0 + eff_rest) * vn * ny

    min_launch = 530.0 * eff_rest
    out_vn = rvx * nx + rvy * ny
    if out_vn < min_launch:
        boost = min_launch - out_vn
        rvx += nx * boost
        rvy += ny * boost

    if extra_vy < -45.0:
        rvy += max(-240.0, extra_vy * 0.30)

    speed = math.hypot(rvx, rvy)
    if speed > MAX_ORB_SPEED:
        scale = MAX_ORB_SPEED / speed
        rvx *= scale
        rvy *= scale

    return rvx, rvy, nx, ny


def reflect_on_segment(orb, x1, y1, x2, y2, restitution=1.0, extra_vy=0.0, thickness=12.0):
    cx, cy, _ = _closest_point_on_segment(orb["x"], orb["y"], x1, y1, x2, y2)
    dist_x = orb["x"] - cx
    dist_y = orb["y"] - cy
    dist = math.hypot(dist_x, dist_y)
    min_dist = orb["r"] + thickness

    if dist < min_dist:
        seg_dx = x2 - x1
        seg_dy = y2 - y1
        seg_len = max(1.0, math.hypot(seg_dx, seg_dy))
        nx = -seg_dy / seg_len
        ny = seg_dx / seg_len
        if ny > 0:
            nx, ny = -nx, -ny

        overlap = min_dist - dist
        if dist > 1e-4:
            orb["x"] += (dist_x / dist) * overlap
            orb["y"] += (dist_y / dist) * overlap
        else:
            orb["x"] += nx * overlap
            orb["y"] += ny * overlap

        vn = orb["vx"] * nx + orb["vy"] * ny
        if vn < 35.0:
            rvx, rvy, _, _ = compute_bridge_bounce_velocity(
                orb["vx"], orb["vy"], x1, y1, x2, y2, restitution, extra_vy, orb["rest_mult"]
            )
            orb["vx"] = rvx
            orb["vy"] = rvy
            return True
    return False


_PREVIEW_CACHE = {"key": None, "paths": []}


def simulate_level_preview(level, bridges, max_time=4.8):
    sig = (
        level.level_num,
        tuple((int(b["p1"][0]), int(b["p1"][1]), int(b["p2"][0]), int(b["p2"][1]), b["tier"]) for b in bridges),
        tuple(sw["active"] for sw in level.switches),
        tuple(k["collected"] for k in level.keys),
        tuple(c["broken"] for c in level.crates),
    )
    if _PREVIEW_CACHE["key"] == sig:
        return _PREVIEW_CACHE["paths"]

    solids = level.get_all_solid_rects_with_type()
    g_base = GRAVEDAD_BASE * level.gravity_scale
    step_dt = 1.0 / 60.0
    substeps = 2
    sub_dt = step_dt / substeps
    drag_sub = ROZAMIENTO_AIRE ** sub_dt
    max_steps = int(max_time / step_dt)
    gx, gy = level.goal_pos

    paths_out = []

    for sp in level.spawners:
        orb = crear_orbe(sp["x"], sp["y"], sp["vx"], sp["vy"], tipo="energy")
        pts = []
        bounces = []
        dot_col = (240, 248, 255)
        outcome = "TIMEOUT"
        end_pos = (orb["x"], orb["y"])

        sim_switches = {sw["id"]: sw["active"] for sw in level.switches}
        sim_keys = {k["id"]: k["collected"] for k in level.keys}
        sim_broken = [c["broken"] for c in level.crates]

        def gates_open_now():
            for gt in level.laser_gates:
                if any(not sim_switches.get(sid, False) for sid in gt.get("req_switches", [])):
                    return False
                if any(not sim_keys.get(kid, False) for kid in gt.get("req_keys", [])):
                    return False
            return True

        for step_i in range(max_steps):
            for cd in ("teleport_cooldown", "bounce_cooldown", "spring_cooldown"):
                if orb[cd] > 0:
                    orb[cd] = max(0.0, orb[cd] - step_dt)

            stopped = False
            for _ in range(substeps):
                orb["vy"] += g_base * sub_dt
                local_drag = drag_sub
                for wz in level.wind_zones:
                    if wz["rect"].collidepoint(orb["x"], orb["y"]):
                        orb["vx"] += wz["ax"] * sub_dt
                        orb["vy"] += wz["ay"] * sub_dt
                        local_drag = (wz.get("drag", 0.94)) ** sub_dt
                orb["vx"] *= local_drag
                orb["vy"] *= local_drag
                orb["x"] += orb["vx"] * sub_dt
                orb["y"] += orb["vy"] * sub_dt
                r = orb["r"]

                if orb["x"] - r < 0:
                    orb["x"] = float(r)
                    orb["vx"] = abs(orb["vx"]) * RESTITUCION_PARED
                elif orb["x"] + r > level.W:
                    orb["x"] = float(level.W - r)
                    orb["vx"] = -abs(orb["vx"]) * RESTITUCION_PARED
                if orb["y"] - r < 58:
                    orb["y"] = float(58 + r)
                    orb["vy"] = abs(orb["vy"]) * RESTITUCION_PARED

                for br in bridges:
                    p1, p2 = br["p1"], br["p2"]
                    hit = reflect_on_segment(orb, p1[0], p1[1], p2[0], p2[1], restitution=br["restitution"], thickness=12.0)
                    if hit and orb["bounce_cooldown"] <= 0:
                        orb["bounce_cooldown"] = 0.08
                        orb["turbo_charged"] = (br["tier"] == "TURBO")
                        dot_col = (255, 220, 60) if br["tier"] == "TURBO" else ((80, 240, 165) if br["tier"] == "NORMAL" else (110, 210, 255))
                        bounces.append((orb["x"], orb["y"], dot_col))

                if orb["spring_cooldown"] <= 0:
                    for sp_pad in level.world_springs:
                        if sp_pad["rect"].inflate(r, r).collidepoint(orb["x"], orb["y"]):
                            orb["vy"] = sp_pad.get("launch_vy", -760.0)
                            orb["vx"] = sp_pad.get("launch_vx", 90.0) if abs(sp_pad.get("launch_vx", 0.0)) > 1.0 else orb["vx"] * 0.65
                            orb["spring_cooldown"] = 0.26
                            orb["turbo_charged"] = True
                            dot_col = (85, 255, 195)
                            bounces.append((orb["x"], orb["y"], dot_col))
                            break

                for ci, crate in enumerate(level.crates):
                    if sim_broken[ci]:
                        continue
                    crect = crate["rect"]
                    cx = max(crect.left, min(orb["x"], crect.right))
                    cy = max(crect.top, min(orb["y"], crect.bottom))
                    if math.hypot(orb["x"] - cx, orb["y"] - cy) < r:
                        spd = math.hypot(orb["vx"], orb["vy"])
                        is_tnt = (crate.get("kind") == "tnt")
                        if is_tnt and (orb["turbo_charged"] or spd > 175.0):
                            sim_broken[ci] = True
                            bx_c, by_c = crect.centerx, crect.centery
                            for cj, oth in enumerate(level.crates):
                                if math.hypot(oth["rect"].centerx - bx_c, oth["rect"].centery - by_c) <= 150.0:
                                    sim_broken[cj] = True
                            for sw in level.switches:
                                if math.hypot(sw["x"] - bx_c, sw["y"] - by_c) <= 150.0:
                                    sim_switches[sw["id"]] = True
                            orb["vy"] = min(orb["vy"], -440.0)
                            orb["turbo_charged"] = True
                            bounces.append((bx_c, by_c, (255, 155, 55)))
                        elif orb["turbo_charged"] or spd > 375.0:
                            sim_broken[ci] = True
                        else:
                            if abs(orb["x"] - crect.centerx) > abs(orb["y"] - crect.centery):
                                orb["vx"] = -orb["vx"] * 0.78
                            else:
                                orb["vy"] = -orb["vy"] * 0.78

                for plat_info in solids:
                    plat = plat_info["rect"]
                    cx = max(plat.left, min(orb["x"], plat.right))
                    cy = max(plat.top, min(orb["y"], plat.bottom))
                    if math.hypot(orb["x"] - cx, orb["y"] - cy) < r:
                        if abs(orb["x"] - plat.centerx) / max(1, plat.width) > abs(orb["y"] - plat.centery) / max(1, plat.height):
                            orb["x"] = float(plat.left - r) if orb["x"] < plat.centerx else float(plat.right + r)
                            orb["vx"] = (-abs(orb["vx"]) if orb["x"] < plat.centerx else abs(orb["vx"])) * RESTITUCION_PARED
                        else:
                            if orb["y"] < plat.centery:
                                orb["y"] = float(plat.top - r)
                                orb["vy"] = -abs(orb["vy"]) * 0.55
                                if abs(orb["vy"]) < 45:
                                    orb["vy"] = 0.0
                                    if abs(orb["vx"]) < 105.0:
                                        orb["vx"] = 128.0 if orb["vx"] >= 0 else -128.0
                            else:
                                orb["y"] = float(plat.bottom + r)
                                orb["vy"] = abs(orb["vy"]) * RESTITUCION_PARED

                for sw in level.switches:
                    if not sim_switches[sw["id"]] and math.hypot(orb["x"] - sw["x"], orb["y"] - sw["y"]) < r + sw["r"]:
                        sim_switches[sw["id"]] = True
                        bounces.append((sw["x"], sw["y"], (75, 245, 145)))
                for k in level.keys:
                    if not sim_keys[k["id"]] and math.hypot(orb["x"] - k["x"], orb["y"] - k["y"]) < r + 28:
                        sim_keys[k["id"]] = True
                        bounces.append((k["x"], k["y"], (255, 225, 60)))

                if orb["teleport_cooldown"] <= 0:
                    for tp in level.teleporters:
                        if math.hypot(orb["x"] - tp["in"][0], orb["y"] - tp["in"][1]) < r + 30:
                            orb["x"], orb["y"] = float(tp["out"][0]), float(tp["out"][1])
                            orb["vx"] = float(tp.get("out_vx", orb["vx"]))
                            orb["vy"] = float(tp.get("out_vy", -60.0))
                            orb["teleport_cooldown"] = 0.65
                            dot_col = (255, 185, 65)
                            bounces.append((orb["x"], orb["y"], dot_col))
                            break

                if gates_open_now() and math.hypot(orb["x"] - gx, orb["y"] - gy) < r + 42:
                    outcome = "GOAL"
                    end_pos = (gx, gy)
                    stopped = True
                    break

                hit_haz = (orb["y"] + r >= level.H - 26)
                if not hit_haz:
                    for spk in level.spike_rects:
                        if spk.inflate(r * 0.55, r * 0.55).collidepoint(orb["x"], orb["y"]):
                            hit_haz = True
                            break
                if not hit_haz:
                    for gt in level.laser_gates:
                        is_gt_open = all(sim_switches.get(sid, False) for sid in gt.get("req_switches", [])) and \
                                     all(sim_keys.get(kid, False) for kid in gt.get("req_keys", []))
                        if not is_gt_open and gt["rect"].inflate(r * 0.65, r * 0.65).collidepoint(orb["x"], orb["y"]):
                            hit_haz = True
                            break
                if hit_haz:
                    outcome = "HAZARD"
                    end_pos = (orb["x"], orb["y"])
                    stopped = True
                    break

            if step_i % 3 == 0:
                pts.append((orb["x"], orb["y"], dot_col))
            if stopped:
                break

        paths_out.append({"points": pts, "bounces": bounces, "outcome": outcome, "end_pos": end_pos})

    _PREVIEW_CACHE["key"] = sig
    _PREVIEW_CACHE["paths"] = paths_out
    return paths_out


def draw_level_trajectory_preview(screen, player, level, sprites=None, bright=True):
    bridges = player.get_active_bridges(include_draft=True)
    paths = simulate_level_preview(level, bridges, max_time=4.8)

    for pinfo in paths:
        pts = pinfo["points"]
        n = max(1, len(pts))
        for i, (px, py, col) in enumerate(pts):
            if not bright and i % 2 == 1:
                continue
            rad = max(2, int((5.2 if bright else 3.5) - (i / n) * 2.2))
            draw_aa_circle(screen, px, py, rad, col, (36, 46, 66), 1)

        for bx, by, bcol in pinfo["bounces"]:
            draw_aa_circle(screen, bx, by, 8, bcol, (36, 46, 66), 2)
            draw_aa_circle(screen, bx, by, 3, (255, 255, 255))

        ex, ey = int(pinfo["end_pos"][0]), int(pinfo["end_pos"][1])
        if pinfo["outcome"] == "GOAL":
            draw_aa_circle(screen, ex, ey - 52, 16, (50, 225, 130), (36, 46, 66), 3)
            chk = sprites.get("icon_check") if sprites else None
            if chk:
                screen.blit(chk, (ex - chk.get_width() // 2, ey - 52 - chk.get_height() // 2))
        elif pinfo["outcome"] == "HAZARD" and bright:
            draw_aa_circle(screen, ex, min(level.H - 46, ey), 13, (238, 68, 85), (36, 46, 66), 2)
            cr = sprites.get("cursor_cross") if sprites else None
            if cr:
                screen.blit(cr, (ex - cr.get_width() // 2, min(level.H - 46, ey) - cr.get_height() // 2))


def _detonate_tnt(crate, level, orbes, particles, shockwaves, audio, floating_texts):
    cx, cy = float(crate["rect"].centerx), float(crate["rect"].centery)
    crate["broken"] = True
    audio.play("explosion", cooldown=0.08)
    shockwaves.append(Shockwave(cx, cy, (255, 130, 45), max_r=155.0, life=0.42, width=7))
    shockwaves.append(Shockwave(cx, cy, (255, 230, 95), max_r=115.0, life=0.30, width=4))
    spawn_particles(particles, cx, cy, (255, 145, 50), count=22, speed=360.0, kind="puff")
    spawn_particles(particles, cx, cy, (255, 230, 90), count=14, speed=320.0, kind="star")
    spawn_particles(particles, cx, cy, (190, 120, 60), count=10, speed=300.0, kind="crate")
    floating_texts.append(FloatingText(cx, cy - 26, "¡BOOM!", (255, 145, 55), life=1.1))

    blast_r = 155.0
    score_bonus = 120

    for other in level.crates:
        if not other["broken"]:
            dist = math.hypot(other["rect"].centerx - cx, other["rect"].centery - cy)
            if dist <= blast_r:
                if other.get("kind") == "tnt":
                    score_bonus += _detonate_tnt(other, level, orbes, particles, shockwaves, audio, floating_texts)
                else:
                    other["broken"] = True
                    score_bonus += 50
                    spawn_particles(particles, other["rect"].centerx, other["rect"].centery, (190, 130, 65), count=10, speed=260.0, kind="crate")

    for sw in level.switches:
        if not sw["active"] and math.hypot(sw["x"] - cx, sw["y"] - cy) <= blast_r:
            sw["active"] = True
            audio.play("door_open")
            shockwaves.append(Shockwave(sw["x"], sw["y"], (80, 255, 165), max_r=85.0, life=0.35, width=4))
            floating_texts.append(FloatingText(sw["x"], sw["y"] - 24, "¡PUERTA ABIERTA!", (75, 245, 145)))

    for b in orbes:
        dx, dy = b["x"] - cx, b["y"] - cy
        d = math.hypot(dx, dy)
        if 1.0 < d < blast_r + 30:
            b["vx"] += (dx / d) * 180.0
            b["vy"] = min(b["vy"], -460.0)
            b["turbo_charged"] = True

    return score_bonus


def actualizar_orbes(orbes, dt, W, H, bridges, player, level, particles, audio,
                     floating_texts=None, shockwaves=None):
    if floating_texts is None:
        floating_texts = []
    if shockwaves is None:
        shockwaves = []

    saved_count = 0
    lost_count = 0
    juice = {"hitstop": 0.0, "shake": 0.0, "score_delta": 0}

    dt = max(1e-4, min(0.05, float(dt)))
    substeps = 4
    sub_dt = dt / substeps
    drag_sub = ROZAMIENTO_AIRE ** sub_dt
    solids = level.get_all_solid_rects_with_type()

    remaining_orbs = []

    for b in orbes:
        b["anim_timer"] += dt
        for cd in ("squash", "teleport_cooldown", "bounce_cooldown", "spring_cooldown", "door_warn_cooldown"):
            val = b.get(cd, 0.0)
            if val > 0:
                rate = 4.6 if cd == "squash" else 1.0
                b[cd] = max(0.0, val - rate * dt)

        b["trail"].append((b["x"], b["y"]))
        if len(b["trail"]) > 11:
            b["trail"].pop(0)

        orb_alive = True
        orb_saved = False

        for _ in range(substeps):
            g_eff = GRAVEDAD_BASE * b["grav_mult"] * level.gravity_scale
            b["vy"] += g_eff * sub_dt

            local_drag = drag_sub
            for wz in level.wind_zones:
                if wz["rect"].collidepoint(b["x"], b["y"]):
                    b["vx"] += wz["ax"] * sub_dt
                    b["vy"] += wz["ay"] * sub_dt
                    local_drag = (wz.get("drag", 0.94)) ** sub_dt

            b["vx"] *= local_drag
            b["vy"] *= local_drag
            spd = math.hypot(b["vx"], b["vy"])
            if not math.isfinite(spd):
                b["vx"], b["vy"] = 120.0, 0.0
            elif spd > MAX_ORB_SPEED:
                sc = MAX_ORB_SPEED / spd
                b["vx"] *= sc
                b["vy"] *= sc

            b["x"] += b["vx"] * sub_dt
            b["y"] += b["vy"] * sub_dt
            if not (math.isfinite(b["x"]) and math.isfinite(b["y"])):
                orb_alive = False
                break
            r = b["r"]

            if b["x"] - r < 0:
                b["x"] = float(r)
                b["vx"] = abs(b["vx"]) * RESTITUCION_PARED
            elif b["x"] + r > W:
                b["x"] = float(W - r)
                b["vx"] = -abs(b["vx"]) * RESTITUCION_PARED
            if b["y"] - r < 58:
                b["y"] = float(58 + r)
                b["vy"] = abs(b["vy"]) * RESTITUCION_PARED

            for br in bridges:
                p1, p2 = br["p1"], br["p2"]
                hit = reflect_on_segment(
                    b, p1[0], p1[1], p2[0], p2[1],
                    restitution=br["restitution"],
                    extra_vy=br.get("vel_y", 0.0),
                    thickness=12.0,
                )
                if hit and b["bounce_cooldown"] <= 0:
                    b["bounce_cooldown"] = 0.08
                    b["squash"] = 1.0
                    player.trigger_bounce_flex(bridge_id=br.get("id"), strength=30.0)
                    if br["tier"] == "TURBO":
                        b["turbo_charged"] = True
                        audio.play("bounce_high")
                        juice["hitstop"] = max(juice["hitstop"], 0.020)
                        juice["shake"] = max(juice["shake"], 0.08)
                        shockwaves.append(Shockwave(b["x"], b["y"] + 8, (255, 220, 60), max_r=68.0, life=0.28, width=4))
                        floating_texts.append(FloatingText(b["x"], b["y"] - 26, "¡SÚPER SALTO!", (255, 220, 60)))
                        spawn_particles(particles, b["x"], b["y"] + 8, (255, 225, 80), count=14, speed=260.0, kind="star")
                    else:
                        b["turbo_charged"] = False
                        audio.play("bounce")
                        shockwaves.append(Shockwave(b["x"], b["y"] + 8, (140, 245, 200), max_r=46.0, life=0.22, width=3))
                        spawn_particles(particles, b["x"], b["y"] + 8, (255, 255, 255), count=10, speed=190.0, kind="puff")

            if b["spring_cooldown"] <= 0:
                for sp_pad in level.world_springs:
                    if sp_pad["rect"].inflate(r, r).collidepoint(b["x"], b["y"]):
                        b["vy"] = sp_pad.get("launch_vy", -760.0)
                        b["vx"] = sp_pad.get("launch_vx", 90.0) if abs(sp_pad.get("launch_vx", 0.0)) > 1.0 else b["vx"] * 0.65
                        b["spring_cooldown"] = 0.26
                        b["squash"] = 1.0
                        b["turbo_charged"] = True
                        sp_pad["anim"] = 0.38
                        audio.play("bounce_high")
                        juice["shake"] = max(juice["shake"], 0.10)
                        shockwaves.append(Shockwave(sp_pad["rect"].centerx, sp_pad["rect"].top, (80, 255, 195), max_r=78.0, life=0.30, width=4))
                        floating_texts.append(FloatingText(sp_pad["rect"].centerx, sp_pad["rect"].top - 16, "¡RESORTE!", (80, 255, 190)))
                        spawn_particles(particles, sp_pad["rect"].centerx, sp_pad["rect"].top, (120, 255, 210), count=12, kind="star")
                        break

            for crate in level.crates:
                if crate["broken"]:
                    continue
                crect = crate["rect"]
                cx = max(crect.left, min(b["x"], crect.right))
                cy = max(crect.top, min(b["y"], crect.bottom))
                if math.hypot(b["x"] - cx, b["y"] - cy) < r:
                    speed = math.hypot(b["vx"], b["vy"])
                    is_tnt = (crate.get("kind") == "tnt")
                    if is_tnt and (b["turbo_charged"] or b["tipo"] == "heavy" or speed > 175.0):
                        juice["score_delta"] += _detonate_tnt(crate, level, orbes, particles, shockwaves, audio, floating_texts)
                        juice["hitstop"] = max(juice["hitstop"], 0.038)
                        juice["shake"] = max(juice["shake"], 0.24)
                    elif b["turbo_charged"] or b["tipo"] == "heavy" or speed > 375.0:
                        crate["broken"] = True
                        juice["score_delta"] += 50
                        juice["hitstop"] = max(juice["hitstop"], 0.020)
                        juice["shake"] = max(juice["shake"], 0.10)
                        audio.play("crate_break")
                        shockwaves.append(Shockwave(crect.centerx, crect.centery, (255, 200, 105), max_r=58.0, life=0.26, width=3))
                        floating_texts.append(FloatingText(crect.centerx, crect.top - 10, "¡CRACK!", (255, 200, 95)))
                        spawn_particles(particles, crect.centerx, crect.centery, (190, 130, 65), count=14, speed=280.0, kind="crate")
                    else:
                        if abs(b["x"] - crect.centerx) > abs(b["y"] - crect.centery):
                            b["x"] = crect.left - r if b["x"] < crect.centerx else crect.right + r
                            b["vx"] = -b["vx"] * 0.78
                        else:
                            b["y"] = crect.top - r if b["y"] < crect.centery else crect.bottom + r
                            b["vy"] = -b["vy"] * 0.78
                        audio.play("switch")

            for plat_info in solids:
                plat = plat_info["rect"]
                closest_x = max(plat.left, min(b["x"], plat.right))
                closest_y = max(plat.top, min(b["y"], plat.bottom))
                if math.hypot(b["x"] - closest_x, b["y"] - closest_y) < r:
                    if abs(b["x"] - plat.centerx) / max(1, plat.width) > abs(b["y"] - plat.centery) / max(1, plat.height):
                        if b["x"] < plat.centerx:
                            b["x"] = float(plat.left - r)
                            b["vx"] = -abs(b["vx"]) * RESTITUCION_PARED
                        else:
                            b["x"] = float(plat.right + r)
                            b["vx"] = abs(b["vx"]) * RESTITUCION_PARED
                    else:
                        if b["y"] < plat.centery:
                            b["y"] = float(plat.top - r)
                            b["vy"] = -abs(b["vy"]) * 0.55
                            if abs(b["vy"]) < 45:
                                b["vy"] = 0.0
                                if abs(b["vx"]) < 105.0:
                                    b["vx"] = 128.0 if b["vx"] >= 0 else -128.0
                            b["x"] += plat_info.get("vx", 0.0) * sub_dt
                        else:
                            b["y"] = float(plat.bottom + r)
                            b["vy"] = abs(b["vy"]) * RESTITUCION_PARED

            for sw in level.switches:
                if not sw["active"] and math.hypot(b["x"] - sw["x"], b["y"] - sw["y"]) < r + sw["r"]:
                    sw["active"] = True
                    juice["score_delta"] += 150
                    audio.play("door_open")
                    shockwaves.append(Shockwave(sw["x"], sw["y"], (80, 255, 165), max_r=90.0, life=0.35, width=4))
                    floating_texts.append(FloatingText(sw["x"], sw["y"] - 22, "¡PUERTA ABIERTA!", (75, 245, 145)))
                    spawn_particles(particles, sw["x"], sw["y"], (80, 255, 160), count=20, speed=260.0, kind="star")

            for gem in level.gems:
                if not gem["collected"] and math.hypot(b["x"] - gem["x"], b["y"] - gem["y"]) < r + 26:
                    gem["collected"] = True
                    level.collected_gems += 1
                    juice["score_delta"] += 250
                    audio.play("gem")
                    shockwaves.append(Shockwave(gem["x"], gem["y"], (255, 230, 80), max_r=64.0, life=0.28, width=3))
                    floating_texts.append(FloatingText(gem["x"], gem["y"] - 18, "+250 GEMA!", (255, 225, 65)))
                    spawn_particles(particles, gem["x"], gem["y"], (255, 230, 80), count=14, speed=220.0, kind="star")

            for key_obj in level.keys:
                if not key_obj["collected"] and math.hypot(b["x"] - key_obj["x"], b["y"] - key_obj["y"]) < r + 30:
                    key_obj["collected"] = True
                    key_obj["being_dragged"] = False
                    level.unlock_by_key(key_obj["id"])
                    juice["score_delta"] += 200
                    audio.play("door_open")
                    shockwaves.append(Shockwave(key_obj["x"], key_obj["y"], (255, 220, 60), max_r=95.0, life=0.35, width=5))
                    floating_texts.append(FloatingText(key_obj["x"], key_obj["y"] - 22, "¡LLAVE!", (255, 220, 60)))
                    spawn_particles(particles, key_obj["x"], key_obj["y"], (255, 220, 60), count=22, speed=270.0, kind="star")

            if b["teleport_cooldown"] <= 0:
                for tp in level.teleporters:
                    in_x, in_y = tp["in"]
                    out_x, out_y = tp["out"]
                    if math.hypot(b["x"] - in_x, b["y"] - in_y) < r + 30:
                        b["x"], b["y"] = float(out_x), float(out_y)
                        b["vx"] = float(tp.get("out_vx", b["vx"]))
                        b["vy"] = float(tp.get("out_vy", -80.0))
                        b["teleport_cooldown"] = 0.65
                        b["trail"].clear()
                        audio.play("teleport")
                        shockwaves.append(Shockwave(in_x, in_y, (65, 195, 255), max_r=75.0, life=0.30, width=4))
                        shockwaves.append(Shockwave(out_x, out_y, (255, 175, 55), max_r=82.0, life=0.32, width=4))
                        floating_texts.append(FloatingText(out_x, out_y - 25, "¡PORTAL!", (255, 185, 70)))
                        spawn_particles(particles, in_x, in_y, (60, 185, 255), count=14, kind="star")
                        spawn_particles(particles, out_x, out_y, (255, 165, 45), count=16, kind="star")
                        break

            gx, gy = level.goal_pos
            dist_goal = math.hypot(b["x"] - gx, b["y"] - gy)
            if level.are_all_gates_open():
                if dist_goal < r + 66 and dist_goal > 1.0:
                    pull = 440.0 * sub_dt
                    b["vx"] += ((gx - b["x"]) / dist_goal) * pull
                    b["vy"] += ((gy - b["y"]) / dist_goal) * pull
                if dist_goal < r + 38:
                    saved_count += 1
                    orb_saved = True
                    juice["score_delta"] += 200
                    audio.play("portal_save")
                    shockwaves.append(Shockwave(gx, gy, (80, 255, 175), max_r=105.0, life=0.38, width=5))
                    floating_texts.append(FloatingText(gx, gy - 38, "¡SALVADO! +200", (80, 255, 175)))
                    spawn_particles(particles, gx, gy, (90, 255, 190), count=22, speed=300.0, kind="star")
                    break
            elif dist_goal < r + 34:
                b["vx"] = -max(150.0, abs(b["vx"]) * 0.8) if b["x"] < gx else max(150.0, abs(b["vx"]) * 0.8)
                b["vy"] = min(b["vy"], -180.0)
                if b.get("door_warn_cooldown", 0.0) <= 0:
                    b["door_warn_cooldown"] = 0.8
                    audio.play("door_locked")
                    floating_texts.append(FloatingText(gx, gy - 44, "¡ACTIVA EL CIRCUITO!", (255, 120, 120)))

            hit_hazard = (b["y"] + r >= H - 26)
            if not hit_hazard:
                for spk in level.spike_rects:
                    if spk.inflate(r * 0.55, r * 0.55).collidepoint(b["x"], b["y"]):
                        hit_hazard = True
                        break
            if not hit_hazard:
                for saw in level.saws:
                    if math.hypot(b["x"] - saw["x"], b["y"] - saw["y"]) < r + saw["r"] - 6:
                        hit_hazard = True
                        break
            if not hit_hazard:
                for enemy in level.enemies:
                    if math.hypot(b["x"] - enemy["x"], b["y"] - enemy["y"]) < r + enemy["r"] - 5:
                        hit_hazard = True
                        break
            if not hit_hazard:
                for gate in level.laser_gates:
                    if not level.is_gate_open(gate) and gate["rect"].inflate(r * 0.65, r * 0.65).collidepoint(b["x"], b["y"]):
                        hit_hazard = True
                        break

            if hit_hazard:
                lost_count += 1
                orb_alive = False
                juice["hitstop"] = max(juice["hitstop"], 0.030)
                juice["shake"] = max(juice["shake"], 0.22)
                audio.play("hazard_hit")
                shockwaves.append(Shockwave(b["x"], b["y"], (255, 85, 100), max_r=78.0, life=0.30, width=5))
                floating_texts.append(FloatingText(b["x"], b["y"] - 22, "¡AUCH!", (255, 95, 110)))
                spawn_particles(particles, b["x"], b["y"], (255, 90, 100), count=20, speed=280.0, kind="puff")
                break

        if orb_alive and not orb_saved:
            remaining_orbs.append(b)

    orbes[:] = remaining_orbs
    return saved_count, lost_count, juice


def dibujar_orbes(screen, orbes, sprites, font_small=None):
    for b in orbes:
        trail = b["trail"]
        for i in range(0, len(trail), 2):
            tx, ty = trail[i]
            rad = max(2, int((i / max(1, len(trail))) * 6))
            col = (255, 235, 110) if b["turbo_charged"] else (255, 255, 255)
            draw_aa_circle(screen, tx, ty + 8, rad, col)

        prefix = b["bot_prefix"]
        in_air = abs(b["vy"]) > 85.0
        frame_idx = int(b["anim_timer"] * 10) % 2
        spr = sprites.get(f"{prefix}_jump") if in_air else sprites.get(f"{prefix}_drive{frame_idx + 1}")

        ix, iy = int(b["x"]), int(b["y"])
        if b["turbo_charged"] and sprites.get("glow_gold"):
            g = sprites["glow_gold"]
            screen.blit(g, (ix - g.get_width() // 2, iy - g.get_height() // 2), special_flags=pygame.BLEND_ADD)

        if spr:
            facing_left = b["vx"] < -15.0
            img = pygame.transform.flip(spr, facing_left, False)
            if b["squash"] > 0.05:
                sw = int(img.get_width() * (1.0 + 0.24 * b["squash"]))
                sh = int(img.get_height() * (1.0 - 0.19 * b["squash"]))
                img = pygame.transform.smoothscale(img, (max(8, sw), max(8, sh)))
            tilt = max(-22.0, min(22.0, -b["vy"] * 0.032))
            if facing_left:
                tilt = -tilt
            rot_img = pygame.transform.rotozoom(img, tilt, 1.0)
            screen.blit(rot_img, (ix - rot_img.get_width() // 2, iy - rot_img.get_height() // 2))
        else:
            draw_aa_circle(screen, ix, iy, b["r"], b["color"], (36, 46, 66), 2)
