# run_gui_test.py
import os
import sys
import pyqt_gui
from PyQt6.QtWidgets import QApplication

print("Starting launcher. PID:", os.getpid())
app = QApplication(sys.argv)
win = pyqt_gui.SimpleFSGui()
win.show()
print("GUI shown. Use Alt+Tab or check taskbar. Waiting for GUI to close...")
app.exec()
print("GUI closed. Exiting launcher.")
