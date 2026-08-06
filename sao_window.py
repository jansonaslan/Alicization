import math
import struct
import sys
import threading
import time
from datetime import datetime

import cv2
import mediapipe as mp
import pygame
import pyttsx3
import speech_recognition as sr

WINDOW_W, WINDOW_H = 1280, 720
FPS = 30

CYAN = (255, 205, 100)
CYAN_BRIGHT = (255, 232, 150)
PANEL = (14, 10, 20)
PANEL_TRANSPARENT = (10, 8, 14, 195)
TITLE = (255, 190, 70)
TEXT = (235, 235, 215)
RED = (255, 90, 90)

PINCH_DIST = 0.08
TAP_SPEED = 0.02
SWIPE_DIST = 90

DETAIL_CONTENT = {
    "Sacred Arts": ["Flossecration", "Radiant Essence", "Dendrosphere", "Crystolysis", "Elemental Gathering"],
    "Fluctlight": ["Synch Status: 99%", "Priority: HIGH", "Memory: Stable", "Overflow: None"],
    "Radiant": ["Essence Lv: MAX", "Absorption Rate 7.3k/s", "Regeneration: On"],
    "Flossecration": ["Area: Wide", "Object: Flora", "Range: 12.0m", "Cost: 45"],
    "Dendrosphere": ["Terrain: All", "Radius: 8.0m", "Cost: 60"],
    "System Log": ["CONSOLE INITIALIZED", "FLUCTLIGHT SYNC OK", "ELEMENTAL CORE ACTIVE", "GODDESS STACIA MODE", "PRIORITY: HIGH"],
}

CONSOLE_LINES = [
    "> SYSTEM CONSOLE v4.2",
    "> FLUCTLIGHT SYNC ............ OK",
    "> ELEMENTAL CORE ......... ACTIVE",
    "> SACRED ART ............ AVAILABLE",
    "> PRIORITY ................... HIGH",
    "> CURSOR ..................... READY",
]


