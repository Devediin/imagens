import time
import threading
import configparser
import os
import sys
import math
import win32gui
import win32con
from vision import find_template, capture_screen, calculate_bar_percentage
from humanizer import varied_keypress, random_delay, occasional_long_pause, jitter_mouse, human_click

def get_base_path():
    if getattr(sys, 'frozen', False): return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))

BASE_PATH = get_base_path()

class TibiaWindow:
    def __init__(self, window_title_prefix="Tibia"):
        self.window_title_prefix = window_title_prefix
        self.hwnd = None
        self.original_style = None

    def find_window(self):
        self.hwnd = None
        def callback(hwnd, extra):
            if self.window_title_prefix in win32gui.GetWindowText(hwnd):
                self.hwnd = hwnd
        win32gui.EnumWindows(callback, None)
        return self.hwnd

    def set_focus(self):
        if self.hwnd:
            try:
                win32gui.SetForegroundWindow(self.hwnd)
                return True
            except Exception as e:
                print(f"Erro ao focar na janela: {e}")
                return False
        return False

    def make_transparent(self):
        if self.hwnd:
            self.original_style = win32gui.GetWindowLong(self.hwnd, win32con.GWL_EXSTYLE)
            new_style = self.original_style | win32con.WS_EX_LAYERED
            win32gui.SetWindowLong(self.hwnd, win32con.GWL_EXSTYLE, new_style)
            win32gui.SetLayeredWindowAttributes(self.hwnd, 0, 1, win32con.LWA_ALPHA)

    def make_opaque(self):
        if self.hwnd and self.original_style is not None:
            win32gui.SetLayeredWindowAttributes(self.hwnd, 0, 255, win32con.LWA_ALPHA)
            win32gui.SetWindowLong(self.hwnd, win32con.GWL_EXSTYLE, self.original_style)
            self.original_style = None

