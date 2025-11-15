# gui_defrag_plugin.py
# This is a small plugin/stub to show how the GUI can call the defragmenter.
try:
    from simplefs import Disk, SimpleFS
    from defrag_tool import defrag_disk
except Exception as e:
    # If imports fail, the plugin remains a stub.
    pass
ECHO is off.
def integrate_with_gui(gui):
    " " "Call this to integrate a defrag action into the GUI (example only)." " "
    def run_defrag():
        if not gui.disk:
            gui.log_msg("Open/Init disk first")
            return
        gui.log_msg("Starting defrag (plugin)...")
        defrag_disk(gui.disk_path)
        gui.log_msg("Defrag (plugin) finished.")
    return run_defrag
