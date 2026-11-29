import os
import math
import time
import random
import pygame
import pygame.gfxdraw


def create_aa_card(w, h, bg_color=(246, 249, 253), border_color=(36, 46, 66),
                   header_color=None, header_h=56, radius=20, shadow_offset=6):
    scale = 2
    total_h = h + shadow_offset
    hi_surf = pygame.Surface((w * scale, total_h * scale), pygame.SRCALPHA)

    r = radius * scale
    bw = 4 * scale
    sh = shadow_offset * scale

    pygame.draw.rect(hi_surf, (20, 32, 54, 92), (0, sh, w * scale, h * scale), border_radius=r)
    pygame.draw.rect(hi_surf, border_color, (0, 0, w * scale, h * scale), border_radius=r)
    pygame.draw.rect(
        hi_surf, bg_color,
        (bw, bw, w * scale - 2 * bw, h * scale - 2 * bw),
        border_radius=max(4, r - bw),
    )
    if header_color is not None:
        hh = header_h * scale
        pygame.draw.rect(
            hi_surf, header_color,
            (bw, bw, w * scale - 2 * bw, hh),
            border_top_left_radius=max(4, r - bw),
            border_top_right_radius=max(4, r - bw),
        )
        pygame.draw.line(
            hi_surf, border_color,
            (bw, bw + hh), (w * scale - bw, bw + hh), 3 * scale,
        )

    return pygame.transform.smoothscale(hi_surf, (w, total_h))


