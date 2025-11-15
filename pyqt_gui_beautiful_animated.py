# pyqt_gui_beautiful_animated.py
# Upgraded Beautiful SimpleFS GUI with:
#  - animations for block changes
#  - custom SVG icons auto-created if missing
#  - dark/light theme toggle
#  - embedded matplotlib fragmentation chart
#
# Place this file in the same folder as simplefs.py and run:
#   python pyqt_gui_beautiful_animated.py

import sys, os, math, time
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QTreeWidget, QTreeWidgetItem,
    QTextEdit, QLineEdit, QPushButton, QFileDialog, QLabel, QHBoxLayout,
    QVBoxLayout, QSplitter, QToolBar, QMessageBox, QInputDialog,
    QSpinBox, QGraphicsView, QGraphicsScene, QGraphicsRectItem, QStyle,
    QMenu, QStatusBar, QSizePolicy
)
from PyQt6.QtGui import QIcon, QColor, QBrush, QFont, QAction

from PyQt6.QtCore import Qt, QRectF, QSize, QPropertyAnimation, QEasingCurve, QPointF
# matplotlib embedding
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure

# import backend (your existing code)
try:
    from simplefs import Disk, SimpleFS, BLOCK_SIZE, TOTAL_BLOCKS
except Exception as e:
    raise RuntimeError("Could not import simplefs.py. Put it in same folder.") from e

# --------- constants ----------
BLOCKS_PER_ROW = 32
SQUARE_SIZE = 14
SQUARE_SPACING = 2
METADATA_BLOCK = 0

# simple light/dark stylesheet sets
LIGHT_STYLE = """
QMainWindow { background: #f6f8fb; }
QToolBar { background: #ffffff; spacing: 6px; }
QPushButton { padding:6px 10px; border-radius:6px; }
QLineEdit { padding:6px; border-radius:6px; background: #ffffff; }
QTreeWidget, QTextEdit { background: #ffffff; border-radius:6px; }
"""

DARK_STYLE = """
QMainWindow { background: #181a1b; color: #ddd; }
QToolBar { background: #242526; spacing: 6px; }
QPushButton { padding:6px 10px; border-radius:6px; color: #eee; background: #2b2d2e; }
QLineEdit { padding:6px; border-radius:6px; background: #1f2122; color: #ddd; }
QTreeWidget, QTextEdit { background: #1f2122; color: #ddd; border-radius:6px; }
"""

# ---------- SVG icon generator ----------
SVG_ICONS = {
    "icon_open.svg": """<svg width="24" height="24" xmlns="http://www.w3.org/2000/svg">
  <rect x="2" y="6" width="20" height="14" rx="2" ry="2" fill="#3b82f6"/>
  <path d="M3 6 L12 2 L21 6" fill="#60a5fa"/>
</svg>
""",
    "icon_init.svg": """<svg width="24" height="24" xmlns="http://www.w3.org/2000/svg">
  <rect x="3" y="3" width="18" height="18" rx="3" fill="#10b981"/>
  <text x="12" y="16" font-size="10" text-anchor="middle" fill="white">N</text>
</svg>
""",
    "icon_fsck.svg": """<svg width="24" height="24" xmlns="http://www.w3.org/2000/svg">
  <circle cx="12" cy="12" r="10" fill="#f97316"/>
  <path d="M10 8 L14 12 L9 15" stroke="white" stroke-width="2" fill="none"/>
</svg>
""",
    "icon_theme.svg": """<svg width="24" height="24" xmlns="http://www.w3.org/2000/svg">
  <circle cx="12" cy="12" r="10" fill="#8b5cf6"/>
  <path d="M12 4 L12 20" stroke="#fff" stroke-width="2"/>
</svg>
"""
}

def ensure_icons():
    for name, svg in SVG_ICONS.items():
        if not os.path.exists(name):
            with open(name, "w", encoding="utf-8") as f:
                f.write(svg)

