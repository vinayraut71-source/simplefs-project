# pyqt_gui.py
# Corrected SimpleFS PyQt6 GUI for Windows
# Make sure simplefs.py (your backend) is in the same folder.

import sys
import os
from PyQt6.QtWidgets import (
    QApplication, QWidget, QPushButton, QVBoxLayout, QHBoxLayout, QLabel,
    QListWidget, QTextEdit, QLineEdit, QMessageBox, QFileDialog,
    QGridLayout, QInputDialog, QSpinBox
)
from PyQt6.QtGui import QTextCursor
from PyQt6.QtCore import Qt

try:
    from simplefs import Disk, SimpleFS
except Exception as e:
    raise RuntimeError("Make sure simplefs.py exists in the same folder.") from e

BLOCKS_PER_ROW = 32


class SimpleFSGui(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("SimpleFS Desktop GUI")
        self.resize(1000, 700)
        self.fs = None
        self.disk = None
        self.disk_path = "disk.img"

        # create widgets (no signal connections yet)
        self._create_widgets()

        # now that widgets exist, define behavior methods are part of class already
        # connect signals AFTER methods exist
        self._connect_signals()

        self.log("GUI ready. Use 'Open Disk' or 'Init Disk' to begin.")

    # ----------------- widget creation -----------------
    def _create_widgets(self):
        self.main_layout = QHBoxLayout(self)

        # ===== LEFT COLUMN =====
        self.left = QVBoxLayout()

        # Disk controls
        self.disk_row = QHBoxLayout()
        self.disk_input = QLineEdit(self.disk_path)
        self.disk_row.addWidget(QLabel("Disk path:"))
        self.disk_row.addWidget(self.disk_input)
        self.btn_open = QPushButton("Open Disk")
        self.btn_init = QPushButton("Init Disk")
        self.disk_row.addWidget(self.btn_open)
        self.disk_row.addWidget(self.btn_init)
        self.left.addLayout(self.disk_row)

        # File list
        self.left.addWidget(QLabel("Files"))
        self.file_list = QListWidget()
        self.left.addWidget(self.file_list)

        # File operations
        self.file_ops = QHBoxLayout()
        self.btn_create = QPushButton("Create")
        self.btn_delete = QPushButton("Delete")
        self.btn_read = QPushButton("Read")
        self.btn_write = QPushButton("Write")
        self.file_ops.addWidget(self.btn_create)
        self.file_ops.addWidget(self.btn_delete)
        self.file_ops.addWidget(self.btn_read)
        self.file_ops.addWidget(self.btn_write)
        self.left.addLayout(self.file_ops)

        # FSCK
        self.fs_row = QHBoxLayout()
        self.btn_fsck = QPushButton("Run fsck")
        self.btn_fsck_repair = QPushButton("Run fsck --repair")
        self.fs_row.addWidget(self.btn_fsck)
        self.fs_row.addWidget(self.btn_fsck_repair)
        self.left.addLayout(self.fs_row)

        # Crash simulator
        self.crash_row = QHBoxLayout()
        self.block_spin = QSpinBox()
        self.block_spin.setRange(1, 1023)
        self.block_spin.setValue(10)
        self.raw_data_input = QLineEdit("RAW_CRASH_DATA")
        self.btn_raw_write = QPushButton("Simulate raw write")
        self.crash_row.addWidget(QLabel("Block:"))
        self.crash_row.addWidget(self.block_spin)
        self.crash_row.addWidget(QLabel("Data:"))
        self.crash_row.addWidget(self.raw_data_input)
        self.crash_row.addWidget(self.btn_raw_write)
        self.left.addLayout(self.crash_row)

        # Export button
        self.export_row = QHBoxLayout()
        self.btn_export = QPushButton("Export selected file")
        self.export_row.addWidget(self.btn_export)
        self.left.addLayout(self.export_row)

        self.main_layout.addLayout(self.left, 3)

        # ===== RIGHT COLUMN =====
        self.right = QVBoxLayout()

        # Block map
        self.right.addWidget(QLabel("Block Map"))
        self.grid_widget = QWidget()
        self.grid_layout = QGridLayout()
        self.grid_layout.setSpacing(2)
        self.grid_widget.setLayout(self.grid_layout)
        self.right.addWidget(self.grid_widget, 4)

        # File details
        self.right.addWidget(QLabel("Details"))
        self.details = QTextEdit()
        self.details.setReadOnly(True)
        self.right.addWidget(self.details, 2)

        # Logs
        self.right.addWidget(QLabel("Log"))
        self.log_view = QTextEdit()
        self.log_view.setReadOnly(True)
        self.right.addWidget(self.log_view, 2)

        self.main_layout.addLayout(self.right, 5)

        self.block_buttons = []

    # ----------------- connect signals -----------------
    def _connect_signals(self):
        self.btn_open.clicked.connect(self.open_disk)
        self.btn_init.clicked.connect(self.init_disk)
        self.btn_create.clicked.connect(self.create_file)
        self.btn_delete.clicked.connect(self.delete_file)
        self.btn_read.clicked.connect(self.read_file)
        self.btn_write.clicked.connect(self.write_file)
        self.btn_fsck.clicked.connect(lambda: self.run_fsck(False))
        self.btn_fsck_repair.clicked.connect(lambda: self.run_fsck(True))
        self.btn_raw_write.clicked.connect(self.simulate_raw_write)
        self.btn_export.clicked.connect(self.export_file)
        self.file_list.itemSelectionChanged.connect(self.on_file_selected)

    # ----------------- helper methods -----------------
    def log(self, msg):
        self.log_view.append(msg)
        self.log_view.moveCursor(QTextCursor.MoveOperation.End)

    def clear_block_map(self):
        for i in reversed(range(self.grid_layout.count())):
            w = self.grid_layout.takeAt(i).widget()
            if w:
                w.setParent(None)
        self.block_buttons = []

    def draw_block_map(self):
        self.clear_block_map()
        if not self.fs:
            return
        bmp = self.fs.meta.get("bitmap", [0] * 1024)
        total = len(bmp)
        rows = (total + BLOCKS_PER_ROW - 1) // BLOCKS_PER_ROW
        idx = 0
        for r in range(rows):
            for c in range(BLOCKS_PER_ROW):
                if idx >= total:
                    break
                btn = QPushButton(str(idx))
                btn.setFixedSize(28, 20)
                used = bmp[idx] == 1
                if idx == 0:
                    btn.setStyleSheet("background: orange;")
                elif used:
                    btn.setStyleSheet("background: red;")
                else:
                    btn.setStyleSheet("background: lightgreen;")
                # bind the click using lambda capture
                btn.clicked.connect(self.make_block_click(idx))
                self.grid_layout.addWidget(btn, r, c)
                self.block_buttons.append(btn)
                idx += 1

    def make_block_click(self, block_id):
        def click():
            if not self.fs:
                self.details.append("No disk mounted.")
                return
            b = self.fs.disk.read_block(block_id)
            data = b.strip(b"\x00")[:200].decode("utf-8", errors="replace")
            self.details.append(f"\nBlock {block_id}: {data}")
            # show owners
            owners = []
            for p, ino in self.fs.meta.get("inodes", {}).items():
                if block_id in ino.get("blocks", []):
                    owners.append(p)
            if owners:
                self.details.append("Owners:")
                for o in owners:
                    self.details.append(f"  {o}")
            else:
                self.details.append("Not referenced by any inode.")
        return click

    # ----------------- disk & fs actions -----------------
    def open_disk(self):
        path = self.disk_input.text().strip()
        if not os.path.exists(path):
            QMessageBox.warning(self, "Open Disk", f"File not found: {path}")
            return
        try:
            self.disk = Disk(path, create_if_missing=False)
            self.fs = SimpleFS(self.disk)
            self.disk_path = path
            self.log(f"Opened disk: {path}")
            self.refresh_ui()
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))

    def init_disk(self):
        path = self.disk_input.text().strip()
        try:
            d = Disk(path, create_if_missing=True)
            fs = SimpleFS(d)
            self.disk = d
            self.fs = fs
            self.disk_path = path
            self.log(f"Initialized disk: {path}")
            self.refresh_ui()
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))

    def refresh_ui(self):
        self.file_list.clear()
        self.details.clear()
        if not self.fs:
            self.log("No disk mounted.")
            self.clear_block_map()
            return
        for p, ino in self.fs.meta.get("inodes", {}).items():
            self.file_list.addItem(f"{p}  {ino.get('size', 0)} bytes  blocks:{len(ino.get('blocks', []))}")
        self.draw_block_map()

    def on_file_selected(self):
        item = self.file_list.currentItem()
        self.details.clear()
        if not item or not self.fs:
            return
        path = item.text().split()[0]
        ino = self.fs.meta["inodes"].get(path)
        if ino:
            self.details.append(f"Path: {path}")
            self.details.append(f"Size: {ino.get('size', 0)} bytes")
            self.details.append(f"Blocks: {ino.get('blocks', [])}")

    def create_file(self):
        if not self.fs:
            QMessageBox.warning(self, "Create", "Mount a disk first.")
            return
        name, ok = QInputDialog.getText(self, "Create File", "Enter path (e.g. /file.txt):")
        if ok and name:
            try:
                self.fs.create_file(name)
                self.log(f"Created {name}")
                self.refresh_ui()
            except Exception as e:
                QMessageBox.critical(self, "Error", str(e))

    def delete_file(self):
        if not self.fs:
            QMessageBox.warning(self, "Delete", "Mount a disk first.")
            return
        item = self.file_list.currentItem()
        if not item:
            QMessageBox.warning(self, "Delete", "Select a file first.")
            return
        path = item.text().split()[0]
        try:
            self.fs.delete_file(path)
            self.log(f"Deleted {path}")
            self.refresh_ui()
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))

    def read_file(self):
        if not self.fs:
            QMessageBox.warning(self, "Read", "Mount a disk first.")
            return
        item = self.file_list.currentItem()
        if not item:
            QMessageBox.warning(self, "Read", "Select a file first.")
            return
        path = item.text().split()[0]
        offset, ok = QInputDialog.getInt(self, "Read", "Offset:", 0, 0)
        if not ok:
            return
        length, ok = QInputDialog.getInt(self, "Read", "Length:", 200, 1)
        if not ok:
            return
        try:
            b = self.fs.read_file(path, offset, length)
            text = b.decode("utf-8", errors="replace")
            self.details.append(f"\n--- Read {len(b)} bytes ---\n{text}")
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))

    def write_file(self):
        if not self.fs:
            QMessageBox.warning(self, "Write", "Mount a disk first.")
            return
        item = self.file_list.currentItem()
        path = item.text().split()[0] if item else ""
        if not path:
            path, ok = QInputDialog.getText(self, "Write", "Enter path:")
            if not ok or not path:
                return
            try:
                if path not in self.fs.meta.get("inodes", {}):
                    self.fs.create_file(path)
            except Exception as e:
                QMessageBox.critical(self, "Error", str(e))
                return
        offset, ok = QInputDialog.getInt(self, "Write", "Offset:", 0, 0)
        if not ok:
            return
        data, ok = QInputDialog.getText(self, "Write", "Data:")
        if not ok:
            return
        try:
            self.fs.write_file(path, offset, data.encode("utf-8"))
            self.log(f"Wrote to {path}")
            self.refresh_ui()
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))

    def run_fsck(self, repair=False):
        if not self.fs:
            QMessageBox.warning(self, "FSCK", "Mount a disk first.")
            return
        try:
            self.fs.fsck(repair=repair)
            self.log("fsck completed.")
            self.refresh_ui()
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))

    def simulate_raw_write(self):
        if not self.disk:
            QMessageBox.warning(self, "Sim Raw", "Open or Init a disk first.")
            return
        blk = int(self.block_spin.value())
        data = self.raw_data_input.text().encode("utf-8")
        try:
            self.disk.write_block(blk, data)
            self.log(f"Wrote raw bytes to block {blk}")
            self.refresh_ui()
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))

    def export_file(self):
        if not self.fs:
            QMessageBox.warning(self, "Export", "Mount a disk first.")
            return
        item = self.file_list.currentItem()
        if not item:
            QMessageBox.warning(self, "Export", "Select a file first.")
            return
        path = item.text().split()[0]
        ino = self.fs.meta["inodes"].get(path)
        if not ino:
            QMessageBox.warning(self, "Export", "Invalid selection.")
            return
        try:
            data = self.fs.read_file(path, 0, ino.get("size", 0))
            out, _ = QFileDialog.getSaveFileName(self, "Save File", os.path.basename(path))
            if not out:
                return
            with open(out, "wb") as f:
                f.write(data)
            QMessageBox.information(self, "Export", f"Saved to {out}")
            self.log(f"Exported {path} to {out}")
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))


def main():
    app = QApplication(sys.argv)
    win = SimpleFSGui()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