class BotAgent:
    def __init__(self, gui):
        self.gui = gui
        self.running = False
        self.thread = None
        self.config = configparser.ConfigParser()
        self.state = "NAVIGATING"
        self.current_waypoint_index = 0
        self.tibia_window = TibiaWindow("Tibia")
        self.regions = {}
        self.thresholds = {}
        self.actions = {}
        self.last_click_time = 0

    def start(self, regions, thresholds):
        if not self.running:
            if not self.tibia_window.find_window():
                self.gui.log("❌ Janela 'Tibia' não encontrada.")
                return False

            self.regions = regions
            self.thresholds = thresholds
            for name, rect in regions.items():
                if not rect or rect[2] == 0 or rect[3] == 0:
                    self.gui.log(f"❌ Região de '{name}' inválida.")
                    return False

            self.running = True
            self.state = "NAVIGATING"
            self.current_waypoint_index = 0
            
            if not self.tibia_window.set_focus():
                 self.gui.log("⚠️ Falha ao focar na janela.")
                 return False

            time.sleep(0.5)
            self.tibia_window.make_transparent()
            
            self.thread = threading.Thread(target=self.run, daemon=True)
            self.thread.start()
            return True

    def stop(self):
        if self.running:
            self.running = False
            self.tibia_window.make_opaque()

    def run(self):
        self.gui.log("▶️ Bot iniciado. Janela transparente e focada.")
        self.config.read(os.path.join(BASE_PATH, 'config.ini'))
        bs = self.config['BotSettings']
        self.actions = self.config['Actions']
        total_waypoints = int(bs['total_waypoints'])
        monitor_number = int(bs.get('target_monitor', 1))

        while self.running:
            screen = capture_screen(monitor_number=monitor_number)
            if screen is None: break

            if self.check_status(screen):
                time.sleep(0.5)
                continue

            if self.state == "NAVIGATING":
                self.navigate_step(screen)
            elif self.state == "HUNTING":
                self.hunt_step(screen)
            
            jitter_mouse()
            occasional_long_pause(self.gui)
            random_delay(150, 300)

        self.tibia_window.make_opaque()
        self.gui.log("⏹️ Bot parado. Visibilidade restaurada.")

    def check_status(self, screen):
        tm = self.config['Timings']
        hk = self.config['Hotkeys']
        general_threshold = self.thresholds.get('general')

        hp_percent = calculate_bar_percentage(screen, self.regions.get('healthbar'), 'red')
        mana_percent = calculate_bar_percentage(screen, self.regions.get('manabar'), 'blue')
        
        if self.actions.getboolean('health_pot_enabled', False):
            if hp_percent < self.actions.getint('health_pot_percent', 50):
                self.gui.log(f"🔥 HP em {hp_percent:.0f}%. Usando poção de vida.")
                varied_keypress(self.actions.get('health_pot_hotkey'))
                random_delay(int(tm['delay_min_ms']), int(tm['delay_max_ms'])); return True

        if self.actions.getboolean('heal_spell_enabled', False):
            if hp_percent < self.actions.getint('heal_spell_percent', 80):
                self.gui.log(f"🔥 HP em {hp_percent:.0f}%. Usando magia de cura.")
                varied_keypress(self.actions.get('heal_spell_hotkey'))
                random_delay(int(tm['delay_min_ms']), int(tm['delay_max_ms'])); return True
        
        if self.actions.getboolean('mana_pot_enabled', False):
            if mana_percent < self.actions.getint('mana_pot_percent', 50):
                self.gui.log(f"🔥 Mana em {mana_percent:.0f}%. Usando poção de mana.")
                varied_keypress(self.actions.get('mana_pot_hotkey'))
                random_delay(int(tm['delay_min_ms']), int(tm['delay_max_ms'])); return True
        
        if find_template(screen, 'images/food.png', threshold=general_threshold, search_region=self.regions.get('statusicons')):
            self.gui.log("🍖 Fome detectada.")
            varied_keypress(hk['food'])
            random_delay(int(tm['delay_min_ms']), int(tm['delay_max_ms']))
            return True

        return False

    def navigate_step(self, screen):
        waypoint_path = f"images/wp{self.current_waypoint_index + 1}.png"
        minimap_region = self.regions.get('minimap')
        general_threshold = self.thresholds.get('general')
        
        waypoint_pos = find_template(screen, waypoint_path, threshold=general_threshold, search_region=minimap_region)

        if not waypoint_pos:
            self.gui.log(f"✅ WP {self.current_waypoint_index + 1} não visível. Mudando para caça.")
            self.state = "HUNTING"
            return

        # **LÓGICA CORRIGIDA E FINAL**
        # Calcula o centro da zona do minimapa
        mx, my, mw, mh = minimap_region
        center_x = mx + mw // 2
        center_y = my + mh // 2

        # Calcula a distância do waypoint encontrado até o centro
        distance_from_center = math.sqrt((waypoint_pos[0] - center_x)**2 + (waypoint_pos[1] - center_y)**2)
        
        # Se a distância for pequena, o jogador chegou
        if distance_from_center <= 10: # Tolerância de 10 pixels
            self.gui.log(f"🎯 Waypoint está no centro do mapa (Distância: {distance_from_center:.1f}px). Mudando para caça.")
            self.state = "HUNTING"
            return

        # Se a distância for grande, clica para andar
        if time.time() - self.last_click_time > 5:
            self.gui.log(f"➡️ Waypoint longe do centro ({distance_from_center:.1f}px). Clicando para navegar...")
            human_click(waypoint_pos[0], waypoint_pos[1])
            self.last_click_time = time.time()
        else:
            self.gui.log(f"🚶‍♂️ Aguardando movimento...")


    def hunt_step(self, screen):
        hk = self.config['Hotkeys']
        bs = self.config['BotSettings']
        tm = self.config['Timings']
        battlelist_region = self.regions.get('battlelist')
        battle_threshold = self.thresholds.get('battle')
        
        battlelist_vazia_path = 'images/battlevazia.png'

        if find_template(screen, battlelist_vazia_path, threshold=battle_threshold, search_region=battlelist_region):
            self.gui.log("🧹 Battle list vazia. Loot e próximo waypoint...")
            varied_keypress(hk['loot'])
            random_delay(int(tm['delay_min_ms']), int(tm['delay_max_ms']))
            
            total_waypoints = int(bs['total_waypoints'])
            self.current_waypoint_index += 1
            if self.current_waypoint_index >= total_waypoints:
                self.current_waypoint_index = 0
                self.gui.log("🔄 Fim do ciclo de waypoints. Reiniciando no Waypoint 1.")
            self.gui.log(f"➡️ Procedendo para o Waypoint {self.current_waypoint_index + 1}.")
            self.state = "NAVIGATING"
        else:
            self.gui.log("⚔️ Monstros na battle list. Atacando...")
            varied_keypress(hk['attack'])
            random_delay(int(tm['attack_delay_min_ms']), int(tm['attack_delay_max_ms']))