def create_title_plaque(w=520, h=116):
    scale = 2
    sw, sh = w * scale, (h + 10) * scale
    hi = pygame.Surface((sw, sh), pygame.SRCALPHA)

    pygame.draw.rect(hi, (18, 30, 50, 105), (0, 16, sw, h * scale), border_radius=52)
    pygame.draw.rect(hi, (36, 46, 66), (0, 0, sw, h * scale), border_radius=52)
    pygame.draw.rect(hi, (250, 206, 76), (10, 10, sw - 20, h * scale - 20), border_radius=44)
    pygame.draw.rect(hi, (41, 146, 218), (20, 20, sw - 40, h * scale - 40), border_radius=36)
    pygame.draw.rect(hi, (74, 174, 238), (24, 24, sw - 48, (h * scale - 48) // 2), border_top_left_radius=32, border_top_right_radius=32)

    for rx, ry in ((46, 44), (sw - 46, 44), (46, h * scale - 44), (sw - 46, h * scale - 44)):
        pygame.draw.circle(hi, (36, 46, 66), (rx, ry), 12)
        pygame.draw.circle(hi, (255, 224, 112), (rx, ry), 8)
        pygame.draw.circle(hi, (255, 250, 220), (rx - 2, ry - 2), 3)

    return pygame.transform.smoothscale(hi, (w, h + 10))


def draw_aa_circle(surface, x, y, radius, color, border_color=None, border_w=2):
    ix, iy, ir = int(x), int(y), max(1, int(radius))
    if border_color is not None and border_w > 0:
        pygame.gfxdraw.filled_circle(surface, ix, iy, ir, border_color)
        pygame.gfxdraw.aacircle(surface, ix, iy, ir, border_color)
        inner_r = max(1, ir - border_w)
        pygame.gfxdraw.filled_circle(surface, ix, iy, inner_r, color)
        pygame.gfxdraw.aacircle(surface, ix, iy, inner_r, color)
    else:
        pygame.gfxdraw.filled_circle(surface, ix, iy, ir, color)
        pygame.gfxdraw.aacircle(surface, ix, iy, ir, color)


_TEXT_CACHE = {}


def render_outlined_text(font, text, fg_color=(255, 255, 255), outline_color=(36, 46, 66), outline_px=3):
    key = (id(font), text, fg_color, outline_color, outline_px)
    cached = _TEXT_CACHE.get(key)
    if cached is not None:
        return cached

    base = font.render(text, True, fg_color)
    out = font.render(text, True, outline_color)
    w = base.get_width() + outline_px * 2 + 2
    h = base.get_height() + outline_px * 2 + 4
    surf = pygame.Surface((w, h), pygame.SRCALPHA)

    for dx in range(-outline_px, outline_px + 1):
        for dy in range(-outline_px, outline_px + 1):
            if dx * dx + dy * dy <= outline_px * outline_px + 1:
                surf.blit(out, (outline_px + dx, outline_px + dy))
    surf.blit(out, (outline_px, outline_px + 2))
    surf.blit(base, (outline_px, outline_px))

    if len(_TEXT_CACHE) > 400:
        _TEXT_CACHE.clear()
    _TEXT_CACHE[key] = surf
    return surf


class AudioManager:
    def __init__(self, base_dir, start_muted=False):
        self.sounds_dir = os.path.join(base_dir, "assets", "sounds")
        self.kenney_dir = os.path.join(base_dir, "assets", "kenney")
        self.enabled = not start_muted
        self.mixer_ok = False
        self.sounds = {}
        self._last_played = {}

        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=512)
            pygame.mixer.set_num_channels(16)
            self.mixer_ok = True

            plat_sfx = os.path.join(self.kenney_dir, "new-platformer-pack", "Sounds")
            scifi_sfx = os.path.join(self.kenney_dir, "sci-fi-sounds", "Audio")
            ui_sfx = os.path.join(self.kenney_dir, "interface-sounds", "Audio")
            imp_sfx = os.path.join(self.kenney_dir, "impact-sounds", "Audio")
            dig_sfx = os.path.join(self.kenney_dir, "digital-audio", "Audio")

            sound_paths = {
                "bounce": [os.path.join(plat_sfx, "sfx_jump.ogg"), os.path.join(self.sounds_dir, "bounce.wav")],
                "bounce_high": [os.path.join(plat_sfx, "sfx_jump-high.ogg"), os.path.join(self.sounds_dir, "bounce.wav")],
                "stamp": [os.path.join(dig_sfx, "powerUp1.ogg"), os.path.join(imp_sfx, "impactBell_heavy_001.ogg")],
                "erase": [os.path.join(dig_sfx, "phaserDown2.ogg"), os.path.join(ui_sfx, "back_002.ogg")],
                "launch": [os.path.join(dig_sfx, "pepSound5.ogg"), os.path.join(dig_sfx, "powerUp7.ogg")],
                "tick": [os.path.join(dig_sfx, "highUp.ogg"), os.path.join(ui_sfx, "click_001.ogg")],
                "denied": [os.path.join(dig_sfx, "lowDown.ogg"), os.path.join(ui_sfx, "error_006.ogg")],
                "pinch": [os.path.join(ui_sfx, "click_002.ogg"), os.path.join(plat_sfx, "sfx_select.ogg")],
                "switch": [os.path.join(plat_sfx, "sfx_bump.ogg"), os.path.join(self.sounds_dir, "switch.wav")],
                "crate_break": [os.path.join(imp_sfx, "impactWood_heavy_000.ogg"), os.path.join(plat_sfx, "sfx_bump.ogg")],
                "explosion": [os.path.join(scifi_sfx, "explosionCrunch_000.ogg"), os.path.join(plat_sfx, "sfx_disappear.ogg")],
                "door_open": [os.path.join(ui_sfx, "confirmation_002.ogg"), os.path.join(scifi_sfx, "doorOpen_000.ogg")],
                "door_locked": [os.path.join(ui_sfx, "error_006.ogg"), os.path.join(plat_sfx, "sfx_bump.ogg")],
                "gem": [os.path.join(plat_sfx, "sfx_gem.ogg"), os.path.join(self.sounds_dir, "switch.wav")],
                "combo": [os.path.join(ui_sfx, "confirmation_004.ogg"), os.path.join(plat_sfx, "sfx_coin.ogg")],
                "portal_save": [os.path.join(plat_sfx, "sfx_magic.ogg"), os.path.join(self.sounds_dir, "portal_save.wav")],
                "teleport": [os.path.join(plat_sfx, "sfx_throw.ogg"), os.path.join(self.sounds_dir, "teleport.wav")],
                "hazard_hit": [os.path.join(plat_sfx, "sfx_hurt.ogg"), os.path.join(self.sounds_dir, "hazard_hit.wav")],
                "ui_click": [os.path.join(ui_sfx, "click_003.ogg"), os.path.join(plat_sfx, "sfx_coin.ogg")],
                "pause": [os.path.join(ui_sfx, "minimize_006.ogg"), os.path.join(ui_sfx, "click_001.ogg")],
                "level_win": [os.path.join(self.sounds_dir, "level_win.wav")],
                "game_over": [os.path.join(self.sounds_dir, "game_over.wav")],
            }

            volumes = {
                "bounce": 0.44, "bounce_high": 0.50, "explosion": 0.56,
                "crate_break": 0.52, "gem": 0.48, "portal_save": 0.52,
                "hazard_hit": 0.48, "ui_click": 0.38, "pinch": 0.34,
                "stamp": 0.46, "erase": 0.42, "launch": 0.54, "tick": 0.34, "denied": 0.42,
            }

            for key, candidates in sound_paths.items():
                for p in candidates:
                    if os.path.exists(p):
                        snd = pygame.mixer.Sound(p)
                        snd.set_volume(volumes.get(key, 0.46))
                        self.sounds[key] = snd
                        break

            bgm_path = os.path.join(self.sounds_dir, "bgm_holobridge.wav")
            if os.path.exists(bgm_path):
                pygame.mixer.music.load(bgm_path)
                pygame.mixer.music.set_volume(0.18 if self.enabled else 0.0)
                pygame.mixer.music.play(-1)
        except Exception:
            self.mixer_ok = False

    def play(self, name, cooldown=0.055):
        if not self.enabled or not self.mixer_ok or name not in self.sounds:
            return
        now = time.perf_counter()
        if now - self._last_played.get(name, 0.0) < cooldown:
            return
        self._last_played[name] = now
        try:
            self.sounds[name].play()
        except Exception:
            pass

    def toggle_mute(self):
        self.enabled = not self.enabled
        if self.mixer_ok:
            try:
                pygame.mixer.music.set_volume(0.18 if self.enabled else 0.0)
            except Exception:
                pass
        return not self.enabled


class AmbientWorldLayer:
    def __init__(self, W=1280, H=720):
        self.W = W
        self.H = H
        rng = random.Random(2026)
        self.clouds = [
            {
                "x": rng.uniform(0, W),
                "y": rng.uniform(38, 225),
                "speed": rng.uniform(10.0, 26.0),
                "key": f"cloud_{rng.randint(1, 4)}",
            }
            for _ in range(6)
        ]
        self.motes = [
            {
                "x": rng.uniform(0, W),
                "y": rng.uniform(40, H - 60),
                "vx": rng.uniform(-16.0, 24.0),
                "vy": rng.uniform(14.0, 38.0),
                "r": rng.uniform(1.8, 3.6),
                "phase": rng.uniform(0, 6.28),
            }
            for _ in range(28)
        ]

    def update(self, dt):
        for c in self.clouds:
            c["x"] += c["speed"] * dt
            if c["x"] > self.W + 170:
                c["x"] = -170.0
        for m in self.motes:
            m["x"] += m["vx"] * dt
            m["y"] += m["vy"] * dt
            if m["y"] > self.H - 40:
                m["y"] = 50.0
                m["x"] = (m["x"] + 217.0) % self.W
            if m["x"] < -10:
                m["x"] = self.W + 10
            elif m["x"] > self.W + 10:
                m["x"] = -10.0

    def draw(self, screen, bg_key, sprites):
        t = time.time()
        if bg_key == "bg_twilight":
            moon = sprites.get("sky_moon")
            if moon:
                screen.blit(moon, (self.W - 210, 64))
        elif bg_key in ("bg_meadow", "bg_desert"):
            sun = sprites.get("sky_sun")
            if sun:
                screen.blit(sun, (self.W - 220, 52))

        for c in self.clouds:
            spr = sprites.get(c["key"])
            if spr:
                screen.blit(spr, (int(c["x"]) - spr.get_width() // 2, int(c["y"])))

        if bg_key == "bg_snow":
            for m in self.motes:
                sx = m["x"] + math.sin(t * 2.2 + m["phase"]) * 12.0
                draw_aa_circle(screen, sx, m["y"], m["r"], (248, 252, 255))
        elif bg_key == "bg_twilight":
            for m in self.motes[:16]:
                sx = m["x"] + math.sin(t * 1.8 + m["phase"]) * 16.0
                sy = (m["y"] * 0.85) + math.cos(t * 1.4 + m["phase"]) * 12.0
                pulse = 0.5 + 0.5 * math.sin(t * 4.0 + m["phase"])
                if pulse > 0.3:
                    draw_aa_circle(screen, sx, sy, max(1.5, m["r"] * pulse), (255, 240, 150))
        elif bg_key == "bg_desert":
            for m in self.motes[:12]:
                draw_aa_circle(screen, m["x"], m["y"], 2.0, (255, 232, 185))


def _load_aa(path, size=None, alpha=True):
    if not os.path.exists(path):
        return None
    try:
        img = pygame.image.load(path)
        img = img.convert_alpha() if alpha else img.convert()
        if size is not None:
            img = pygame.transform.smoothscale(img, size)
        return img
    except Exception:
        return None


def _tint_glow(raw_surf, color_rgb, size, alpha=110):
    if raw_surf is None:
        return None
    s = pygame.transform.smoothscale(raw_surf, size).copy()
    tint = pygame.Surface(size, pygame.SRCALPHA)
    tint.fill((*color_rgb, 255))
    s.blit(tint, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    s.set_alpha(alpha)
    return s


def _compose_atmospheric_biome(phys_bg_dir, filename, sky_top, sky_bot, tint_rgba, W=1280, H=720, stars=False):
    surf = pygame.Surface((W, H))

    for y in range(H):
        t = y / H
        r = int(sky_top[0] + (sky_bot[0] - sky_top[0]) * t)
        g = int(sky_top[1] + (sky_bot[1] - sky_top[1]) * t)
        b = int(sky_top[2] + (sky_bot[2] - sky_top[2]) * t)
        pygame.draw.line(surf, (r, g, b), (0, y), (W, y))

    tile = _load_aa(os.path.join(phys_bg_dir, filename), (720, 720), alpha=False)
    if tile:
        tile_layer = pygame.Surface((W, H))
        for x in range(0, W + 720, 720):
            tile_layer.blit(tile, (x, 0))
        tile_layer.set_alpha(195)
        surf.blit(tile_layer, (0, 0))

    if tint_rgba[3] > 0:
        atm = pygame.Surface((W, H), pygame.SRCALPHA)
        atm.fill(tint_rgba)
        surf.blit(atm, (0, 0))

    if stars:
        rng = random.Random(77)
        for _ in range(85):
            sx = rng.randint(10, W - 10)
            sy = rng.randint(10, int(H * 0.55))
            rad = rng.choice([1, 2, 2])
            draw_aa_circle(surf, sx, sy, rad, (255, 248, 215))

    return surf


def load_sprites(base_dir, W=1280, H=720):
    kenney_dir = os.path.join(base_dir, "assets", "kenney")
    sprites = {}

    phys_bg = os.path.join(kenney_dir, "physics-assets", "PNG", "Backgrounds")
    phys_debris = os.path.join(kenney_dir, "physics-assets", "PNG", "Debris")
    bg_elems = os.path.join(kenney_dir, "background-elements", "PNG")
    chars_double = os.path.join(kenney_dir, "new-platformer-pack", "Sprites", "Characters", "Double")
    tiles_double = os.path.join(kenney_dir, "new-platformer-pack", "Sprites", "Tiles", "Double")
    enemies_double = os.path.join(kenney_dir, "new-platformer-pack", "Sprites", "Enemies", "Double")
    deluxe_tiles = os.path.join(kenney_dir, "platformer-art-deluxe", "Base pack", "Tiles")
    r_side = os.path.join(kenney_dir, "robot-pack", "PNG", "Side view")
    ufo_dir = os.path.join(kenney_dir, "alien-ufo-pack", "PNG")
    ui_pack_dir = os.path.join(kenney_dir, "ui-pack", "PNG")
    ui_scifi_dir = os.path.join(kenney_dir, "ui-pack-sci-fi", "PNG")
    part_dir = os.path.join(kenney_dir, "particle-pack", "PNG (Transparent)")
    icons_dir = os.path.join(kenney_dir, "game-icons", "PNG", "White", "2x")
    cursor_dir = os.path.join(kenney_dir, "cursor-pack", "PNG", "Outline", "Double")
    prompts_dir = os.path.join(kenney_dir, "input-prompts", "Keyboard & Mouse", "Default")

    sprites["bg_meadow"] = _compose_atmospheric_biome(
        phys_bg, "colored_grass.png",
        sky_top=(86, 174, 242), sky_bot=(214, 244, 255), tint_rgba=(20, 90, 140, 16), W=W, H=H,
    )
    sprites["bg_desert"] = _compose_atmospheric_biome(
        phys_bg, "colored_desert.png",
        sky_top=(238, 142, 86), sky_bot=(255, 226, 174), tint_rgba=(210, 105, 45, 36), W=W, H=H,
    )
    sprites["bg_snow"] = _compose_atmospheric_biome(
        phys_bg, "blue_land.png",
        sky_top=(74, 138, 206), sky_bot=(218, 242, 255), tint_rgba=(185, 228, 255, 58), W=W, H=H,
    )
    sprites["bg_twilight"] = _compose_atmospheric_biome(
        phys_bg, "colored_shroom.png",
        sky_top=(34, 46, 98), sky_bot=(104, 82, 152), tint_rgba=(28, 22, 68, 118), W=W, H=H, stars=True,
    )

    for i in range(1, 5):
        cl = _load_aa(os.path.join(bg_elems, f"cloud{i}.png"), (140 + i * 16, 62 + i * 6))
        if cl:
            cl.set_alpha(175)
            sprites[f"cloud_{i}"] = cl
    sun_s = _load_aa(os.path.join(bg_elems, "sun.png"), (96, 96))
    if sun_s:
        sun_s.set_alpha(225)
        sprites["sky_sun"] = sun_s
    moon_s = _load_aa(os.path.join(bg_elems, "moon_full.png"), (82, 82))
    if moon_s:
        moon_s.set_alpha(230)
        sprites["sky_moon"] = moon_s

    raw_light = _load_aa(os.path.join(part_dir, "light_01.png"))
    sprites["glow_gold"] = _tint_glow(raw_light, (255, 205, 65), (76, 76), alpha=105)
    sprites["glow_green"] = _tint_glow(raw_light, (60, 255, 165), (132, 132), alpha=130)
    sprites["glow_blue"] = _tint_glow(raw_light, (65, 195, 255), (110, 110), alpha=125)
    sprites["glow_red"] = _tint_glow(raw_light, (255, 85, 95), (96, 96), alpha=115)
    sprites["part_star"] = _tint_glow(_load_aa(os.path.join(part_dir, "star_07.png")), (255, 240, 140), (26, 26), alpha=215)

    for i in range(1, 4):
        sprites[f"debris_wood_{i}"] = _load_aa(os.path.join(phys_debris, f"debrisWood_{i}.png"), (22, 14))

    sprites["bot_green_drive1"] = _load_aa(os.path.join(chars_double, "character_green_walk_a.png"), (52, 52))
    sprites["bot_green_drive2"] = _load_aa(os.path.join(chars_double, "character_green_walk_b.png"), (52, 52))
    sprites["bot_green_jump"] = _load_aa(os.path.join(chars_double, "character_green_jump.png"), (52, 52))

    sprites["bot_blue_drive1"] = _load_aa(os.path.join(r_side, "robot_blueDrive1.png"), (50, 46))
    sprites["bot_blue_drive2"] = _load_aa(os.path.join(r_side, "robot_blueDrive2.png"), (50, 46))
    sprites["bot_blue_jump"] = _load_aa(os.path.join(r_side, "robot_blueJump.png"), (50, 48))

    sprites["bot_yellow_drive1"] = _load_aa(os.path.join(r_side, "robot_yellowDrive1.png"), (54, 50))
    sprites["bot_yellow_drive2"] = _load_aa(os.path.join(r_side, "robot_yellowDrive2.png"), (54, 50))
    sprites["bot_yellow_jump"] = _load_aa(os.path.join(r_side, "robot_yellowJump.png"), (54, 52))

    sprites["ufo_left"] = _load_aa(os.path.join(ufo_dir, "shipBlue_manned.png"), (56, 50))
    sprites["ufo_right"] = _load_aa(os.path.join(ufo_dir, "shipPink_manned.png"), (56, 50))
    sprites["spawner_dome"] = _load_aa(os.path.join(ufo_dir, "shipYellow_manned.png"), (72, 60))
    sprites["bridge_plank"] = _load_aa(os.path.join(tiles_double, "bridge.png"), (34, 20))
    sprites["plank_slot_full"] = _load_aa(os.path.join(tiles_double, "bridge.png"), (32, 17))
    if sprites["plank_slot_full"]:
        empty_sl = sprites["plank_slot_full"].copy()
        empty_sl.set_alpha(65)
        sprites["plank_slot_empty"] = empty_sl
    sprites["spring_pad"] = _load_aa(os.path.join(tiles_double, "spring_out.png"), (40, 34))
    sprites["world_spring_in"] = _load_aa(os.path.join(tiles_double, "spring.png"), (48, 34))
    sprites["world_spring_out"] = _load_aa(os.path.join(tiles_double, "spring_out.png"), (48, 46))
    sprites["crate_box"] = _load_aa(os.path.join(deluxe_tiles, "boxAlt.png"), (48, 48)) or _load_aa(os.path.join(tiles_double, "block_planks.png"), (48, 48))
    sprites["crate_tnt"] = _load_aa(os.path.join(deluxe_tiles, "boxExplosive.png"), (48, 48)) or _load_aa(os.path.join(tiles_double, "bomb_active.png"), (48, 48))

    sprites["cursor_pencil"] = _load_aa(os.path.join(cursor_dir, "drawing_pencil.png"), (44, 44))
    sprites["cursor_eraser"] = _load_aa(os.path.join(cursor_dir, "drawing_eraser.png"), (40, 40))
    sprites["cursor_hand_point"] = _load_aa(os.path.join(cursor_dir, "hand_point.png"), (42, 42))
    sprites["cursor_hand_open"] = _load_aa(os.path.join(cursor_dir, "hand_open.png"), (42, 42))
    sprites["cursor_hand_closed"] = _load_aa(os.path.join(cursor_dir, "hand_closed.png"), (44, 44))
    sprites["cursor_cross"] = _load_aa(os.path.join(cursor_dir, "cross_small.png"), (22, 22))
    sprites["crosshair_normal"] = _load_aa(os.path.join(ui_scifi_dir, "Blue", "Double", "crosshair_color_a.png"), (40, 40))
    sprites["crosshair_pinch"] = _load_aa(os.path.join(ui_scifi_dir, "Green", "Double", "crosshair_color_b.png"), (44, 44))

    for style in ("grass", "sand", "snow", "purple", "stone"):
        sprites[f"cloud_{style}_left"] = _load_aa(os.path.join(tiles_double, f"terrain_{style}_cloud_left.png"), (48, 48))
        sprites[f"cloud_{style}_mid"] = _load_aa(os.path.join(tiles_double, f"terrain_{style}_cloud_middle.png"), (48, 48))
        sprites[f"cloud_{style}_right"] = _load_aa(os.path.join(tiles_double, f"terrain_{style}_cloud_right.png"), (48, 48))
        mapping = {
            "tl": f"terrain_{style}_block_top_left.png",
            "tm": f"terrain_{style}_block_top.png",
            "tr": f"terrain_{style}_block_top_right.png",
            "ml": f"terrain_{style}_block_left.png",
            "mm": f"terrain_{style}_block_center.png",
            "mr": f"terrain_{style}_block_right.png",
            "bl": f"terrain_{style}_block_bottom_left.png",
            "bm": f"terrain_{style}_block_bottom.png",
            "br": f"terrain_{style}_block_bottom_right.png",
        }
        for k, fname in mapping.items():
            sprites[f"blk_{style}_{k}"] = _load_aa(os.path.join(tiles_double, fname), (48, 48))

    sprites["decor_bush"] = _load_aa(os.path.join(tiles_double, "bush.png"), (46, 46))
    sprites["decor_grass"] = _load_aa(os.path.join(tiles_double, "grass.png"), (38, 38))
    sprites["decor_cactus"] = _load_aa(os.path.join(tiles_double, "cactus.png"), (46, 46))
    sprites["decor_mushroom"] = _load_aa(os.path.join(tiles_double, "mushroom_red.png"), (42, 42))
    sprites["decor_rock"] = _load_aa(os.path.join(tiles_double, "rock.png"), (42, 42))
    sprites["decor_snow"] = _load_aa(os.path.join(tiles_double, "snow.png"), (46, 40))
    for dk in ("decor_bush", "decor_grass", "decor_cactus", "decor_mushroom", "decor_rock", "decor_snow"):
        ds = sprites.get(dk)
        if ds is not None:
            br = ds.get_bounding_rect()
            if br.width > 4 and br.height > 4:
                sprites[dk] = ds.subsurface(br).copy()

    for col in ("red", "green", "blue", "yellow"):
        sprites[f"switch_{col}_off"] = _load_aa(os.path.join(tiles_double, f"switch_{col}.png"), (48, 48))
        sprites[f"switch_{col}_on"] = _load_aa(os.path.join(tiles_double, f"switch_{col}_pressed.png"), (48, 48))

    sprites["key_yellow"] = _load_aa(os.path.join(tiles_double, "key_yellow.png"), (46, 46))
    sprites["lock_yellow"] = _load_aa(os.path.join(tiles_double, "lock_yellow.png"), (48, 48))
    sprites["gem_blue"] = _load_aa(os.path.join(tiles_double, "gem_blue.png"), (40, 40))
    sprites["gem_yellow"] = _load_aa(os.path.join(tiles_double, "gem_yellow.png"), (40, 40))
    sprites["gem_green"] = _load_aa(os.path.join(tiles_double, "gem_green.png"), (40, 40))

    for gcol in ("blue", "yellow", "green"):
        g_sm = _load_aa(os.path.join(tiles_double, f"gem_{gcol}.png"), (24, 24))
        sprites[f"hud_gem_{gcol}"] = g_sm
        if g_sm:
            g_dim = g_sm.copy()
            g_dim.set_alpha(60)
            sprites[f"hud_gem_{gcol}_dim"] = g_dim

    for key_name, c_out, c_in in [
        ("teleport_in", (41, 152, 226), (175, 232, 255)),
        ("teleport_out", (245, 145, 35), (255, 225, 155)),
    ]:
        tp_s = pygame.Surface((128, 128), pygame.SRCALPHA)
        draw_aa_circle(tp_s, 64, 64, 56, (*c_out, 85), border_color=(36, 46, 66), border_w=6)
        draw_aa_circle(tp_s, 64, 64, 44, c_out, border_color=(255, 255, 255), border_w=4)
        draw_aa_circle(tp_s, 64, 64, 26, (26, 36, 54), border_color=c_in, border_w=5)
        sprites[key_name] = pygame.transform.smoothscale(tp_s, (64, 64))

    for prefix, bot_f, top_f in [
        ("door_open", "door_open.png", "door_open_top.png"),
        ("door_closed", "door_closed.png", "door_closed_top.png"),
    ]:
        db = _load_aa(os.path.join(tiles_double, bot_f), (60, 60))
        dt_s = _load_aa(os.path.join(tiles_double, top_f), (60, 60))
        if db and dt_s:
            df = pygame.Surface((60, 92), pygame.SRCALPHA)
            df.blit(dt_s, (0, 0))
            df.blit(db, (0, 32))
            sprites[prefix] = df

    sprites["flag_green_a"] = _load_aa(os.path.join(tiles_double, "flag_green_a.png"), (46, 46))
    sprites["flag_green_b"] = _load_aa(os.path.join(tiles_double, "flag_green_b.png"), (46, 46))
    sprites["sign_exit"] = _load_aa(os.path.join(tiles_double, "sign_exit.png"), (46, 46))

    raw_saw = _load_aa(os.path.join(enemies_double, "saw_a.png"), (60, 60))
    if raw_saw:
        sprites["saw_frames"] = [pygame.transform.rotozoom(raw_saw, i * 10, 1.0) for i in range(36)]
    sprites["bee_a"] = _load_aa(os.path.join(enemies_double, "bee_a.png"), (50, 50))
    sprites["bee_b"] = _load_aa(os.path.join(enemies_double, "bee_b.png"), (50, 50))
    sprites["lava_tile"] = _load_aa(os.path.join(tiles_double, "lava_top.png"), (44, 34))
    sprites["water_tile"] = _load_aa(os.path.join(tiles_double, "water_top.png"), (44, 34))
    sprites["spikes_tile"] = _load_aa(os.path.join(tiles_double, "spikes.png"), (48, 28))
    if sprites["spikes_tile"]:
        sprites["spikes_tile_down"] = pygame.transform.flip(sprites["spikes_tile"], False, True)

    for col_name in ("Blue", "Green", "Yellow", "Red", "Grey"):
        sprites[f"ui_btn_{col_name.lower()}"] = _load_aa(
            os.path.join(ui_pack_dir, col_name, "Double", "button_rectangle_depth_gloss.png"), (330, 56)
        )
        sprites[f"ui_round_{col_name.lower()}"] = _load_aa(
            os.path.join(ui_pack_dir, col_name, "Double", "button_round_depth_gloss.png"), (46, 46)
        )

    sprites["ui_star_full"] = _load_aa(os.path.join(ui_pack_dir, "Yellow", "Double", "star.png"), (64, 64))
    sprites["ui_star_empty"] = _load_aa(os.path.join(ui_pack_dir, "Grey", "Double", "star_outline_depth.png"), (64, 64))
    sprites["ui_star_sm_full"] = _load_aa(os.path.join(ui_pack_dir, "Yellow", "Double", "star.png"), (22, 22))
    sprites["ui_star_sm_empty"] = _load_aa(os.path.join(ui_pack_dir, "Grey", "Double", "star_outline_depth.png"), (22, 22))
    sprites["ui_arrow_down"] = _load_aa(os.path.join(ui_pack_dir, "Yellow", "Double", "arrow_basic_s_small.png"), (24, 24))
    sprites["ui_arrow_right"] = _load_aa(os.path.join(ui_pack_dir, "Yellow", "Double", "arrow_decorative_e.png"), (34, 26))

    sprites["heart_full"] = _load_aa(os.path.join(tiles_double, "hud_heart.png"), (32, 32))
    sprites["heart_empty"] = _load_aa(os.path.join(tiles_double, "hud_heart_empty.png"), (32, 32))
    sprites["hud_bot_icon"] = _load_aa(os.path.join(tiles_double, "hud_player_helmet_green.png"), (32, 32))
    sprites["hud_gem_icon"] = _load_aa(os.path.join(tiles_double, "gem_yellow.png"), (30, 30))

    icon_map = {
        "icon_ar": "contrast.png",
        "icon_fullscreen": "larger.png",
        "icon_camera": "video.png",
        "icon_mirror": "scrollHorizontal.png",
        "icon_restart": "return.png",
        "icon_home": "home.png",
        "icon_pause": "pause.png",
        "icon_audio_on": "audioOn.png",
        "icon_audio_off": "audioOff.png",
        "icon_locked": "locked.png",
        "icon_trophy": "trophy.png",
        "icon_check": "checkmark.png",
        "icon_play": "right.png",
        "icon_exit": "exitRight.png",
        "icon_trash": "trashcan.png",
        "icon_question": "question.png",
        "icon_grid": "menuGrid.png",
        "icon_hand_1": "singleplayer.png",
        "icon_hand_2": "multiplayer.png",
        "icon_wrench": "wrench.png",
    }
    for k, fname in icon_map.items():
        sz = (46, 46) if k == "icon_trophy" else ((22, 22) if k in ("icon_check", "icon_exit", "icon_trash") else (24, 24))
        sprites[k] = _load_aa(os.path.join(icons_dir, fname), sz)

    prompt_map = {
        "key_space": ("keyboard_space.png", (52, 30)),
        "key_z": ("keyboard_z.png", (30, 30)),
        "key_e": ("keyboard_e.png", (30, 30)),
        "key_o": ("keyboard_o.png", (30, 30)),
        "key_f": ("keyboard_f.png", (30, 30)),
        "mouse_left": ("mouse_left.png", (30, 30)),
        "mouse_right": ("mouse_right.png", (30, 30)),
    }
    for k, (fname, sz) in prompt_map.items():
        sprites[k] = _load_aa(os.path.join(prompts_dir, fname), sz)

    return sprites


class HoloButton:
    def __init__(self, x, y, w, h, text, action_id, style="blue", icon_key=None, hero=False):
        self.rect = pygame.Rect(x, y, w, h)
        self.text = text
        self.action_id = action_id
        self.style = style
        self.icon_key = icon_key
        self.hero = hero
        self.hovered = False
        self._cached_bg = None
        self._cached_hover_bg = None

    def set_text(self, new_text):
        self.text = new_text

    def draw(self, screen, font, sprites=None):
        if sprites and self._cached_bg is None:
            raw_norm = sprites.get(f"ui_btn_{self.style}") or sprites.get("ui_btn_blue")
            raw_hov = sprites.get("ui_btn_yellow") if self.style != "red" else sprites.get("ui_btn_red")
            if raw_norm:
                self._cached_bg = pygame.transform.smoothscale(raw_norm, (self.rect.width, self.rect.height))
            if raw_hov:
                self._cached_hover_bg = pygame.transform.smoothscale(raw_hov, (self.rect.width, self.rect.height))

        pulse = int(math.sin(time.time() * 4.0) * 1.5) if (self.hero and not self.hovered) else 0
        draw_y = self.rect.y - (3 if self.hovered else 0) + pulse
        spr = self._cached_hover_bg if (self.hovered and self._cached_hover_bg) else self._cached_bg
        if spr:
            screen.blit(spr, (self.rect.x, draw_y))
        else:
            pygame.draw.rect(screen, (41, 152, 226), (self.rect.x, draw_y, self.rect.width, self.rect.height), border_radius=12)

        outline_col = (35, 52, 78) if not self.hovered else (95, 60, 15)
        txt_surf = render_outlined_text(font, self.text, (255, 255, 255), outline_col, outline_px=3 if self.hero else 2)
        ic = sprites.get(self.icon_key) if (sprites and self.icon_key) else None

        if ic is not None:
            gap = 8
            total_w = ic.get_width() + gap + txt_surf.get_width()
            sx = self.rect.centerx - total_w // 2
            screen.blit(ic, (sx, draw_y + (self.rect.height - ic.get_height()) // 2 - 2))
            screen.blit(txt_surf, (sx + ic.get_width() + gap, draw_y + (self.rect.height - txt_surf.get_height()) // 2 - 2))
        else:
            tx = self.rect.centerx - txt_surf.get_width() // 2
            ty = draw_y + (self.rect.height - txt_surf.get_height()) // 2 - 2
            screen.blit(txt_surf, (tx, ty))


class LevelCardButton:
    def __init__(self, x, y, w, h, level_num, title, biome_tag, budget=3, style="blue"):
        self.rect = pygame.Rect(x, y, w, h)
        self.level_num = level_num
        self.title = title
        self.biome_tag = biome_tag
        self.budget = budget
        self.action_id = f"LVL_{level_num}"
        self.style = style
        self.hovered = False
        self._cached_bg = None
        self._cached_hover_bg = None

    def draw(self, screen, font_title, font_small, sprites, stars=0, best_score=0):
        if sprites and self._cached_bg is None:
            raw_norm = sprites.get(f"ui_btn_{self.style}") or sprites.get("ui_btn_blue")
            raw_hov = sprites.get("ui_btn_yellow")
            if raw_norm:
                self._cached_bg = pygame.transform.smoothscale(raw_norm, (self.rect.width, self.rect.height))
            if raw_hov:
                self._cached_hover_bg = pygame.transform.smoothscale(raw_hov, (self.rect.width, self.rect.height))

        dy = -2 if self.hovered else 0
        spr = self._cached_hover_bg if (self.hovered and self._cached_hover_bg) else self._cached_bg
        if spr:
            screen.blit(spr, (self.rect.x, self.rect.y + dy))

        outline = (35, 52, 78) if not self.hovered else (95, 60, 15)
        lbl = render_outlined_text(font_title, f"{self.level_num}. {self.title}", (255, 255, 255), outline, 2)
        screen.blit(lbl, (self.rect.x + 18, self.rect.y + 11 + dy))

        sub_txt = f"{self.biome_tag} · {self.budget} puentes" + (f" · {best_score} pts" if best_score > 0 else "")
        sub = render_outlined_text(font_small, sub_txt, (235, 248, 255), outline, 2)
        screen.blit(sub, (self.rect.x + 18, self.rect.y + 42 + dy))

        st_full = sprites.get("ui_star_sm_full")
        st_empty = sprites.get("ui_star_sm_empty")
        sx_base = self.rect.right - 92
        sy_base = self.rect.y + self.rect.height // 2 - 12 + dy
        for i in range(3):
            st = st_full if i < stars else st_empty
            if st:
                screen.blit(st, (sx_base + i * 26, sy_base))


class IconButton:
    def __init__(self, x, y, icon_key, action_id, style="blue", tooltip=""):
        self.rect = pygame.Rect(x, y, 44, 44)
        self.icon_key = icon_key
        self.action_id = action_id
        self.style = style
        self.tooltip = tooltip
        self.hovered = False

    def draw(self, screen, sprites, font_small=None, screen_w=1280, tip_above=False):
        bg_key = "ui_round_yellow" if self.hovered else f"ui_round_{self.style}"
        bg = sprites.get(bg_key)
        dy = -2 if self.hovered else 0
        if bg:
            screen.blit(bg, (self.rect.x - 1, self.rect.y - 1 + dy))
        ic = sprites.get(self.icon_key)
        if ic:
            screen.blit(ic, (self.rect.centerx - ic.get_width() // 2, self.rect.centery - ic.get_height() // 2 + dy - 1))
        if self.hovered and self.tooltip and font_small:
            tip = render_outlined_text(font_small, self.tooltip, (255, 255, 255), (36, 46, 66), outline_px=2)
            tx = max(12, min(screen_w - tip.get_width() - 12, self.rect.centerx - tip.get_width() // 2))
            ty = (self.rect.top - tip.get_height() - 6) if tip_above else (self.rect.bottom + 5)
            screen.blit(tip, (tx, ty))


class GameUI:
    def __init__(self, W=1280, H=720, base_dir=None):
        self.W = W
        self.H = H
        if base_dir is None:
            base_dir = os.path.dirname(os.path.abspath(__file__))

        font_future = os.path.join(base_dir, "assets", "kenney", "kenney-fonts", "Fonts", "Kenney Future.ttf")
        self.font_logo = pygame.font.Font(font_future, 52) if os.path.exists(font_future) else pygame.font.SysFont("verdana", 48, bold=True)
        self.font_hero = pygame.font.SysFont("verdana", 24, bold=True)
        self.font_title = pygame.font.SysFont("verdana", 26, bold=True)
        self.font_subtitle = pygame.font.SysFont("verdana", 17, bold=True)
        self.font_btn = pygame.font.SysFont("verdana", 15, bold=True)
        self.font_hud_big = pygame.font.SysFont("verdana", 21, bold=True)
        self.font_hud = pygame.font.SysFont("verdana", 15, bold=True)
        self.font_small = pygame.font.SysFont("verdana", 13, bold=True)

        self.ambient = AmbientWorldLayer(W, H)

        self.title_plaque = create_title_plaque(540, 108)
        self.how_card = create_aa_card(950, 500, (246, 249, 253), (36, 46, 66), (41, 152, 226), header_h=56, radius=22)
        self.how_subcard = create_aa_card(282, 292, (234, 243, 252), (178, 198, 222), None, radius=16, shadow_offset=3)
        self.lvl_card = create_aa_card(940, 500, (246, 249, 253), (36, 46, 66), (41, 152, 226), header_h=56, radius=22)
        self.cam_card = create_aa_card(880, 480, (246, 249, 253), (36, 46, 66), (41, 152, 226), header_h=56, radius=22)
        self.pause_card = create_aa_card(440, 388, (246, 249, 253), (36, 46, 66), (41, 152, 226), header_h=58, radius=22)
        self.end_card_win = create_aa_card(510, 468, (246, 249, 253), (36, 46, 66), (44, 185, 118), header_h=62, radius=22)
        self.end_card_lose = create_aa_card(490, 448, (246, 249, 253), (36, 46, 66), (232, 72, 85), header_h=62, radius=22)
        self.campaign_card = create_aa_card(560, 434, (246, 249, 253), (36, 46, 66), (242, 175, 36), header_h=64, radius=22)

    def _draw_mini_bridge(self, screen, p1, p2, beam_col, core_col, sprites, flex=0.0, with_spring=True):
        dx, dy = p2[0] - p1[0], p2[1] - p1[1]
        length = max(1.0, math.hypot(dx, dy))
        angle_deg = -math.degrees(math.atan2(dy, dx))
        nx, ny = -dy / length, dx / length
        if ny < 0:
            nx, ny = -nx, -ny

        steps = max(3, min(10, int(length // 24)))
        pts = []
        for i in range(steps + 1):
            u = i / steps
            sag = math.sin(u * math.pi) * flex
            pts.append((int(p1[0] + dx * u + nx * sag), int(p1[1] + dy * u + ny * sag)))

        if len(pts) > 1:
            pygame.draw.lines(screen, (36, 46, 66), False, pts, 11)
            pygame.draw.lines(screen, beam_col, False, pts, 6)
            pygame.draw.aalines(screen, core_col, False, pts)

        plank_spr = sprites.get("bridge_plank")
        if plank_spr and len(pts) > 1:
            rp = pygame.transform.rotozoom(plank_spr, angle_deg, 0.85)
            pw2, ph2 = rp.get_width() // 2, rp.get_height() // 2
            for i in range(len(pts) - 1):
                mx = (pts[i][0] + pts[i + 1][0]) // 2
                my = (pts[i][1] + pts[i + 1][1]) // 2
                screen.blit(rp, (mx - pw2, my - ph2))

        if with_spring and sprites.get("spring_pad") and len(pts) >= 2:
            mid = pts[len(pts) // 2]
            rs = pygame.transform.rotozoom(sprites["spring_pad"], angle_deg, 0.85)
            screen.blit(rs, (mid[0] - rs.get_width() // 2, mid[1] - rs.get_height() // 2 - 4))

        for pt in (p1, p2):
            draw_aa_circle(screen, pt[0], pt[1], 9, beam_col, (36, 46, 66), 3)
            draw_aa_circle(screen, pt[0], pt[1], 3, (255, 255, 255))

    def draw_hud(self, screen, level, phase, plan_timer, saved_orbs, lives, score, combo,
                 player, audio, sprites, hud_icons, toolbar_buttons, mode_icon_btn=None):
        panel = pygame.Surface((266, 80), pygame.SRCALPHA)
        pygame.draw.rect(panel, (26, 38, 58, 158), (0, 0, 266, 80), border_radius=18)
        pygame.draw.rect(panel, (255, 255, 255, 70), (0, 0, 266, 80), 2, border_radius=18)
        screen.blit(panel, (14, 12))

        bot_icon = sprites.get("hud_bot_icon")
        if bot_icon:
            screen.blit(bot_icon, (24, 18))
        bots_num = render_outlined_text(self.font_hud_big, f"{saved_orbs}/{level.target_saved}", (255, 255, 255), (26, 38, 58), 2)
        screen.blit(bots_num, (62, 20))

        for idx, g in enumerate(level.gems[:3]):
            gcol = g.get("color", "yellow")
            gk = f"hud_gem_{gcol}" if g.get("collected") else f"hud_gem_{gcol}_dim"
            gspr = sprites.get(gk)
            if gspr:
                screen.blit(gspr, (152 + idx * 32, 22))

        rem = player.remaining_trampolines()
        tot = player.max_trampolines
        sl_full = sprites.get("plank_slot_full")
        sl_empty = sprites.get("plank_slot_empty")
        sx = 26
        for i in range(tot):
            spr = sl_full if i < rem else sl_empty
            if spr:
                screen.blit(spr, (sx + i * 36, 62))
        bud_col = (255, 228, 105) if rem > 0 else (255, 130, 136)
        bud_txt = render_outlined_text(self.font_small, f"{rem}/{tot}", bud_col, (26, 38, 58), 2)
        screen.blit(bud_txt, (sx + tot * 36 + 8, 60))

        title_s = render_outlined_text(self.font_subtitle, level.title, (255, 255, 255), (36, 46, 66), 3)
        screen.blit(title_s, (self.W // 2 - title_s.get_width() // 2, 10))

        if phase == "PLANNING":
            secs = max(0, int(math.ceil(plan_timer)))
            urgent = (plan_timer <= 6.0)
            p_bg = (224, 66, 82, 225) if (urgent and int(time.time() * 6) % 2 == 0) else (32, 46, 72, 190)
            p_txt = f"{secs:02d} s"
            p_col = (255, 232, 118) if not urgent else (255, 255, 255)
            dot_col = (255, 208, 72) if not urgent else (255, 255, 255)
        else:
            if combo >= 2:
                p_bg = (224, 146, 32, 220)
                p_txt = f"¡Combo x{combo}! · {score} pts"
                p_col = (255, 255, 255)
                dot_col = (255, 240, 135)
            else:
                p_bg = (30, 142, 96, 205)
                p_txt = f"{score} pts"
                p_col = (242, 255, 248)
                dot_col = (120, 255, 185)

        obj_s = render_outlined_text(self.font_hud, p_txt, p_col, (26, 36, 54), 2)
        pw = obj_s.get_width() + 34
        pill = pygame.Surface((pw, 28), pygame.SRCALPHA)
        pygame.draw.rect(pill, p_bg, (0, 0, pw, 28), border_radius=14)
        pygame.draw.rect(pill, (255, 255, 255, 95), (0, 0, pw, 28), 1, border_radius=14)
        px = self.W // 2 - pw // 2
        screen.blit(pill, (px, 38))
        draw_aa_circle(screen, px + 14, 52, 5, dot_col, (26, 36, 54), 1)
        screen.blit(obj_s, (px + 24, 41))

        if phase == "PLANNING" and level.objective:
            hint_s = render_outlined_text(self.font_small, level.objective, (255, 252, 225), (36, 46, 66), 2)
            screen.blit(hint_s, (self.W // 2 - hint_s.get_width() // 2, 70))

        if phase == "PLANNING" and level.level_num == 1 and len(player.placed_trampolines) == 0 and not player.draft_active:
            bob = int(math.sin(time.time() * 3.8) * 5)
            tip_txt = "Arrastra aquí para dibujar tu primer puente"
            ts = render_outlined_text(self.font_hud, tip_txt, (255, 250, 195), (36, 46, 66), 2)
            tw = ts.get_width() + 34
            tp = pygame.Surface((tw, 34), pygame.SRCALPHA)
            pygame.draw.rect(tp, (28, 42, 66, 170), (0, 0, tw, 34), border_radius=17)
            pygame.draw.rect(tp, (255, 232, 125, 130), (0, 0, tw, 34), 2, border_radius=17)
            tx = 390 - tw // 2
            ty = 472 + bob
            screen.blit(tp, (tx, ty))
            screen.blit(ts, (tx + 17, ty + 6))

        for ib in hud_icons:
            if ib.action_id == "TOGGLE_SOUND":
                ib.icon_key = "icon_audio_on" if audio.enabled else "icon_audio_off"
            elif ib.action_id == "CYCLE_AR":
                ib.tooltip = f"Fondo cámara: {player.ar_mode_label}"
            ib.draw(screen, sprites, self.font_small, self.W)

        hf = sprites.get("heart_full")
        he = sprites.get("heart_empty")
        max_h = level.max_lives
        start_hx = self.W - 18 - max_h * 33
        for i in range(max_h):
            spr = hf if i < lives else he
            if spr:
                screen.blit(spr, (start_hx + i * 33, 66))

        for tb in toolbar_buttons:
            tb.draw(screen, self.font_btn, sprites)

        if mode_icon_btn is not None and phase == "PLANNING":
            mode_icon_btn.icon_key = "icon_hand_1" if player.draw_mode == "DRAW_1H" else "icon_hand_2"
            mode_icon_btn.tooltip = "Dibujo con 1 mano" if player.draw_mode == "DRAW_1H" else "Regla con 2 manos"
            mode_icon_btn.draw(screen, sprites, self.font_small, self.W, tip_above=True)

    def _draw_menu_diorama(self, screen, sprites, player, t):
        bg = sprites.get("bg_meadow")
        if bg:
            screen.blit(bg, (0, 0))
        player.draw_ar_backdrop(screen, "bg_meadow")
        self.ambient.draw(screen, "bg_meadow", sprites)
        player.draw_ar_hands_overlay(screen)

        tw = 48
        for row in range(5):
            for col in range(6):
                k = ("tl" if col == 0 else ("tr" if col == 5 else "tm")) if row == 0 else ("ml" if col == 0 else ("mr" if col == 5 else "mm"))
                spr = sprites.get(f"blk_grass_{k}")
                if spr:
                    screen.blit(spr, (col * tw, 456 + row * tw))
        for row in range(5):
            for col in range(6):
                k = ("tl" if col == 0 else ("tr" if col == 5 else "tm")) if row == 0 else ("ml" if col == 0 else ("mr" if col == 5 else "mm"))
                spr = sprites.get(f"blk_grass_{k}")
                if spr:
                    screen.blit(spr, (992 + col * tw, 456 + row * tw))

        wt = sprites.get("water_tile")
        if wt:
            wave_off = int(math.sin(t * 3.0) * 6)
            for x in range(-44, self.W + 44, wt.get_width()):
                screen.blit(wt, (x + wave_off, self.H - 32))

        bush = sprites.get("decor_bush")
        grass = sprites.get("decor_grass")
        if bush:
            screen.blit(bush, (34, 422))
            screen.blit(bush, (1186, 422))
        if grass:
            screen.blit(grass, (218, 426))

        gg = sprites.get("glow_green")
        if gg:
            screen.blit(gg, (1112 - gg.get_width() // 2, 412 - gg.get_height() // 2), special_flags=pygame.BLEND_ADD)
        door = sprites.get("door_open")
        flag = sprites.get("flag_green_a" if int(t * 5) % 2 == 0 else "flag_green_b")
        sign = sprites.get("sign_exit")
        if door:
            screen.blit(door, (1082, 366))
        if flag:
            screen.blit(flag, (1146, 404))
        if sign:
            screen.blit(sign, (1030, 412))

        spawner = sprites.get("spawner_dome")
        if spawner:
            screen.blit(spawner, (124, 344 + int(5 * math.sin(t * 3.2))))

        bp1, bp2 = (446, 560), (686, 526)
        b_mid = ((bp1[0] + bp2[0]) * 0.5, (bp1[1] + bp2[1]) * 0.5)

        cycle = 3.2
        u = (t % cycle) / cycle
        impact_age = (u - 0.36) if u >= 0.36 else 1.0
        bridge_flex = 16.0 * math.exp(-impact_age * 16.0) * math.cos(impact_age * 45.0) if impact_age < 0.35 else 0.0

        for step in range(1, 20):
            s = step / 20.0
            if s < 0.36:
                k = s / 0.36
                dx = 164 + (b_mid[0] - 164) * k
                dy = 374 + (b_mid[1] - 20 - 374) * (k * k) - 42 * math.sin(k * math.pi)
            else:
                k = (s - 0.36) / 0.64
                dx = b_mid[0] + (1108 - b_mid[0]) * k
                dy = (b_mid[1] - 20) + (418 - (b_mid[1] - 20)) * k - 178 * math.sin(k * math.pi)
            draw_aa_circle(screen, dx, dy, 4, (255, 245, 165), (36, 46, 66), 1)

        self._draw_mini_bridge(screen, bp1, bp2, (255, 198, 42), (255, 248, 195), sprites, flex=bridge_flex, with_spring=True)

        gem_y = sprites.get("gem_yellow")
        if gem_y:
            gx, gy = 842, 370 + int(6 * math.sin(t * 3.6))
            ggold = sprites.get("glow_gold")
            if ggold:
                screen.blit(ggold, (gx - ggold.get_width() // 2, gy - ggold.get_height() // 2), special_flags=pygame.BLEND_ADD)
            screen.blit(gem_y, (gx - gem_y.get_width() // 2, gy - gem_y.get_height() // 2))

        for bot_key, phase_off in (("bot_green_jump", 0.0), ("bot_blue_jump", 0.5)):
            bu = ((t / cycle) + phase_off) % 1.0
            if bu < 0.36:
                k = bu / 0.36
                bx = 164 + (b_mid[0] - 164) * k
                by = 374 + (b_mid[1] - 22 - 374) * (k * k) - 42 * math.sin(k * math.pi)
                rot = -18 * k
            else:
                k = (bu - 0.36) / 0.64
                bx = b_mid[0] + (1108 - b_mid[0]) * k
                by = (b_mid[1] - 22) + (418 - (b_mid[1] - 22)) * k - 178 * math.sin(k * math.pi)
                rot = 26 * (1.0 - 2.0 * k)
            bspr = sprites.get(bot_key)
            if bspr:
                rb = pygame.transform.rotozoom(bspr, rot, 1.0)
                screen.blit(rb, (int(bx) - rb.get_width() // 2, int(by) - rb.get_height() // 2))

    def draw_main_menu(self, screen, sprites, player, audio, buttons, menu_icons, save_mgr):
        t = time.time()
        self._draw_menu_diorama(screen, sprites, player, t)

        pl_x = self.W // 2 - self.title_plaque.get_width() // 2
        pl_y = 68 + int(math.sin(t * 2.2) * 3)
        screen.blit(self.title_plaque, (pl_x, pl_y))

        logo = render_outlined_text(self.font_logo, "HOLO-BRIDGE", (255, 255, 255), (26, 44, 72), outline_px=5)
        screen.blit(logo, (self.W // 2 - logo.get_width() // 2, pl_y + 22))

        for gkey, gx_off in (("gem_blue", -44), ("gem_yellow", 0), ("gem_green", 44)):
            gs = sprites.get(gkey)
            if gs:
                sm = pygame.transform.smoothscale(gs, (28, 28))
                screen.blit(sm, (self.W // 2 + gx_off - 14, pl_y - 14))

        tot_s = save_mgr.get_total_stars()
        max_s = save_mgr.get_max_stars()
        st_pill = pygame.Surface((132, 42), pygame.SRCALPHA)
        pygame.draw.rect(st_pill, (26, 38, 58, 165), (0, 0, 132, 42), border_radius=21)
        pygame.draw.rect(st_pill, (255, 224, 102, 130), (0, 0, 132, 42), 2, border_radius=21)
        screen.blit(st_pill, (18, 16))
        st_spr = sprites.get("ui_star_sm_full")
        if st_spr:
            screen.blit(st_spr, (30, 26))
        badge_txt = render_outlined_text(self.font_hud, f"{tot_s} / {max_s}", (255, 236, 110), (26, 38, 58), 2)
        screen.blit(badge_txt, (58, 25))

        for ib in menu_icons:
            if ib.action_id == "TOGGLE_SOUND":
                ib.icon_key = "icon_audio_on" if audio.enabled else "icon_audio_off"
            ib.draw(screen, sprites, self.font_small, self.W)

        for b in buttons:
            f = self.font_hero if b.hero else self.font_btn
            b.draw(screen, f, sprites)

        player.draw_cursor_only(screen, sprites, in_playfield=False)

    def draw_how_to_play(self, screen, sprites, player, back_btn):
        bg = sprites.get("bg_meadow")
        if bg:
            screen.blit(bg, (0, 0))
        player.draw_ar_backdrop(screen, "bg_meadow")
        self.ambient.draw(screen, "bg_meadow", sprites)

        cx, cy = (self.W - 950) // 2, 44
        screen.blit(self.how_card, (cx, cy))

        hdr = render_outlined_text(self.font_title, "CÓMO JUGAR", (255, 255, 255), (36, 46, 66), 3)
        screen.blit(hdr, (self.W // 2 - hdr.get_width() // 2, cy + 12))

        card_w = 282
        gap = 20
        sx = cx + (950 - (card_w * 3 + gap * 2)) // 2
        sy = cy + 78

        titles = ("1. Dibuja", "2. Rebote", "3. Lanza")
        captions = (
            ("Arrastra con el mouse o cierra", "tu mano derecha para trazar."),
            ("El largo del puente decide", "la fuerza de cada salto."),
            ("Borra con clic derecho o tu mano", "izquierda y pulsa Lanzar."),
        )

        for i in range(3):
            bx = sx + i * (card_w + gap)
            screen.blit(self.how_subcard, (bx, sy))
            tt = render_outlined_text(self.font_subtitle, titles[i], (255, 255, 255), (41, 128, 195), 2)
            screen.blit(tt, (bx + card_w // 2 - tt.get_width() // 2, sy + 14))

            if i == 0:
                self._draw_mini_bridge(screen, (bx + 54, sy + 150), (bx + 228, sy + 114), (48, 205, 138), (210, 255, 232), sprites, with_spring=True)
                hc = sprites.get("cursor_hand_closed")
                pen = sprites.get("cursor_pencil")
                ml = sprites.get("mouse_left")
                arr = sprites.get("ui_arrow_right")
                if hc:
                    screen.blit(hc, (bx + 36, sy + 156))
                if arr:
                    screen.blit(arr, (bx + 122, sy + 162))
                if pen:
                    screen.blit(pen, (bx + 214, sy + 72))
                if ml:
                    screen.blit(ml, (bx + 234, sy + 166))
            elif i == 1:
                tiers = [
                    (sy + 76, 90, (255, 198, 42), (255, 248, 195), "Fuerte"),
                    (sy + 128, 134, (48, 205, 138), (210, 255, 232), "Normal"),
                    (sy + 180, 178, (64, 178, 245), (215, 244, 255), "Suave"),
                ]
                for ty_pos, bw_len, c1, c2, lbl in tiers:
                    self._draw_mini_bridge(screen, (bx + 24, ty_pos), (bx + 24 + bw_len, ty_pos), c1, c2, sprites, with_spring=False)
                    ls = self.font_small.render(lbl, True, (48, 62, 86))
                    screen.blit(ls, (bx + 24 + bw_len + 14, ty_pos - 9))
            else:
                door = sprites.get("door_open")
                bot = sprites.get("bot_green_jump")
                chk = sprites.get("icon_check")
                er = sprites.get("cursor_eraser")
                mr = sprites.get("mouse_right")
                for k in range(1, 9):
                    u = k / 9.0
                    px = bx + 64 + u * 124
                    py = sy + 148 - math.sin(u * math.pi) * 62
                    draw_aa_circle(screen, px, py, 3, (65, 215, 145), (36, 46, 66), 1)
                if bot:
                    sm_bot = pygame.transform.smoothscale(bot, (42, 42))
                    screen.blit(sm_bot, (bx + 44, sy + 124))
                if door:
                    sm_door = pygame.transform.smoothscale(door, (48, 74))
                    screen.blit(sm_door, (bx + 190, sy + 92))
                if chk:
                    draw_aa_circle(screen, bx + 214, sy + 86, 13, (46, 204, 113), (36, 46, 66), 2)
                    sm_chk = pygame.transform.smoothscale(chk, (15, 15))
                    screen.blit(sm_chk, (bx + 207, sy + 79))
                if er:
                    screen.blit(er, (bx + 32, sy + 168))
                if mr:
                    screen.blit(mr, (bx + 76, sy + 174))

            for li, line in enumerate(captions[i]):
                cs = self.font_small.render(line, True, (52, 68, 92))
                screen.blit(cs, (bx + card_w // 2 - cs.get_width() // 2, sy + 228 + li * 22))

        strip_y = sy + 318
        pygame.draw.line(screen, (206, 218, 232), (sx, strip_y - 12), (sx + card_w * 3 + gap * 2, strip_y - 12), 2)
        prompts = [
            ("key_space", "Lanzar"),
            ("key_z", "Deshacer"),
            ("key_e", "Editar"),
            ("key_o", "Fondo"),
            ("key_f", "Espejo"),
        ]
        chip_w, chip_h, chip_gap = 160, 40, 14
        px0 = self.W // 2 - (len(prompts) * chip_w + (len(prompts) - 1) * chip_gap) // 2
        for idx, (pk, label) in enumerate(prompts):
            ix = px0 + idx * (chip_w + chip_gap)
            pygame.draw.rect(screen, (42, 58, 84), (ix, strip_y, chip_w, chip_h), border_radius=12)
            pygame.draw.rect(screen, (28, 38, 58), (ix, strip_y, chip_w, chip_h), 2, border_radius=12)
            ks = sprites.get(pk)
            ls = self.font_small.render(label, True, (245, 250, 255))
            if ks:
                tot_w = ks.get_width() + 8 + ls.get_width()
                kx = ix + (chip_w - tot_w) // 2
                screen.blit(ks, (kx, strip_y + (chip_h - ks.get_height()) // 2))
                screen.blit(ls, (kx + ks.get_width() + 8, strip_y + (chip_h - ls.get_height()) // 2))
            else:
                screen.blit(ls, (ix + (chip_w - ls.get_width()) // 2, strip_y + (chip_h - ls.get_height()) // 2))

        back_btn.draw(screen, self.font_btn, sprites)
        player.draw_cursor_only(screen, sprites, in_playfield=False)

    def draw_level_select(self, screen, sprites, player, level_cards, back_btn, save_mgr):
        bg = sprites.get("bg_meadow")
        if bg:
            screen.blit(bg, (0, 0))
        player.draw_ar_backdrop(screen, "bg_meadow")
        self.ambient.draw(screen, "bg_meadow", sprites)

        cx, cy = (self.W - 940) // 2, 42
        screen.blit(self.lvl_card, (cx, cy))

        hdr = render_outlined_text(
            self.font_title,
            f"NIVELES   ({save_mgr.get_total_stars()}/{save_mgr.get_max_stars()})",
            (255, 255, 255), (36, 46, 66), 3,
        )
        st_spr = sprites.get("ui_star_sm_full")
        tot_w = hdr.get_width() + (30 if st_spr else 0)
        hx = self.W // 2 - tot_w // 2
        screen.blit(hdr, (hx, cy + 12))
        if st_spr:
            screen.blit(st_spr, (hx + hdr.get_width() + 6, cy + 20))

        for card in level_cards:
            st = save_mgr.get_level_stats(card.level_num)
            card.draw(screen, self.font_btn, self.font_small, sprites, stars=st["stars"], best_score=st["best_score"])

        back_btn.draw(screen, self.font_btn, sprites)
        player.draw_cursor_only(screen, sprites, in_playfield=False)

    def draw_camera_select(self, screen, sprites, player, cam_buttons, back_btn):
        bg = sprites.get("bg_meadow")
        if bg:
            screen.blit(bg, (0, 0))
        player.draw_ar_backdrop(screen, "bg_meadow")
        self.ambient.draw(screen, "bg_meadow", sprites)

        cx, cy = (self.W - 880) // 2, 52
        screen.blit(self.cam_card, (cx, cy))

        hdr = render_outlined_text(self.font_title, "CÁMARA", (255, 255, 255), (36, 46, 66), 3)
        screen.blit(hdr, (self.W // 2 - hdr.get_width() // 2, cy + 12))

        px, py, pw, ph = cx + 32, cy + 92, 344, 258
        pygame.draw.rect(screen, (36, 46, 66), (px - 4, py - 4, pw + 8, ph + 8), border_radius=14)
        if player.camera_active and player.camera_surface is not None:
            prev = pygame.transform.smoothscale(player.camera_surface, (pw, ph))
            screen.blit(prev, (px, py))
        else:
            pygame.draw.rect(screen, (216, 228, 240), (px, py, pw, ph), border_radius=10)
            ic = sprites.get("icon_camera")
            if ic:
                big_ic = pygame.transform.smoothscale(ic, (42, 42))
                draw_aa_circle(screen, px + pw // 2, py + ph // 2 - 22, 34, (41, 152, 226), (36, 46, 66), 2)
                screen.blit(big_ic, (px + pw // 2 - 21, py + ph // 2 - 43))
            m1 = self.font_hud.render("Cámara desactivada", True, (52, 68, 92))
            m2 = self.font_small.render("Puedes jugar usando el mouse", True, (86, 106, 134))
            screen.blit(m1, (px + pw // 2 - m1.get_width() // 2, py + ph // 2 + 24))
            screen.blit(m2, (px + pw // 2 - m2.get_width() // 2, py + ph // 2 + 50))

        cam_name = player.get_camera_display_name()
        status_txt = f"Cámara: {cam_name}" if player.camera_active else "Sin cámara activa"
        status = self.font_small.render(status_txt, True, (48, 66, 92))
        screen.blit(status, (px + pw // 2 - status.get_width() // 2, py + ph + 16))

        for b in cam_buttons:
            b.draw(screen, self.font_btn, sprites)
        back_btn.draw(screen, self.font_btn, sprites)

        player.draw_cursor_only(screen, sprites, in_playfield=False)

    def draw_pause_overlay(self, screen, sprites, player, level_title, buttons):
        dim = pygame.Surface((self.W, self.H), pygame.SRCALPHA)
        dim.fill((20, 32, 54, 155))
        screen.blit(dim, (0, 0))

        cx, cy = (self.W - 440) // 2, 152
        screen.blit(self.pause_card, (cx, cy))

        hdr = render_outlined_text(self.font_title, "PAUSA", (255, 255, 255), (36, 46, 66), 3)
        screen.blit(hdr, (self.W // 2 - hdr.get_width() // 2, cy + 12))

        sub = self.font_small.render(level_title, True, (58, 76, 106))
        screen.blit(sub, (self.W // 2 - sub.get_width() // 2, cy + 74))

        for b in buttons:
            b.draw(screen, self.font_btn, sprites)

        player.draw_cursor_only(screen, sprites, in_playfield=False)

    def draw_end_overlay(self, screen, sprites, player, victory, level_num, saved, target, gems,
                         lives, score, stars_earned, is_new_record, reveal_timer, buttons, confetti=None):
        dim = pygame.Surface((self.W, self.H), pygame.SRCALPHA)
        dim.fill((20, 32, 54, 145))
        screen.blit(dim, (0, 0))

        card = self.end_card_win if victory else self.end_card_lose
        cw = card.get_width()
        cx, cy = (self.W - cw) // 2, 116
        screen.blit(card, (cx, cy))

        title = f"¡NIVEL {level_num} SUPERADO!" if victory else "¡INTÉNTALO DE NUEVO!"
        hdr = render_outlined_text(self.font_title, title, (255, 255, 255), (36, 46, 66), 3)
        screen.blit(hdr, (self.W // 2 - hdr.get_width() // 2, cy + 14))

        if victory:
            st_full = sprites.get("ui_star_full")
            st_empty = sprites.get("ui_star_empty")
            for i in range(3):
                unlocked = (i < stars_earned) and (reveal_timer >= 0.18 + i * 0.22)
                spr = st_full if unlocked else st_empty
                if spr:
                    age = max(0.0, reveal_timer - (0.18 + i * 0.22))
                    scale = 1.0 + (0.28 * math.exp(-age * 9.0) * math.sin(age * 16.0)) if unlocked else 1.0
                    s_draw = pygame.transform.rotozoom(spr, 0, scale) if abs(scale - 1.0) > 0.02 else spr
                    sx = self.W // 2 - 96 + i * 96 - s_draw.get_width() // 2
                    sy = cy + 114 - s_draw.get_height() // 2
                    screen.blit(s_draw, (sx, sy))

            s1 = self.font_hud.render(f"Robots: {saved}/{target}   ·   Gemas: {gems}/3   ·   Vidas: {lives}", True, (48, 62, 86))
            screen.blit(s1, (self.W // 2 - s1.get_width() // 2, cy + 162))

            sc_lbl = render_outlined_text(self.font_subtitle, f"{score} puntos", (255, 215, 55), (36, 46, 66), 2)
            screen.blit(sc_lbl, (self.W // 2 - sc_lbl.get_width() // 2, cy + 194))

            if is_new_record:
                rec = render_outlined_text(self.font_small, "¡Nuevo récord!", (65, 235, 140), (36, 46, 66), 2)
                screen.blit(rec, (self.W // 2 - rec.get_width() // 2, cy + 224))
        else:
            s1 = self.font_subtitle.render(f"Robots salvados: {saved} / {target}", True, (48, 62, 86))
            screen.blit(s1, (self.W // 2 - s1.get_width() // 2, cy + 102))
            s2 = self.font_small.render("Puedes ajustar tus puentes sin empezar de cero.", True, (52, 108, 165))
            screen.blit(s2, (self.W // 2 - s2.get_width() // 2, cy + 138))

        for b in buttons:
            b.draw(screen, self.font_btn, sprites)

        if confetti:
            for c in confetti:
                c.draw(screen)

        player.draw_cursor_only(screen, sprites, in_playfield=False)

    def draw_campaign_complete(self, screen, sprites, player, save_mgr, buttons, confetti=None):
        bg = sprites.get("bg_twilight")
        if bg:
            screen.blit(bg, (0, 0))
        player.draw_ar_backdrop(screen, "bg_twilight")
        self.ambient.draw(screen, "bg_twilight", sprites)

        cx, cy = (self.W - 560) // 2, 124
        screen.blit(self.campaign_card, (cx, cy))

        hdr = render_outlined_text(self.font_title, "¡CAMPAÑA COMPLETADA!", (255, 255, 255), (36, 46, 66), 3)
        screen.blit(hdr, (self.W // 2 - hdr.get_width() // 2, cy + 16))

        trophy = sprites.get("icon_trophy")
        if trophy:
            pygame.gfxdraw.filled_circle(screen, self.W // 2, cy + 122, 38, (245, 180, 35))
            pygame.gfxdraw.aacircle(screen, self.W // 2, cy + 122, 38, (36, 46, 66))
            screen.blit(trophy, (self.W // 2 - trophy.get_width() // 2, cy + 122 - trophy.get_height() // 2))

        t1 = self.font_subtitle.render("¡Completaste todos los niveles de HOLO-BRIDGE!", True, (42, 58, 84))
        screen.blit(t1, (self.W // 2 - t1.get_width() // 2, cy + 176))

        tot = save_mgr.get_total_stars()
        mx = save_mgr.get_max_stars()
        t2 = render_outlined_text(self.font_hud_big, f"Estrellas: {tot} / {mx}", (255, 210, 45), (36, 46, 66), 3)
        screen.blit(t2, (self.W // 2 - t2.get_width() // 2, cy + 214))

        for b in buttons:
            b.draw(screen, self.font_btn, sprites)

        if confetti:
            for c in confetti:
                c.draw(screen)

        player.draw_cursor_only(screen, sprites, in_playfield=False)
