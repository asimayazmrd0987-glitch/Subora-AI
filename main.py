import sys, sqlite3, ctypes, time, uuid
from pathlib import Path
from threading import Thread, Event
from PySide6.QtWidgets import *
from PySide6.QtGui import *
from PySide6.QtCore import *
import engine as E

CSS = """
QWidget {background:#10131d;color:#e6ecfb;font: 14px 'Segoe UI';}
QLabel {background:transparent;}
QLabel#title {font: bold 26px 'Segoe UI';}
QLabel#hint {color:#aebad2;}
QLabel#accent {color:#64e8d7;font:bold 13px 'Segoe UI';}
QFrame#card {background:#191f30;border:1px solid #30384b;border-radius:15px;}
QPushButton,QComboBox,QLineEdit,QSpinBox {border:1px solid #36405b;background:#20283c;padding:9px;border-radius:7px;}
QPushButton:hover {background:#323c58;}
QPushButton:disabled {color:#74819b;background:#22283a;}
QPushButton#primary {background:#7151db;color:white;font-weight:bold;padding:12px 18px;}
QPushButton#primary:hover {background:#8466f0;}
QListWidget,QTextEdit {background:#161c2b;border:1px solid #30384b;border-radius:10px;padding:6px;}
QListWidget::item {padding:10px;border-radius:6px;}
QListWidget::item:selected {background:#38305e;color:#fafaff;}
QProgressBar {background:#272e43;border:0;border-radius:4px;max-height:8px;}
QProgressBar::chunk {background:#50dfc8;border-radius:4px;}
QSlider::groove:horizontal {height:5px;background:#414660;}
QSlider::handle:horizontal {background:#b7abff;width:15px;margin:-6px 0;border-radius:7px;}
QToolTip {background:#25283c;color:white;}
"""


def label(t, name=""):
    w = QLabel(t)
    w.setObjectName(name)
    w.setWordWrap(True)
    w.setTextFormat(Qt.PlainText)
    return w


def btn(t, f, primary=False):
    b = QPushButton(t)
    b.clicked.connect(lambda checked=False: f())
    b.setCursor(Qt.PointingHandCursor)
    if primary:
        b.setObjectName("primary")
    return b


def row(*items):
    l = QHBoxLayout()
    l.setSpacing(10)
    for x in items:
        if x is None:
            l.addStretch()
        else:
            l.addWidget(x)
    return l


def combo(items, value=""):
    w = QComboBox()
    w.addItems(items)
    w.setCurrentText(value)
    return w


def bar():
    p = QProgressBar()
    p.setTextVisible(False)
    p.setValue(0)
    return p


class Overlay(QLabel):
    def __init__(self):
        super().__init__(
            None,
            Qt.Tool
            | Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.WindowDoesNotAcceptFocus,
        )
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setAlignment(Qt.AlignCenter)
        self.setWordWrap(True)
        self.posn = None
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.hide)

    def mousePressEvent(self, e):
        self.drag = e.globalPosition().toPoint() - self.pos()

    def mouseMoveEvent(self, e):
        if e.buttons() & Qt.LeftButton:
            self.posn = e.globalPosition().toPoint() - self.drag
            self.move(self.posn)

    def display(self, en, ur, ui, duration=6000):
        if ui.hidden:
            return
        self.setWindowFlag(Qt.WindowTransparentForInput, ui.through.isChecked())
        screens = QApplication.screens()
        rect = screens[
            max(0, min(ui.monitor.currentIndex(), len(screens) - 1))
        ].availableGeometry()
        w = int(rect.width() * 0.76)
        size = ui.size_px.value()
        self.setFixedWidth(w)
        self.setStyleSheet(
            f"background:rgba(5,7,15,{int(ui.opacity.value() * 2.55)});border-radius:12px;padding:10px;color:{ui.color.currentText()};font:600 {size}px 'Segoe UI';"
        )
        parts = []
        if en:
            parts.append('<div dir="ltr">' + E.html.escape(en) + "</div>")
        if ur:
            parts.append(
                f'<div dir="rtl" style="font-family:Noto Nastaliq Urdu;font-size:{size}px">'
                + E.html.escape(ur)
                + "</div>"
            )
        self.setTextFormat(Qt.RichText)
        self.setText("".join(parts))
        self.setFixedHeight(max(size + 36, self.heightForWidth(w) + 16))
        self.move(
            self.posn
            or QPoint(
                rect.x() + (rect.width() - w) // 2,
                rect.bottom() - self.height() - ui.bottom.value(),
            )
        )
        self.show()
        self.raise_()
        self.timer.start(duration)


