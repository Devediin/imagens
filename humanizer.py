import time
import random
import pyautogui
import keyboard

def random_delay(min_ms, max_ms):
    time.sleep(random.uniform(min_ms / 1000, max_ms / 1000))

def varied_keypress(key):
    press_duration = random.uniform(0.05, 0.12)
    if random.choice([True, False]):
        keyboard.press(key)
        time.sleep(press_duration)
        keyboard.release(key)
    else:
        pyautogui.keyDown(key)
        time.sleep(press_duration)
        pyautogui.keyUp(key)

def human_click(x, y):
    current_x, current_y = pyautogui.position()
    distance = max(abs(x - current_x), abs(y - current_y))
    duration = max(0.3, min(1.0, distance / 1000))
    pyautogui.moveTo(x, y, duration=duration, tween=pyautogui.easeOutQuad)
    random_delay(50, 150)
    pyautogui.click()
    random_delay(100, 200)

def occasional_long_pause(gui, chance=0.03):
    if random.random() < chance:
        pause_duration = random.uniform(3.0, 8.0)
        if gui:
            gui.log(f"🧠 Pausa humana de {pause_duration:.1f}s...")
        time.sleep(pause_duration)

def jitter_mouse(offset=5):
    if random.random() < 0.1: 
        x, y = pyautogui.position()
        new_x = x + random.randint(-offset, offset)
        new_y = y + random.randint(-offset, offset)
        pyautogui.moveTo(new_x, new_y, duration=random.uniform(0.1, 0.3))