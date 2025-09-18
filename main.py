import tkinter as tk
from gui import AppGUI

if __name__ == "__main__":
    try:
        from ctypes import windll
        windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
        
    root = tk.Tk()
    app = AppGUI(root)
    root.mainloop()