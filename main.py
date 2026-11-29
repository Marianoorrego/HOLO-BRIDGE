import os
import sys
import math
import time
import random
import traceback
import pygame

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from save_manager import SaveManager, TOTAL_LEVELS
from player import HandBridgePlayer
from ball import (
    crear_orbe, actualizar_orbes, dibujar_orbes, draw_level_trajectory_preview,
    FloatingText, Shockwave, spawn_particles, spawn_confetti,
)
from level import Level, LEVEL_METADATA
from ui import AudioManager, GameUI, HoloButton, LevelCardButton, IconButton, load_sprites

W, H = 1280, 720


class HoloBridgeGame:
    def __init__(self, start_fullscreen=True, auto_start_camera=True):
        pygame.init()
        self.fullscreen = start_fullscreen
        self.screen = self._create_display(self.fullscreen)
        pygame.display.set_caption("HOLO-BRIDGE")
        self.clock = pygame.time.Clock()

        self.save_mgr = SaveManager(BASE_DIR)
        self.audio = AudioManager(BASE_DIR, start_muted=self.save_mgr.is_muted())
        self.sprites = load_sprites(BASE_DIR, W, H)
        self.ui = GameUI(W, H, BASE_DIR)
        self.player = HandBridgePlayer(W, H, auto_start_camera=auto_start_camera)

        self.state = "MENU"
        self.phase = "PLANNING"
        self._return_state_from_cam = "MENU"
        self.running = True

        self.current_level_num = 1
        self.level = None
        self.plan_timer = 35.0
        self._last_tick_sec = 99

        self.orbes = []
        self.particles = []
        self.shockwaves = []
        self.floating_texts = []
        self.confetti = []

        self.saved_orbs = 0
        self.lives = 5
        self.score = 0
        self.combo = 0
        self.stars_earned = 0
        self.is_new_record = False
        self.end_reveal_timer = 0.0

        self.hitstop_timer = 0.0
        self.shake_timer = 0.0
        self.fade_alpha = 0.0

        self._fade_surf = pygame.Surface((W, H))
        self._fade_surf.fill((20, 32, 54))

        self._build_menus()

    def _create_display(self, fullscreen):
        flags = (pygame.FULLSCREEN | pygame.SCALED) if fullscreen else pygame.SCALED
        try:
            return pygame.display.set_mode((W, H), flags)
        except Exception:
            return pygame.display.set_mode((W, H))

    def toggle_fullscreen(self):
        self.fullscreen = not self.fullscreen
        self.screen = self._create_display(self.fullscreen)

    def set_state(self, new_state, fade=True):
        if new_state == self.state:
            return
        self.state = new_state
        self.player.reset_input_state()
        self.fade_alpha = 180.0 if fade else 0.0
        for btn_group in (
            self.menu_buttons, self.menu_icons, self.level_cards, self.camera_buttons,
            self.pause_buttons, self.victory_buttons, self.gameover_buttons,
            self.campaign_buttons, self.hud_icons, self.plan_toolbar, self.action_toolbar,
            [self.btn_draw_mode_icon, self.back_button],
        ):
            for b in btn_group:
                b.hovered = False

    def _build_menus(self):
        self.menu_buttons = [
            HoloButton(W // 2 - 146, 224, 292, 68, "JUGAR", "PLAY_CAMPAIGN", "green", icon_key="icon_play", hero=True),
            HoloButton(W // 2 - 204, 310, 196, 52, "NIVELES", "LEVEL_SELECT", "blue", icon_key="icon_grid"),
            HoloButton(W // 2 + 8, 310, 196, 52, "CÓMO JUGAR", "HOW_TO_PLAY", "blue", icon_key="icon_question"),
        ]

        mx_r = W - 210
        self.menu_icons = [
            IconButton(mx_r, 16, "icon_camera", "CAMERA_SELECT", "blue", "Cámara"),
            IconButton(mx_r + 50, 16, "icon_audio_on", "TOGGLE_SOUND", "blue", "Sonido"),
            IconButton(mx_r + 100, 16, "icon_fullscreen", "TOGGLE_FS", "blue", "Pantalla completa"),
            IconButton(mx_r + 150, 16, "icon_exit", "QUIT", "red", "Salir"),
        ]

        self.level_cards = []
        card_w, card_h = 432, 74
        gap_x, gap_y = 24, 16
        start_x = (W - (card_w * 2 + gap_x)) // 2
        start_y = 122
        for idx, meta in enumerate(LEVEL_METADATA):
            col = idx % 2
            row = idx // 2
            x = start_x + col * (card_w + gap_x)
            y = start_y + row * (card_h + gap_y)
            self.level_cards.append(
                LevelCardButton(
                    x, y, card_w, card_h, meta["num"], meta["short"],
                    meta["biome"], meta["budget"], meta["style"],
                )
            )

        self.camera_buttons = []
        self._rebuild_camera_buttons()

        self.back_button = HoloButton(W // 2 - 140, 586, 280, 50, "Volver", "BACK_FROM_SUB", "red")

        self.pause_buttons = [
            HoloButton(W // 2 - 150, 260, 300, 50, "Continuar", "RESUME", "green", icon_key="icon_play"),
            HoloButton(W // 2 - 150, 320, 300, 48, "Editar puentes", "EDIT_BRIDGES", "blue", icon_key="icon_wrench"),
            HoloButton(W // 2 - 150, 378, 300, 48, "Cámara", "CAMERA_FROM_PAUSE", "blue", icon_key="icon_camera"),
            HoloButton(W // 2 - 150, 436, 300, 48, "Menú principal", "BACK_MENU", "red", icon_key="icon_home"),
        ]

        self.victory_buttons = [
            HoloButton(W // 2 - 155, 378, 310, 52, "Siguiente nivel", "NEXT_LEVEL", "green", icon_key="icon_play"),
            HoloButton(W // 2 - 155, 440, 310, 48, "Repetir nivel", "EDIT_BRIDGES", "blue", icon_key="icon_restart"),
            HoloButton(W // 2 - 155, 498, 310, 48, "Menú principal", "BACK_MENU", "red", icon_key="icon_home"),
        ]

        self.gameover_buttons = [
            HoloButton(W // 2 - 155, 316, 310, 52, "Editar puentes", "EDIT_BRIDGES", "green", icon_key="icon_wrench"),
            HoloButton(W // 2 - 155, 378, 310, 48, "Empezar de cero", "RETRY", "blue", icon_key="icon_restart"),
            HoloButton(W // 2 - 155, 436, 310, 48, "Menú principal", "BACK_MENU", "red", icon_key="icon_home"),
        ]

        self.campaign_buttons = [
            HoloButton(W // 2 - 155, 396, 310, 50, "Elegir nivel", "LEVEL_SELECT", "green", icon_key="icon_grid"),
            HoloButton(W // 2 - 155, 458, 310, 50, "Menú principal", "BACK_MENU", "blue", icon_key="icon_home"),
        ]

        rx = W - 304
        self.hud_icons = [
            IconButton(rx, 14, "icon_ar", "CYCLE_AR", "blue", "Fondo cámara"),
            IconButton(rx + 48, 14, "icon_mirror", "CAM_FLIP_X", "blue", "Espejo"),
            IconButton(rx + 96, 14, "icon_camera", "CAMERA_FROM_PLAY", "blue", "Cámara"),
            IconButton(rx + 144, 14, "icon_audio_on", "TOGGLE_SOUND", "blue", "Sonido"),
            IconButton(rx + 192, 14, "icon_fullscreen", "TOGGLE_FS", "blue", "Pantalla completa"),
            IconButton(rx + 240, 14, "icon_pause", "PAUSE", "red", "Pausa"),
        ]

        by = H - 56
        total_plan_w = 172 + 12 + 144 + 12 + 132 + 12 + 44
        px0 = W // 2 - total_plan_w // 2
        self.plan_toolbar = [
            HoloButton(px0, by, 172, 46, "LANZAR", "LAUNCH_SIM", "green", icon_key="icon_play"),
            HoloButton(px0 + 184, by + 1, 144, 44, "Deshacer", "UNDO_TRAMP", "blue", icon_key="icon_restart"),
            HoloButton(px0 + 340, by + 1, 132, 44, "Limpiar", "CLEAR_TRAMPS", "red", icon_key="icon_trash"),
        ]
        self.btn_draw_mode_icon = IconButton(px0 + 484, by + 1, "icon_hand_1", "TOGGLE_DRAW_MODE", "blue", "Dibujo con 1 mano")

        total_act_w = 196 + 14 + 148
        ax0 = W // 2 - total_act_w // 2
        self.action_toolbar = [
            HoloButton(ax0, by, 196, 46, "Editar puentes", "EDIT_BRIDGES", "blue", icon_key="icon_wrench"),
            HoloButton(ax0 + 210, by, 148, 46, "+1 Robot", "SPAWN_BOT", "green", icon_key="icon_play"),
        ]

    def _rebuild_camera_buttons(self):
        self.camera_buttons = []
        cx = (W - 880) // 2
        bx = cx + 404
        bw = 442
        y = 142

        mirror_txt = "Activado" if self.player.mirror_x else "Desactivado"
        self.camera_buttons.append(
            HoloButton(bx, y, bw, 46, f"Fondo en juego: {self.player.ar_mode_label}", "CYCLE_AR_MENU", "green")
        )
        y += 54
        self.camera_buttons.append(
            HoloButton(bx, y, bw, 46, f"Efecto espejo: {mirror_txt}", "CAM_FLIP_X_MENU", "blue")
        )
        y += 54
        self.camera_buttons.append(
            HoloButton(bx, y, bw, 46, "Detectar cámara", "CAM_AUTO", "blue")
        )
        y += 54

        cams = self.player.get_available_cameras()
        for list_idx, cam in enumerate(cams[:2]):
            label = str(cam["name"])[:28]
            self.camera_buttons.append(
                HoloButton(bx, y, bw, 46, label, f"CAM_USE_{list_idx}", "blue")
            )
            y += 54

        self.camera_buttons.append(
            HoloButton(bx, y, bw, 44, "Buscar cámaras", "CAM_RESCAN", "blue")
        )
        y += 52
        self.camera_buttons.append(
            HoloButton(bx, y, bw, 44, "Usar solo mouse", "CAM_OFF", "red")
        )

    def _current_play_buttons(self):
        if self.phase == "PLANNING":
            return self.hud_icons + self.plan_toolbar + [self.btn_draw_mode_icon]
        return self.hud_icons + self.action_toolbar

    def start_level(self, num, keep_trampolines=False):
        self.current_level_num = max(1, min(TOTAL_LEVELS, int(num)))
        self.level = Level(self.current_level_num, W, H)
        self.player.set_level_budget(self.level.trampoline_budget, clear_existing=not keep_trampolines)
        self.orbes.clear()
        self.particles.clear()
        self.shockwaves.clear()
        self.floating_texts.clear()
        self.confetti.clear()

        self.phase = "PLANNING"
        self.plan_timer = self.level.plan_time
        self._last_tick_sec = 99
        self.saved_orbs = 0
        self.lives = self.level.max_lives
        self.score = 0
        self.combo = 0
        self.stars_earned = 0
        self.is_new_record = False
        self.end_reveal_timer = 0.0
        self.hitstop_timer = 0.0
        self.shake_timer = 0.0
        self.set_state("PLAYING", fade=not keep_trampolines)

    def edit_level_keep_bridges(self):
        if self.level is None:
            return
        self.start_level(self.current_level_num, keep_trampolines=True)

    def launch_simulation(self, manual=True):
        if self.phase == "ACTION" or self.level is None:
            return
        self.player.cancel_draft()
        self.phase = "ACTION"
        self.audio.play("launch")

        if manual and self.plan_timer > 1.0 and len(self.player.placed_trampolines) > 0:
            speed_bonus = int(self.plan_timer) * 10
            self.score += speed_bonus
            self.floating_texts.append(
                FloatingText(W // 2, 112, f"+{speed_bonus}", (80, 255, 175), life=1.0)
            )

        for sp in self.level.spawners:
            self.shockwaves.append(Shockwave(sp["x"], sp["y"], (255, 225, 75), max_r=95.0, life=0.38, width=5))

    def spawn_manual_orb(self):
        if self.level and self.phase == "ACTION" and len(self.orbes) < 5:
            sp = self.level.spawners[0]
            self.orbes.append(crear_orbe(sp["x"], sp["y"], sp["vx"], sp["vy"], tipo=sp["types"][0]))
            self.level.spawn_timer = self.level.spawn_interval

    def _complete_level(self):
        bonus_lives = self.lives * 150
        bonus_gems = self.level.collected_gems * 100
        bonus_unused = self.player.remaining_trampolines() * 120
        self.score += bonus_lives + bonus_gems + bonus_unused

        if self.level.collected_gems >= 3 and self.lives >= max(1, self.level.max_lives - 1):
            self.stars_earned = 3
        elif self.level.collected_gems >= 2 or self.lives >= self.level.max_lives:
            self.stars_earned = 2
        else:
            self.stars_earned = 1

        self.is_new_record = self.save_mgr.record_victory(
            self.current_level_num, self.stars_earned, self.score, self.level.collected_gems
        )
        self.end_reveal_timer = 0.0
        self.confetti.clear()
        spawn_confetti(self.confetti, W // 2, 220, count=65)
        self.audio.play("level_win")
        self.set_state("VICTORY", fade=False)

    def handle_action(self, action):
        self.audio.play("ui_click")
        if action == "PLAY_CAMPAIGN":
            next_unbeaten = 1
            for i in range(1, TOTAL_LEVELS + 1):
                if not self.save_mgr.get_level_stats(i)["completed"]:
                    next_unbeaten = i
                    break
            self.start_level(next_unbeaten, keep_trampolines=False)
        elif action == "LEVEL_SELECT":
            self._return_state_from_cam = "MENU"
            self.set_state("LEVEL_SELECT")
        elif action == "HOW_TO_PLAY":
            self._return_state_from_cam = "MENU"
            self.set_state("HOW_TO_PLAY")
        elif action == "CAMERA_SELECT":
            self._return_state_from_cam = "MENU"
            self._rebuild_camera_buttons()
            self.set_state("CAMERA_SELECT")
        elif action in ("CAMERA_FROM_PAUSE", "CAMERA_FROM_PLAY"):
            self._return_state_from_cam = "PAUSED" if self.level is not None else "MENU"
            self._rebuild_camera_buttons()
            self.set_state("CAMERA_SELECT")
        elif action == "BACK_FROM_SUB":
            target = self._return_state_from_cam if self.state == "CAMERA_SELECT" else "MENU"
            if target == "PAUSED" and self.level is None:
                target = "MENU"
            self.set_state(target)
        elif action == "CYCLE_AR":
            self.player.cycle_ar_opacity()
        elif action == "CYCLE_AR_MENU":
            self.player.cycle_ar_opacity()
            self._rebuild_camera_buttons()
        elif action == "CAM_FLIP_X_MENU":
            self.player.toggle_mirror_x()
            self._rebuild_camera_buttons()
        elif action == "TOGGLE_DRAW_MODE":
            self.player.toggle_draw_mode()
        elif action == "LAUNCH_SIM":
            self.launch_simulation(manual=True)
        elif action == "UNDO_TRAMP":
            self.player.erase_trampoline_near(None)
        elif action == "CLEAR_TRAMPS":
            if self.player.placed_trampolines:
                self.player.clear_trampolines()
                self.audio.play("erase")
        elif action == "EDIT_BRIDGES":
            self.edit_level_keep_bridges()
        elif action == "SPAWN_BOT":
            self.spawn_manual_orb()
        elif action == "PAUSE":
            if self.state == "PLAYING":
                self.audio.play("pause")
                self.set_state("PAUSED", fade=False)
        elif action == "RESUME":
            if self.state == "PAUSED" and self.level is not None:
                self.set_state("PLAYING", fade=False)
        elif action == "TOGGLE_FS":
            self.toggle_fullscreen()
        elif action == "CAM_FLIP_X":
            self.player.toggle_mirror_x()
        elif action == "CAM_AUTO":
            self.player.auto_detect_camera()
            self._rebuild_camera_buttons()
        elif action == "CAM_RESCAN":
            self.player.rescan_cameras()
            self._rebuild_camera_buttons()
        elif action == "CAM_OFF":
            self.player.disable_camera()
        elif action.startswith("CAM_USE_"):
            list_idx = int(action.split("_")[-1])
            self.player.select_camera_by_index(list_idx)
        elif action == "TOGGLE_SOUND":
            muted = self.audio.toggle_mute()
            self.save_mgr.set_muted(muted)
        elif action == "BACK_MENU":
            self.set_state("MENU")
        elif action == "RETRY":
            self.start_level(self.current_level_num, keep_trampolines=False)
        elif action == "NEXT_LEVEL":
            if self.current_level_num < TOTAL_LEVELS:
                self.start_level(self.current_level_num + 1, keep_trampolines=False)
            else:
                self.confetti.clear()
                spawn_confetti(self.confetti, W // 2, 210, count=80)
                self.set_state("CAMPAIGN_COMPLETE")
        elif action.startswith("LVL_"):
            lvl = int(action.split("_")[1])
            self.start_level(lvl, keep_trampolines=False)
        elif action == "QUIT":
            self.running = False

    def _process_buttons(self, btn_list, dt):
        cursor = self.player.primary_cursor
        click_triggered = self.player.just_pinched
        hovered_btn = None
        for b in btn_list:
            b.hovered = b.rect.collidepoint(cursor[0], cursor[1])
            if b.hovered:
                hovered_btn = b
        dwell_ok = self.player.update_dwell_click(dt, hovered_btn.action_id if hovered_btn else None)
        if hovered_btn is not None and (click_triggered or dwell_ok):
            self.handle_action(hovered_btn.action_id)
            return True
        return False

    def step(self, dt, events, synthetic_hands=None):
        dt = max(1e-4, min(0.033, float(dt)))

        for e in events:
            if e.type == pygame.QUIT:
                self.running = False
                return
            elif e.type == pygame.KEYDOWN:
                if e.key == pygame.K_ESCAPE:
                    if self.state == "MENU":
                        self.running = False
                        return
                    elif self.state == "PLAYING":
                        self.audio.play("pause")
                        self.set_state("PAUSED", fade=False)
                    elif self.state == "PAUSED":
                        self.set_state("PLAYING", fade=False)
                    elif self.state == "CAMERA_SELECT":
                        self.handle_action("BACK_FROM_SUB")
                    else:
                        self.set_state("MENU")
                elif e.key == pygame.K_p and self.state in ("PLAYING", "PAUSED"):
                    if self.state == "PLAYING":
                        self.audio.play("pause")
                        self.set_state("PAUSED", fade=False)
                    else:
                        self.set_state("PLAYING", fade=False)
                elif e.key == pygame.K_F11:
                    self.toggle_fullscreen()
                elif e.key == pygame.K_c:
                    self.player.toggle_camera()
                elif e.key == pygame.K_f:
                    self.player.toggle_mirror_x()
                    if self.state == "CAMERA_SELECT":
                        self._rebuild_camera_buttons()
                elif e.key == pygame.K_v:
                    self.player.toggle_flip_y()
                elif e.key == pygame.K_TAB:
                    self._return_state_from_cam = "PAUSED" if self.state in ("PLAYING", "PAUSED") else "MENU"
                    self._rebuild_camera_buttons()
                    self.set_state("CAMERA_SELECT")
                elif e.key == pygame.K_m:
                    muted = self.audio.toggle_mute()
                    self.save_mgr.set_muted(muted)
                elif self.state == "PLAYING":
                    if e.key == pygame.K_SPACE:
                        if self.phase == "PLANNING":
                            self.launch_simulation(manual=True)
                        else:
                            self.spawn_manual_orb()
                    elif e.key == pygame.K_e:
                        self.edit_level_keep_bridges()
                    elif e.key == pygame.K_r:
                        self.start_level(self.current_level_num, keep_trampolines=False)
                    elif pygame.K_1 <= e.key <= pygame.K_8:
                        self.start_level(e.key - pygame.K_0, keep_trampolines=False)

        if self.fade_alpha > 0:
            self.fade_alpha = max(0.0, self.fade_alpha - 950.0 * dt)

        self.ui.ambient.update(dt)

        active_play_btns = self._current_play_buttons() if self.state == "PLAYING" else []
        cursor_pre = self.player.primary_cursor
        ui_hover_block = False
        if self.state == "PLAYING":
            check_pts = [cursor_pre]
            for ev in events:
                if ev.type == pygame.MOUSEBUTTONDOWN:
                    check_pts.append(ev.pos)
            ui_hover_block = any(
                b.rect.collidepoint(pt[0], pt[1]) for b in active_play_btns for pt in check_pts
            )

        self.player.update(
            dt, events,
            can_draw=(self.state == "PLAYING"),
            ui_hover_block=ui_hover_block,
            level=self.level,
            synthetic_hands=synthetic_hands,
        )

        if self.player.just_stamped_trampoline is not None:
            tr = self.player.just_stamped_trampoline
            mx = (tr["p1"][0] + tr["p2"][0]) * 0.5
            my = (tr["p1"][1] + tr["p2"][1]) * 0.5
            self.audio.play("stamp")
            col = (255, 220, 60) if tr["tier"] == "TURBO" else ((75, 240, 160) if tr["tier"] == "NORMAL" else (110, 210, 255))
            self.shockwaves.append(Shockwave(mx, my, col, max_r=78.0, life=0.32, width=4))
            spawn_particles(self.particles, mx, my, col, count=12, speed=210.0, kind="star")

        if self.player.just_erased_trampoline is not None:
            tr = self.player.just_erased_trampoline
            mx = (tr["p1"][0] + tr["p2"][0]) * 0.5
            my = (tr["p1"][1] + tr["p2"][1]) * 0.5
            self.audio.play("erase")
            self.shockwaves.append(Shockwave(mx, my, (255, 130, 110), max_r=65.0, life=0.28, width=3))

        if self.player.just_denied_reason:
            self.audio.play("denied")
            cx, cy = self.player.primary_cursor
            self.floating_texts.append(FloatingText(cx, cy - 28, self.player.just_denied_reason, (255, 115, 125), life=0.85))

        if self.player.just_pinched:
            self.audio.play("pinch")

        if self.state == "MENU":
            self._process_buttons(self.menu_buttons + self.menu_icons, dt)
        elif self.state == "LEVEL_SELECT":
            self._process_buttons(self.level_cards + [self.back_button], dt)
        elif self.state == "HOW_TO_PLAY":
            self._process_buttons([self.back_button], dt)
        elif self.state == "CAMERA_SELECT":
            self._process_buttons(self.camera_buttons + [self.back_button], dt)
        elif self.state == "PAUSED":
            self._process_buttons(self.pause_buttons, dt)
        elif self.state == "VICTORY":
            self.end_reveal_timer += dt
            for c in self.confetti:
                c.update(dt)
            self.confetti[:] = [c for c in self.confetti if c.life > 0]
            self._process_buttons(self.victory_buttons, dt)
        elif self.state == "GAME_OVER":
            self._process_buttons(self.gameover_buttons, dt)
        elif self.state == "CAMPAIGN_COMPLETE":
            for c in self.confetti:
                c.update(dt)
            self.confetti[:] = [c for c in self.confetti if c.life > 0]
            if len(self.confetti) < 18:
                spawn_confetti(self.confetti, W // 2, 160, count=24)
            self._process_buttons(self.campaign_buttons, dt)
        elif self.state == "PLAYING":
            if self._process_buttons(active_play_btns, dt):
                return

            if self.shake_timer > 0:
                self.shake_timer = max(0.0, self.shake_timer - dt)

            if self.phase == "PLANNING":
                self.plan_timer = max(0.0, self.plan_timer - dt)
                sec_now = int(math.ceil(self.plan_timer))
                if 1 <= sec_now <= 5 and sec_now != self._last_tick_sec:
                    self._last_tick_sec = sec_now
                    self.audio.play("tick")
                self.level.update(
                    dt, self.orbes, self.player, self.particles, self.audio,
                    self.floating_texts, self.shockwaves, phase="PLANNING",
                )
                if self.plan_timer <= 0.0:
                    self.launch_simulation(manual=False)
            else:
                if self.hitstop_timer > 0:
                    self.hitstop_timer = max(0.0, self.hitstop_timer - dt)
                    return

                self.level.update(
                    dt, self.orbes, self.player, self.particles, self.audio,
                    self.floating_texts, self.shockwaves, phase="ACTION",
                )

                bridges = self.player.get_active_bridges(include_draft=False)
                saved, lost, juice = actualizar_orbes(
                    self.orbes, dt, W, H, bridges, self.player, self.level,
                    self.particles, self.audio, self.floating_texts, self.shockwaves,
                )

                self.score += juice["score_delta"]
                self.hitstop_timer = max(self.hitstop_timer, juice["hitstop"])
                self.shake_timer = max(self.shake_timer, juice["shake"])

                if saved > 0:
                    self.saved_orbs += saved
                    self.combo += saved
                    if self.combo >= 2:
                        combo_bonus = 50 * (self.combo - 1)
                        self.score += combo_bonus
                        self.audio.play("combo")
                        gx, gy = self.level.goal_pos
                        self.floating_texts.append(
                            FloatingText(gx, gy - 68, f"¡Combo x{self.combo}! +{combo_bonus}", (255, 220, 60), life=1.15)
                        )
                if lost > 0:
                    self.lives = max(0, self.lives - lost)
                    self.combo = 0

                if self.saved_orbs >= self.level.target_saved:
                    self._complete_level()
                elif self.lives <= 0:
                    self.audio.play("game_over")
                    self.set_state("GAME_OVER", fade=False)

            for p in self.particles:
                p.update(dt)
            self.particles[:] = [p for p in self.particles if p.life > 0]

            for sw in self.shockwaves:
                sw.update(dt)
            self.shockwaves[:] = [sw for sw in self.shockwaves if sw.life > 0]

            for ft in self.floating_texts:
                ft.update(dt)
            self.floating_texts[:] = [ft for ft in self.floating_texts if ft.life > 0]

    def _draw_level_scene(self, ox=0, oy=0, show_live_player=True):
        bg_key = self.level.bg_key if self.level else "bg_meadow"
        bg = self.sprites.get(bg_key) or self.sprites.get("bg_meadow")
        if bg:
            self.screen.blit(bg, (ox, oy))

        self.player.draw_ar_backdrop(self.screen, bg_key)
        self.ui.ambient.draw(self.screen, bg_key, self.sprites)
        self.player.draw_ar_hands_overlay(self.screen)

        if self.level:
            self.level.draw(self.screen, self.sprites, self.ui.font_small, phase=self.phase)

            if self.phase == "PLANNING":
                draw_level_trajectory_preview(self.screen, self.player, self.level, self.sprites, bright=True)
            elif self.player.draft_active:
                draw_level_trajectory_preview(self.screen, self.player, self.level, self.sprites, bright=False)

            if show_live_player:
                self.player.draw(self.screen, self.sprites, self.ui.font_small)

            dibujar_orbes(self.screen, self.orbes, self.sprites, self.ui.font_small)
            for sw in self.shockwaves:
                sw.draw(self.screen, self.sprites)
            for p in self.particles:
                p.draw(self.screen, self.sprites)
            for ft in self.floating_texts:
                ft.draw(self.screen, self.ui.font_hud)

    def render(self):
        if self.state == "MENU":
            self.ui.draw_main_menu(
                self.screen, self.sprites, self.player, self.audio,
                self.menu_buttons, self.menu_icons, self.save_mgr,
            )
        elif self.state == "LEVEL_SELECT":
            self.ui.draw_level_select(self.screen, self.sprites, self.player, self.level_cards, self.back_button, self.save_mgr)
        elif self.state == "HOW_TO_PLAY":
            self.ui.draw_how_to_play(self.screen, self.sprites, self.player, self.back_button)
        elif self.state == "CAMERA_SELECT":
            self.ui.draw_camera_select(self.screen, self.sprites, self.player, self.camera_buttons, self.back_button)
        elif self.state == "PLAYING":
            amp = int(math.ceil(self.shake_timer * 26.0)) if self.shake_timer > 0 else 0
            ox = random.randint(-amp, amp) if amp > 0 else 0
            oy = random.randint(-amp, amp) if amp > 0 else 0
            self._draw_level_scene(ox, oy, show_live_player=True)
            toolbar = self.plan_toolbar if self.phase == "PLANNING" else self.action_toolbar
            self.ui.draw_hud(
                self.screen, self.level, self.phase, self.plan_timer,
                self.saved_orbs, self.lives, self.score, self.combo,
                self.player, self.audio, self.sprites, self.hud_icons, toolbar,
                mode_icon_btn=self.btn_draw_mode_icon,
            )
        elif self.state == "PAUSED":
            self._draw_level_scene(0, 0, show_live_player=False)
            self.ui.draw_pause_overlay(
                self.screen, self.sprites, self.player,
                self.level.title if self.level else "", self.pause_buttons,
            )
        elif self.state == "VICTORY":
            self._draw_level_scene(0, 0, show_live_player=False)
            self.ui.draw_end_overlay(
                self.screen, self.sprites, self.player, True,
                self.current_level_num, self.saved_orbs, self.level.target_saved,
                self.level.collected_gems, self.lives, self.score, self.stars_earned,
                self.is_new_record, self.end_reveal_timer, self.victory_buttons, self.confetti,
            )
        elif self.state == "GAME_OVER":
            self._draw_level_scene(0, 0, show_live_player=False)
            self.ui.draw_end_overlay(
                self.screen, self.sprites, self.player, False,
                self.current_level_num, self.saved_orbs, self.level.target_saved,
                self.level.collected_gems, self.lives, self.score, 0,
                False, 0.0, self.gameover_buttons, None,
            )
        elif self.state == "CAMPAIGN_COMPLETE":
            self.ui.draw_campaign_complete(
                self.screen, self.sprites, self.player, self.save_mgr,
                self.campaign_buttons, self.confetti,
            )

        if self.fade_alpha > 2.0:
            self._fade_surf.set_alpha(int(self.fade_alpha))
            self.screen.blit(self._fade_surf, (0, 0))

    def shutdown(self):
        try:
            self.player.release()
        except Exception:
            pass
        try:
            pygame.quit()
        except Exception:
            pass

    def run(self):
        try:
            while self.running:
                dt = min(0.033, self.clock.tick(60) / 1000.0)
                events = pygame.event.get()
                self.step(dt, events)
                if not self.running:
                    break
                self.render()
                pygame.display.flip()
        finally:
            self.shutdown()


if __name__ == "__main__":
    try:
        game = HoloBridgeGame(start_fullscreen=True)
        game.run()
    except Exception:
        log_path = os.path.join(BASE_DIR, "crash_log.txt")
        with open(log_path, "w", encoding="utf-8") as f:
            f.write(f"Error ({time.strftime('%Y-%m-%d %H:%M:%S')})\n")
            f.write(traceback.format_exc())
        traceback.print_exc()
        sys.exit(1)
