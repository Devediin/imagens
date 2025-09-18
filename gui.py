import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox, filedialog
import time
import os
import sys
import keyboard 
import configparser
import mss
from agent import BotAgent

def get_base_path():
    if getattr(sys, 'frozen', False): return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))

BASE_PATH = get_base_path()

class MonitorDetector(tk.Toplevel):
    def __init__(self, parent, callback):
        super().__init__(parent)
        self.callback = callback
        self.title("Detector de Monitor")
        self.geometry("300x100")
        self.transient(parent)
        self.attributes('-topmost', True)
        ttk.Label(self, text="Arraste esta janela para o monitor\nonde está o projetor do OBS.").pack(pady=10)
        ttk.Button(self, text="OK, Detectar Agora", command=self.detect).pack(pady=5)
    def detect(self):
        x, y = self.winfo_x(), self.winfo_y()
        with mss.mss() as sct:
            for i, monitor in enumerate(sct.monitors):
                if i == 0: continue
                if monitor["left"] <= x < monitor["left"] + monitor["width"] and monitor["top"] <= y < monitor["top"] + monitor["height"]:
                    self.callback(i)
                    self.destroy()
                    return
        self.callback(None)
        self.destroy()

class AreaSelector(tk.Toplevel):
    def __init__(self, parent, callback):
        super().__init__(parent)
        self.parent = parent
        self.callback = callback
        self.start_x = self.start_y = 0
        self.rect = None
        self.attributes('-fullscreen', True)
        self.attributes('-alpha', 0.3)
        self.configure(bg='black')
        self.wait_visibility()
        self.grab_set()
        self.canvas = tk.Canvas(self, cursor="cross", bg="black", highlightthickness=0)
        self.canvas.pack(fill=tk.BOTH, expand=True)
        self.canvas.bind("<ButtonPress-1>", self.on_button_press)
        self.canvas.bind("<B1-Motion>", self.on_mouse_drag)
        self.canvas.bind("<ButtonRelease-1>", self.on_button_release)
        self.bind("<Escape>", lambda e: self.on_button_release(None))
    def on_button_press(self, event):
        self.start_x = self.canvas.canvasx(event.x)
        self.start_y = self.canvas.canvasy(event.y)
        if self.rect: self.canvas.delete(self.rect)
        self.rect = self.canvas.create_rectangle(self.start_x, self.start_y, self.start_x, self.start_y, outline='red', width=2)
    def on_mouse_drag(self, event):
        cur_x, cur_y = self.canvas.canvasx(event.x), self.canvas.canvasy(event.y)
        self.canvas.coords(self.rect, self.start_x, self.start_y, cur_x, cur_y)
    def on_button_release(self, event):
        region = None
        if event:
            end_x, end_y = self.canvas.canvasx(event.x), self.canvas.canvasy(event.y)
            x, y = min(self.start_x, end_x), min(self.start_y, end_y)
            width, height = abs(end_x - self.start_x), abs(end_y - self.start_y)
            region = {'x': int(x), 'y': int(y), 'width': int(width), 'height': int(height)}
        self.grab_release()
        self.destroy()
        self.callback(region)

class AppGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("NiideHelper Bot - Painel de Controle")
        self.root.geometry("700x700")
        self.root.resizable(False, False)
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)
        
        self.agent = BotAgent(self)
        self.config = configparser.ConfigParser()
        
        self.create_widgets()
        self.load_config()
        self.setup_hotkeys()

    def setup_hotkeys(self):
        try:
            keyboard.add_hotkey('f1', self.start_bot)
            keyboard.add_hotkey('f2', self.stop_bot)
            self.log("✅ Hotkeys registradas: F1 (Iniciar), F2 (Parar)")
        except Exception:
            self.log("⚠️ Falha ao registrar hotkeys. Tente executar como administrador.")

    def create_widgets(self):
        notebook = ttk.Notebook(self.root)
        notebook.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        main_tab = ttk.Frame(notebook)
        notebook.add(main_tab, text="Controle Principal (F1/F2)")
        self.create_main_tab(main_tab)

        config_tab = ttk.Frame(notebook)
        notebook.add(config_tab, text="Configurações de Zonas")
        self.create_config_tab(config_tab)

        actions_tab = ttk.Frame(notebook)
        notebook.add(actions_tab, text="Configurações de Ações")
        self.create_actions_tab(actions_tab)

    def create_main_tab(self, parent):
        controls_frame = ttk.LabelFrame(parent, text="Controles Manuais", padding="10")
        controls_frame.pack(fill=tk.X, pady=10, padx=10)
        self.start_button = ttk.Button(controls_frame, text="Iniciar (F1)", command=self.start_bot)
        self.start_button.pack(side=tk.LEFT, padx=5, expand=True, fill=tk.X)
        self.stop_button = ttk.Button(controls_frame, text="Parar (F2)", command=self.stop_bot, state=tk.DISABLED)
        self.stop_button.pack(side=tk.LEFT, padx=5, expand=True, fill=tk.X)
        log_frame = ttk.LabelFrame(parent, text="Log de Atividades", padding="10")
        log_frame.pack(fill=tk.BOTH, expand=True, pady=10, padx=10)
        self.log_text = scrolledtext.ScrolledText(log_frame, state='disabled', wrap=tk.WORD, font=("Consolas", 9))
        self.log_text.pack(fill=tk.BOTH, expand=True)

    def create_config_tab(self, parent):
        config_frame = ttk.Frame(parent, padding="10")
        config_frame.pack(fill=tk.BOTH, expand=True)
        
        monitor_frame = ttk.LabelFrame(config_frame, text="Monitor Alvo", padding="10")
        monitor_frame.pack(fill=tk.X, padx=10, pady=5)
        self.target_monitor_var = tk.StringVar(value="Monitor 1 (Principal)")
        ttk.Label(monitor_frame, textvariable=self.target_monitor_var).pack(side=tk.LEFT, padx=5)
        ttk.Button(monitor_frame, text="Detectar Monitor do Projetor", command=self.detect_monitor).pack(side=tk.RIGHT, padx=5)

        def create_region_frame(parent, text, x, y, w, h, cb):
            frame = ttk.LabelFrame(parent, text=text, padding="10")
            frame.pack(fill=tk.X, padx=10, pady=5)
            ttk.Label(frame, text="X:").grid(row=0, column=0); ttk.Entry(frame, width=10, textvariable=x).grid(row=0, column=1)
            ttk.Label(frame, text="Y:").grid(row=0, column=2); ttk.Entry(frame, width=10, textvariable=y).grid(row=0, column=3)
            ttk.Label(frame, text="Largura:").grid(row=1, column=0); ttk.Entry(frame, width=10, textvariable=w).grid(row=1, column=1)
            ttk.Label(frame, text="Altura:").grid(row=1, column=2); ttk.Entry(frame, width=10, textvariable=h).grid(row=1, column=3)
            ttk.Button(frame, text=f"Selecionar Área", command=cb).grid(row=2, column=0, columnspan=4, pady=10)

        self.minimap_x, self.minimap_y, self.minimap_w, self.minimap_h = tk.StringVar(), tk.StringVar(), tk.StringVar(), tk.StringVar()
        self.battlelist_x, self.battlelist_y, self.battlelist_w, self.battlelist_h = tk.StringVar(), tk.StringVar(), tk.StringVar(), tk.StringVar()
        self.statusicons_x, self.statusicons_y, self.statusicons_w, self.statusicons_h = tk.StringVar(), tk.StringVar(), tk.StringVar(), tk.StringVar()
        
        create_region_frame(config_frame, "Minimapa", self.minimap_x, self.minimap_y, self.minimap_w, self.minimap_h, lambda: self.select_area_for("minimap"))
        create_region_frame(config_frame, "Battle List", self.battlelist_x, self.battlelist_y, self.battlelist_w, self.battlelist_h, lambda: self.select_area_for("battlelist"))
        create_region_frame(config_frame, "Ícones de Status (HP, Mana, Food)", self.statusicons_x, self.statusicons_y, self.statusicons_w, self.statusicons_h, lambda: self.select_area_for("statusicons"))

    def create_actions_tab(self, parent):
        actions_frame = ttk.Frame(parent, padding="10")
        actions_frame.pack(fill=tk.BOTH, expand=True)

        def create_action_frame(parent, text, enabled_var, percent_var, hotkey_var, mana=False):
            frame = ttk.LabelFrame(parent, text=text, padding="10")
            frame.pack(fill=tk.X, padx=10, pady=5)
            ttk.Checkbutton(frame, text="Ativado", variable=enabled_var).grid(row=0, column=0, padx=5, sticky=tk.W)
            label_text = "Se mana for a imagem de <" if mana else "Se vida for a imagem de <"
            ttk.Label(frame, text=label_text).grid(row=1, column=0, padx=5, sticky=tk.E)
            ttk.Spinbox(frame, from_=10, to=100, increment=1, width=5, textvariable=percent_var).grid(row=1, column=1, sticky=tk.W)
            ttk.Label(frame, text="% usar hotkey:").grid(row=1, column=2, padx=5, sticky=tk.E)
            ttk.Entry(frame, width=10, textvariable=hotkey_var).grid(row=1, column=3, sticky=tk.W)

        self.heal_spell_enabled = tk.BooleanVar()
        self.heal_spell_percent = tk.StringVar()
        self.heal_spell_hotkey = tk.StringVar()
        create_action_frame(actions_frame, "Cura com Magia", self.heal_spell_enabled, self.heal_spell_percent, self.heal_spell_hotkey)

        self.health_pot_enabled = tk.BooleanVar()
        self.health_pot_percent = tk.StringVar()
        self.health_pot_hotkey = tk.StringVar()
        create_action_frame(actions_frame, "Poção de Vida", self.health_pot_enabled, self.health_pot_percent, self.health_pot_hotkey)

        self.mana_pot_enabled = tk.BooleanVar()
        self.mana_pot_percent = tk.StringVar()
        self.mana_pot_hotkey = tk.StringVar()
        create_action_frame(actions_frame, "Poção de Mana", self.mana_pot_enabled, self.mana_pot_percent, self.mana_pot_hotkey, mana=True)
        
        detection_frame = ttk.LabelFrame(actions_frame, text="Sensibilidade da Detecção", padding="10")
        detection_frame.pack(fill=tk.X, padx=10, pady=10)
        self.threshold_var = tk.DoubleVar(value=0.8)
        ttk.Label(detection_frame, text="Geral (Waypoints, Status, Food):").pack(anchor=tk.W)
        self.threshold_label = ttk.Label(detection_frame, text="Confiança: 80%")
        self.threshold_label.pack(anchor=tk.W)
        ttk.Scale(detection_frame, from_=0.6, to=0.95, variable=self.threshold_var, orient='horizontal', command=self.update_threshold_label).pack(fill=tk.X, expand=True, pady=(0, 10))
        
        self.battle_threshold_var = tk.DoubleVar(value=0.9)
        ttk.Label(detection_frame, text="Battle List Vazia:").pack(anchor=tk.W)
        self.battle_threshold_label = ttk.Label(detection_frame, text="Confiança: 90%")
        self.battle_threshold_label.pack(anchor=tk.W)
        ttk.Scale(detection_frame, from_=0.6, to=0.99, variable=self.battle_threshold_var, orient='horizontal', command=self.update_battle_threshold_label).pack(fill=tk.X, expand=True)

        ttk.Button(actions_frame, text="Salvar Todas as Configurações", command=self.save_config).pack(pady=20)

    def detect_monitor(self): MonitorDetector(self.root, self.on_monitor_detected)
    def on_monitor_detected(self, monitor_index):
        if monitor_index is not None:
            self.log(f"✅ Monitor do projetor detectado: {monitor_index}")
            self.target_monitor_var.set(f"Monitor {monitor_index}")
            self.save_config()
        else: self.log("❌ Falha ao detectar o monitor.")
    
    def select_area_for(self, name): self.root.withdraw(); AreaSelector(self.root, lambda r: self.on_area_selected(name, r))
    def on_area_selected(self, name, region):
        self.root.deiconify()
        if not region: self.log(f"ℹ️ Seleção de área para {name} cancelada."); return
        
        vars = {
            "minimap": (self.minimap_x, self.minimap_y, self.minimap_w, self.minimap_h),
            "battlelist": (self.battlelist_x, self.battlelist_y, self.battlelist_w, self.battlelist_h),
            "statusicons": (self.statusicons_x, self.statusicons_y, self.statusicons_w, self.statusicons_h)
        }
        if name in vars:
            x_v, y_v, w_v, h_v = vars[name]
            x_v.set(str(region['x'])); y_v.set(str(region['y'])); w_v.set(str(region['width'])); h_v.set(str(region['height']))
        self.log(f"ℹ️ Área de {name} selecionada: {region}")
    
    def update_threshold_label(self, v): self.threshold_label.config(text=f"Confiança: {float(v):.0%}")
    def update_battle_threshold_label(self, v): self.battle_threshold_label.config(text=f"Confiança: {float(v):.0%}")

    def load_config(self):
        self.config.read(os.path.join(BASE_PATH, 'config.ini'))
        
        self.target_monitor_var.set(f"Monitor {self.config.getint('BotSettings', 'target_monitor', fallback=1)}")

        def load_r(section, x, y, w, h):
            if self.config.has_section(section):
                r = self.config[section]
                x.set(r.get('x', '0')); y.set(r.get('y', '0')); w.set(r.get('width', '100')); h.set(r.get('height', '100'))
        
        load_r('MinimapRegion', self.minimap_x, self.minimap_y, self.minimap_w, self.minimap_h)
        load_r('BattleListRegion', self.battlelist_x, self.battlelist_y, self.battlelist_w, self.battlelist_h)
        load_r('StatusIconsRegion', self.statusicons_x, self.statusicons_y, self.statusicons_w, self.statusicons_h)
        
        if self.config.has_section('Thresholds'):
            self.threshold_var.set(self.config.getfloat('Thresholds', 'template_match', fallback=0.8))
            self.update_threshold_label(self.threshold_var.get())
            self.battle_threshold_var.set(self.config.getfloat('Thresholds', 'battle_threshold', fallback=0.9))
            self.update_battle_threshold_label(self.battle_threshold_var.get())

        if self.config.has_section('Actions'):
            a = self.config['Actions']
            self.heal_spell_enabled.set(a.getboolean('heal_spell_enabled', False)); self.heal_spell_percent.set(a.get('heal_spell_percent', '80')); self.heal_spell_hotkey.set(a.get('heal_spell_hotkey', ''))
            self.health_pot_enabled.set(a.getboolean('health_pot_enabled', False)); self.health_pot_percent.set(a.get('health_pot_percent', '50')); self.health_pot_hotkey.set(a.get('health_pot_hotkey', ''))
            self.mana_pot_enabled.set(a.getboolean('mana_pot_enabled', False)); self.mana_pot_percent.set(a.get('mana_pot_percent', '50')); self.mana_pot_hotkey.set(a.get('mana_pot_hotkey', ''))

    def save_config(self):
        def save_r(section, x, y, w, h):
            if not self.config.has_section(section): self.config.add_section(section)
            self.config.set(section, 'x', x.get()); self.config.set(section, 'y', y.get()); self.config.set(section, 'width', w.get()); self.config.set(section, 'height', h.get())
        
        save_r('MinimapRegion', self.minimap_x, self.minimap_y, self.minimap_w, self.minimap_h)
        save_r('BattleListRegion', self.battlelist_x, self.battlelist_y, self.battlelist_w, self.battlelist_h)
        save_r('StatusIconsRegion', self.statusicons_x, self.statusicons_y, self.statusicons_w, self.statusicons_h)
        
        self.config.set('BotSettings', 'target_monitor', self.target_monitor_var.get().split(' ')[1])

        if not self.config.has_section('Thresholds'): self.config.add_section('Thresholds')
        self.config.set('Thresholds', 'template_match', str(round(self.threshold_var.get(), 2)))
        self.config.set('Thresholds', 'battle_threshold', str(round(self.battle_threshold_var.get(), 2)))
        
        if not self.config.has_section('Actions'): self.config.add_section('Actions')
        a = self.config['Actions']
        a['heal_spell_enabled'] = str(self.heal_spell_enabled.get()); a['heal_spell_percent'] = self.heal_spell_percent.get(); a['heal_spell_hotkey'] = self.heal_spell_hotkey.get()
        a['health_pot_enabled'] = str(self.health_pot_enabled.get()); a['health_pot_percent'] = self.health_pot_percent.get(); a['health_pot_hotkey'] = self.health_pot_hotkey.get()
        a['mana_pot_enabled'] = str(self.mana_pot_enabled.get()); a['mana_pot_percent'] = self.mana_pot_percent.get(); a['mana_pot_hotkey'] = self.mana_pot_hotkey.get()
        
        try:
            with open(os.path.join(BASE_PATH, 'config.ini'), 'w') as f: self.config.write(f)
            self.log("💾 Configurações salvas!")
        except Exception as e: self.log(f"❌ Erro ao salvar configurações: {e}")

    def start_bot(self):
        if self.agent.running: return
        try:
            regions = {
                'minimap': (int(self.minimap_x.get()), int(self.minimap_y.get()), int(self.minimap_w.get()), int(self.minimap_h.get())),
                'battlelist': (int(self.battlelist_x.get()), int(self.battlelist_y.get()), int(self.battlelist_w.get()), int(self.battlelist_h.get())),
                'statusicons': (int(self.statusicons_x.get()), int(self.statusicons_y.get()), int(self.statusicons_w.get()), int(self.statusicons_h.get())),
            }
            thresholds = {'general': self.threshold_var.get(), 'battle': self.battle_threshold_var.get()}
            if self.agent.start(regions, thresholds):
                self.start_button.config(state=tk.DISABLED)
                self.stop_button.config(state=tk.NORMAL)
        except ValueError: self.log("❌ Erro nas coordenadas. Verifique se são números válidos.")

    def stop_bot(self):
        if not self.agent.running: return
        self.agent.stop()
        self.start_button.config(state=tk.NORMAL)
        self.stop_button.config(state=tk.DISABLED)

    def log(self, message):
        def _log():
            self.log_text.config(state='normal')
            self.log_text.insert(tk.END, f"[{time.strftime('%H:%M:%S')}] {message}\n")
            self.log_text.see(tk.END)
            self.log_text.config(state='disabled')
        self.root.after(0, _log)

    def on_closing(self):
        self.agent.stop()
        try: keyboard.unhook_all()
        except Exception: pass
        self.root.destroy()