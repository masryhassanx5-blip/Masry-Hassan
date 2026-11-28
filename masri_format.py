"""
مصري فورمات - Masri Format
محوّل وسائط (فيديو / صوت / صور) بواجهة رسومية فوق FFmpeg.

المتطلبات:  pip install PySide6
ضع ffmpeg.exe و ffprobe.exe بجوار هذا الملف (أو ثبّتهما في PATH).
"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import Qt, QProcess, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QApplication, QComboBox, QFileDialog, QHBoxLayout, QHeaderView, QLabel,
    QMainWindow, QMessageBox, QProgressBar, QPushButton, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QWidget, QAbstractItemView,
)

APP_NAME = "مصري فورمات"

# (الاسم الظاهر، الامتداد، وسائط ffmpeg)
PRESETS = [
    ("فيديو ← MP4 جودة عالية", "mp4",
     ["-c:v", "libx264", "-crf", "20", "-preset", "medium", "-c:a", "aac", "-b:a", "192k"]),
    ("فيديو ← MP4 حجم صغير", "mp4",
     ["-c:v", "libx264", "-crf", "28", "-preset", "fast", "-vf", "scale=-2:720",
      "-c:a", "aac", "-b:a", "128k"]),
    ("فيديو ← MP4 متوافق مع الهاتف", "mp4",
     ["-c:v", "libx264", "-profile:v", "main", "-pix_fmt", "yuv420p", "-crf", "23",
      "-vf", "scale=-2:720", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart"]),
    ("فيديو ← MKV", "mkv", ["-c:v", "libx264", "-crf", "20", "-c:a", "aac", "-b:a", "192k"]),
    ("فيديو ← AVI", "avi", ["-c:v", "mpeg4", "-q:v", "4", "-c:a", "libmp3lame", "-q:a", "4"]),
    ("فيديو ← WebM", "webm", ["-c:v", "libvpx-vp9", "-crf", "32", "-b:v", "0",
                              "-c:a", "libopus", "-b:a", "128k"]),
    ("استخراج الصوت ← MP3", "mp3", ["-vn", "-c:a", "libmp3lame", "-b:a", "192k"]),
    ("صوت ← MP3", "mp3", ["-vn", "-c:a", "libmp3lame", "-b:a", "192k"]),
    ("صوت ← AAC (M4A)", "m4a", ["-vn", "-c:a", "aac", "-b:a", "192k"]),
    ("صوت ← WAV", "wav", ["-vn", "-c:a", "pcm_s16le"]),
    ("صوت ← FLAC", "flac", ["-vn", "-c:a", "flac"]),
    ("صوت ← OGG", "ogg", ["-vn", "-c:a", "libvorbis", "-q:a", "5"]),
    ("صورة ← JPG", "jpg", ["-q:v", "2"]),
    ("صورة ← PNG", "png", []),
    ("صورة ← WebP", "webp", ["-q:v", "80"]),
]

WAITING, RUNNING, DONE, FAILED, CANCELED = "في الانتظار", "جارٍ التحويل", "تم ✓", "فشل ✗", "أُلغي"


def find_tool(name):
    exe = name + (".exe" if os.name == "nt" else "")
    bases = [Path(getattr(sys, "_MEIPASS", Path(__file__).parent)), Path(sys.executable).parent]
    for b in bases:
        if (b / exe).exists():
            return str(b / exe)
    return shutil.which(name)


def media_duration(ffprobe, path):
    """مدة الملف بالثواني (0 إن لم تتوفر)."""
    if not ffprobe:
        return 0.0
    try:
        flags = 0x08000000 if os.name == "nt" else 0
        r = subprocess.run(
            [ffprobe, "-v", "error", "-show_entries", "format=duration",
             "-of", "default=nw=1:nk=1", path],
            capture_output=True, text=True, timeout=20, creationflags=flags)
        return float(r.stdout.strip())
    except Exception:
        return 0.0


def unique_path(p: Path) -> Path:
    if not p.exists():
        return p
    i = 1
    while True:
        q = p.with_name(f"{p.stem}_{i}{p.suffix}")
        if not q.exists():
            return q
        i += 1


class Table(QTableWidget):
    """جدول يقبل سحب وإفلات الملفات."""

    def __init__(self, on_files):
        super().__init__(0, 3)
        self.on_files = on_files
        self.setAcceptDrops(True)
        self.setHorizontalHeaderLabels(["الملف", "الحالة", "التقدم"])
        h = self.horizontalHeader()
        h.setSectionResizeMode(0, QHeaderView.Stretch)
        h.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        h.setSectionResizeMode(2, QHeaderView.Fixed)
        self.setColumnWidth(2, 200)
        self.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.setEditTriggers(QAbstractItemView.NoEditTriggers)

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    dragMoveEvent = dragEnterEvent

    def dropEvent(self, e):
        self.on_files([u.toLocalFile() for u in e.mimeData().urls()])


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(APP_NAME)
        self.resize(900, 560)
        self.setLayoutDirection(Qt.RightToLeft)
        self.ffmpeg, self.ffprobe = find_tool("ffmpeg"), find_tool("ffprobe")
        self.jobs = []          # كل عنصر: dict
        self.proc = None
        self.current = None
        self.canceled = False
        self.out_dir = Path.home() / "MasriFormat"

        root = QWidget()
        self.setCentralWidget(root)
        lay = QVBoxLayout(root)

        top = QHBoxLayout()
        for text, fn in [("➕ إضافة ملفات", self.pick_files), ("📁 إضافة مجلد", self.pick_folder),
                         ("🗑 حذف المحدد", self.remove_selected), ("🧹 مسح الكل", self.clear_all)]:
            b = QPushButton(text)
            b.clicked.connect(fn)
            top.addWidget(b)
        top.addStretch()
        lay.addLayout(top)

        self.table = Table(self.add_paths)
        lay.addWidget(self.table)

        opts = QHBoxLayout()
        opts.addWidget(QLabel("التحويل إلى:"))
        self.preset = QComboBox()
        self.preset.addItems([p[0] for p in PRESETS])
        self.preset.setMinimumWidth(260)
        opts.addWidget(self.preset)
        opts.addStretch()
        self.out_btn = QPushButton()
        self.out_btn.clicked.connect(self.pick_out)
        self.refresh_out()
        opts.addWidget(self.out_btn)
        open_btn = QPushButton("فتح المجلد")
        open_btn.clicked.connect(lambda: (self.out_dir.mkdir(parents=True, exist_ok=True),
                                          QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.out_dir)))))
        opts.addWidget(open_btn)
        lay.addLayout(opts)

        run = QHBoxLayout()
        self.start_btn = QPushButton("▶ ابدأ التحويل")
        self.start_btn.clicked.connect(self.start)
        self.stop_btn = QPushButton("⏹ إيقاف")
        self.stop_btn.clicked.connect(self.stop)
        self.stop_btn.setEnabled(False)
        run.addWidget(self.start_btn)
        run.addWidget(self.stop_btn)
        run.addStretch()
        lay.addLayout(run)

        self.statusBar().showMessage("اسحب الملفات وأفلتها هنا، أو استخدم زر الإضافة.")
        if not self.ffmpeg:
            QMessageBox.warning(self, APP_NAME,
                                "لم يتم العثور على ffmpeg.\nضع ffmpeg.exe و ffprobe.exe بجوار البرنامج.")

    # ---------- إدارة القائمة ----------
    def refresh_out(self):
        self.out_btn.setText(f"📂 المخرجات: {self.out_dir}")

    def pick_out(self):
        d = QFileDialog.getExistingDirectory(self, "اختر مجلد المخرجات", str(self.out_dir))
        if d:
            self.out_dir = Path(d)
            self.refresh_out()

    def pick_files(self):
        files, _ = QFileDialog.getOpenFileNames(self, "اختر الملفات")
        self.add_paths(files)

    def pick_folder(self):
        d = QFileDialog.getExistingDirectory(self, "اختر مجلداً")
        if d:
            self.add_paths([d])

    def add_paths(self, paths):
        known = {j["path"] for j in self.jobs}
        for p in paths:
            items = [str(f) for f in Path(p).rglob("*") if f.is_file()] if Path(p).is_dir() else [p]
            for f in items:
                if f not in known and Path(f).is_file():
                    known.add(f)
                    self.add_row(f)

    def add_row(self, path):
        r = self.table.rowCount()
        self.table.insertRow(r)
        self.table.setItem(r, 0, QTableWidgetItem(Path(path).name))
        status = QTableWidgetItem(WAITING)
        self.table.setItem(r, 1, status)
        bar = QProgressBar()
        bar.setRange(0, 100)
        self.table.setCellWidget(r, 2, bar)
        self.jobs.append({"path": path, "status": WAITING, "bar": bar, "item": status, "out": None})

    def remove_selected(self):
        if self.proc:
            return
        for r in sorted({i.row() for i in self.table.selectedIndexes()}, reverse=True):
            self.table.removeRow(r)
            del self.jobs[r]

    def clear_all(self):
        if self.proc:
            return
        self.table.setRowCount(0)
        self.jobs.clear()

    def set_status(self, job, text):
        job["status"] = text
        job["item"].setText(text)

    # ---------- التحويل ----------
    def start(self):
        if not self.ffmpeg or self.proc:
            return
        if not any(j["status"] in (WAITING, FAILED, CANCELED) for j in self.jobs):
            return
        for j in self.jobs:
            if j["status"] in (FAILED, CANCELED):
                self.set_status(j, WAITING)
                j["bar"].setValue(0)
        self.out_dir.mkdir(parents=True, exist_ok=True)
        self.canceled = False
        self.start_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)
        self.preset.setEnabled(False)
        self.run_next()

    def run_next(self):
        job = next((j for j in self.jobs if j["status"] == WAITING), None)
        if self.canceled or job is None:
            return self.finish()
        _, ext, args = PRESETS[self.preset.currentIndex()]
        src = Path(job["path"])
        job["out"] = unique_path(self.out_dir / f"{src.stem}.{ext}")
        job["dur"] = media_duration(self.ffprobe, job["path"])
        self.current = job
        self.set_status(job, RUNNING)
        if job["dur"] <= 0:
            job["bar"].setRange(0, 0)   # شريط غير محدد المدة
        self.err = ""
        self.proc = QProcess(self)
        self.proc.readyReadStandardOutput.connect(self.on_out)
        self.proc.readyReadStandardError.connect(self.on_err)
        self.proc.finished.connect(self.on_finished)
        cmd = ["-y", "-i", job["path"], *args, "-progress", "pipe:1", "-nostats", str(job["out"])]
        self.proc.start(self.ffmpeg, cmd)

    def on_out(self):
        job = self.current
        text = bytes(self.proc.readAllStandardOutput()).decode(errors="ignore")
        for line in text.splitlines():
            if line.startswith("out_time_us=") and job["dur"] > 0:
                try:
                    secs = int(line.split("=")[1]) / 1_000_000
                    job["bar"].setValue(min(99, int(secs / job["dur"] * 100)))
                except ValueError:
                    pass

    def on_err(self):
        self.err = (self.err + bytes(self.proc.readAllStandardError()).decode(errors="ignore"))[-2000:]

    def on_finished(self, code, _status):
        job, self.proc = self.current, None
        job["bar"].setRange(0, 100)
        if self.canceled:
            self.set_status(job, CANCELED)
            job["bar"].setValue(0)
            self.cleanup(job)
        elif code == 0:
            self.set_status(job, DONE)
            job["bar"].setValue(100)
        else:
            self.set_status(job, FAILED)
            job["item"].setToolTip(self.err)
            self.cleanup(job)
        self.run_next()

    @staticmethod
    def cleanup(job):
        try:
            if job["out"] and Path(job["out"]).exists():
                Path(job["out"]).unlink()
        except OSError:
            pass

    def stop(self):
        self.canceled = True
        if self.proc:
            self.proc.kill()
        else:
            self.finish()

    def finish(self):
        ok = sum(j["status"] == DONE for j in self.jobs)
        bad = sum(j["status"] == FAILED for j in self.jobs)
        self.start_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self.preset.setEnabled(True)
        self.statusBar().showMessage(f"انتهى: {ok} ناجح، {bad} فاشل")
        if not self.canceled:
            QMessageBox.information(self, APP_NAME, f"اكتمل التحويل.\nناجح: {ok}\nفاشل: {bad}")


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    w = MainWindow()
    w.show()
    sys.exit(app.exec())