# ---------- small helper for animations ----------
def pulse_item(item, duration=700):
    # animate opacity using QPropertyAnimation on brush color alpha
    # QGraphicsRectItem doesn't expose opacity on brush directly; use setOpacity
    anim = QPropertyAnimation(item, b"opacity")
    anim.setDuration(duration)
    anim.setStartValue(1.0)
    anim.setKeyValueAt(0.5, 0.2)
    anim.setEndValue(1.0)
    anim.setEasingCurve(QEasingCurve.Type.InOutQuad)
    anim.start()
    # keep reference so it isn't garbage-collected immediately
    item._anim = anim

# ---------- Block rect subclass ----------
class BlockRect(QGraphicsRectItem):
    def __init__(self, idx, rect, color):
        super().__init__(rect)
        self.idx = idx
        self.setBrush(QBrush(color))
        self.setPen(QColor("#444"))
        self.setAcceptHoverEvents(True)
        self.setFlag(QGraphicsRectItem.GraphicsItemFlag.ItemIsSelectable, True)

    def hoverEnterEvent(self, event):
        self.setPen(QColor("#fff"))
        super().hoverEnterEvent(event)

    def hoverLeaveEvent(self, event):
        self.setPen(QColor("#444"))
        super().hoverLeaveEvent(event)

# ---------- Matplotlib widget ----------
class FragCanvas(FigureCanvas):
    def __init__(self, parent=None, width=3, height=1.5, dpi=100):
        fig = Figure(figsize=(width, height), dpi=dpi, tight_layout=True)
        super().__init__(fig)
        self.setParent(parent)
        self.ax = fig.add_subplot(111)
        self.ax.axis('off')

    def plot_frag(self, used, free):
        self.ax.clear()
        labels = ['Used', 'Free']
        sizes = [used, free]
        colors = ['#e74c3c', '#2ecc71']
        self.ax.pie(sizes, labels=labels, colors=colors, autopct='%1.0f%%', startangle=90, textprops={'color':'white' if self.figure.get_facecolor()[0]<0.5 else 'black'})
        self.draw()

