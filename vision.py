import cv2
import numpy as np
import mss
from PIL import Image
import os
import sys

def get_base_path():
    if getattr(sys, 'frozen', False): return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))

BASE_PATH = get_base_path()
template_cache = {}

def get_template(path):
    if path not in template_cache:
        try:
            full_path = path if os.path.isabs(path) else os.path.join(BASE_PATH, path)
            normalized_path = os.path.normpath(full_path)
            template = cv2.imread(normalized_path, 0)
            if template is None:
                raise FileNotFoundError(f"Não foi possível carregar o template: {normalized_path}")
            template_cache[path] = template
        except Exception as e:
            print(e)
            return None
    return template_cache[path]

def find_template(screen_capture, template_path, threshold=0.8, search_region=None):
    template = get_template(template_path)
    if template is None: return None
    
    search_area = screen_capture
    if search_region:
        x, y, w, h = search_region
        h_screen, w_screen = screen_capture.shape[:2]
        x1, y1 = max(0, x), max(0, y)
        x2, y2 = min(w_screen, x + w), min(h_screen, y + h)
        search_area = screen_capture[y1:y2, x1:x2]

    if search_area.shape[0] < template.shape[0] or search_area.shape[1] < template.shape[1]: return None 

    screen_gray = cv2.cvtColor(search_area, cv2.COLOR_BGR2GRAY)
    res = cv2.matchTemplate(screen_gray, template, cv2.TM_CCOEFF_NORMED)
    _, max_val, _, max_loc = cv2.minMaxLoc(res)
    if max_val >= threshold:
        template_h, template_w = template.shape
        center_x = max_loc[0] + template_w // 2
        center_y = max_loc[1] + template_h // 2
        if search_region:
            center_x += search_region[0]
            center_y += search_region[1]
        return (center_x, center_y)
    return None

def calculate_bar_percentage(screen_capture, bar_region, color):
    if not bar_region or bar_region[2] == 0 or bar_region[3] == 0: return 0
    x, y, w, h = bar_region
    bar_area = screen_capture[y:y+h, x:x+w]
    
    RED_RANGE = (np.array([0, 0, 100]), np.array([80, 80, 255]))
    BLUE_RANGE = (np.array([100, 0, 0]), np.array([255, 80, 80]))
    
    color_range = RED_RANGE if color == 'red' else BLUE_RANGE
    mask = cv2.inRange(bar_area, color_range[0], color_range[1])
    filled_pixels = cv2.countNonZero(mask)
    total_pixels = w * h
    if total_pixels == 0: return 0
    return (filled_pixels / total_pixels) * 100

def capture_screen(monitor_number=1):
    with mss.mss() as sct:
        try:
            monitor = sct.monitors[monitor_number]
            sct_img = sct.grab(monitor)
            return np.array(Image.frombytes("RGB", sct_img.size, sct_img.bgra, "raw", "BGRX"))
        except IndexError:
            print(f"Erro: Monitor {monitor_number} não encontrado.")
            return None