class SaoWindow:
    def __init__(self, x, y, w, h, title="SYSTEM CONSOLE", mode="console", content=None):
        self.x, self.y = x, y
        self.w, self.h = w, h
        self.title = title
        self.mode = mode
        self.content = content or []
        self.dragging = False
        self.menu = ["Sacred Arts", "Fluctlight", "Radiant", "Flossecration", "Dendrosphere", "System Log"]
        self.selected = 0
        self.detail = None
        self.anim = 0.0
        self.open_target = True
        self.hovered = False
        self.level = 3

    def set_open(self, open_):
        self.open_target = open_

    def update(self, dt):
        diff = self.open_target - self.anim
        self.anim += diff * min(1.0, dt * 7.0)
        if abs(diff) < 0.005:
            self.anim = self.open_target

    @property
    def visible(self):
        return self.anim > 0.01

    def contains(self, px, py):
        return self.x <= px <= self.x + self.w and self.y <= py <= self.y + self.h

    def close_button_rect(self):
        return pygame.Rect(self.x + self.w - 44, self.y + 12, 32, 32)

    def menu_rect(self, i):
        return pygame.Rect(self.x + 16, self.y + 56 + i * 38, 150, 32)

    def menu_hit(self, px, py):
        if self.mode != "console":
            return -1
        for i in range(len(self.menu)):
            if self.menu_rect(i).collidepoint(px, py):
                return i
        return -1

    def move_to(self, nx, ny):
        self.x = max(10, min(nx, WINDOW_W - self.w - 10))
        self.y = max(10, min(ny, WINDOW_H - self.h - 10))

    def draw_glow(self, surf, gx, gy, ease):
        for r, a in [(3, 20), (2, 45), (1, 90)]:
            glow = pygame.Surface((self.w + 2 * r, self.h + 2 * r), pygame.SRCALPHA)
            pygame.draw.rect(glow, (*CYAN, int(a * ease)), glow.get_rect(), width=r, border_radius=18)
            surf.blit(glow, (gx - r, gy - r))

    def draw(self, surf):
        if self.anim <= 0.01:
            return
        ease = 1 - (1 - self.anim) ** 3
        dy = int(self.y - (1 - ease) * 90)
        self.draw_glow(surf, self.x, dy, ease)
        self.draw_glow(surf, self.x, dy + 3, ease)

        canvas = pygame.Surface((self.w, self.h), pygame.SRCALPHA)
        pygame.draw.rect(canvas, PANEL_TRANSPARENT, canvas.get_rect(), border_radius=10)
        pygame.draw.rect(canvas, (*CYAN, 200), canvas.get_rect(), width=2, border_radius=10)
        pygame.draw.rect(canvas, (*TITLE, 120), (4, 4, self.w - 8, self.h - 8), width=1, border_radius=8)

        if self.hovered:
            hl = pygame.Surface((self.w + 8, self.h + 8), pygame.SRCALPHA)
            pygame.draw.rect(hl, (*CYAN_BRIGHT, 150), hl.get_rect(), width=2, border_radius=13)
            surf.blit(hl, (self.x - 4, dy - 4))
            pygame.draw.rect(canvas, (*CYAN_BRIGHT, 200), canvas.get_rect(), width=3, border_radius=10)

        self._corner_ornaments(canvas, self.w, self.h)

        small = pygame.font.SysFont("consolas", 18)
        tiny = pygame.font.SysFont("consolas", 14)

        header = small.render(self.title, True, (*CYAN_BRIGHT, 255))
        canvas.blit(header, (18, 14))
        pygame.draw.line(canvas, (*TITLE, 180), (18, 40), (self.w - 18, 40), 1)

        close = pygame.Rect(self.w - 40, 10, 26, 26)
        pygame.draw.rect(canvas, (*RED, 180), close, border_radius=5)
        pygame.draw.rect(canvas, TEXT, close, width=1, border_radius=5)
        cx, cy = close.centerx, close.centery
        pygame.draw.line(canvas, TEXT, (cx - 6, cy - 6), (cx + 6, cy + 6), 2)
        pygame.draw.line(canvas, TEXT, (cx + 6, cy - 6), (cx - 6, cy + 6), 2)

        if self.mode == "console":
            self._draw_console(canvas, tiny)
        else:
            self._draw_sub(canvas, tiny)

        canvas.set_alpha(int(255 * ease))
        surf.blit(canvas, (self.x, dy), special_flags=pygame.BLEND_ALPHA_SDL2)

    def _draw_console(self, canvas, tiny):
        font = pygame.font.SysFont("consolas", 16, bold=True)
        for i, item in enumerate(self.menu):
            btn = self.menu_rect(i)
            lx, ly, lw, lh = btn.x - self.x, btn.y - self.y, btn.w, btn.h
            if i == self.selected:
                pygame.draw.rect(canvas, (*TITLE, 120), (lx, ly, lw, lh), border_radius=6)
                pygame.draw.rect(canvas, CYAN_BRIGHT, (lx, ly, lw, lh), width=2, border_radius=6)
                render = font.render(item, True, (15, 12, 6))
            else:
                pygame.draw.rect(canvas, (255, 255, 255, 18), (lx, ly, lw, lh), border_radius=6)
                pygame.draw.rect(canvas, (*CYAN, 150), (lx, ly, lw, lh), width=1, border_radius=6)
                render = font.render(item, True, TEXT)
            canvas.blit(render, (lx + 10, ly + 8))

        px, py = 188, 52
        console_h = self.h - py - 10
        console = pygame.Rect(px - 6, py - 6, self.w - px - 8, console_h)
        pygame.draw.rect(canvas, (0, 0, 0, 120), console, border_radius=6)
        pygame.draw.rect(canvas, (*CYAN, 120), console, width=1, border_radius=6)

        blink = (pygame.time.get_ticks() // 500) % 2 == 0
        for i, line in enumerate(CONSOLE_LINES):
            col = CYAN if i % 2 == 0 else TEXT
            canvas.blit(tiny.render(line, True, col), (px, py + i * 21))
        cmd_y = py + len(CONSOLE_LINES) * 21 + 4
        canvas.blit(tiny.render("> " + ("_" if blink else " "), True, CYAN_BRIGHT), (px, cmd_y))

        foot = tiny.render("TWO-FINGER SWIPE DOWN TO CLOSE", True, (*CYAN, 220))
        canvas.blit(foot, (18, self.h - 26))

    def _draw_sub(self, canvas, tiny):
        px, py = 18, 56
        if self.mode == "stats":
            font = pygame.font.SysFont("consolas", 22, bold=True)
            canvas.blit(font.render("KIRITO", True, TEXT), (px, py))
            canvas.blit(tiny.render("LV.81  UNDERWORLD", True, CYAN), (px, py + 30))
            hp = self.content[0] if self.content else 0.82
            mp = self.content[1] if len(self.content) > 1 else 0.36
            canvas.blit(tiny.render("HP", True, CYAN), (px, py + 56))
            self._bar(canvas, px + 30, py + 56, self.w - px - 40, 14, hp, (30, 230, 120))
            canvas.blit(tiny.render("MP", True, CYAN), (px, py + 80))
            self._bar(canvas, px + 30, py + 80, self.w - px - 40, 14, mp, (60, 150, 255))
            canvas.blit(tiny.render("FLUCTLIGHT 99%", True, TEXT), (px, py + 108))
            canvas.blit(tiny.render("PRIORITY HIGH", True, TEXT), (px, py + 130))
        elif self.mode == "clock":
            now = datetime.now()
            big = pygame.font.SysFont("consolas", 42, bold=True).render(now.strftime("%H:%M:%S"), True, CYAN_BRIGHT)
            canvas.blit(big, (px, py))
            canvas.blit(tiny.render(now.strftime("%Y-%m-%d"), True, TEXT), (px, py + 70))
            canvas.blit(tiny.render("UNDERWORLD DAY 354", True, CYAN), (px, py + 94))
        elif self.mode == "gauge":
            for i, (label, val, color) in enumerate(self.content):
                canvas.blit(tiny.render(label, True, CYAN), (px, py + i * 36))
                self._bar(canvas, px + 96, py + i * 36, self.w - px - 110, 14, val, color)
        elif self.mode == "pain":
            lvlfont = pygame.font.SysFont("consolas", 30, bold=True).render("LEVEL %d" % self.level, True, CYAN_BRIGHT)
            canvas.blit(lvlfont, (px, py))
            canvas.blit(tiny.render("PAIN ABSORPTION SKILL", True, TEXT), (px, py + 44))
            cw, ch, gap = 42, 22, 8
            for i in range(10):
                cxx = px + (i % 5) * (cw + gap)
                cyy = py + 72 + (i // 5) * (ch + gap)
                cell = pygame.Rect(cxx, cyy, cw, ch)
                if i + 1 <= self.level:
                    pygame.draw.rect(canvas, (*CYAN, 200), cell, border_radius=4)
                    pygame.draw.rect(canvas, CYAN_BRIGHT, cell, width=1, border_radius=4)
                elif i + 1 == self.level + 1:
                    pygame.draw.rect(canvas, (255, 255, 255, 30), cell, border_radius=4)
                    pygame.draw.rect(canvas, (*TITLE, 220), cell, width=2, border_radius=4)
                else:
                    pygame.draw.rect(canvas, (255, 255, 255, 12), cell, border_radius=4)
                    pygame.draw.rect(canvas, (*CYAN, 80), cell, width=1, border_radius=4)
            for i in range(self.level):
                canvas.blit(tiny.render("OK", True, (10, 15, 5)), (px + (i % 5) * (cw + gap) + 9, py + 72 + (i // 5) * (ch + gap) + 3))
            canvas.blit(tiny.render("SAY: 'CHANGE TO LEVEL N'", True, CYAN), (px, py + 130))
        else:
            font = pygame.font.SysFont("consolas", 15)
            for i, line in enumerate(self.content):
                col = CYAN_BRIGHT if i == 0 else TEXT
                canvas.blit(font.render("> " + line, True, col), (px, py + i * 26))

    def _corner_ornaments(self, canvas, w, h):
        for cx, cy, sx, sy in [(8, 8, 1, 1), (w - 8, 8, -1, 1), (8, h - 8, 1, -1), (w - 8, h - 8, -1, -1)]:
            pygame.draw.line(canvas, (*TITLE, 200), (cx, cy), (cx + 14 * sx, cy), 2)
            pygame.draw.line(canvas, (*TITLE, 200), (cx, cy), (cx, cy + 14 * sy), 2)

    def draw_detail(self, surf):
        if self.anim <= 0.01 or self.detail is None:
            return
        ease = 1 - (1 - self.anim) ** 3
        dw, dh = 320, 300
        dx = self.x + self.w + 30
        dy = self.y + 60
        ox = int((1 - ease) * 60)
        for r, a in [(3, 20), (2, 45), (1, 90)]:
            glow = pygame.Surface((dw + 2 * r, dh + 2 * r), pygame.SRCALPHA)
            pygame.draw.rect(glow, (*CYAN, int(a * ease)), glow.get_rect(), width=r, border_radius=16)
            surf.blit(glow, (dx + ox - r, dy - r))

        canvas = pygame.Surface((dw, dh), pygame.SRCALPHA)
        pygame.draw.rect(canvas, PANEL_TRANSPARENT, canvas.get_rect(), border_radius=10)
        pygame.draw.rect(canvas, (*CYAN, 200), canvas.get_rect(), width=2, border_radius=10)
        pygame.draw.line(canvas, (*TITLE, 220), (14, 42), (dw - 14, 42), 1)
        surftitle = pygame.font.SysFont("consolas", 22, bold=True).render(self.detail, True, CYAN_BRIGHT)
        canvas.blit(surftitle, (16, 12))
        for i, item in enumerate(DETAIL_CONTENT.get(self.detail, [])):
            row = pygame.font.SysFont("consolas", 20).render("  " + item, True, TEXT)
            canvas.blit(row, (16, 54 + i * 30))
        canvas.set_alpha(int(255 * ease))
        surf.blit(canvas, (dx + ox, dy), special_flags=pygame.BLEND_ALPHA_SDL2)

    def _bar(self, surf, x, y, w, h, frac, color):
        bg = pygame.Surface((w, h), pygame.SRCALPHA)
        pygame.draw.rect(bg, (255, 255, 255, 60), bg.get_rect(), border_radius=6)
        surf.blit(bg, (x, y))
        fill_w = int(w * frac)
        if fill_w > 0:
            fg = pygame.Surface((fill_w, h), pygame.SRCALPHA)
            pygame.draw.rect(fg, (*color, 210), fg.get_rect(), border_radius=6)
            surf.blit(fg, (x, y))
        pygame.draw.rect(surf, (*CYAN, 200), (x, y, w, h), 1, border_radius=6)


def hand_geometry(hand):
    lm = hand.landmark
    idx_tip = lm[8]
    mid_tip = lm[12]
    thumb_tip = lm[4]
    pinching = _dist(thumb_tip, mid_tip) < PINCH_DIST
    index_pos = (int(idx_tip.x * WINDOW_W), int(idx_tip.y * WINDOW_H))
    grab_pos = (int(mid_tip.x * WINDOW_W), int(mid_tip.y * WINDOW_H))
    fingers_extended = (
        _extended(hand, (8, 6)) + _extended(hand, (12, 10))
        + _extended(hand, (16, 14)) + _extended(hand, (20, 18))
    )
    pointer = bool(_extended(hand, (8, 6))) and not _extended(hand, (12, 10))
    return index_pos, grab_pos, pinching, fingers_extended, pointer


def _dist(a, b):
    return math.hypot(a.x - b.x, a.y - b.y)


def _extended(hand, tip_pip):
    tip_i, pip_i = tip_pip
    tip, pip = hand.landmark[tip_i], hand.landmark[pip_i]
    return int(tip.y < pip.y)


class VoiceController(threading.Thread):
    def __init__(self):
        super().__init__(daemon=True)
        self.recognizer = sr.Recognizer()
        self.open_flag = None
        self.status = "INIT"
        self.last_text = ""
        self.error = ""
        self.armed = False
        self.armed_at = 0
        self.pain_open_flag = None
        self.pain_level = None
        try:
            self.mic = sr.Microphone()
        except Exception as e:
            self.mic = None
            self.error = "NO MICROPHONE: " + str(e)

    def _extract_level(self, text):
        import re
        m = re.search(r"(\d+)", text)
        if m:
            n = int(m.group(1))
            if 1 <= n <= 10:
                return n
        words = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
                 "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}
        for w, n in words.items():
            if w in text:
                return n
        return None

    def _speak(self, text):
        try:
            engine = pyttsx3.init()
            for v in engine.getProperty("voices"):
                if "female" in v.name.lower() or "zira" in v.name.lower():
                    engine.setProperty("voice", v.id)
                    break
            engine.setProperty("rate", 175)
            engine.say(text)
            engine.runAndWait()
            engine.stop()
        except Exception:
            pass

    def run(self):
        if self.mic is None:
            return
        try:
            with self.mic as source:
                self.recognizer.adjust_for_ambient_noise(source, duration=1)
            self.status = "SLEEP - SAY 'SYSTEM CONSOLE'"
            while True:
                try:
                    with self.mic as source:
                        audio = self.recognizer.listen(source, timeout=1, phrase_time_limit=6)
                    text = self.recognizer.recognize_google(audio).lower()
                    self.last_text = text

                    if "thank you" in text:
                        self._speak("You're welcome master, have a nice day.")
                        self.status = "THANK YOU"
                    elif "change" in text and "level" in text:
                        lvl = self._extract_level(text)
                        if lvl:
                            self.pain_level = lvl
                            self._speak("Pain absorber changed to level %d." % lvl)
                            self.status = "PAIN: LEVEL %d" % lvl
                        else:
                            self.status = "HEARD: " + text
                    elif "pain" in text or "absorber" in text:
                        if "open" in text or "activate" in text:
                            self.pain_open_flag = True
                            self._speak("Open pain absorber for master.")
                            self.status = "PAIN: OPEN"
                        elif "close" in text or "deactivate" in text:
                            self.pain_open_flag = False
                            self._speak("Pain absorber closed.")
                            self.status = "PAIN: CLOSE"
                        else:
                            self.status = "HEARD: " + text
                    elif not self.armed:
                        if "system call" in text and "administrator system" in text:
                            self.armed = True
                            self.armed_at = time.time()
                            self.status = "ARMED: AWAITING COMMAND"
                            self._speak("Yes, master?")
                        elif ("open" in text and "console" in text) or "activate" in text:
                            if "heat" in text:
                                self.open_flag = True
                                self._speak("Open console for master.")
                                self.status = "TRIGGERED: OPEN"
                            else:
                                self._speak("ID not recognized. Access denied.")
                                self.status = "ACCESS DENIED"
                        elif "close" in text or "deactivate" in text:
                            self.open_flag = False
                            self._speak("System console deactivated.")
                            self.status = "TRIGGERED: CLOSE"
                        else:
                            self.status = "HEARD: " + text
                    else:
                        if time.time() - self.armed_at > 15:
                            self.armed = False
                            self.status = "SLEEP - SAY 'SYSTEM CALL, ADMINISTRATOR SYSTEM'"
                        elif "open" in text or "activate" in text:
                            self.open_flag = True
                            self.armed = False
                            self._speak("Open console for master.")
                            self.status = "TRIGGERED: OPEN"
                        elif "close" in text or "deactivate" in text:
                            self.open_flag = False
                            self.armed = False
                            self._speak("System console deactivated.")
                            self.status = "TRIGGERED: CLOSE"
                        else:
                            self.status = "HEARD (COMMAND): " + text
                except sr.WaitTimeoutError:
                    continue
                except sr.UnknownValueError:
                    self.status = "COULD NOT UNDERSTAND"
                except sr.RequestError as e:
                    self.error = "NO INTERNET / API: " + str(e)
                    self.status = "ERROR"
                except Exception as e:
                    self.error = str(e)
                    self.status = "ERROR"
        except Exception as e:
            self.status = "ERROR"
            self.error = str(e)


def _synth_chime(up=True, sr=22050):
    if up:
        seq = [(1046.5, 0.07), (1567.98, 0.07), (1046.5, 0.09)]
    else:
        seq = [(783.99, 0.06), (523.25, 0.10)]
    samples = []
    for f, dur in seq:
        n = int(sr * dur)
        for i in range(n):
            t = i / sr
            env = math.exp(-t * 30)
            samples.append(int(0.5 * 32767 * env * math.sin(2 * math.pi * f * t)))
        samples += [0] * int(sr * 0.05)
    samples += [0] * int(sr * 0.06)
    return struct.pack("<%dh" % len(samples), *samples)


class SoundFX:
    def __init__(self):
        self.ok = False
        self.sounds = {}
        try:
            pygame.mixer.init(frequency=22050, size=-16, channels=1)
            self.sounds["open"] = pygame.mixer.Sound(buffer=_synth_chime(up=True))
            self.sounds["close"] = pygame.mixer.Sound(buffer=_synth_chime(up=False))
            self.ok = True
        except Exception:
            pass

    def play(self, name):
        if self.ok and name in self.sounds:
            self.sounds[name].play()


def main():
    pygame.init()
    screen = pygame.display.set_mode((WINDOW_W, WINDOW_H))
    pygame.display.set_caption("SAO Window - swipe down to close")
    clock = pygame.time.Clock()

    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        print("ERROR: could not open camera.")
        sys.exit(1)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, WINDOW_W)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, WINDOW_H)

    mp_hands = mp.solutions.hands
    hands = mp_hands.Hands(min_detection_confidence=0.6, min_tracking_confidence=0.5)

    windows = [
        SaoWindow(20, 40, 690, 430, "SYSTEM CONSOLE", mode="console"),
        SaoWindow(740, 40, 270, 200, "FLUCTLIGHT STATUS", mode="stats", content=[0.82, 0.36]),
        SaoWindow(1010, 40, 270, 200, "SACRED ARTS", mode="lines",
                  content=["Flossecration", "Radiant Essence", "Dendrosphere", "Crystolysis", "Gathering"]),
        SaoWindow(740, 260, 270, 200, "SYSTEM CLOCK", mode="clock"),
        SaoWindow(1010, 260, 270, 200, "ELEMENTAL GATHERING", mode="gauge",
                  content=[("LIGHT", 0.8, (255, 200, 60)), ("WATER", 0.55, (60, 150, 255)),
                           ("DARK", 0.35, (150, 80, 220)), ("PUTREFACTION", 0.1, (120, 220, 120))]),
        SaoWindow(740, 480, 270, 200, "SYSTEM LOG", mode="lines",
                  content=["CONSOLE INITIALIZED", "FLUCTLIGHT SYNC OK", "ELEMENTAL CORE ACTIVE",
                           "STACIA MODE", "PRIORITY HIGH"]),
        SaoWindow(1010, 480, 270, 200, "MEMORY CORE", mode="lines",
                  content=["FLUCTLIGHT STABLE", "MEMORY 92%", "SYNCH 99.7%", "OVERFLOW NONE", "STATUS NOMINAL"]),
        SaoWindow(20, 500, 420, 190, "PAIN ABSORBER", mode="pain"),
    ]

    pain_btn = pygame.Rect(WINDOW_W - 190, 16, 174, 46)

    for w in windows:
        w.set_open(False)

    voice = VoiceController()
    voice.start()
    sfx = SoundFX()

    hint = pygame.font.SysFont("consolas", 22)
    status_text = "SAY 'SYSTEM CONSOLE' TO WAKE, THEN 'OPEN CONSOLE'"
    drag_win = None
    drag_grab = None
    prev_index_y = None
    swipe_start = None
    swipe_cooldown = 0
    trail = []
    TRAIL_LEN = 40

    def find_window(px, py):
        for w in reversed(windows):
            if w.visible and w.contains(px, py):
                return w
        return None

    running = True
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                running = False
            if event.type == pygame.KEYDOWN and event.key == pygame.K_o:
                for w in windows:
                    w.set_open(True)
                sfx.play("open")
                status_text = "KEYBOARD: ALL WINDOWS OPEN"
            if event.type == pygame.KEYDOWN and event.key == pygame.K_c:
                for w in windows:
                    w.set_open(False)
                sfx.play("close")
                status_text = "KEYBOARD: ALL WINDOWS CLOSED"

        dt = clock.tick(FPS) / 1000.0
        swipe_cooldown = max(0.0, swipe_cooldown - dt)
        for w in windows:
            w.update(dt)

        if voice.open_flag is not None:
            for w in windows:
                if w.mode != "pain":
                    w.set_open(voice.open_flag)
                w.dragging = False
            sfx.play("open" if voice.open_flag else "close")
            status_text = "VOICE COMMAND: SYSTEM CONSOLE " + ("ACTIVATED" if voice.open_flag else "DEACTIVATED")
            voice.open_flag = None

        if voice.pain_open_flag is not None:
            for w in windows:
                if w.mode == "pain":
                    w.set_open(voice.pain_open_flag)
            sfx.play("open" if voice.pain_open_flag else "close")
            status_text = "VOICE COMMAND: PAIN ABSORBER " + ("OPENED" if voice.pain_open_flag else "CLOSED")
            voice.pain_open_flag = None

        if voice.pain_level is not None:
            for w in windows:
                if w.mode == "pain":
                    w.level = voice.pain_level
            status_text = "VOICE COMMAND: PAIN ABSORBER LEVEL " + str(voice.pain_level)
            voice.pain_level = None

        ok, frame = cap.read()
        if not ok:
            break
        frame = cv2.flip(frame, 1)
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        rgb = cv2.resize(rgb, (WINDOW_W, WINDOW_H))
        result = hands.process(rgb)

        bg = pygame.image.frombuffer(rgb.tobytes(), (WINDOW_W, WINDOW_H), "RGB")
        screen.blit(bg, (0, 0))

        if result.multi_hand_landmarks:
            hand = result.multi_hand_landmarks[0]
            index_pos, grab_pos, pinching, fingers, pointer = hand_geometry(hand)

            trail.append(index_pos)
            if len(trail) > TRAIL_LEN:
                trail.pop(0)

            index_vy = 0.0
            if prev_index_y is not None:
                index_vy = index_pos[1] - prev_index_y
            prev_index_y = index_pos[1]
            tapped = pointer and index_vy > TAP_SPEED and swipe_cooldown == 0

            if not pinching and fingers >= 2 and swipe_cooldown == 0:
                if swipe_start is None:
                    swipe_start = index_pos
                else:
                    swipe_dist = index_pos[1] - swipe_start[1]
                    if swipe_dist > SWIPE_DIST:
                        target = find_window(index_pos[0], index_pos[1])
                        if target:
                            target.set_open(not target.open_target)
                            target.dragging = False
                            sfx.play("open" if target.open_target else "close")
                            status_text = "CLOSED: " + target.title if not target.open_target else "OPENED: " + target.title
                        else:
                            for w in windows:
                                w.set_open(not w.open_target)
                                w.dragging = False
                            sfx.play("open" if windows[0].open_target else "close")
                            status_text = "ALL WINDOWS OPEN" if windows[0].open_target else "ALL WINDOWS CLOSED"
                        swipe_cooldown = 0.8
                        swipe_start = None
                    elif swipe_dist < -20:
                        swipe_start = index_pos
            else:
                swipe_start = None

            target = find_window(index_pos[0], index_pos[1])
            for w in windows:
                w.hovered = False
            if target:
                target.hovered = True

            if drag_win is not None and drag_win.dragging:
                drag_win.move_to(grab_pos[0] - drag_grab[0], grab_pos[1] - drag_grab[1])
                if not pinching:
                    drag_win.dragging = False
                    drag_win = None
            elif target and target.close_button_rect().collidepoint(index_pos[0], index_pos[1]) and tapped:
                target.set_open(False)
                sfx.play("close")
                status_text = "CLOSED: " + target.title + " - SWIPE DOWN TO REOPEN"
                swipe_cooldown = 0.5
            elif target and tapped:
                row_hit = target.menu_hit(index_pos[0], index_pos[1])
                if row_hit >= 0:
                    target.selected = row_hit
                    target.detail = target.menu[row_hit] if target.detail != target.menu[row_hit] else None
                    status_text = ("OPENED: " if target.detail else "CLOSED: ") + target.menu[row_hit]
                    swipe_cooldown = 0.4
            elif target and pinching and swipe_cooldown == 0:
                row_hit = target.menu_hit(index_pos[0], index_pos[1])
                if row_hit < 0:
                    drag_win = target
                    target.dragging = True
                    drag_grab = (grab_pos[0] - target.x, grab_pos[1] - target.y)
                    status_text = "DRAGGING " + target.title
            elif target:
                row_hit = target.menu_hit(index_pos[0], index_pos[1])
                if row_hit >= 0:
                    target.selected = row_hit
                    if target.detail is None:
                        status_text = "TAP TO CLICK: " + target.menu[row_hit]
                else:
                    status_text = "TAP BUTTON TO OPEN - PINCH TO DRAG"

            if pain_btn.collidepoint(index_pos) and tapped:
                pwin = None
                for w in windows:
                    if w.mode == "pain":
                        pwin = w
                if pwin:
                    pwin.set_open(not pwin.open_target)
                    sfx.play("open" if pwin.open_target else "close")
                    status_text = "PAIN ABSORBER " + ("OPENED" if pwin.open_target else "CLOSED")
                    swipe_cooldown = 0.4

            pygame.draw.circle(screen, (0, 255, 220), index_pos, 8, 2)
            pygame.draw.circle(screen, (255, 255, 255), index_pos, 3)
            if pinching:
                pygame.draw.circle(screen, (0, 240, 255), grab_pos, 10, 2)
        else:
            prev_index_y = None
            swipe_start = None
            for w in windows:
                w.hovered = False
            if trail:
                trail.clear()
            if drag_win:
                drag_win.dragging = False
                drag_win = None
                status_text = "TAP BUTTON TO OPEN - PINCH TO DRAG"

        for i in range(len(trail) - 1):
            p0 = trail[i]
            frac = i / max(1, len(trail) - 1)
            width = max(1, int(6 * frac))
            alpha = int(120 * frac)
            glow = pygame.Surface((width * 3, width * 3), pygame.SRCALPHA)
            pygame.draw.circle(glow, (0, 200, 255, alpha), (width * 3 // 2, width * 3 // 2), width)
            screen.blit(glow, (p0[0] - width * 3 // 2, p0[1] - width * 3 // 2))
            if i + 1 < len(trail):
                pygame.draw.line(screen, (0, 220, 255), p0, trail[i + 1], width)

        for w in windows:
            w.draw(screen)
            w.draw_detail(screen)

        btn_hover = pain_btn.collidepoint(index_pos) if result.multi_hand_landmarks else False
        pwin = next((w for w in windows if w.mode == "pain"), None)
        btn_fill = (*CYAN, 80) if not btn_hover else (*CYAN, 160)
        bc = pygame.Surface((pain_btn.w, pain_btn.h), pygame.SRCALPHA)
        pygame.draw.rect(bc, btn_fill, bc.get_rect(), border_radius=8)
        pygame.draw.rect(bc, (*TITLE, 200), bc.get_rect(), width=2, border_radius=8)
        screen.blit(bc, pain_btn.topleft)
        btnfont = pygame.font.SysFont("consolas", 16, bold=True)
        btext = "PAIN ABSORBER" + ("  LV %d" % pwin.level if pwin else "")
        blab = btnfont.render(btext, True, TEXT)
        shadow = btnfont.render(btext, True, (0, 0, 0))
        bx = pain_btn.centerx - blab.get_width() // 2
        by = pain_btn.centery - blab.get_height() // 2
        screen.blit(shadow, (bx + 1, by + 1))
        screen.blit(blab, (bx, by))

        label = hint.render(status_text, True, CYAN_BRIGHT)
        sh = hint.render(status_text, True, (0, 0, 0))
        screen.blit(sh, (WINDOW_W // 2 - label.get_width() // 2 + 2, 692))
        screen.blit(label, (WINDOW_W // 2 - label.get_width() // 2, 690))

        vtext = ("VOICE: " + voice.status) if not voice.error else ("VOICE ERROR: " + voice.error)
        if voice.last_text and not voice.error:
            vtext += "  |  " + voice.last_text
        vlabel = hint.render(vtext, True, TEXT)
        vsh = hint.render(vtext, True, (0, 0, 0))
        screen.blit(vsh, (WINDOW_W // 2 - vlabel.get_width() // 2 + 2, 664))
        screen.blit(vlabel, (WINDOW_W // 2 - vlabel.get_width() // 2, 662))

        pygame.display.flip()

    cap.release()
    pygame.quit()


if __name__ == "__main__":
    main()