# ---------- Main Window ----------
class AnimatedBeautifulWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("SimpleFS — Animated Beautiful GUI")
        self.resize(1200, 760)
        ensure_icons()
        self.fs = None
        self.disk = None
        self.disk_path = "disk.img"
        self.dark_mode = False

        # toolbar
        self.toolbar = QToolBar("Main")
        self.addToolBar(self.toolbar)
        self.add_toolbar_actions()

        # layout
        self._create_main_layout()
        self.apply_theme()

        # initial empty map
        self.draw_blockmap_empty()

    def add_toolbar_actions(self):
        self.act_open = QAction(QIcon("icon_open.svg"), "Open Disk", self)
        self.act_init = QAction(QIcon("icon_init.svg"), "Init Disk", self)
        self.act_fsck = QAction(QIcon("icon_fsck.svg"), "Check (fsck)", self)
        self.act_fsck_repair = QAction(QIcon("icon_fsck.svg"), "Repair (fsck --repair)", self)
        self.act_theme = QAction(QIcon("icon_theme.svg"), "Toggle Theme", self)

        self.toolbar.addAction(self.act_open)
        self.toolbar.addAction(self.act_init)
        self.toolbar.addSeparator()
        self.toolbar.addAction(self.act_fsck)
        self.toolbar.addAction(self.act_fsck_repair)
        self.toolbar.addSeparator()
        self.toolbar.addAction(self.act_theme)

        # connect
        self.act_open.triggered.connect(self.open_disk_dialog)
        self.act_init.triggered.connect(self.init_disk_dialog)
        self.act_fsck.triggered.connect(lambda: self.run_fsck(False))
        self.act_fsck_repair.triggered.connect(lambda: self.run_fsck(True))
        self.act_theme.triggered.connect(self.toggle_theme)

    def _create_main_layout(self):
        # left side: tree & controls
        left_w = QWidget()
        left_v = QVBoxLayout()
        left_w.setLayout(left_v)

        # disk row
        row = QHBoxLayout()
        self.disk_input = QLineEdit(self.disk_path)
        btn_open = QPushButton("Open")
        btn_init = QPushButton("Init")
        btn_open.clicked.connect(self.open_disk_inline)
        btn_init.clicked.connect(self.init_disk_inline)
        row.addWidget(QLabel("Disk:"))
        row.addWidget(self.disk_input)
        row.addWidget(btn_open)
        row.addWidget(btn_init)
        left_v.addLayout(row)

        # file tree
        left_v.addWidget(QLabel("Files"))
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["Path", "Size", "Blocks"])
        self.tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self.on_tree_context)
        left_v.addWidget(self.tree, 6)

        # file ops
        ops = QHBoxLayout()
        btn_create = QPushButton("Create"); btn_create.clicked.connect(self.create_file_dialog)
        btn_delete = QPushButton("Delete"); btn_delete.clicked.connect(self.delete_selected)
        btn_write = QPushButton("Write"); btn_write.clicked.connect(self.write_selected)
        btn_read = QPushButton("Read"); btn_read.clicked.connect(self.read_selected)
        btn_export = QPushButton("Export"); btn_export.clicked.connect(self.export_selected)
        ops.addWidget(btn_create); ops.addWidget(btn_delete); ops.addWidget(btn_write); ops.addWidget(btn_read); ops.addWidget(btn_export)
        left_v.addLayout(ops)

        # right side: blockmap + preview + chart
        right_w = QWidget()
        right_v = QVBoxLayout()
        right_w.setLayout(right_v)

        # graphics view for blockmap
        right_v.addWidget(QLabel("Block Map"))
        self.scene = QGraphicsScene()
        self.view = QGraphicsView(self.scene)
        self.view.setRenderHints(self.view.renderHints())
        right_v.addWidget(self.view, 6)

        # preview and chart
        preview_row = QHBoxLayout()
        self.preview = QTextEdit(); self.preview.setReadOnly(True)
        self.preview.setMinimumWidth(300)
        self.frag_canvas = FragCanvas(width=3.0, height=2.0)
        preview_row.addWidget(self.preview, 3)
        preview_row.addWidget(self.frag_canvas, 2)
        right_v.addLayout(preview_row, 3)

        # logs
        right_v.addWidget(QLabel("Logs"))
        self.log = QTextEdit(); self.log.setReadOnly(True)
        right_v.addWidget(self.log, 2)

        # footer simulation controls
        footer = QHBoxLayout()
        self.block_spin = QSpinBox(); self.block_spin.setRange(1, TOTAL_BLOCKS-1); self.block_spin.setValue(10)
        self.raw_input = QLineEdit("ORPHAN_DATA")
        btn_raw = QPushButton("Raw Write Now"); btn_raw.clicked.connect(self.simulate_raw_now)
        footer.addWidget(QLabel("Sim Block:")); footer.addWidget(self.block_spin); footer.addWidget(QLabel("Data:")); footer.addWidget(self.raw_input); footer.addWidget(btn_raw)
        right_v.addLayout(footer)

        splitter = QSplitter()
        splitter.addWidget(left_w)
        splitter.addWidget(right_w)
        splitter.setStretchFactor(0, 2)
        splitter.setStretchFactor(1, 5)
        self.setCentralWidget(splitter)

    # ---------- utilities ----------
    def log_msg(self, s):
        ts = time.strftime("%H:%M:%S")
        self.log.append(f"[{ts}] {s}")
        self.statusBar().showMessage(s, 3000)

    def apply_theme(self):
        if self.dark_mode:
            self.setStyleSheet(DARK_STYLE)
        else:
            self.setStyleSheet(LIGHT_STYLE)

    def toggle_theme(self):
        self.dark_mode = not self.dark_mode
        self.apply_theme()
        self.log_msg("Toggled theme")

    # ---------- blockmap drawing ----------
    def draw_blockmap_empty(self):
        self.scene.clear()
        total = TOTAL_BLOCKS
        cols = BLOCKS_PER_ROW
        rows = math.ceil(total / cols)
        idx = 0
        for r in range(rows):
            for c in range(cols):
                if idx >= total:
                    break
                x = c*(SQUARE_SIZE + SQUARE_SPACING)
                y = r*(SQUARE_SIZE + SQUARE_SPACING)
                rect = QRectF(x, y, SQUARE_SIZE, SQUARE_SIZE)
                color = QColor("#ffcc66") if idx==METADATA_BLOCK else QColor("#eeeeee")
                item = BlockRect(idx, rect, color)
                self.scene.addItem(item)
                idx += 1

    def draw_blockmap(self):
        self.scene.clear()
        if not self.fs:
            self.draw_blockmap_empty()
            return
        bmp = self.fs.meta.get("bitmap", [0]*TOTAL_BLOCKS)
        total = TOTAL_BLOCKS
        cols = BLOCKS_PER_ROW
        rows = math.ceil(total / cols)
        idx = 0
        # store items to allow animation later
        self._block_items = {}
        for r in range(rows):
            for c in range(cols):
                if idx >= total:
                    break
                x = c*(SQUARE_SIZE + SQUARE_SPACING)
                y = r*(SQUARE_SIZE + SQUARE_SPACING)
                rect = QRectF(x, y, SQUARE_SIZE, SQUARE_SIZE)
                if idx == METADATA_BLOCK:
                    color = QColor("#ffcc66")
                elif bmp[idx] == 1:
                    color = QColor("#e74c3c")
                else:
                    color = QColor("#2ecc71")
                item = BlockRect(idx, rect, color)
                item.setToolTip(f"Block {idx}")
                self.scene.addItem(item)
                self._block_items[idx] = item
                idx += 1
        # update frag chart
        used = sum(bmp)
        free = len(bmp)-used
        self.frag_canvas.plot_frag(used, free)

    # ---------- disk/fs actions ----------
    def open_disk_dialog(self):
        p,_ = QFileDialog.getOpenFileName(self, "Open disk image", ".", "Disk images (*.img);;All Files (*)")
        if p:
            self.disk_input.setText(p); self.open_disk(p)

    def init_disk_dialog(self):
        p,_ = QFileDialog.getSaveFileName(self, "Create disk image", "disk.img", "Disk images (*.img);;All Files (*)")
        if p:
            self.disk_input.setText(p); self.init_disk(p)

    def open_disk_inline(self):
        p = self.disk_input.text().strip()
        if p: self.open_disk(p)

    def init_disk_inline(self):
        p = self.disk_input.text().strip()
        if p: self.init_disk(p)

    def open_disk(self, path):
        if not os.path.exists(path):
            self.log_msg(f"Disk not found: {path}"); return
        try:
            self.disk = Disk(path, create_if_missing=False)
            self.fs = SimpleFS(self.disk)
            self.log_msg(f"Opened disk: {path}")
            self.refresh_all()
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))

    def init_disk(self, path):
        try:
            d = Disk(path, create_if_missing=True)
            fs = SimpleFS(d)
            self.disk = d; self.fs = fs
            self.log_msg(f"Initialized disk: {path}")
            self.refresh_all()
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))

    def refresh_all(self):
        self.tree.clear()
        if not self.fs:
            self.draw_blockmap_empty()
            return
        for p, ino in sorted(self.fs.meta.get("inodes", {}).items()):
            item = QTreeWidgetItem([p, str(ino.get("size",0)), str(len(ino.get("blocks",[])))])
            self.tree.addTopLevelItem(item)
        self.draw_blockmap()
        self.preview.clear()

    # context menu
    def on_tree_context(self, pos):
        item = self.tree.itemAt(pos)
        if not item: return
        menu = QMenu()
        menu.addAction("Read", lambda: self.read_path(item.text(0)))
        menu.addAction("Export", lambda: self.export_path(item.text(0)))
        menu.addAction("Delete", lambda: self.delete_path(item.text(0)))
        menu.exec(self.tree.mapToGlobal(pos))

    def create_file_dialog(self):
        if not self.fs:
            QMessageBox.warning(self, "Create", "Open or Init disk first."); return
        path,ok = QInputDialog.getText(self, "Create file", "File path (e.g. /notes.txt):")
        if not ok or not path: return
        try:
            self.fs.create_file(path); self.log_msg(f"Created {path}"); self.refresh_all()
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))

    def delete_selected(self): 
        item = self.tree.currentItem()
        if item: self.delete_path(item.text(0))

    def delete_path(self, path):
        if not self.fs: return
        confirm = QMessageBox.question(self, "Delete", f"Delete {path}?", QMessageBox.StandardButtons.Yes | QMessageBox.StandardButtons.No)
        if confirm != QMessageBox.StandardButtons.Yes: return
        try:
            self.fs.delete_file(path); self.log_msg(f"Deleted {path}"); self.refresh_all()
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))

    def write_selected(self):
        item = self.tree.currentItem()
        path = item.text(0) if item else None
        if not self.fs: QMessageBox.warning(self,"Write","Open/Init disk first"); return
        if not path:
            path,ok = QInputDialog.getText(self,"Write","File path (e.g. /file.txt):")
            if not ok or not path: return
            if path not in self.fs.meta.get("inodes", {}):
                self.fs.create_file(path)
        offset,ok = QInputDialog.getInt(self,"Write","Offset:",0,0)
        if not ok: return
        data,ok = QInputDialog.getText(self,"Write","Data:")
        if not ok: return
        try:
            self.fs.write_file(path, offset, data.encode("utf-8"))
            self.log_msg(f"Wrote to {path}"); self.refresh_all()
        except Exception as e:
            QMessageBox.critical(self,"Error",str(e))

    def read_selected(self):
        item = self.tree.currentItem()
        if item: self.read_path(item.text(0))

    def read_path(self, path):
        if not self.fs: return
        offset,ok = QInputDialog.getInt(self,"Read","Offset:",0,0)
        if not ok: return
        length,ok = QInputDialog.getInt(self,"Read","Length:",200,1)
        if not ok: return
        try:
            b = self.fs.read_file(path, offset, length)
            txt = b.decode("utf-8", errors="replace")
            self.preview.setPlainText(txt); self.log_msg(f"Read {len(b)} bytes")
        except Exception as e:
            QMessageBox.critical(self,"Error",str(e))

    def export_selected(self):
        item = self.tree.currentItem()
        if item: self.export_path(item.text(0))

    def export_path(self, path):
        if not self.fs: return
        ino = self.fs.meta["inodes"].get(path)
        if not ino: return
        data = self.fs.read_file(path, 0, ino.get("size",0))
        out,_ = QFileDialog.getSaveFileName(self,"Save file", os.path.basename(path))
        if not out: return
        with open(out,"wb") as f: f.write(data)
        self.log_msg(f"Exported {path} to {out}")

    def simulate_raw_now(self):
        # raw write using footer controls
        if not os.path.exists(self.disk_input.text().strip()) and not self.fs:
            QMessageBox.warning(self,"Simulate","Open or Init disk first."); return
        blk = int(self.block_spin.value())
        data = self.raw_input.text().encode("utf-8")
        try:
            if not self.disk:
                self.disk = Disk(self.disk_input.text().strip(), create_if_missing=False)
            self.disk.write_block(blk, data)
            self.log_msg(f"Raw wrote data to block {blk}")
            self.refresh_all()
        except Exception as e:
            QMessageBox.critical(self,"Error",str(e))

    def run_fsck(self, repair=False):
        if not self.fs:
            QMessageBox.warning(self,"FSCK","Open or Init disk first"); return
        # capture bitmap before and after to animate changed blocks
        before = list(self.fs.meta.get("bitmap", []))
        try:
            self.fs.fsck(repair=repair)
            self.log_msg("fsck finished (repair=%s)" % str(repair))
        except Exception as e:
            QMessageBox.critical(self,"Error",str(e))
            return
        self.refresh_all()
        after = list(self.fs.meta.get("bitmap", []))
        # animate blocks that changed from 0->1 (newly allocated) to highlight recovery
        changed = [i for i,(b0,b1) in enumerate(zip(before,after)) if b0==0 and b1==1]
        for idx in changed:
            item = getattr(self, "_block_items", {}).get(idx)
            if item:
                pulse_item(item, duration=900)
        if changed:
            self.log_msg(f"Animated {len(changed)} recovered blocks")

# ---------- app entry ----------
def main():
    app = QApplication(sys.argv)
    app.setFont(QFont("Segoe UI", 9))
    w = AnimatedBeautifulWindow()
    w.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
