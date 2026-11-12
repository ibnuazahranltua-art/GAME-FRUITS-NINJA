import math
import os
import sys
import time
import pygame

from core.settings import SettingsManager
from core.sound_manager import SoundManager
from core.hand_tracker import HandTracker
from core.database import DatabaseManager
from core.dataexcel import GameDataSaver
from game.solo_game import SoloFruitNinjaGame
from game.multi_game import MultiFruitNinjaGame
from ui.components import (
    FontCache,
    ModernButtonManager,
    HandCursorManager,
    TextInputBox,
    draw_glass_panel,
    truncate_text,
)


class MenuApp:
    def __init__(self):
        pygame.init()
        try:
            pygame.mixer.init()
        except Exception:
            pass

        self.WIDTH, self.HEIGHT = 1280, 720
        self.screen = pygame.display.set_mode((self.WIDTH, self.HEIGHT), pygame.RESIZABLE)
        pygame.display.set_caption("Fruit Ninja")

        self.settings = SettingsManager()
        self.sounds = SoundManager(settings=self.settings)
        self.db = DatabaseManager()
        self.data_saver = GameDataSaver()
        self.hand_tracker = HandTracker(max_hands=1)
        self.btn_mgr = ModernButtonManager()
        self.hand_cursor = HandCursorManager(dwell_time=self.settings.dwell_time)
        self.clock = pygame.time.Clock()

        self.MENU_MUSIC = "assets/sounds/music.mp3"

        self.themes = {
            "kaktus": "assets/themes/1.png",
            "kayu": "assets/themes/2.png",
            "salju": "assets/themes/3.png",
            "sakura": "assets/themes/4.png",
        }
        self.theme_labels = {
            "kaktus": "Gurun Kaktus",
            "kayu": "Dojo Kayu",
            "salju": "Lembah Salju",
            "sakura": "Taman Sakura",
        }
        self.selected_theme = self.settings.selected_theme
        if self.selected_theme not in self.themes:
            self.selected_theme = "kayu"

        self.theme_surfaces_raw = {}
        for name, path in self.themes.items():
            try:
                self.theme_surfaces_raw[name] = pygame.image.load(path).convert()
            except Exception:
                surf = pygame.Surface((1280, 720))
                surf.fill((36, 22, 14))
                self.theme_surfaces_raw[name] = surf

        self.theme_thumbs = {
            name: pygame.transform.smoothscale(surf, (245, 148))
            for name, surf in self.theme_surfaces_raw.items()
        }

        try:
            self.logo_img = pygame.image.load("assets/images2/45.png").convert_alpha()
        except Exception:
            self.logo_img = None

        self._cached_bg_size = None
        self.bg_scaled = None
        self._cached_overlay = None
        menu_bg_candidates = [
            "assets/asset/latarbk.png",
            os.path.join(os.path.dirname(__file__), "..", "assets", "asset", "latarbk.png"),
        ]
        self.menu_bg_raw = None
        for p in menu_bg_candidates:
            if os.path.exists(p):
                try:
                    self.menu_bg_raw = pygame.image.load(p).convert()
                    break
                except Exception as e:
                    print(f"Warning: Gagal memuat {p} ({e})")
        if self.menu_bg_raw is None:
            self.menu_bg_raw = self.theme_surfaces_raw.get("kayu")

        # Latar pembuka (splash screen) dari assets/asset/latarp.png
        self.splash_bg_path = "assets/asset/latarp.png"
        try:
            self.splash_bg_raw = pygame.image.load(self.splash_bg_path).convert()
        except Exception as e:
            print(f"Warning: Gagal memuat {self.splash_bg_path} ({e}), menggunakan latar menu.")
            self.splash_bg_raw = self.menu_bg_raw
        self.splash_shown = False

        self.menu_characters = []
        self._char_scale_cache = {}
        self._init_menu_characters()
        self._init_theme_menu_assets()

        self.current_user = None
        self.last_p2_name = "Rival"
        self.toast_message = None
        self.toast_color = (115, 245, 145)
        self.toast_time = 0.0
        if self.settings.menu_hand_tracking:
            self.hand_tracker.ensure_camera(self.WIDTH, self.HEIGHT)

    def _init_menu_characters(self):
        char_specs = [
            {
                "id": "karakter6",
                "file": "assets/asset/karakter6.png",
                "name": "Sensei Semangka",
                "x_ratio": 0.115,
                "h_ratio": 0.500,
                "z_order": 2,
                "phase": 0.0,
                "glow_color": (110, 245, 130),
            },
            {
                "id": "karakter1",
                "file": "assets/asset/karakter1.png",
                "name": "Master Gutsu",
                "x_ratio": 0.290,
                "h_ratio": 0.400,
                "z_order": 1,
                "phase": 1.1,
                "glow_color": (255, 205, 70),
            },
            {
                "id": "karakter4",
                "file": "assets/asset/karakter4.png",
                "name": "Ninja Pisang",
                "x_ratio": 0.408,
                "h_ratio": 0.300,
                "z_order": 0,
                "phase": 2.2,
                "glow_color": (255, 238, 80),
            },
            {
                "id": "karakter5",
                "file": "assets/asset/karakter5.png",
                "name": "Ninja Jeruk",
                "x_ratio": 0.620,
                "h_ratio": 0.300,
                "z_order": 0,
                "phase": 3.3,
                "glow_color": (255, 165, 50),
            },
            {
                "id": "karakter3",
                "file": "assets/asset/karakter3.png",
                "name": "Ninja Stroberi",
                "x_ratio": 0.755,
                "h_ratio": 0.400,
                "z_order": 1,
                "phase": 4.4,
                "glow_color": (255, 95, 120),
            },
            {
                "id": "karakter2",
                "file": "assets/asset/karakter2.png",
                "name": "Ninja Katsuro",
                "x_ratio": 0.905,
                "h_ratio": 0.500,
                "z_order": 2,
                "phase": 5.5,
                "glow_color": (135, 255, 95),
            },
        ]
        for spec in char_specs:
            try:
                surf = pygame.image.load(spec["file"]).convert_alpha()
                aspect = surf.get_width() / max(1, surf.get_height())
                item = dict(spec)
                item["surf"] = surf
                item["aspect"] = aspect
                item["scale"] = 1.0
                item["lift"] = 0.0
                item["glow"] = 0.0
                self.menu_characters.append(item)
            except Exception as e:
                print(f"Warning: Gagal memuat karakter {spec['file']} ({e})")

    def _get_scaled_char_surface(self, char_id: str, raw_surf: pygame.Surface, w: int, h: int) -> pygame.Surface:
        qw = max(16, (w // 2) * 2)
        qh = max(16, (h // 2) * 2)
        key = (char_id, qw, qh)
        if key not in self._char_scale_cache:
            if len(self._char_scale_cache) > 120:
                self._char_scale_cache.clear()
            self._char_scale_cache[key] = pygame.transform.smoothscale(raw_surf, (qw, qh))
        return self._char_scale_cache[key]

    def _draw_menu_characters(self):
        if not self.menu_characters:
            return

        w, h = self.WIDTH, self.HEIGHT
        now = time.time()
        mouse_pos = pygame.mouse.get_pos()
        hand_pos = self.hand_cursor.pointer_pos if self.settings.menu_hand_tracking else None

        hovered_id = None
        hovered_z = -1

        for c in self.menu_characters:
            base_h = int(h * c["h_ratio"])
            base_w = int(base_h * c["aspect"])
            cx = int(w * c["x_ratio"])
            base_rect = pygame.Rect(0, 0, base_w, base_h)
            base_rect.midbottom = (cx, h + 10)
            hit_rect = base_rect.inflate(-int(base_w * 0.15), -int(base_h * 0.06))

            is_hit = hit_rect.collidepoint(mouse_pos) or (hand_pos is not None and hit_rect.collidepoint(hand_pos))
            if is_hit and c["z_order"] >= hovered_z:
                hovered_id = c["id"]
                hovered_z = c["z_order"]

        for c in self.menu_characters:
            is_hov = c["id"] == hovered_id
            target_scale = 1.13 if is_hov else 1.0
            target_lift = -18.0 if is_hov else 0.0
            target_glow = 1.0 if is_hov else 0.0

            c["scale"] += (target_scale - c["scale"]) * 0.18
            c["lift"] += (target_lift - c["lift"]) * 0.18
            c["glow"] += (target_glow - c["glow"]) * 0.20

        draw_order = sorted(
            self.menu_characters,
            key=lambda item: (1 if item["id"] == hovered_id else 0, item["z_order"]),
        )

        lbl_font = FontCache.get_ui_font(16, bold=True)

        for c in draw_order:
            idle_bob = math.sin(now * 2.3 + c["phase"]) * 3.5
            cur_h = int(h * c["h_ratio"] * c["scale"])
            cur_w = int(cur_h * c["aspect"])
            cx = int(w * c["x_ratio"])
            bottom_y = h + 12 + int(c["lift"] + idle_bob)

            scaled_surf = self._get_scaled_char_surface(c["id"], c["surf"], cur_w, cur_h)
            draw_rect = scaled_surf.get_rect(midbottom=(cx, bottom_y))

            if c["glow"] > 0.03:
                glow_r = int(max(cur_w, cur_h) * 0.48)
                glow_surf = pygame.Surface((glow_r * 2, glow_r * 2), pygame.SRCALPHA)
                g_col = c["glow_color"]
                alpha_outer = int(55 * c["glow"])
                alpha_inner = int(95 * c["glow"])
                pygame.draw.circle(glow_surf, (*g_col, alpha_outer), (glow_r, glow_r), glow_r)
                pygame.draw.circle(glow_surf, (*g_col, alpha_inner), (glow_r, glow_r), int(glow_r * 0.68))
                self.screen.blit(glow_surf, (draw_rect.centerx - glow_r, draw_rect.centery - glow_r + 12))

            self.screen.blit(scaled_surf, draw_rect.topleft)

            if c["glow"] > 0.12:
                badge_alpha = int(255 * min(1.0, c["glow"]))
                txt_s = lbl_font.render(c["name"], True, (255, 245, 210))
                pad_w, pad_h = txt_s.get_width() + 24, txt_s.get_height() + 10
                badge_surf = pygame.Surface((pad_w, pad_h), pygame.SRCALPHA)
                pygame.draw.rect(
                    badge_surf,
                    (28, 18, 10, int(220 * c["glow"])),
                    pygame.Rect(0, 0, pad_w, pad_h),
                    border_radius=12,
                )
                pygame.draw.rect(
                    badge_surf,
                    (*c["glow_color"], badge_alpha),
                    pygame.Rect(0, 0, pad_w, pad_h),
                    width=2,
                    border_radius=12,
                )
                txt_s.set_alpha(badge_alpha)
                badge_surf.blit(txt_s, (12, 5))
                badge_y = max(88, draw_rect.top - pad_h - 6)
                self.screen.blit(badge_surf, (cx - pad_w // 2, badge_y))
    def _init_theme_menu_assets(self):
            """
            Memuat aset khusus halaman Pilih Tema dari assets/asset/:
            - latartema.png sebagai latar belakang halaman pilih tema
            - kaktus.png, kayu.png, salju.png, sakura.png sebagai kartu pilihan tema
            - kembali.png sebagai tombol kembali
            """
            self.theme_bg_path = "assets/asset/latartema.png"
            try:
                self.theme_bg_raw = pygame.image.load(self.theme_bg_path).convert()
            except Exception as e:
                print(f"Warning: Gagal memuat {self.theme_bg_path} ({e}), menggunakan latar menu.")
                self.theme_bg_raw = self.menu_bg_raw
            self._cached_theme_bg_size = None
            self.theme_bg_scaled = None

            # Normalisasi keempat kartu tema pada kanvas standar (336x292) agar ukuran bingkai kayu
            # keempat kartu sejajar sempurna meskipun ada dekorasi salju/bunga/daun di tepi luar.
            self.theme_card_std_size = (336, 292)
            self.theme_card_frame_rel = (28 / 336.0, 20 / 292.0, 280 / 336.0, 263 / 292.0)
            self.theme_card_raw = {}
            self._theme_card_scale_cache = {}
            self._theme_card_hover = {}

            for name in ("kaktus", "kayu", "salju", "sakura"):
                path = f"assets/asset/{name}.png"
                self._theme_card_hover[name] = {
                    "scale": 1.0,
                    "lift": 0.0,
                    "glow": 0.0,
                    "dwell_start": 0.0,
                }
                try:
                    raw = pygame.image.load(path).convert_alpha()
                    rw, rh = raw.get_size()
                    xs = [x for x in range(rw) if raw.get_at((x, rh // 2)).a > 128]
                    ys = [y for y in range(rh) if raw.get_at((rw // 2, y)).a > 128]
                    if xs and ys:
                        fx0, fx1 = min(xs), max(xs)
                        fy0, fy1 = min(ys), max(ys)
                        fw = max(1, fx1 - fx0)
                        fh = max(1, fy1 - fy0)
                        # Koreksi rasio tinggi apabila bingkai kayu sedikit lebih tinggi (mis. salju.png)
                        if abs(fh - 263) > 6 or abs(fw - 280) > 6:
                            scale_x = 280.0 / fw
                            scale_y = 263.0 / fh
                            new_w = max(1, int(round(rw * scale_x)))
                            new_h = max(1, int(round(rh * scale_y)))
                            raw = pygame.transform.smoothscale(raw, (new_w, new_h))
                            fx0 = int(round(fx0 * scale_x))
                            fy0 = int(round(fy0 * scale_y))

                        canvas = pygame.Surface(self.theme_card_std_size, pygame.SRCALPHA)
                        canvas.blit(raw, (28 - fx0, 20 - fy0))
                        self.theme_card_raw[name] = canvas
                    else:
                        bbox = raw.get_bounding_rect(min_alpha=20)
                        self.theme_card_raw[name] = raw.subsurface(bbox).copy()
                except Exception as e:
                    print(f"Warning: Gagal memuat kartu tema {path}: {e}")
                    self.theme_card_raw[name] = None

            # Muat tombol kembali.png dan crop margin transparannya
            self.theme_back_raw = None
            self._theme_back_cache = {}
            self._theme_back_hover = {"scale": 1.0, "lift": 0.0, "glow": 0.0, "dwell_start": 0.0}
            try:
                back_surf = pygame.image.load("assets/asset/kembali.png").convert_alpha()
                bbox = back_surf.get_bounding_rect(min_alpha=20)
                if bbox.width > 0 and bbox.height > 0:
                    self.theme_back_raw = back_surf.subsurface(bbox).copy()
                else:
                    self.theme_back_raw = back_surf
            except Exception as e:
                print(f"Warning: Gagal memuat assets/asset/kembali.png: {e}")

    def show_toast(self, message: str, is_error: bool = False):
        self.toast_message = message
        self.toast_color = (255, 110, 100) if is_error else (120, 250, 150)
        self.toast_time = time.time()

    def blit_scaled_background(self):
        w, h = self.screen.get_size()
        self.WIDTH, self.HEIGHT = w, h
        if self._cached_bg_size != (w, h) or self.bg_scaled is None:
            raw = self.menu_bg_raw if self.menu_bg_raw is not None else self.theme_surfaces_raw.get("kayu")
            if raw is not None:
                self.bg_scaled = pygame.transform.smoothscale(raw, (w, h))
            else:
                self.bg_scaled = pygame.Surface((w, h))
                self.bg_scaled.fill((36, 22, 14))
            self._cached_overlay = pygame.Surface((w, h), pygame.SRCALPHA)
            self._cached_overlay.fill((16, 10, 6, 85))
            self._cached_bg_size = (w, h)

        self.screen.blit(self.bg_scaled, (0, 0))
        self.screen.blit(self._cached_overlay, (0, 0))

    def _update_menu_hand_tracking(self):
        if not self.settings.menu_hand_tracking:
            self.hand_cursor.update_pointer(None)
            return None

        ok, cam_frame = self.hand_tracker.read_frame()
        if not ok or cam_frame is None:
            self.hand_cursor.update_pointer(None)
            return None

        pos = self.hand_tracker.get_single_pointer(
            cam_frame,
            self.WIDTH,
            self.HEIGHT,
            finger_mode=self.settings.finger_mode,
            require_raised=True,
        )
        self.hand_cursor.update_pointer(pos, dwell_time=self.settings.dwell_time)
        return cam_frame

    def _draw_overlay_extras(self, cam_frame, pip_top_left: bool = False):
        if self.settings.menu_hand_tracking and self.settings.show_webcam_pip and cam_frame is not None:
            pip_w, pip_h = 185, 122
            ptr = self.hand_cursor.pointer_pos
            norm_pt = (ptr[0] / self.WIDTH, ptr[1] / self.HEIGHT) if ptr else None
            pip_surf = self.hand_tracker.frame_to_pip_surface(cam_frame, (pip_w, pip_h), norm_pt)
            if pip_top_left:
                pip_rect = pygame.Rect(22, 96, pip_w, pip_h)
            else:
                pip_rect = pygame.Rect(self.WIDTH - pip_w - 22, self.HEIGHT - pip_h - 22, pip_w, pip_h)
            draw_glass_panel(self.screen, pip_rect.inflate(10, 10), border_radius=12, shadow=False)
            self.screen.blit(pip_surf, pip_rect.topleft)

        if self.toast_message:
            if time.time() - self.toast_time < 2.6:
                font = FontCache.get_ui_font(18, bold=True)
                surf = font.render(self.toast_message, True, self.toast_color)
                rect = surf.get_rect(center=(self.WIDTH // 2, self.HEIGHT - 36))
                draw_glass_panel(self.screen, rect.inflate(28, 14), border_radius=12, shadow=False)
                self.screen.blit(surf, rect)
            else:
                self.toast_message = None

        if self.settings.menu_hand_tracking:
            self.hand_cursor.draw_cursor(self.screen)

    def fade_transition(self):
        width, height = self.screen.get_size()
        fade = pygame.Surface((width, height))
        fade.fill((14, 8, 4))
        for alpha in range(0, 210, 40):
            fade.set_alpha(alpha)
            self.screen.blit(fade, (0, 0))
            pygame.display.update()
            pygame.time.delay(10)
    
    def splash_screen(self, duration: float = 6.0):
        """
        Tampilan pembuka menggunakan assets/asset/latarp.png selama 5-7 detik (default 6 detik)
        sebelum masuk ke menu login/input username & password.
        """
        start_time = time.time()
        cached_size = None
        scaled_splash = None

        while True:
            elapsed = time.time() - start_time
            if elapsed >= duration:
                break

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self._shutdown()

            w, h = self.screen.get_size()
            self.WIDTH, self.HEIGHT = w, h
            if cached_size != (w, h) or scaled_splash is None:
                raw = self.splash_bg_raw if self.splash_bg_raw is not None else self.menu_bg_raw
                scaled_splash = pygame.transform.smoothscale(raw, (w, h))
                cached_size = (w, h)

            self.screen.blit(scaled_splash, (0, 0))

            # Efek fade-in halus pada 0.5 detik pertama
            if elapsed < 0.5:
                fade_alpha = int(255 * (1.0 - (elapsed / 0.5)))
                fade_surf = pygame.Surface((w, h))
                fade_surf.fill((10, 6, 4))
                fade_surf.set_alpha(fade_alpha)
                self.screen.blit(fade_surf, (0, 0))

            # Loading progress bar elegan di bagian bawah layar
            progress = min(1.0, elapsed / duration)
            bar_w = min(420, int(w * 0.36))
            bar_h = 10
            bar_x = (w - bar_w) // 2
            bar_y = h - 46

            bar_bg = pygame.Rect(bar_x - 4, bar_y - 4, bar_w + 8, bar_h + 8)
            pygame.draw.rect(self.screen, (28, 16, 8), bar_bg, border_radius=8)
            pygame.draw.rect(self.screen, (195, 150, 75), bar_bg, width=2, border_radius=8)

            fill_w = max(8, int(bar_w * progress))
            fill_rect = pygame.Rect(bar_x, bar_y, fill_w, bar_h)
            pygame.draw.rect(self.screen, (255, 195, 55), fill_rect, border_radius=6)

            lbl_font = FontCache.get_ui_font(15, bold=True)
            lbl_surf = lbl_font.render("Memuat Dojo...", True, (255, 235, 195))
            self.screen.blit(lbl_surf, lbl_surf.get_rect(center=(w // 2, bar_y - 18)))

            pygame.display.flip()
            self.clock.tick(60)

        self.fade_transition()

   
    def auth_menu(self):
        cx, cy = self.WIDTH // 2, self.HEIGHT // 2
        user_box = TextInputBox(pygame.Rect(cx - 190, cy - 55, 380, 50), placeholder="Masukkan nama akun...")
        pass_box = TextInputBox(pygame.Rect(cx - 190, cy + 30, 380, 50), placeholder="Masukkan kata sandi...", is_password=True)
        user_box.active = True

        running = True
        while running:
            mouse_clicked = False
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self._shutdown()
                user_box.handle_event(event)
                pass_box.handle_event(event)
                if event.type == pygame.KEYDOWN and event.key == pygame.K_TAB:
                    user_box.active = not user_box.active
                    pass_box.active = not pass_box.active
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    mouse_clicked = True

            self.blit_scaled_background()
            cam_frame = self._update_menu_hand_tracking()
            cx, cy = self.WIDTH // 2, self.HEIGHT // 2

            card_rect = pygame.Rect(0, 0, 490, 460)
            card_rect.center = (cx, cy)
            draw_glass_panel(self.screen, card_rect, border_radius=24)

            title_font = FontCache.get_title_font(44)
            sub_font = FontCache.get_ui_font(16, bold=False)

            title_s = title_font.render("AKUN DOJO", True, (255, 215, 75))
            self.screen.blit(title_s, title_s.get_rect(center=(cx, card_rect.top + 48)))

            sub_s = sub_font.render("Masuk untuk menyimpan rekor dan peringkat Anda", True, (220, 195, 160))
            self.screen.blit(sub_s, sub_s.get_rect(center=(cx, card_rect.top + 86)))

            user_box.rect.topleft = (cx - 190, card_rect.top + 132)
            pass_box.rect.topleft = (cx - 190, card_rect.top + 218)
            user_box.draw(self.screen, label="Username", hand_cursor=self.hand_cursor)
            pass_box.draw(self.screen, label="Password", hand_cursor=self.hand_cursor)

            btn_y1 = card_rect.top + 295
            login_rect = pygame.Rect(cx - 190, btn_y1, 184, 50)
            reg_rect = pygame.Rect(cx + 6, btn_y1, 184, 50)
            guest_rect = pygame.Rect(cx - 190, btn_y1 + 64, 380, 46)

            if self.btn_mgr.draw_button(
                self.screen,
                "auth_login",
                "Masuk",
                login_rect,
                scheme="primary",
                icon="user",
                font_size=20,
                hand_cursor=self.hand_cursor,
                mouse_clicked_event=mouse_clicked,
            ):
                ok, msg, user_data = self.db.login_user(user_box.text, pass_box.text)
                self.show_toast(msg, is_error=not ok)
                if ok:
                    self.current_user = user_data
                    self.fade_transition()
                    return

            if self.btn_mgr.draw_button(
                self.screen,
                "auth_register",
                "Daftar Baru",
                reg_rect,
                scheme="success",
                icon="user",
                font_size=20,
                hand_cursor=self.hand_cursor,
                mouse_clicked_event=mouse_clicked,
            ):
                ok, msg, user_data = self.db.register_user(user_box.text, pass_box.text)
                self.show_toast(msg, is_error=not ok)
                if ok:
                    self.current_user = user_data
                    self.fade_transition()
                    return

            if self.btn_mgr.draw_button(
                self.screen,
                "auth_guest",
                "Main Tanpa Akun",
                guest_rect,
                scheme="dark",
                icon="play",
                font_size=19,
                hand_cursor=self.hand_cursor,
                mouse_clicked_event=mouse_clicked,
            ):
                self.current_user = {"id": None, "username": "Tamu", "is_guest": True}
                self.fade_transition()
                return

            self._draw_overlay_extras(cam_frame)
            pygame.display.flip()
            self.clock.tick(60)

    def main_menu(self):
        self.sounds.play_music(self.MENU_MUSIC)
        if not self.splash_shown:
                    self.splash_shown = True
                    self.splash_screen(duration=6.0)            
        if self.current_user is None:
            self.auth_menu()
        running = True
        while running:
            mouse_clicked = False
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self._shutdown()
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    mouse_clicked = True

            self.blit_scaled_background()
            cam_frame = self._update_menu_hand_tracking()
            w, h = self.WIDTH, self.HEIGHT
            cx = w // 2

            # 1. Bar Kiri Atas: Badge Profil Ringkas + Tombol Ikon Ganti Akun
            stats = self.db.get_user_stats(self.current_user)
            prof_rect = pygame.Rect(22, 20, 235, 62)
            draw_glass_panel(self.screen, prof_rect, border_radius=16)

            u_font = FontCache.get_ui_font(18, bold=True)
            s_font = FontCache.get_ui_font(15, bold=False)
            uname_disp = truncate_text(u_font, self.current_user["username"], 145)
            self.screen.blit(u_font.render(uname_disp, True, (255, 225, 95)), (prof_rect.x + 16, prof_rect.y + 8))
            self.screen.blit(
                s_font.render(f"Rekor: {stats['highscore']}   •   {stats['total_games']}x main", True, (225, 195, 155)),
                (prof_rect.x + 16, prof_rect.y + 34),
            )

            if self.btn_mgr.draw_icon_button(
                self.screen,
                "icon_switch_user",
                "user",
                pygame.Rect(prof_rect.right + 10, 23, 56, 56),
                scheme="dark",
                tooltip="Ganti Akun",
                hand_cursor=self.hand_cursor,
                mouse_clicked_event=mouse_clicked,
            ):
                self.fade_transition()
                self.auth_menu()

            # 2. Bar Kanan Atas: Tombol Ikon Navigasi (Leaderboard, Tema, Pengaturan, Keluar)
            icon_size = 56
            icon_gap = 14
            right_start = w - 22 - icon_size

            if self.btn_mgr.draw_icon_button(
                self.screen,
                "icon_exit",
                "exit",
                pygame.Rect(right_start, 22, icon_size, icon_size),
                scheme="dark",
                tooltip="Keluar",
                hand_cursor=self.hand_cursor,
                mouse_clicked_event=mouse_clicked,
            ):
                self._shutdown()

            if self.btn_mgr.draw_icon_button(
                self.screen,
                "icon_settings",
                "settings",
                pygame.Rect(right_start - (icon_size + icon_gap), 22, icon_size, icon_size),
                scheme="dark",
                tooltip="Pengaturan",
                hand_cursor=self.hand_cursor,
                mouse_clicked_event=mouse_clicked,
            ):
                self.fade_transition()
                self.settings_menu()

            if self.btn_mgr.draw_icon_button(
                self.screen,
                "icon_theme",
                "theme",
                pygame.Rect(right_start - (icon_size + icon_gap) * 2, 22, icon_size, icon_size),
                scheme="dark",
                tooltip="Tema Arena",
                hand_cursor=self.hand_cursor,
                mouse_clicked_event=mouse_clicked,
            ):
                self.fade_transition()
                self.theme_menu()

            if self.btn_mgr.draw_icon_button(
                self.screen,
                "icon_leaderboard",
                "trophy",
                pygame.Rect(right_start - (icon_size + icon_gap) * 3, 22, icon_size, icon_size),
                scheme="dark",
                tooltip="Peringkat",
                hand_cursor=self.hand_cursor,
                mouse_clicked_event=mouse_clicked,
            ):
                self.fade_transition()
                self.leaderboard_menu()

            # 4. Dua Kartu Mode Utama di Tengah (Main Solo & Duel Multi)
            card_w, card_h = 315, 212
            card_y = max(205, int(h * 0.295))
            solo_card = pygame.Rect(cx - card_w - 22, card_y, card_w, card_h)
            multi_card = pygame.Rect(cx + 22, card_y, card_w, card_h)

            draw_glass_panel(self.screen, solo_card, border_radius=22)
            draw_glass_panel(self.screen, multi_card, border_radius=22)

            mode_title_font = FontCache.get_title_font(32)
            mode_desc_font = FontCache.get_ui_font(15, bold=False)

            # Kartu Solo
            s_t = mode_title_font.render("MODE SOLO", True, (255, 215, 75))
            self.screen.blit(s_t, s_t.get_rect(center=(solo_card.centerx, solo_card.top + 38)))
            s_d1 = mode_desc_font.render("Tebas buah yang melambung,", True, (225, 200, 165))
            s_d2 = mode_desc_font.render("raih combo & hindari bom!", True, (225, 200, 165))
            self.screen.blit(s_d1, s_d1.get_rect(center=(solo_card.centerx, solo_card.top + 78)))
            self.screen.blit(s_d2, s_d2.get_rect(center=(solo_card.centerx, solo_card.top + 102)))

            if self.btn_mgr.draw_button(
                self.screen,
                "main_start_solo",
                "MAIN SOLO",
                pygame.Rect(solo_card.left + 28, solo_card.bottom - 70, card_w - 56, 52),
                scheme="primary",
                icon="solo",
                font_size=23,
                use_title_font=True,
                hand_cursor=self.hand_cursor,
                mouse_clicked_event=mouse_clicked,
            ):
                self.fade_transition()
                game = SoloFruitNinjaGame(
                    background_path=self.themes[self.selected_theme],
                    screen=self.screen,
                    settings=self.settings,
                    sounds=self.sounds,
                    hand_tracker=self.hand_tracker,
                    db=self.db,
                    current_user=self.current_user,
                )
                result = game.run()
                pygame.display.set_caption("Fruit Ninja")
                self.sounds.play_music(self.MENU_MUSIC)
                if result == "exit":
                    self._shutdown()
                elif result == "leaderboard":
                    self.leaderboard_menu()

            # Kartu Duel Multi
            m_t = mode_title_font.render("DUEL MULTI", True, (255, 215, 75))
            self.screen.blit(m_t, m_t.get_rect(center=(multi_card.centerx, multi_card.top + 38)))
            m_d1 = mode_desc_font.render("2 Pemain dalam 1 kamera,", True, (225, 200, 165))
            m_d2 = mode_desc_font.render("adu ketangkasan sisi kiri vs kanan!", True, (225, 200, 165))
            self.screen.blit(m_d1, m_d1.get_rect(center=(multi_card.centerx, multi_card.top + 78)))
            self.screen.blit(m_d2, m_d2.get_rect(center=(multi_card.centerx, multi_card.top + 102)))

            if self.btn_mgr.draw_button(
                self.screen,
                "main_start_multi",
                "DUEL MULTI",
                pygame.Rect(multi_card.left + 28, multi_card.bottom - 70, card_w - 56, 52),
                scheme="info",
                icon="multi",
                font_size=23,
                use_title_font=True,
                hand_cursor=self.hand_cursor,
                mouse_clicked_event=mouse_clicked,
            ):
                self.fade_transition()
                self.multi_setup_menu()

            # 4. Karakter 1-6 di Bagian Bawah Latar Menu Utama dengan Efek Hover Smooth
            self._draw_menu_characters()

            self._draw_overlay_extras(cam_frame, pip_top_left=True)
            pygame.display.flip()
            self.clock.tick(38)

    def multi_setup_menu(self):
        """
        Modal persiapan singkat sebelum Multiplayer dimulai agar Player 2 memiliki nama/identitas.
        """
        cx, cy = self.WIDTH // 2, self.HEIGHT // 2
        p1_name = self.current_user.get("username", "Ninja 1") if self.current_user else "Ninja 1"
        if p1_name in ("Guest", "Tamu", ""):
            p1_name = "Ninja 1"

        p2_box = TextInputBox(pygame.Rect(cx + 35, cy - 25, 290, 48), placeholder="Ketik nama Pemain 2...")
        p2_box.text = self.last_p2_name
        p2_box.active = True

        existing_users = self.db.get_registered_usernames(exclude_username=p1_name, limit=4)

        running = True
        while running:
            mouse_clicked = False
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self._shutdown()
                if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                    return
                p2_box.handle_event(event)
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    mouse_clicked = True

            self.blit_scaled_background()
            cam_frame = self._update_menu_hand_tracking()
            cx, cy = self.WIDTH // 2, self.HEIGHT // 2

            panel_rect = pygame.Rect(0, 0, 760, 450)
            panel_rect.center = (cx, cy)
            draw_glass_panel(self.screen, panel_rect, border_radius=24)

            title_font = FontCache.get_title_font(44)
            title = title_font.render("PERSIAPAN DUEL", True, (255, 215, 75))
            self.screen.blit(title, title.get_rect(center=(cx, panel_rect.top + 48)))

            # Kotak Pemain 1 (Kiri)
            p1_card = pygame.Rect(panel_rect.left + 38, panel_rect.top + 95, 305, 235)
            p2_card = pygame.Rect(panel_rect.right - 343, panel_rect.top + 95, 305, 235)
            pygame.draw.rect(self.screen, (48, 30, 18), p1_card, border_radius=18)
            pygame.draw.rect(self.screen, (175, 130, 70), p1_card, width=2, border_radius=18)
            pygame.draw.rect(self.screen, (48, 30, 18), p2_card, border_radius=18)
            pygame.draw.rect(self.screen, (175, 130, 70), p2_card, width=2, border_radius=18)

            vs_font = FontCache.get_title_font(34)
            vs_s = vs_font.render("VS", True, (240, 95, 45))
            self.screen.blit(vs_s, vs_s.get_rect(center=(cx, p1_card.centery)))

            h_font = FontCache.get_ui_font(18, bold=True)
            name_font = FontCache.get_title_font(32)
            sub_font = FontCache.get_ui_font(15, bold=False)

            self.screen.blit(h_font.render("PEMAIN 1 • SISI KIRI", True, (215, 180, 130)), (p1_card.x + 22, p1_card.y + 18))
            p1_disp = truncate_text(name_font, p1_name, p1_card.width - 40)
            self.screen.blit(name_font.render(p1_disp, True, (255, 225, 85)), (p1_card.x + 22, p1_card.y + 72))
            self.screen.blit(sub_font.render("Menggunakan akun aktif saat ini", True, (185, 160, 130)), (p1_card.x + 22, p1_card.y + 125))

            # Kotak Pemain 2 (Kanan)
            self.screen.blit(h_font.render("PEMAIN 2 • SISI KANAN", True, (215, 180, 130)), (p2_card.x + 22, p2_card.y + 18))
            p2_box.rect = pygame.Rect(p2_card.x + 20, p2_card.y + 56, p2_card.width - 40, 46)
            p2_box.draw(self.screen, hand_cursor=self.hand_cursor)

            if existing_users:
                self.screen.blit(sub_font.render("Atau pilih akun terdaftar:", True, (200, 175, 140)), (p2_card.x + 22, p2_card.y + 114))
                pill_w = (p2_card.width - 50) // 2
                for idx, uname in enumerate(existing_users[:4]):
                    col = idx % 2
                    row = idx // 2
                    px = p2_card.x + 20 + col * (pill_w + 10)
                    py = p2_card.y + 142 + row * 40
                    u_short = truncate_text(sub_font, uname, pill_w - 16)
                    if self.btn_mgr.draw_button(
                        self.screen,
                        f"pick_p2_{uname}",
                        u_short,
                        pygame.Rect(px, py, pill_w, 34),
                        scheme="info" if p2_box.text.lower() == uname.lower() else "dark",
                        font_size=15,
                        hand_cursor=self.hand_cursor,
                        mouse_clicked_event=mouse_clicked,
                        border_radius=10,
                    ):
                        p2_box.text = uname

            btn_y = panel_rect.bottom - 74
            if self.btn_mgr.draw_button(
                self.screen,
                "duel_back",
                "Batal",
                pygame.Rect(cx - 240, btn_y, 170, 52),
                scheme="dark",
                icon="back",
                font_size=20,
                hand_cursor=self.hand_cursor,
                mouse_clicked_event=mouse_clicked,
            ):
                return

            if self.btn_mgr.draw_button(
                self.screen,
                "duel_start",
                "MULAI DUEL",
                pygame.Rect(cx - 50, btn_y, 290, 52),
                scheme="primary",
                icon="multi",
                font_size=24,
                use_title_font=True,
                hand_cursor=self.hand_cursor,
                mouse_clicked_event=mouse_clicked,
            ):
                chosen_p2 = p2_box.text.strip() if p2_box.text.strip() else "Rival"
                self.last_p2_name = chosen_p2
                self.fade_transition()
                game = MultiFruitNinjaGame(
                    background_path=self.themes[self.selected_theme],
                    screen=self.screen,
                    settings=self.settings,
                    sounds=self.sounds,
                    hand_tracker=self.hand_tracker,
                    db=self.db,
                    current_user=self.current_user,
                    p2_name=chosen_p2,
                )
                result = game.run()
                pygame.display.set_caption("Fruit Ninja")
                self.sounds.play_music(self.MENU_MUSIC)
                if result == "exit":
                    self._shutdown()
                elif result == "leaderboard":
                    self.leaderboard_menu()
                return

            self._draw_overlay_extras(cam_frame)
            pygame.display.flip()
            self.clock.tick(60)

    def settings_menu(self):
        dwell_presets = [0.8, 1.2, 1.6]
        running = True

        while running:
            mouse_clicked = False
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self._shutdown()
                if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                    return
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    mouse_clicked = True

            self.blit_scaled_background()
            cam_frame = self._update_menu_hand_tracking()
            w, h = self.WIDTH, self.HEIGHT
            cx = w // 2

            panel_rect = pygame.Rect(cx - 410, 52, 820, 600)
            draw_glass_panel(self.screen, panel_rect, border_radius=24)

            title_font = FontCache.get_title_font(44)
            title = title_font.render("PENGATURAN", True, (255, 215, 75))
            self.screen.blit(title, title.get_rect(center=(cx, panel_rect.top + 48)))

            lbl_font = FontCache.get_ui_font(21, bold=True)
            sub_font = FontCache.get_ui_font(15, bold=False)

            items = [
                ("Musik Latar", "Putar musik latar selama di menu dan arena", "toggle", "set_bgm", self.settings.bgm_enabled),
                ("Efek Suara", "Suara tebasan pedang, kombo, dan ledakan bom", "toggle", "set_sfx", self.settings.sfx_enabled),
                ("Gesture Jari", "Bagian tangan yang dilacak kamera sebagai pedang", "cycle", "set_finger", f"<  {self.settings.get_finger_label()}  >"),
                ("Navigasi Tangan di Menu", "Gunakan gerakan tangan sejak di menu awal", "toggle", "set_menu_hand", self.settings.menu_hand_tracking),
                ("Waktu Tahan Klik", "Durasi menahan jari pada tombol menu", "cycle", "set_dwell", f"<  {self.settings.dwell_time:.1f} Detik  >"),
                ("Layar Kamera Mini", "Tampilkan pratinjau kamera di sudut kanan bawah", "toggle", "set_pip", self.settings.show_webcam_pip),
            ]

            start_y = panel_rect.top + 98
            row_h = 70

            for i, (title_str, desc_str, kind, btn_id, val) in enumerate(items):
                ry = start_y + i * row_h
                row_bg = pygame.Rect(panel_rect.left + 36, ry, panel_rect.width - 72, 60)
                pygame.draw.rect(self.screen, (52, 32, 20), row_bg, border_radius=14)
                pygame.draw.rect(self.screen, (125, 88, 52), row_bg, width=1, border_radius=14)

                self.screen.blit(lbl_font.render(title_str, True, (250, 240, 225)), (row_bg.left + 20, row_bg.top + 7))
                self.screen.blit(sub_font.render(desc_str, True, (205, 175, 140)), (row_bg.left + 20, row_bg.top + 34))

                if kind == "toggle":
                    sw_rect = pygame.Rect(row_bg.right - 125, row_bg.top + 10, 105, 40)
                    if self.btn_mgr.draw_toggle_switch(
                        self.screen,
                        btn_id,
                        bool(val),
                        sw_rect,
                        hand_cursor=self.hand_cursor,
                        mouse_clicked_event=mouse_clicked,
                    ):
                        if btn_id == "set_bgm":
                            self.settings.bgm_enabled = not self.settings.bgm_enabled
                            self.sounds.sync_with_settings()
                        elif btn_id == "set_sfx":
                            self.settings.sfx_enabled = not self.settings.sfx_enabled
                            self.sounds.sync_with_settings()
                        elif btn_id == "set_menu_hand":
                            self.settings.menu_hand_tracking = not self.settings.menu_hand_tracking
                            if self.settings.menu_hand_tracking:
                                self.hand_tracker.ensure_camera(self.WIDTH, self.HEIGHT)
                        elif btn_id == "set_pip":
                            self.settings.show_webcam_pip = not self.settings.show_webcam_pip
                else:
                    cyc_rect = pygame.Rect(row_bg.right - 220, row_bg.top + 8, 200, 44)
                    if self.btn_mgr.draw_button(
                        self.screen,
                        btn_id,
                        str(val),
                        cyc_rect,
                        scheme="primary" if btn_id == "set_finger" else "info",
                        font_size=18,
                        hand_cursor=self.hand_cursor,
                        mouse_clicked_event=mouse_clicked,
                        border_radius=12,
                    ):
                        if btn_id == "set_finger":
                            self.settings.cycle_finger_mode(1)
                        elif btn_id == "set_dwell":
                            curr = round(self.settings.dwell_time, 1)
                            idx = dwell_presets.index(curr) if curr in dwell_presets else 1
                            self.settings.dwell_time = dwell_presets[(idx + 1) % len(dwell_presets)]

            back_rect = pygame.Rect(cx - 130, panel_rect.bottom - 66, 260, 48)
            if self.btn_mgr.draw_button(
                self.screen,
                "settings_back",
                "Kembali",
                back_rect,
                scheme="dark",
                icon="back",
                font_size=20,
                hand_cursor=self.hand_cursor,
                mouse_clicked_event=mouse_clicked,
            ):
                self.fade_transition()
                return

            self._draw_overlay_extras(cam_frame)
            pygame.display.flip()
            self.clock.tick(60)

    def leaderboard_menu(self):
        active_tab = "solo"
        running = True

        while running:
            mouse_clicked = False
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self._shutdown()
                if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                    return
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    mouse_clicked = True

            self.blit_scaled_background()
            cam_frame = self._update_menu_hand_tracking()
            w, h = self.WIDTH, self.HEIGHT
            cx = w // 2

            panel_rect = pygame.Rect(cx - 460, 45, 920, 615)
            draw_glass_panel(self.screen, panel_rect, border_radius=24)

            title_font = FontCache.get_title_font(44)
            title = title_font.render("PAPAN PERINGKAT", True, (255, 215, 75))
            self.screen.blit(title, title.get_rect(center=(cx, panel_rect.top + 44)))

            # Tombol Ikon Export Excel di Pojok Kanan Atas Panel Leaderboard
            export_rect = pygame.Rect(panel_rect.right - 74, panel_rect.top + 22, 48, 48)
            if self.btn_mgr.draw_icon_button(
                self.screen,
                "lb_export_excel",
                "save",
                export_rect,
                scheme="success",
                tooltip="Ekspor ke Excel",
                hand_cursor=self.hand_cursor,
                mouse_clicked_event=mouse_clicked,
            ):
                solo_rows = self.db.get_solo_leaderboard(limit=50)
                for r in solo_rows:
                    self.data_saver.save_solo(r["highscore"], 0, r["max_level"], username=r["username"])
                self.show_toast("Data peringkat berhasil diekspor ke game_data.xlsx!")

            # Tab Selector Tanpa Tanda Kurung
            tab_w, tab_h = 240, 44
            tab_y = panel_rect.top + 84
            if self.btn_mgr.draw_button(
                self.screen,
                "tab_solo",
                "MODE SOLO",
                pygame.Rect(cx - tab_w - 10, tab_y, tab_w, tab_h),
                scheme="primary" if active_tab == "solo" else "dark",
                icon="trophy",
                font_size=18,
                hand_cursor=self.hand_cursor,
                mouse_clicked_event=mouse_clicked,
            ):
                active_tab = "solo"

            if self.btn_mgr.draw_button(
                self.screen,
                "tab_multi",
                "DUEL MULTI",
                pygame.Rect(cx + 10, tab_y, tab_w, tab_h),
                scheme="info" if active_tab == "multi" else "dark",
                icon="multi",
                font_size=18,
                hand_cursor=self.hand_cursor,
                mouse_clicked_event=mouse_clicked,
            ):
                active_tab = "multi"

            head_font = FontCache.get_ui_font(17, bold=True)
            row_font = FontCache.get_ui_font(17, bold=False)
            table_top = tab_y + 58
            table_left = panel_rect.left + 36
            table_w = panel_rect.width - 72  # 848 px

            head_rect = pygame.Rect(table_left, table_top, table_w, 38)
            pygame.draw.rect(self.screen, (72, 46, 26), head_rect, border_radius=10)
            pygame.draw.rect(self.screen, (165, 122, 68), head_rect, width=1, border_radius=10)

            if active_tab == "solo":
                # Semua offset + lebar kolom dijamin <= 835px sehingga tidak pernah keluar garis!
                cols = [
                    ("RANK", 22, 65),
                    ("NAMA PEMAIN", 105, 220),
                    ("SKOR TERTINGGI", 345, 150),
                    ("LEVEL", 520, 85),
                    ("MAIN", 620, 75),
                    ("WAKTU", 715, 118),
                ]
                for col_name, ox, _ in cols:
                    s = head_font.render(col_name, True, (255, 220, 95))
                    self.screen.blit(s, (table_left + ox, table_top + 7))

                rows = self.db.get_solo_leaderboard(limit=9)
                if not rows:
                    empty_s = head_font.render("Belum ada rekor tercatat. Ayo mulai bermain!", True, (220, 195, 160))
                    self.screen.blit(empty_s, empty_s.get_rect(center=(cx, table_top + 180)))
                else:
                    for idx, r in enumerate(rows):
                        ry = table_top + 44 + idx * 38
                        is_me = self.current_user and r["username"].lower() == self.current_user["username"].lower()
                        bg_c = (68, 82, 46) if is_me else ((52, 34, 20) if idx % 2 == 0 else (42, 26, 15))
                        pygame.draw.rect(self.screen, bg_c, pygame.Rect(table_left, ry, table_w, 34), border_radius=8)

                        txt_col = (255, 225, 85) if r["rank"] <= 3 else (245, 235, 220)
                        date_short = str(r["last_played"])[:10]

                        vals = [
                            (f"#{r['rank']}", 22, 65),
                            (str(r["username"]), 105, 220),
                            (str(r["highscore"]), 385, 110),
                            (f"Lv.{r['max_level']}", 525, 80),
                            (f"{r['total_games']}x", 628, 70),
                            (date_short, 715, 118),
                        ]
                        for val_str, ox, max_w in vals:
                            safe_str = truncate_text(row_font, val_str, max_w)
                            self.screen.blit(row_font.render(safe_str, True, txt_col), (table_left + ox, ry + 5))
            else:
                cols = [
                    ("RANK", 22, 65),
                    ("PERTANDINGAN", 105, 245),
                    ("SKOR AKHIR", 370, 145),
                    ("PEMENANG", 535, 160),
                    ("WAKTU", 715, 118),
                ]
                for col_name, ox, _ in cols:
                    s = head_font.render(col_name, True, (255, 220, 95))
                    self.screen.blit(s, (table_left + ox, table_top + 7))

                rows = self.db.get_multi_leaderboard(limit=9)
                if not rows:
                    empty_s = head_font.render("Belum ada riwayat duel Multiplayer.", True, (220, 195, 160))
                    self.screen.blit(empty_s, empty_s.get_rect(center=(cx, table_top + 180)))
                else:
                    for idx, r in enumerate(rows):
                        ry = table_top + 44 + idx * 38
                        bg_c = (52, 34, 20) if idx % 2 == 0 else (42, 26, 15)
                        pygame.draw.rect(self.screen, bg_c, pygame.Rect(table_left, ry, table_w, 34), border_radius=8)
                        txt_col = (255, 225, 85) if r["rank"] <= 3 else (245, 235, 220)
                        date_short = str(r["played_at"])[:10]

                        vals = [
                            (f"#{r['rank']}", 22, 65),
                            (f"{r['p1_name']} vs {r['p2_name']}", 105, 245),
                            (f"{r['p1_score']} - {r['p2_score']}", 385, 130),
                            (str(r["winner"]), 535, 160),
                            (date_short, 715, 118),
                        ]
                        for val_str, ox, max_w in vals:
                            safe_str = truncate_text(row_font, val_str, max_w)
                            self.screen.blit(row_font.render(safe_str, True, txt_col), (table_left + ox, ry + 5))

            back_rect = pygame.Rect(cx - 130, panel_rect.bottom - 64, 260, 48)
            if self.btn_mgr.draw_button(
                self.screen,
                "lb_back",
                "Kembali",
                back_rect,
                scheme="dark",
                icon="back",
                font_size=20,
                hand_cursor=self.hand_cursor,
                mouse_clicked_event=mouse_clicked,
            ):
                self.fade_transition()
                return

            self._draw_overlay_extras(cam_frame)
            pygame.display.flip()
            self.clock.tick(60)

    def theme_menu(self):
            if not hasattr(self, "_cached_theme_bg_size") or not hasattr(self, "theme_card_raw"):
                self._init_theme_menu_assets()
            running = True
            while running:
                mouse_clicked = False
                for event in pygame.event.get():
                    if event.type == pygame.QUIT:
                        self._shutdown()
                    if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                        self.fade_transition()
                        return
                    if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                        mouse_clicked = True

                # 1. Render latar belakang latartema.png
                w, h = self.screen.get_size()
                self.WIDTH, self.HEIGHT = w, h
                if self._cached_theme_bg_size != (w, h) or self.theme_bg_scaled is None:
                    raw_bg = self.theme_bg_raw if self.theme_bg_raw is not None else self.menu_bg_raw
                    self.theme_bg_scaled = pygame.transform.smoothscale(raw_bg, (w, h))
                    self._cached_theme_bg_size = (w, h)
                self.screen.blit(self.theme_bg_scaled, (0, 0))

                cam_frame = self._update_menu_hand_tracking()
                cx = w // 2
                now = time.time()

                mouse_pos = pygame.mouse.get_pos()
                hand_pos = (
                    self.hand_cursor.pointer_pos
                    if (self.settings.menu_hand_tracking and self.hand_cursor and self.hand_cursor.active)
                    else None
                )

                # 2. Susunan 4 Kartu Tema (kaktus.png, kayu.png, salju.png, sakura.png)
                theme_order = ["kaktus", "kayu", "salju", "sakura"]
                num_themes = len(theme_order)

                # Ukuran proporsional terhadap layar (mengikuti komposisi contoh gambar)
                base_frame_w = max(210, min(268, int(w * 0.198)))
                std_w, std_h = self.theme_card_std_size
                rx, ry, rw, rh = self.theme_card_frame_rel
                base_card_w = int(round(base_frame_w / rw))
                base_card_h = int(round(base_card_w * (std_h / std_w)))
                base_frame_h = int(round(base_card_h * rh))

                gap = max(16, min(30, int(w * 0.020)))
                total_frames_w = num_themes * base_frame_w + (num_themes - 1) * gap
                start_frame_x = (w - total_frames_w) // 2
                card_center_y = int(h * 0.515)

                for idx, name in enumerate(theme_order):
                    state = self._theme_card_hover[name]
                    is_selected = name == self.selected_theme

                    slot_cx = start_frame_x + idx * (base_frame_w + gap) + base_frame_w // 2
                    slot_cy = card_center_y

                    hit_rect = pygame.Rect(0, 0, base_frame_w, base_frame_h + 26)
                    hit_rect.center = (slot_cx, slot_cy + 8)

                    mouse_over = hit_rect.collidepoint(mouse_pos)
                    hand_over = hand_pos is not None and hit_rect.collidepoint(hand_pos)
                    is_hovered = mouse_over or hand_over

                    # Smooth LERP untuk hover dan seleksi aktif
                    target_scale = 1.055 if is_hovered else (1.02 if is_selected else 1.0)
                    target_lift = -9.0 if is_hovered else (-3.0 if is_selected else 0.0)
                    target_glow = 1.0 if (is_selected or is_hovered) else 0.0
                    lerp_speed = 0.20

                    state["scale"] += (target_scale - state["scale"]) * lerp_speed
                    state["lift"] += (target_lift - state["lift"]) * lerp_speed
                    state["glow"] += (target_glow - state["glow"]) * lerp_speed

                    cur_w = max(64, int(round(base_card_w * state["scale"])))
                    cur_h = max(64, int(round(base_card_h * state["scale"])))
                    draw_cy = int(round(slot_cy + state["lift"]))

                    # Posisi kanvas kartu dan posisi bingkai kayu inti (frame_rect)
                    card_rect = pygame.Rect(0, 0, cur_w, cur_h)
                    # Agar pusat bingkai kayu tepat di (slot_cx, draw_cy)
                    frame_w = int(round(cur_w * rw))
                    frame_h = int(round(cur_h * rh))
                    frame_rect = pygame.Rect(0, 0, frame_w, frame_h)
                    frame_rect.center = (slot_cx, draw_cy)
                    card_rect.left = frame_rect.left - int(round(cur_w * rx))
                    card_rect.top = frame_rect.top - int(round(cur_h * ry))

                    # A. Efek Pendaran Cahaya Emas Menyala di Belakang Kartu Saat Aktif
                    if is_selected:
                        pulse = 0.86 + 0.14 * math.sin(now * 4.2)
                        pad = 34
                        glow_surf = pygame.Surface((frame_w + pad * 2, frame_h + pad * 2), pygame.SRCALPHA)
                        for expand, alpha, col in (
                            (26, int(52 * pulse), (255, 175, 15)),
                            (19, int(88 * pulse), (255, 195, 30)),
                            (12, int(130 * pulse), (255, 215, 55)),
                            (6, int(180 * pulse), (255, 235, 110)),
                        ):
                            g_rect = pygame.Rect(
                                pad - expand,
                                pad - expand,
                                frame_w + expand * 2,
                                frame_h + expand * 2,
                            )
                            pygame.draw.rect(glow_surf, (*col, alpha), g_rect, border_radius=26 + expand // 2)
                        self.screen.blit(glow_surf, (frame_rect.left - pad, frame_rect.top - pad))
                    elif state["glow"] > 0.04:
                        # Efek glow halus saat kartu belum dipilih tetapi di-hover
                        pad = 20
                        glow_surf = pygame.Surface((frame_w + pad * 2, frame_h + pad * 2), pygame.SRCALPHA)
                        g_rect = pygame.Rect(pad - 8, pad - 8, frame_w + 16, frame_h + 16)
                        pygame.draw.rect(
                            glow_surf,
                            (255, 210, 80, int(70 * state["glow"])),
                            g_rect,
                            border_radius=26,
                        )
                        self.screen.blit(glow_surf, (frame_rect.left - pad, frame_rect.top - pad))

                    # B. Render Gambar Kartu Tema (kaktus.png, kayu.png, salju.png, sakura.png)
                    raw_card = self.theme_card_raw.get(name)
                    if raw_card is not None:
                        cache_key = (name, cur_w, cur_h)
                        if cache_key not in self._theme_card_scale_cache:
                            if len(self._theme_card_scale_cache) > 64:
                                self._theme_card_scale_cache.clear()
                            self._theme_card_scale_cache[cache_key] = pygame.transform.smoothscale(
                                raw_card, (cur_w, cur_h)
                            )
                        self.screen.blit(self._theme_card_scale_cache[cache_key], card_rect.topleft)

                    # C. Garis Bingkai Keliling Emas Menyala Saat Tema Aktif (seperti contoh gambar)
                    if is_selected:
                        pulse = 0.88 + 0.12 * math.sin(now * 4.2)
                        rim_pad = 16
                        rim_surf = pygame.Surface((frame_w + rim_pad * 2, frame_h + rim_pad * 2), pygame.SRCALPHA)
                        base_r = pygame.Rect(rim_pad, rim_pad, frame_w, frame_h)

                        # Pendaran luar bingkai emas
                        pygame.draw.rect(
                            rim_surf,
                            (255, 185, 20, int(135 * pulse)),
                            base_r.inflate(10, 10),
                            width=7,
                            border_radius=26,
                        )
                        # Garis utama emas menyala mengelilingi kartu
                        pygame.draw.rect(
                            rim_surf,
                            (255, 215, 45, 255),
                            base_r.inflate(4, 4),
                            width=5,
                            border_radius=24,
                        )
                        # Inti cahaya kuning-putih keemasan
                        pygame.draw.rect(
                            rim_surf,
                            (255, 250, 180, int(245 * pulse)),
                            base_r.inflate(2, 2),
                            width=2,
                            border_radius=23,
                        )
                        self.screen.blit(rim_surf, (frame_rect.left - rim_pad, frame_rect.top - rim_pad))

                    # D. Indikator Lingkaran Bawah (Centang Emas Menyala saat Aktif / Lingkaran Cokelat saat Nonaktif)
                    badge_cx = frame_rect.centerx
                    badge_cy = frame_rect.bottom - 1
                    if is_selected:
                        badge_r = max(16, int(round(frame_w * 0.072)))
                        glow_r = badge_r + 12
                        b_glow = pygame.Surface((glow_r * 2, glow_r * 2), pygame.SRCALPHA)
                        pygame.draw.circle(b_glow, (255, 195, 25, 115), (glow_r, glow_r), glow_r)
                        pygame.draw.circle(b_glow, (255, 225, 80, 175), (glow_r, glow_r), badge_r + 5)
                        self.screen.blit(b_glow, (badge_cx - glow_r, badge_cy - glow_r))

                        pygame.draw.circle(self.screen, (135, 80, 12), (badge_cx, badge_cy + 2), badge_r + 2)
                        pygame.draw.circle(self.screen, (235, 162, 22), (badge_cx, badge_cy), badge_r)
                        pygame.draw.circle(self.screen, (255, 205, 48), (badge_cx, badge_cy), badge_r - 3)
                        pygame.draw.circle(self.screen, (255, 246, 165), (badge_cx, badge_cy), badge_r, width=3)

                        # Ikon centang (✓) di dalam bulatan emas
                        ck_pts = [
                            (badge_cx - int(badge_r * 0.38), badge_cy + int(badge_r * 0.02)),
                            (badge_cx - int(badge_r * 0.08), badge_cy + int(badge_r * 0.34)),
                            (badge_cx + int(badge_r * 0.42), badge_cy - int(badge_r * 0.30)),
                        ]
                        pygame.draw.lines(self.screen, (120, 68, 8), False, [(x, y + 2) for x, y in ck_pts], 4)
                        pygame.draw.lines(self.screen, (255, 250, 205), False, ck_pts, 4)
                    else:
                        badge_r = max(14, int(round(frame_w * 0.062)))
                        pygame.draw.circle(self.screen, (36, 20, 11), (badge_cx, badge_cy + 2), badge_r + 2)
                        pygame.draw.circle(self.screen, (72, 44, 25), (badge_cx, badge_cy), badge_r)
                        pygame.draw.circle(self.screen, (52, 31, 17), (badge_cx, badge_cy), badge_r - 4)
                        rim_c = (195, 148, 88) if is_hovered else (148, 104, 62)
                        pygame.draw.circle(self.screen, rim_c, (badge_cx, badge_cy), badge_r, width=2)

                    # E. Interaksi Klik Mouse & Dwell Hand-Tracking untuk Memilih Tema
                    card_clicked = mouse_over and mouse_clicked
                    if hand_over:
                        if state["dwell_start"] == 0.0:
                            state["dwell_start"] = now
                        elapsed = now - state["dwell_start"]
                        dwell_need = max(0.4, getattr(self.settings, "dwell_time", 1.0))
                        progress = min(1.0, elapsed / dwell_need)
                        arc_rect = pygame.Rect(slot_cx - 28, draw_cy - 28, 56, 56)
                        pygame.draw.arc(
                            self.screen,
                            (255, 235, 110),
                            arc_rect,
                            math.pi / 2,
                            math.pi / 2 + progress * math.pi * 2,
                            5,
                        )
                        if progress >= 1.0:
                            state["dwell_start"] = 0.0
                            card_clicked = True
                    else:
                        state["dwell_start"] = 0.0

                    if card_clicked and self.selected_theme != name:
                        self.selected_theme = name
                        self.settings.selected_theme = name
                        if hasattr(self.sounds, "play_button"):
                            self.sounds.play_button()

                # 3. Tombol Kembali (menggunakan assets/asset/kembali.png)
                back_cy = int(h * 0.865)
                if self.theme_back_raw is not None:
                    b_state = self._theme_back_hover
                    bw_raw, bh_raw = self.theme_back_raw.get_size()
                    base_back_w = max(230, min(305, int(w * 0.225)))
                    base_back_h = int(round(base_back_w * (bh_raw / bw_raw)))

                    back_hit = pygame.Rect(0, 0, base_back_w, base_back_h)
                    back_hit.center = (cx, back_cy)

                    b_mouse_over = back_hit.collidepoint(mouse_pos)
                    b_hand_over = hand_pos is not None and back_hit.collidepoint(hand_pos)
                    b_hovered = b_mouse_over or b_hand_over

                    t_scale = 1.07 if b_hovered else 1.0
                    t_lift = -5.0 if b_hovered else 0.0
                    t_glow = 1.0 if b_hovered else 0.0
                    b_state["scale"] += (t_scale - b_state["scale"]) * 0.22
                    b_state["lift"] += (t_lift - b_state["lift"]) * 0.22
                    b_state["glow"] += (t_glow - b_state["glow"]) * 0.22

                    cur_bw = max(64, int(round(base_back_w * b_state["scale"])))
                    cur_bh = max(24, int(round(base_back_h * b_state["scale"])))
                    draw_bcy = int(round(back_cy + b_state["lift"]))

                    if b_state["glow"] > 0.04:
                        g_surf = pygame.Surface((cur_bw + 24, cur_bh + 24), pygame.SRCALPHA)
                        pygame.draw.rect(
                            g_surf,
                            (255, 205, 65, int(75 * b_state["glow"])),
                            pygame.Rect(8, 8, cur_bw + 8, cur_bh + 8),
                            border_radius=(cur_bh + 8) // 2,
                        )
                        self.screen.blit(g_surf, (cx - (cur_bw + 24) // 2, draw_bcy - (cur_bh + 24) // 2))

                    b_key = (cur_bw, cur_bh)
                    if b_key not in self._theme_back_cache:
                        if len(self._theme_back_cache) > 24:
                            self._theme_back_cache.clear()
                        self._theme_back_cache[b_key] = pygame.transform.smoothscale(self.theme_back_raw, b_key)
                    b_surf = self._theme_back_cache[b_key]
                    self.screen.blit(b_surf, b_surf.get_rect(center=(cx, draw_bcy)))

                    back_clicked = b_mouse_over and mouse_clicked
                    if b_hand_over:
                        if b_state["dwell_start"] == 0.0:
                            b_state["dwell_start"] = now
                        elapsed = now - b_state["dwell_start"]
                        dwell_need = max(0.4, getattr(self.settings, "dwell_time", 1.0))
                        progress = min(1.0, elapsed / dwell_need)
                        arc_rect = pygame.Rect(cx - 24, draw_bcy - 24, 48, 48)
                        pygame.draw.arc(
                            self.screen,
                            (255, 235, 110),
                            arc_rect,
                            math.pi / 2,
                            math.pi / 2 + progress * math.pi * 2,
                            5,
                        )
                        if progress >= 1.0:
                            b_state["dwell_start"] = 0.0
                            back_clicked = True
                    else:
                        b_state["dwell_start"] = 0.0

                    if back_clicked:
                        self.fade_transition()
                        return
                else:
                    back_rect = pygame.Rect(cx - 130, back_cy - 26, 260, 52)
                    if self.btn_mgr.draw_button(
                        self.screen,
                        "theme_back",
                        "Kembali",
                        back_rect,
                        scheme="dark",
                        icon="back",
                        font_size=21,
                        hand_cursor=self.hand_cursor,
                        mouse_clicked_event=mouse_clicked,
                    ):
                        self.fade_transition()
                        return

                self._draw_overlay_extras(cam_frame)
                pygame.display.flip()
                self.clock.tick(60)
    def _shutdown(self):
        self.hand_tracker.close()
        pygame.quit()
        sys.exit()