class Bus(QObject):
    info = Signal(str)
    meter = Signal(int)
    progress = Signal(int)
    finish = Signal(str)
    error = Signal(str)
    text = Signal(object)
    saved = Signal(str, str)


class Window(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Subora AI")
        self.resize(1030, 720)
        self.setAcceptDrops(True)
        self.task = None
        self.hidden = False
        self.overlay = Overlay()
        self.cfg = QSettings(str(E.HOME / "preferences.ini"), QSettings.IniFormat)
        self.db = sqlite3.connect(E.HOME / "library.db")
        self.db.execute("create table if not exists jobs(title text,path text)")
        self.bus = Bus()
        base = QWidget()
        self.setCentralWidget(base)
        layout = QHBoxLayout(base)
        layout.setContentsMargins(18, 22, 22, 18)
        layout.setSpacing(24)
        side = QVBoxLayout()
        layout.addLayout(side)
        side.addWidget(label("◈  Subora", "title"))
        side.addWidget(label("   LOCAL  •  AI CAPTIONS", "accent"))
        side.addSpacing(20)
        self.nav = QListWidget()
        self.nav.setFixedWidth(196)
        self.nav.setMinimumHeight(310)
        self.nav.addItems(
            [
                "Home",
                "Live subtitles",
                "Generate files",
                "Subtitle library",
                "AI models",
                "Appearance",
                "Settings",
            ]
        )
        side.addWidget(self.nav)
        side.addWidget(label("DESKTOP    /    1.0 beta", "hint"))
        right = QVBoxLayout()
        layout.addLayout(right, 1)
        right.setSpacing(14)
        self.model = combo(E.SPEECH, self.cfg.value("model", "tiny"))
        self.mode = combo(
            ["English", "Urdu", "Both"], self.cfg.value("mode", "English")
        )
        self.lang = QLineEdit(self.cfg.value("lang", ""))
        self.lang.setPlaceholderText("Auto")
        self.lang.setMaximumWidth(90)
        self.lang.setToolTip(
            "Blank for automatic detection or a Whisper code, e.g. ko, en, hi, ur"
        )
        right.addLayout(
            row(
                label("Model", "hint"),
                self.model,
                None,
                label("Spoken", "hint"),
                self.lang,
                None,
                label("Captions", "hint"),
                self.mode,
            )
        )
        self.pages = QStackedWidget()
        right.addWidget(self.pages, 1)
        self.nav.currentRowChanged.connect(self.pages.setCurrentIndex)
        self.nav.setCurrentRow(0)
        self.status = label("Ready   •   No audio capture", "accent")
        self.cancel = btn("Stop", self.stop)
        self.cancel.setEnabled(False)
        self.progress = bar()
        right.addWidget(self.progress)
        self.status.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        right.addLayout(row(self.status, self.cancel))
        self.bus.info.connect(self.status.setText)
        self.bus.progress.connect(self.progress.setValue)
        self.bus.error.connect(self.problem)
        self.bus.finish.connect(self.finish)
        self.bus.text.connect(self.receive)
        self.bus.saved.connect(self.record)
        self.starts = []
        home = self.page(
            "Watch in your language",
            "Generate subtitles on this computer. Your audio stays on your device.",
        )
        for title, desc, action, index in [
            (
                "Live subtitles",
                "Listen to the Windows output while you watch in VLC, PotPlayer or your browser.",
                "Open live mode",
                1,
            ),
            (
                "Subtitle files",
                "Drop a movie or podcast here to create timed SRT, WebVTT and text files.",
                "Choose media",
                2,
            ),
        ]:
            frame = QFrame()
            frame.setObjectName("card")
            box = QVBoxLayout(frame)
            box.setContentsMargins(24, 20, 24, 20)
            box.addWidget(label(title, "title"))
            box.addWidget(label(desc, "hint"))
            box.addSpacing(8)
            box.addLayout(
                row(btn(action, lambda i=index: self.navigate(i), index == 1), None)
            )
            home.addWidget(frame)
        self.ready = label("", "accent")
        home.addWidget(self.ready)
        home.addStretch()
        l = self.page(
            "Live subtitles",
            "This captures all sounds on the selected output, including calls and alerts. No microphone is used. Saved live timestamps are relative to capture, not video playback. For video timing, use Generate subtitle files.",
        )
        self.device = combo(["Default output"])
        self.device.setMinimumWidth(220)
        self.device.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        l.addLayout(row(self.device, btn("Refresh outputs", self.refresh_audio)))
        self.meter = bar()
        self.bus.meter.connect(self.meter.setValue)
        l.addWidget(self.meter)
        self.livebtn = btn("Start listening", self.live, True)
        self.starts.append(self.livebtn)
        l.addLayout(
            row(
                self.livebtn,
                btn("Show / hide overlay", self.toggle),
                None,
                btn("Clear", self.clear_live),
                btn("Save session", self.save_live),
            )
        )
        self.log = QTextEdit()
        self.log.setReadOnly(True)
        self.log.setMinimumHeight(140)
        self.log.setPlaceholderText(
            "Live transcript will appear here. Start playback after the model loads."
        )
        l.addWidget(self.log)
        self.rows = []
        self.live_mode = "English"
        f = self.page(
            "Generate subtitle files",
            "Add movies or audio in any order. Each job gets its own folder. The original media stays untouched.",
        )
        self.queue = QListWidget()
        self.queue.setMinimumHeight(130)
        f.addWidget(self.queue)
        self.go = btn("Generate", self.generate, True)
        self.starts.append(self.go)
        f.addLayout(
            row(
                btn("Add media", self.choose),
                btn("Clear list", self.queue.clear),
                None,
                self.go,
            )
        )
        self.output = QLineEdit(
            self.cfg.value("output", str(Path.home() / "Subora Captions"))
        )
        f.addLayout(row(self.output, btn("Browse", self.browse)))
        lib = self.page(
            "Subtitle library",
            "Select a saved session to read its transcript. Double-click to open its folder.",
        )
        self.library = QListWidget()
        self.library.setMinimumHeight(110)
        lib.addWidget(self.library)
        self.preview = QTextEdit()
        self.preview.setMinimumHeight(100)
        self.preview.setReadOnly(True)
        lib.addWidget(self.preview)
        self.library.itemDoubleClicked.connect(
            lambda item: QDesktopServices.openUrl(
                QUrl.fromLocalFile(item.data(Qt.UserRole))
            )
        )
        self.library.currentItemChanged.connect(self.read_item)
        lib.addLayout(
            row(
                btn("Remove from history", self.remove),
                None,
                btn("Open output folder", self.open_output),
            )
        )
        self.reload()
        m = self.page(
            "AI models",
            "Tiny is fastest on CPU but may make more errors. Larger speech models can improve quality but need more memory. Review captions and translations. Urdu output uses the separate OPUS-MT model.",
        )
        self.models = QListWidget()
        self.models.setMinimumHeight(255)
        m.addWidget(self.models)
        self.download = btn("Download selected", lambda: self.setup(False), True)
        self.usb = btn("Import folder", lambda: self.setup(True))
        self.starts.extend([self.download, self.usb])
        m.addLayout(row(self.download, self.usb, None))
        m.addWidget(
            label(
                "Only Download contacts Hugging Face. Import a trusted, unpacked model folder from USB for offline setup.",
                "hint",
            )
        )
        self.refresh_models()
        a = self.page(
            "Subtitle appearance",
            "Unlock the overlay to drag it. Preview uses sample text only.",
        )

        def slider(name, lo, hi, default):
            w = QSlider(Qt.Horizontal)
            w.setRange(lo, hi)
            w.setValue(int(self.cfg.value(name, default)))
            val = label(str(w.value()))
            val.setMinimumWidth(48)
            w.valueChanged.connect(lambda n: val.setText(str(n)))
            a.addLayout(row(label(name), w, val))
            w.valueChanged.connect(lambda n: self.cfg.setValue(name, n))
            return w

        self.size_px = slider("Font size", 16, 56, 28)
        self.opacity = slider("Opacity", 0, 100, 80)
        self.bottom = slider("Bottom margin", 0, 350, 68)
        self.color = combo(
            ["white", "gold", "cyan", "lightgreen"], self.cfg.value("color", "white")
        )
        self.monitor = combo(
            [f"Screen {i + 1}" for i in range(len(QApplication.screens()))],
            self.cfg.value("screen", "Screen 1"),
        )
        a.addLayout(row(label("Text colour"), self.color, None, self.monitor))
        self.through = QCheckBox("Click through captions")
        self.through.setChecked(self.cfg.value("through", True, type=bool))
        a.addWidget(self.through)
        a.addLayout(
            row(
                btn("Preview", self.sample, True),
                btn("Reset position", self.reset),
                None,
            )
        )
        a.addStretch()
        s = self.page(
            "Settings",
            "All recognition and translation runs locally. Downloads are optional once models are installed.",
        )
        self.gpu = QCheckBox(
            "Use NVIDIA GPU for speech (requires compatible CUDA and cuDNN)"
        )
        self.trayopt = QCheckBox("Minimize to system tray")
        self.autorun = QCheckBox("Launch Subora at Windows sign-in")
        for key, w in [
            ("gpu", self.gpu),
            ("tray", self.trayopt),
            ("startup", self.autorun),
        ]:
            w.setChecked(self.cfg.value(key, False, type=bool))
            s.addWidget(w)
        self.autorun.toggled.connect(self.startup)
        s.addSpacing(18)
        s.addWidget(label("GLOBAL SHORTCUTS", "accent"))
        s.addWidget(
            label(
                "Ctrl + Alt + S     Start or stop live subtitles\nCtrl + Alt + U     Cycle output before the next job\nCtrl + Alt + H     Hide or show overlay"
            )
        )
        self.hotstatus = label("", "hint")
        s.addWidget(self.hotstatus)
        s.addStretch()
        self.tray = QSystemTrayIcon(self.windowIcon(), self)
        self.menu = QMenu()
        self.menu.addAction("Open Subora", self.restore)
        self.menu.addAction("Stop", self.stop)
        self.menu.addAction("Quit", self.close)
        self.tray.setContextMenu(self.menu)
        self.tray.activated.connect(
            lambda reason: self.restore() if reason == QSystemTrayIcon.Trigger else None
        )
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.tray.show()
        self.keys = []
        if sys.platform == "win32":
            for k in "SUH":
                if ctypes.windll.user32.RegisterHotKey(
                    int(self.winId()), ord(k), 0x4003, ord(k)
                ):
                    self.keys.append(ord(k))
                else:
                    self.hotstatus.setText("Shortcut unavailable for " + k)

    def page(self, title, desc):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        w = QWidget()
        scroll.setWidget(w)
        self.pages.addWidget(scroll)
        l = QVBoxLayout(w)
        l.setContentsMargins(2, 14, 6, 8)
        l.setSpacing(15)
        l.addWidget(label(title, "title"))
        l.addWidget(label(desc, "hint"))
        return l

    def navigate(self, i):
        self.nav.setCurrentRow(i)
        if i == 2:
            self.choose()

    def refresh_audio(self):
        if self.task:
            return
        try:
            self.device.clear()
            self.device.addItems(["Default output"] + E.devices())
        except Exception as ex:
            self.problem(str(ex))

    def refresh_models(self):
        self.models.clear()
        for n in E.REPOS:
            self.models.addItem(
                n
                + "     •     "
                + ("Installed" if E.available(n) else "Available to install")
            )
        self.models.setCurrentRow(0)
        self.ready.setText(
            "Installed   /   "
            + (
                ", ".join(n for n in E.REPOS if E.available(n))
                or "Open AI models to get started"
            )
        )

    def setup(self, usb):
        name = list(E.REPOS)[self.models.currentRow()]
        if E.available(name):
            self.status.setText(name + " is already installed.")
            return
        src = (
            QFileDialog.getExistingDirectory(self, "Select " + name + " model folder")
            if usb
            else ""
        )
        if usb and not src:
            return
        self.run(
            "Model setup", lambda stop: E.install(name, src, self.bus.info.emit, stop)
        )

    def run(self, kind, fn):
        if self.task:
            return
        self.task = kind
        self.livebtn.setText("Live session active" if kind == "Live" else "Start listening")
        self.halt = Event()
        self.progress.setValue(0)
        self.status.setText(kind + "   •   Preparing…")
        for w in self.starts + [
            self.model,
            self.mode,
            self.lang,
            self.gpu,
            self.device,
        ]:
            w.setEnabled(False)
        self.cancel.setEnabled(True)

        def wrapped():
            result = kind + " complete"
            try:
                fn(self.halt)
            except Exception as ex:
                result = "Job failed"
                self.bus.error.emit(str(ex)[:600])
            finally:
                self.bus.finish.emit("Stopped" if self.halt.is_set() else result)

        self.worker = Thread(target=wrapped, daemon=True)
        self.worker.start()

    def problem(self, msg):
        QMessageBox.warning(self, "Subora", msg)

    def stop(self):
        if self.task:
            self.halt.set()
            self.status.setText("Stopping after current operation…")
            self.overlay.hide()

    def finish(self, msg):
        self.task = None
        self.livebtn.setText("Start listening")
        self.status.setText(msg)
        self.cancel.setEnabled(False)
        self.overlay.hide()
        self.refresh_models()
        for w in self.starts + [
            self.model,
            self.mode,
            self.lang,
            self.gpu,
            self.device,
        ]:
            w.setEnabled(True)
        self.tray.setToolTip("Subora AI")
        self.setWindowTitle("Subora AI")
        self.tray.setIcon(self.windowIcon())

    def options(self):
        return (
            self.model.currentText(),
            self.lang.text().strip().lower(),
            self.mode.currentText(),
            self.gpu.isChecked(),
        )

    def live(self):
        if self.task:
            return
        self.nav.setCurrentRow(1)
        if (
            self.rows
            and QMessageBox.question(
                self,
                "New session",
                "Discard the current live transcript and start again?",
            )
            != QMessageBox.Yes
        ):
            return
        self.clear_live()
        self.hidden = False
        opts = self.options()
        self.live_mode = opts[2]
        device = self.device.currentText() if self.device.currentIndex() > 0 else ""
        self.tray.setToolTip("Subora • Live capture active")
        self.setWindowTitle("Subora AI   •   LIVE CAPTURE")
        badge = self.windowIcon().pixmap(64, 64)
        paint = QPainter(badge)
        paint.setBrush(QColor("#ff365e"))
        paint.setPen(Qt.NoPen)
        paint.drawEllipse(34, 0, 30, 30)
        paint.end()
        self.tray.setIcon(QIcon(badge))

        def work(stop):
            engine = E.Engine(*opts)
            if stop.is_set():
                return
            self.bus.info.emit("Listening   •   Waiting for speech")
            E.live(
                engine,
                device,
                stop,
                self.bus.meter.emit,
                self.bus.text.emit,
                self.bus.info.emit,
            )

        self.run("Live", work)

    def receive(self, rows):
        if self.halt.is_set():
            return
        self.rows.extend(rows)
        en, ur = [" ".join(r[i] for r in rows if r[i]) for i in [2, 3]]
        self.log.moveCursor(QTextCursor.End)
        self.log.insertPlainText("\n".join(filter(None, [en, ur])) + "\n\n")
        self.overlay.display(en, ur, self)

    def clear_live(self):
        self.rows = []
        self.log.clear()
        self.overlay.hide()

    def save_live(self):
        if not self.rows:
            return
        try:
            self.write(self.rows, "Live", Path(self.output.text()), self.live_mode)
        except Exception as ex:
            self.problem(str(ex))

    def write(self, rows, name, folder, mode):
        dest = folder / (
            name[:65]
            + "_"
            + time.strftime("%Y%m%d-%H%M%S")
            + "_"
            + uuid.uuid4().hex[:5]
        )
        dest.mkdir(parents=True)
        E.export(rows, dest / name[:65], mode)
        self.bus.saved.emit(name, str(dest))

    def choose(self):
        files, _ = QFileDialog.getOpenFileNames(
            self,
            "Select videos or audio",
            "",
            "Media (*.mkv *.mp4 *.avi *.mov *.webm *.mp3 *.wav *.m4a *.flac *.ogg *.m4v *.aac);;All files (*)",
        )
        self.queue.addItems(files)

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        self.nav.setCurrentRow(2)
        self.queue.addItems(
            [
                u.toLocalFile()
                for u in e.mimeData().urls()
                if u.isLocalFile() and Path(u.toLocalFile()).is_file()
            ]
        )

    def browse(self):
        d = QFileDialog.getExistingDirectory(self, "Output folder")
        if d:
            self.output.setText(d)

    def generate(self):
        files = [Path(self.queue.item(i).text()) for i in range(self.queue.count())]
        if not files:
            self.choose()
            return
        folder = Path(self.output.text())
        opts = self.options()

        def work(stop):
            engine = E.Engine(*opts)
            for i, path in enumerate(files):
                engine.source = opts[1] or None
                rows = []
                clock = time.monotonic()
                self.bus.info.emit("Decoding " + path.name)
                for audio, start, total in E.chunks(path, stop):
                    for r in engine.infer(audio, start):
                        if stop.is_set():
                            return
                        rows.append(r)
                    frac = min(1, (start + len(audio) / E.RATE) / total) if total else 0
                    eta = (
                        int((time.monotonic() - clock) * (1 - frac) / frac)
                        if frac
                        else None
                    )
                    self.bus.progress.emit(int(100 * (i + frac) / len(files)))
                    self.bus.info.emit(
                        f"{i + 1}/{len(files)}   •   {engine.source or 'Auto'}   •   {path.name[:35]}"
                        + (f"   •   ~{eta}s left in file" if eta is not None else "")
                    )
                if stop.is_set():
                    return
                if rows:
                    self.write(rows, path.stem, folder, opts[2])
                else:
                    self.bus.error.emit("No speech detected in " + path.name)
                self.bus.progress.emit(int(100 * (i + 1) / len(files)))

        self.run("Generation", work)

    def record(self, title, path):
        self.db.execute("insert into jobs values (?,?)", (title, path))
        self.db.commit()
        self.reload()

    def reload(self):
        self.library.clear()
        for id, title, path in self.db.execute(
            "select rowid,* from jobs order by rowid desc"
        ):
            item = QListWidgetItem(Path(path).name)
            item.setData(Qt.UserRole, path)
            item.setData(Qt.UserRole + 1, id)
            self.library.addItem(item)

    def read_item(self, item, prev):
        self.preview.clear()
        if item:
            try:
                self.preview.setPlainText(
                    next(Path(item.data(Qt.UserRole)).glob("*.txt")).read_text(
                        encoding="utf8"
                    )
                )
            except (StopIteration, OSError):
                self.preview.setPlainText("Transcript unavailable.")

    def remove(self):
        item = self.library.currentItem()
        if item:
            self.db.execute(
                "delete from jobs where rowid=?", (item.data(Qt.UserRole + 1),)
            )
            self.db.commit()
            self.reload()

    def open_output(self):
        d = Path(self.output.text())
        d.mkdir(exist_ok=True, parents=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(d)))

    def toggle(self):
        self.hidden = not self.hidden
        if self.hidden:
            self.overlay.hide()
        elif self.rows:
            self.overlay.display(*self.rows[-1][2:], self)

    def sample(self):
        self.hidden = False
        self.overlay.display("Where are we going?", "ہم کہاں جا رہے ہیں؟", self, 9000)

    def reset(self):
        self.overlay.posn = None
        self.sample()

    def startup(self, on):
        if sys.platform != "win32":
            return
        import winreg

        try:
            with winreg.CreateKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Run",
            ) as key:
                if on:
                    exe = Path(sys.executable).with_name("pythonw.exe")
                    cmd = (
                        f'"{exe}" "{E.ROOT / "main.py"}"'
                        if not getattr(sys, "frozen", False)
                        else f'"{sys.executable}"'
                    )
                    winreg.SetValueEx(key, "Subora", 0, winreg.REG_SZ, cmd)
                else:
                    try:
                        winreg.DeleteValue(key, "Subora")
                    except FileNotFoundError:
                        pass
        except OSError as ex:
            self.problem(str(ex))

    def nativeEvent(self, typ, message):
        if sys.platform == "win32":
            from ctypes.wintypes import MSG

            msg = MSG.from_address(int(message))
            if msg.message == 0x312:
                k = chr(msg.wParam)
                if k == "S":
                    if self.task == "Live":
                        self.stop()
                    elif not self.task:
                        self.restore()
                        self.live()
                if k == "H":
                    self.toggle()
                if k == "U" and not self.task:
                    self.mode.setCurrentIndex((self.mode.currentIndex() + 1) % 3)
                return True, 0
        return False, 0

    def restore(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def changeEvent(self, event):
        super().changeEvent(event)
        if (
            event.type() == QEvent.WindowStateChange
            and self.isMinimized()
            and self.trayopt.isChecked()
            and self.tray.isVisible()
        ):
            QTimer.singleShot(0, self.hide)

    def closeEvent(self, event):
        if self.task:
            self.stop()
            event.ignore()
            QTimer.singleShot(450, self.close)
            return
        for k in self.keys:
            ctypes.windll.user32.UnregisterHotKey(int(self.winId()), k)
        for key, val in dict(
            model=self.model.currentText(),
            mode=self.mode.currentText(),
            lang=self.lang.text(),
            output=self.output.text(),
            through=self.through.isChecked(),
            screen=self.monitor.currentText(),
            color=self.color.currentText(),
            gpu=self.gpu.isChecked(),
            tray=self.trayopt.isChecked(),
            startup=self.autorun.isChecked(),
        ).items():
            self.cfg.setValue(key, val)
        self.cfg.sync()
        self.overlay.close()
        self.tray.hide()
        self.db.close()
        event.accept()


def app():
    a = QApplication(sys.argv)
    a.setStyle("Fusion")
    a.setStyleSheet(CSS)
    QFontDatabase.addApplicationFont(str(E.ROOT / "Urdu.ttf"))
    icon = QPixmap(64, 64)
    icon.fill(Qt.transparent)
    p = QPainter(icon)
    p.setRenderHint(QPainter.Antialiasing)
    p.setBrush(QColor("#7251dc"))
    p.setPen(Qt.NoPen)
    p.drawRoundedRect(0, 0, 64, 64, 14, 14)
    p.setPen(QPen(QColor("#9dfff0"), 5, Qt.SolidLine, Qt.RoundCap))
    for x, h in enumerate([6, 13, 21, 11, 6]):
        p.drawLine(12 + x * 10, 32 - h, 12 + x * 10, 32 + h)
    p.end()
    a.setWindowIcon(QIcon(icon))
    return a


if __name__ == "__main__":
    a = app()
    w = Window()
    w.show()
    sys.exit(a.exec())
