import os
import re
import sys
import shutil
import platform
import subprocess
import threading
import time
from pathlib import Path

from PySide6.QtCore import QStorageInfo, QSize, QThread, Qt, QUrl, Signal
from PySide6.QtGui import QIcon, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QWidget,
    QDialog,
    QPushButton,
    QLabel,
    QFileDialog,
    QMessageBox,
    QAbstractItemView,
    QHBoxLayout,
    QVBoxLayout,
    QSizePolicy,
)

from ui.icons import make_svg_icon

from ui import (
    PathSelectorRow,
    SPACING,
    THEMES,
    TransferProgressCard,
    build_stylesheet,
)


def resource_path(path):
    base = Path(
        getattr(
            sys,
            "_MEIPASS",
            Path(__file__).resolve().parent,
        )
    )

    return str(base / path)


try:
    import psutil

    HAS_PSUTIL = True
except ImportError:
    HAS_PSUTIL = False


IS_WINDOWS = platform.system() == "Windows"
IS_LINUX = platform.system() == "Linux"


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #
def get_dir_size(path):
    """Return the total size in bytes of all files in a directory recursively."""
    total = 0

    if not path or not os.path.isdir(path):
        return 0

    for root, _dirs, files in os.walk(path):
        for filename in files:
            filepath = os.path.join(root, filename)

            try:
                total += os.path.getsize(filepath)
            except OSError:
                pass

    return total


def format_size(size):
    """Format a byte count as a human-readable size."""
    size = float(size)

    if size < 1024:
        return f"{size:.0f} B"

    if size < 1024**2:
        return f"{size / 1024:.1f} KB"

    if size < 1024**3:
        return f"{size / 1024 ** 2:.1f} MB"

    if size < 1024**4:
        return f"{size / 1024 ** 3:.2f} GB"

    return f"{size / 1024 ** 4:.2f} TB"


def format_duration(seconds):
    seconds = float(seconds)
    hours, remainder = divmod(seconds, 3600)
    minutes, seconds = divmod(remainder, 60)

    if hours >= 1:
        return f"{hours:.0f}h {minutes:.0f}m {seconds:.2f}s"

    if minutes >= 1:
        return f"{minutes:.0f}m {seconds:.2f}s"

    return f"{seconds:.2f}s"


def get_process_write_bytes(pid):
    """
    Return the total number of bytes a process (and all of its live
    descendants) has actually caused to be written to the storage
    layer, as reported by the kernel — the same figure exposed via
    /proc/<pid>/io's 'write_bytes' field on Linux, or
    GetProcessIoCounters() on Windows.
    """

    if not HAS_PSUTIL:
        return None

    try:
        root_process = psutil.Process(pid)
    except Exception:
        return None

    processes = [root_process]

    try:
        processes.extend(root_process.children(recursive=True))
    except Exception:
        pass

    total = 0
    got_any = False

    for process in processes:
        try:
            total += process.io_counters().write_bytes
            got_any = True
        except Exception:
            continue

    return total if got_any else None


# --------------------------------------------------------------------------- #
# Copy tool
# --------------------------------------------------------------------------- #
class CopyTool:
    def __init__(self):
        self.name = "robocopy" if IS_WINDOWS else "rsync"

    def is_installed(self):
        return shutil.which(self.name) is not None

    def get_package_manager(self):
        """Detect the available Linux package manager."""
        if not IS_LINUX:
            return None

        package_managers = (
            ("apt", "apt-get"),
            ("pacman", "pacman"),
            ("dnf", "dnf"),
            ("zypper", "zypper"),
        )

        for name, command in package_managers:
            if shutil.which(command):
                return name

        return None

    def get_version(self):
        if not self.is_installed():
            return None

        try:
            if IS_WINDOWS:
                output = subprocess.run(
                    ["robocopy", "/?"],
                    capture_output=True,
                    text=True,
                    timeout=5,
                    creationflags=subprocess.CREATE_NO_WINDOW,
                ).stdout

                match = re.search(
                    r"Version\s+([\d.]+)",
                    output,
                )

                return match.group(1) if match else "Built into Windows"

            output = subprocess.run(
                ["rsync", "--version"],
                capture_output=True,
                text=True,
                timeout=5,
            ).stdout

            match = re.search(
                r"version\s+([\d.]+)",
                output,
            )

            if match:
                return match.group(1)

            lines = output.splitlines()

            return lines[0].strip() if lines else "Unknown"

        except Exception:
            return None

    def _run_package_command(self, arguments):
        """Run a package manager command using pkexec or sudo."""
        if not arguments:
            return False, "No package manager command was provided."

        if shutil.which("pkexec"):
            command = ["pkexec"] + arguments

            try:
                result = subprocess.run(
                    command,
                    capture_output=True,
                    text=True,
                    timeout=300,
                )

                if result.returncode == 0:
                    return True, ""

                error = (
                    result.stderr.strip()
                    or result.stdout.strip()
                    or f"Command exited with code {result.returncode}."
                )

                return False, error

            except FileNotFoundError:
                pass

            except subprocess.TimeoutExpired:
                return False, "The package manager operation timed out."

            except Exception as e:
                return False, f"Error running '{' '.join(command)}': {e}"

        if shutil.which("sudo"):
            command = ["sudo"] + arguments

            try:
                result = subprocess.run(
                    command,
                    capture_output=True,
                    text=True,
                    timeout=300,
                )

                if result.returncode == 0:
                    return True, ""

                error = (
                    result.stderr.strip()
                    or result.stdout.strip()
                    or f"Command exited with code {result.returncode}."
                )

                return False, error

            except FileNotFoundError:
                pass

            except subprocess.TimeoutExpired:
                return False, "The package manager operation timed out."

            except Exception as e:
                return False, f"Error running '{' '.join(command)}': {e}"

        return (
            False,
            "Neither pkexec nor sudo is available on this system.",
        )

    def install(self):
        """Install rsync using the detected Linux package manager."""
        if IS_WINDOWS:
            return (
                False,
                "robocopy is built into Windows and does not need to be installed.",
            )

        package_manager = self.get_package_manager()

        if package_manager is None:
            return (
                False,
                "No supported package manager was found.\n\n"
                "Supported package managers:\n"
                "• apt\n"
                "• pacman\n"
                "• dnf\n"
                "• zypper",
            )

        commands = {
            "apt": ["apt-get", "install", "-y", "rsync"],
            "pacman": ["pacman", "-S", "--noconfirm", "rsync"],
            "dnf": ["dnf", "install", "-y", "rsync"],
            "zypper": ["zypper", "--non-interactive", "install", "rsync"],
        }

        ok, message = self._run_package_command(commands[package_manager])

        if ok:
            return (
                True,
                f"rsync was installed successfully using {package_manager}.",
            )

        return (
            False,
            f"Failed to install rsync using {package_manager}.\n\n{message}",
        )

    def update(self):
        """Update rsync using the detected Linux package manager."""
        if IS_WINDOWS:
            return (
                False,
                "robocopy is included with Windows and is updated "
                "through Windows Update.",
            )

        package_manager = self.get_package_manager()

        if package_manager is None:
            return (
                False,
                "No supported package manager was found.\n\n"
                "Supported package managers:\n"
                "• apt\n"
                "• pacman\n"
                "• dnf\n"
                "• zypper",
            )

        commands = {
            "apt": ["apt-get", "install", "--only-upgrade", "-y", "rsync"],
            "pacman": ["pacman", "-S", "--needed", "--noconfirm", "rsync"],
            "dnf": ["dnf", "upgrade", "-y", "rsync"],
            "zypper": ["zypper", "--non-interactive", "update", "rsync"],
        }

        ok, message = self._run_package_command(commands[package_manager])

        if ok:
            return (
                True,
                f"rsync was updated successfully using {package_manager}.\n\n"
                "The package was already up to date if no changes were needed.",
            )

        return (
            False,
            f"Failed to update rsync using {package_manager}.\n\n{message}",
        )

    def build_command(self, src, dst, move):
        """Build the native copy command."""
        src = os.path.normpath(src)
        dst = os.path.normpath(dst)

        if IS_WINDOWS:
            if os.path.isdir(src):
                command = [
                    "robocopy",
                    src,
                    os.path.join(dst, os.path.basename(src)),
                    "/E",
                ]

                if move:
                    command.append("/MOVE")

            else:
                command = [
                    "robocopy",
                    os.path.dirname(src),
                    dst,
                    os.path.basename(src),
                ]

                if move:
                    command.append("/MOV")

            command.extend(
                [
                    "/MT:8",
                    "/R:2",
                    "/W:1",
                    "/BYTES",
                    "/ETA",
                ]
            )

            return command

        command = [
            "rsync",
            "-a",
            "--info=name1",
        ]

        if move:
            command.append("--remove-source-files")

        command.extend([src, dst])

        return command


# --------------------------------------------------------------------------- #
# Copy worker
# --------------------------------------------------------------------------- #
class CopyWorker(QThread):
    progress = Signal(int)
    file_update = Signal(str)
    stats_update = Signal(str, str, str)
    finished_ok = Signal(bool)
    error = Signal(str)

    def __init__(self, sources, dst, move):
        super().__init__()

        self.sources = list(sources)
        self.dst = dst
        self.move = move

        self.proc = None
        self.paused = False
        self.cancelled = False

        self.tool = CopyTool()

        self.total_size = 0
        self.total_files = 0

        self.transferred_size = 0
        self.elapsed_seconds = 0
        self.status = "Preparing"

        self.last_progress = 0
        self.completed_bytes = 0

        self.transfer_started_at = 0
        self.last_speed_time = 0
        self.last_speed_bytes = 0
        self.current_speed = 0

        self.write_bytes_baseline = 0
        self.io_tracking_available = HAS_PSUTIL
        self._stop_poll = threading.Event()
        self._io_poll_thread = None

    def run(self):
        started_at = time.monotonic()

        self.transfer_started_at = started_at
        self.last_speed_time = started_at
        self.last_speed_bytes = 0
        self.current_speed = 0

        self.status = "Running"

        try:
            if not self.tool.is_installed():
                self._fail(
                    f"'{self.tool.name}' is not installed. "
                    "Open [About] to install it."
                )

                return

            self.file_update.emit("Scanning source...")

            entries = self._scan_sources()

            self.total_size = sum(entry[1] for entry in entries)
            self.total_files = sum(entry[2] for entry in entries)

            self.transferred_size = 0
            self.completed_bytes = 0

            self.last_progress = 0

            self.progress.emit(0)

            self._update_stats(force=True)

            for src, size, _count in entries:
                if self.cancelled:
                    break

                if not self._run_source(src):
                    if not self.cancelled:
                        return

                    break

                self.completed_bytes += size

            if self.cancelled:
                self.status = "Cancelled"
                self.elapsed_seconds = time.monotonic() - started_at

                self._update_stats(speed=0, force=True)

                self.finished_ok.emit(True)
                return

            self.transferred_size = self.total_size
            self.elapsed_seconds = time.monotonic() - started_at
            self.status = "Success"

            self._emit_progress(100)
            self._update_stats(speed=0, force=True)
            self.finished_ok.emit(False)

        except Exception as e:
            self._stop_io_poller()
            self.status = "Error"
            self.elapsed_seconds = time.monotonic() - started_at
            self._update_stats(speed=0, force=True)
            self.error.emit(str(e))

    def _run_source(self, src):
        command = self.tool.build_command(
            src,
            self.dst,
            self.move,
        )

        popen_kwargs = {
            "stdout": subprocess.PIPE,
            "stderr": subprocess.STDOUT,
            "text": True,
            "bufsize": 1,
            "universal_newlines": True,
        }

        if IS_WINDOWS:
            popen_kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW

        self.proc = subprocess.Popen(
            command,
            **popen_kwargs,
        )

        self._start_io_poller()

        if IS_LINUX:
            self._run_rsync()
        else:
            self._run_robocopy()

        if self.proc.poll() is None:
            self.file_update.emit(
                "Finishing up — waiting for the copy process to complete..."
            )
            self.proc.wait()

        self._stop_io_poller()

        if self.cancelled:
            return False

        returncode = self.proc.returncode

        if IS_WINDOWS:
            if returncode >= 8:
                self._fail(f"Robocopy exited with error code {returncode}.")
                return False

        elif returncode != 0:
            self._fail(f"rsync exited with error code {returncode}.")
            return False

        if self.move and IS_LINUX:
            self.file_update.emit("Cleaning up empty source folders...")
            self._cleanup_empty_source_dirs(src)

        return True

    def _fail(self, message):
        self.status = "Error"
        self.elapsed_seconds = time.monotonic() - self.transfer_started_at
        self._update_stats(speed=0, force=True)
        self.error.emit(message)

    def _update_stats(self, speed=None, force=False):
        now = time.monotonic()

        if speed is None:
            elapsed = now - self.last_speed_time

            if elapsed >= 0.25:
                byte_delta = self.transferred_size - self.last_speed_bytes
                self.current_speed = max(0, byte_delta) / elapsed
                self.last_speed_bytes = self.transferred_size
                self.last_speed_time = now

        else:
            self.current_speed = max(0, speed)

            if force:
                self.last_speed_bytes = self.transferred_size
                self.last_speed_time = now

        self.stats_update.emit(
            format_size(self.current_speed) + "/s",
            format_size(self.transferred_size),
            format_size(self.total_size),
        )

    def _emit_progress(self, percentage):
        percentage = max(0, min(100, int(percentage)))

        if self.status == "Running":
            percentage = min(percentage, 99)

        if percentage < self.last_progress:
            return

        self.last_progress = percentage
        self.progress.emit(percentage)

    def _update_progress_from_bytes(self, transferred_bytes):
        if self.total_size <= 0:
            return

        transferred_bytes = max(0, min(self.total_size, int(transferred_bytes)))

        if transferred_bytes < self.transferred_size:
            return

        self.transferred_size = transferred_bytes
        self._update_stats()
        percentage = self.transferred_size / self.total_size * 100
        self._emit_progress(percentage)

    def _start_io_poller(self):
        if not self.io_tracking_available:
            return

        baseline = get_process_write_bytes(self.proc.pid)
        self.write_bytes_baseline = baseline if baseline is not None else 0
        self._stop_poll.clear()

        self._io_poll_thread = threading.Thread(
            target=self._io_poll_loop,
            daemon=True,
        )
        self._io_poll_thread.start()

    def _stop_io_poller(self):
        self._stop_poll.set()

        if self._io_poll_thread is not None:
            self._io_poll_thread.join(timeout=2)
            self._io_poll_thread = None

    def _io_poll_loop(self):
        poll_interval = 0.5

        while not self._stop_poll.is_set():
            self._poll_io_once()

            if self._stop_poll.wait(poll_interval):
                break

        self._poll_io_once()

    def _poll_io_once(self):
        written_total = get_process_write_bytes(self.proc.pid)

        if written_total is None:
            return

        written = max(0, written_total - self.write_bytes_baseline)
        self._update_progress_from_bytes(self.completed_bytes + written)

    def _run_rsync(self):
        for raw_line in self.proc.stdout:
            if self.cancelled:
                break

            line = raw_line.strip()

            if not line:
                continue

            self.file_update.emit(line[:160])

    def _run_robocopy(self):
        for raw_line in self.proc.stdout:
            if self.cancelled:
                break

            line = raw_line.strip()

            if not line:
                continue

            lower = line.lower()
            display_line = re.sub(r"\s+", " ", line).strip()

            if lower.startswith(
                (
                    "-------------------------------------------------------------------------------",
                    "total",
                    "dirs",
                    "files",
                    "bytes",
                    "times",
                    "ended",
                    "new dir",
                )
            ):
                continue

            file_progress = re.search(
                r"^\s*(\d+(?:\.\d+)?)%\s+" r"(.+?)\s+" r"(\d+)\s+" r"(.+)$",
                line,
            )

            if file_progress:
                filename = file_progress.group(4).strip()
                self.file_update.emit(filename[:160])
                continue

            if (
                "new file" in lower
                or "newer" in lower
                or "older" in lower
                or "extra file" in lower
                or "modified" in lower
            ):
                self.file_update.emit(display_line[:160])
                continue

            if "\\" in line:
                self.file_update.emit(display_line[:160])

    def _scan_sources(self):
        entries = []

        for src in self.sources:
            if os.path.isdir(src):
                entries.append(
                    (src, get_dir_size(src), self._count_files(src))
                )
                continue

            try:
                size = os.path.getsize(src)
            except OSError:
                size = 0

            entries.append((src, size, 1))

        return entries

    def _count_files(self, path):
        count = 0

        try:
            for root, _dirs, files in os.walk(path):
                count += len(files)
        except OSError:
            return 0

        return count

    def _cleanup_empty_source_dirs(self, src):
        try:
            for root, dirs, _files in os.walk(src, topdown=False):
                for directory in dirs:
                    path = os.path.join(root, directory)
                    try:
                        os.rmdir(path)
                    except OSError:
                        pass

            try:
                os.rmdir(src)
            except OSError:
                pass

        except OSError:
            pass

    def pause(self):
        if not self.proc:
            return False

        self.paused = True

        if HAS_PSUTIL:
            try:
                psutil.Process(self.proc.pid).suspend()
                return True
            except Exception:
                return False

        if IS_LINUX:
            try:
                os.kill(self.proc.pid, 19)
                return True
            except Exception:
                return False

        return False

    def resume(self):
        if not self.proc:
            return

        self.paused = False

        if HAS_PSUTIL:
            try:
                psutil.Process(self.proc.pid).resume()
            except Exception:
                pass

        elif IS_LINUX:
            try:
                os.kill(self.proc.pid, 18)
            except Exception:
                pass

    def cancel(self):
        self.cancelled = True

        if self.proc:
            try:
                if HAS_PSUTIL:
                    process = psutil.Process(self.proc.pid)
                    for child in process.children(recursive=True):
                        child.terminate()

                self.proc.terminate()
            except Exception:
                pass


# --------------------------------------------------------------------------- #
# Background worker for Install/Update
# --------------------------------------------------------------------------- #
class ActionWorker(QThread):
    result = Signal(bool, str)

    def __init__(self, func):
        super().__init__()
        self.func = func

    def run(self):
        try:
            ok, message = self.func()
            self.result.emit(ok, message)
        except Exception as e:
            self.result.emit(False, str(e))


# --------------------------------------------------------------------------- #
# Source dialog
# --------------------------------------------------------------------------- #
EXTRA_VOLUME_PREFIXES = (
    "/media/",
    "/mnt/",
    "/run/media/",
)


def get_volume_urls():
    urls = []

    for volume in QStorageInfo.mountedVolumes():
        if not volume.isReady():
            continue

        root = volume.rootPath()

        if IS_LINUX and root != os.sep:
            if not root.startswith(EXTRA_VOLUME_PREFIXES):
                continue

        urls.append(QUrl.fromLocalFile(root))

    return urls


class SourceDialog(QFileDialog):
    def __init__(self, parent=None):
        super().__init__(parent, "Select Source Files or Folder")

        self.setFileMode(QFileDialog.AnyFile)
        self.setOption(QFileDialog.DontUseNativeDialog, True)

        for view in self.findChildren(QAbstractItemView):
            view.setSelectionMode(QAbstractItemView.ExtendedSelection)

        sidebar = self.sidebarUrls()

        for url in get_volume_urls():
            if url not in sidebar:
                sidebar.append(url)

        self.setSidebarUrls(sidebar)

    def accept(self):
        if self.selectedFiles():
            QDialog.accept(self)


# --------------------------------------------------------------------------- #
# Main window
# --------------------------------------------------------------------------- #
class MainWindow(QWidget):
    def __init__(self, theme_name="dark"):
        super().__init__()

        self.theme_name = theme_name
        self.setWindowTitle("Fast Copy Tool")
        self.setWindowIcon(QIcon(resource_path("assets/icon.png")))
        self.setMinimumSize(680, 338)
        self.resize(760, 358)

        self.worker = None
        self.current_operation = None
        self.source_paths = []
        self.last_source_dir = str(Path.home())

        self._build_ui()
        self._apply_theme(self.theme_name)
        self._bind_shortcuts()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setSpacing(SPACING["md"])
        root.setContentsMargins(SPACING["lg"], SPACING["lg"], SPACING["lg"], SPACING["md"])

        self.btn_theme = QPushButton("Theme")
        self.btn_theme.setObjectName("ghostBtn")
        self.btn_theme.setIconSize(QSize(16, 16))
        self.btn_theme.setCursor(Qt.PointingHandCursor)
        self.btn_theme.clicked.connect(self.toggle_theme)

        # Path card
        path_card = QWidget()
        path_card.setObjectName("card")
        path_layout = QVBoxLayout(path_card)
        path_layout.setContentsMargins(SPACING["lg"], SPACING["lg"], SPACING["lg"], SPACING["lg"])
        path_layout.setSpacing(SPACING["sm"])
        path_card.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)

        btn_width = 104
        self.src_row = PathSelectorRow(
            "From",
            "Source files or folder path...",
            button_width=btn_width,
        )
        self.src_row.browse_clicked.connect(self.choose_src)
        self.src_row.text_edited.connect(self._on_src_edited)

        self.dst_row = PathSelectorRow(
            "To",
            "Destination directory path...",
            button_width=btn_width,
        )
        self.dst_row.browse_clicked.connect(self.choose_dst)

        path_layout.addWidget(self.src_row)
        path_layout.addWidget(self.dst_row)
        root.addWidget(path_card)

        # Transfer status and progress
        self.progress_card = TransferProgressCard()
        self.progress_card.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        self.progress_card.details_requested.connect(self._show_details_from_btn)
        root.addWidget(self.progress_card)

        # Action bar
        bottom = QHBoxLayout()
        bottom.setSpacing(SPACING["sm"])

        self.btn_copy = QPushButton("Copy")
        self.btn_copy.setObjectName("primary")
        self.btn_copy.setToolTip("Copy selected source to destination")
        self.btn_copy.clicked.connect(lambda: self.start(move=False))

        self.btn_move = QPushButton("Move")
        self.btn_move.setObjectName("primary")
        self.btn_move.setToolTip("Move selected source to destination")
        self.btn_move.clicked.connect(lambda: self.start(move=True))

        self.btn_pause = QPushButton("Pause")
        self.btn_pause.setEnabled(False)
        self.btn_pause.setToolTip("Pause or resume active transfer")
        self.btn_pause.clicked.connect(self.toggle_pause)

        self.btn_cancel = QPushButton("Cancel")
        self.btn_cancel.setObjectName("danger")
        self.btn_cancel.setEnabled(False)
        self.btn_cancel.setToolTip("Cancel active transfer (Esc)")
        self.btn_cancel.clicked.connect(self.cancel)

        self.btn_quit = QPushButton("Quit")
        self.btn_quit.setToolTip("Quit Fast Copy Tool")
        self.btn_quit.clicked.connect(self.close)

        self.btn_about = QPushButton("About")
        self.btn_about.setToolTip("Tool status and installer")
        self.btn_about.clicked.connect(self.show_about)

        for button in (
            self.btn_copy,
            self.btn_move,
            self.btn_pause,
            self.btn_cancel,
            self.btn_quit,
            self.btn_about,
            self.btn_theme,
        ):
            button.setMinimumWidth(78)

        bottom.addWidget(self.btn_copy)
        bottom.addWidget(self.btn_move)
        bottom.addWidget(self.btn_pause)
        bottom.addWidget(self.btn_cancel)
        bottom.addWidget(self.btn_quit)
        bottom.addStretch(1)
        bottom.addWidget(self.btn_theme)
        bottom.addWidget(self.btn_about)

        root.addLayout(bottom)

    def _apply_theme(self, theme_name):
        self.theme_name = theme_name

        app = QApplication.instance()
        if app is not None:
            app.setStyleSheet(build_stylesheet(theme_name))

        colors = THEMES[theme_name]
        self.btn_theme.setIcon(make_svg_icon("theme", colors["text_secondary"], 18))
        target = "light" if theme_name == "dark" else "dark"
        self.btn_theme.setToolTip(f"Switch to {target} theme")

    def toggle_theme(self):
        next_theme = "light" if self.theme_name == "dark" else "dark"
        self._apply_theme(next_theme)

    def _bind_shortcuts(self):
        QShortcut(QKeySequence("Escape"), self, activated=self.cancel)
        QShortcut(QKeySequence("Ctrl+O"), self, activated=self.choose_src)
        QShortcut(QKeySequence("Ctrl+D"), self, activated=self.choose_dst)

    def choose_src(self):
        dialog = SourceDialog(self)
        dialog.setDirectory(self.last_source_dir)

        if dialog.exec() != QFileDialog.Accepted:
            return

        paths = [path for path in dialog.selectedFiles() if path]

        if not paths:
            return

        self.source_paths = paths
        selected_path = paths[0]
        self.last_source_dir = (
            selected_path if os.path.isdir(selected_path)
            else os.path.dirname(selected_path)
        ) or self.last_source_dir

        if len(paths) == 1:
            self.src_row.setText(paths[0])
            self.src_row.setToolTip("")
        else:
            self.src_row.setText(
                f"{os.path.basename(paths[0])} (+{len(paths) - 1} more)"
            )
            self.src_row.setToolTip("\n".join(paths))

    def _on_src_edited(self, _text):
        self.source_paths = []
        self.src_row.setToolTip("")

    def choose_dst(self):
        dialog = QFileDialog(self, "Select Destination Directory")
        dialog.setFileMode(QFileDialog.Directory)
        dialog.setOption(QFileDialog.ShowDirsOnly, True)
        dialog.setOption(QFileDialog.DontUseNativeDialog, True)
        dialog.setSidebarUrls(get_volume_urls())

        if dialog.exec() != QFileDialog.Accepted:
            return

        directories = dialog.selectedFiles()
        if directories:
            self.dst_row.setText(directories[0])

    def start(self, move):
        dst = self.dst_row.text().strip()
        sources = self.source_paths or [self.src_row.text().strip()]
        sources = [path for path in sources if path]

        if not sources or not dst:
            QMessageBox.warning(
                self,
                "Missing Information",
                "Please select a source and a destination.",
            )
            return

        for src in sources:
            if not os.path.exists(src):
                QMessageBox.critical(
                    self,
                    "Error",
                    f"'{src}' does not exist.",
                )
                return

        if os.path.exists(dst) and not os.path.isdir(dst):
            QMessageBox.critical(
                self,
                "Error",
                "The destination must be a directory.",
            )
            return

        for src in sources:
            target = os.path.join(
                os.path.abspath(dst),
                os.path.basename(os.path.normpath(src)),
            )

            if os.path.abspath(src) in (
                os.path.abspath(dst),
                target,
            ):
                QMessageBox.critical(
                    self,
                    "Error",
                    "The destination cannot be a source itself "
                    "or its parent directory.",
                )
                return

        os.makedirs(dst, exist_ok=True)

        tool = CopyTool()

        if not tool.is_installed():
            QMessageBox.warning(
                self,
                "Missing Tool",
                f"'{tool.name}' is not installed.\n"
                "Please open [About] and install it first.",
            )
            return

        self.current_operation = "Move" if move else "Copy"

        self.progress_card.reset_transfer(self.theme_name)
        self._set_inputs_enabled(False)

        self.btn_copy.setEnabled(False)
        self.btn_move.setEnabled(False)
        self.btn_pause.setEnabled(True)
        self.btn_pause.setText("Pause")
        self.btn_cancel.setEnabled(True)

        self.worker = CopyWorker(sources, dst, move)
        self.worker.progress.connect(self.progress_card.progress_bar.setValue)
        self.worker.stats_update.connect(self._on_stats_update)
        self.worker.finished_ok.connect(self._on_done)
        self.worker.error.connect(self._on_error)
        self.worker.start()

    def _set_inputs_enabled(self, enabled):
        self.src_row.setEnabled(enabled)
        self.dst_row.setEnabled(enabled)
        self.btn_theme.setEnabled(enabled)

    def _on_stats_update(self, speed, transferred, total):
        self.progress_card.stats_label.setText(
            f"{transferred} of {total}  •  {speed}"
        )

    def _on_done(self, cancelled):
        operation = self.current_operation or "Operation"

        self._reset_buttons()
        self._set_inputs_enabled(True)

        if cancelled:
            self.progress_card.set_badge("Cancelled", role="paused", theme_name=self.theme_name)
            return

        if self.worker:
            total_text = format_size(self.worker.total_size)
            self.progress_card.stats_label.setText(
                f"{total_text} of {total_text}  •  0 B/s"
            )

        self.progress_card.set_badge("Completed", role="success", theme_name=self.theme_name)
        self.progress_card.detail_btn.setVisible(True)

        details = self._details_text("Success")
        QMessageBox.information(
            self,
            f"{operation} completed",
            f"{operation} operation completed successfully.\n\n{details}",
        )

    def _on_error(self, message):
        operation = self.current_operation or "Operation"

        self._reset_buttons()
        self._set_inputs_enabled(True)

        self.progress_card.set_badge("Error", role="error", theme_name=self.theme_name)
        self.progress_card.detail_btn.setVisible(True)

        details = self._details_text("Error")
        QMessageBox.critical(
            self,
            f"{operation} error",
            f"{message}\n\n{details}",
        )

    def _details_text(self, status):
        if not self.worker:
            return f"Status: {status}"

        return (
            f"Status: {status}\n"
            f"Files: {self.worker.total_files}\n"
            f"Size: {format_size(self.worker.transferred_size)} / "
            f"{format_size(self.worker.total_size)}\n"
            f"Time: {format_duration(self.worker.elapsed_seconds)}"
        )

    def _show_details_from_btn(self):
        operation = self.current_operation or "Operation"
        status = self.worker.status if self.worker else "Unknown"

        QMessageBox.information(
            self,
            f"{operation} details",
            self._details_text(status),
        )

    def _reset_buttons(self):
        self.btn_copy.setEnabled(True)
        self.btn_move.setEnabled(True)
        self.btn_pause.setEnabled(False)
        self.btn_pause.setText("Pause")
        self.btn_cancel.setEnabled(False)

    def toggle_pause(self):
        if not self.worker:
            return

        if self.worker.paused:
            self.worker.resume()
            self.btn_pause.setText("Pause")
            self.progress_card.set_badge("Running", role="running", theme_name=self.theme_name)
        else:
            ok = self.worker.pause()
            if ok:
                self.btn_pause.setText("Resume")
                self.progress_card.set_badge("Paused", role="paused", theme_name=self.theme_name)
            else:
                QMessageBox.warning(
                    self,
                    "Not Supported",
                    "Pausing is not supported on this system.\n\n"
                    "On Windows, install psutil with:\n"
                    "pip install psutil",
                )

    def cancel(self):
        if self.worker:
            self.worker.cancel()

    def show_about(self):
        dialog = AboutDialog(self, theme_name=self.theme_name)
        dialog.exec()


# --------------------------------------------------------------------------- #
# About dialog
# --------------------------------------------------------------------------- #
class AboutDialog(QDialog):
    def __init__(self, parent, theme_name="dark"):
        super().__init__(parent)

        self.theme_name = theme_name
        self.setWindowTitle("About — Fast Copy Tool")
        self.setMinimumSize(400, 220)
        self.resize(420, 240)

        self.tool = CopyTool()
        self._action_worker = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(SPACING["lg"], SPACING["lg"], SPACING["lg"], SPACING["md"])
        layout.setSpacing(SPACING["md"])

        card = QWidget()
        card.setObjectName("card")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(SPACING["md"], SPACING["md"], SPACING["md"], SPACING["md"])

        self.info_label = QLabel()
        self.info_label.setObjectName("aboutInfo")
        self.info_label.setWordWrap(True)
        self.info_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        card_layout.addWidget(self.info_label)
        layout.addWidget(card, 1)

        buttons = QHBoxLayout()
        buttons.setSpacing(SPACING["sm"])

        self.btn_install = QPushButton("Install")
        self.btn_install.setObjectName("primary")
        self.btn_install.clicked.connect(self.do_install)

        self.btn_update = QPushButton("Update")
        self.btn_update.clicked.connect(self.do_update)

        btn_close = QPushButton("Close")
        btn_close.clicked.connect(self.close)

        buttons.addWidget(self.btn_install)
        buttons.addWidget(self.btn_update)
        buttons.addStretch(1)
        buttons.addWidget(btn_close)

        layout.addLayout(buttons)
        self.refresh()

    def refresh(self):
        installed = self.tool.is_installed()
        version = self.tool.get_version() if installed else None
        package_manager = self.tool.get_package_manager() if IS_LINUX else None

        if IS_WINDOWS:
            os_name = "Windows"
        elif IS_LINUX:
            os_name = "Linux"
        else:
            os_name = platform.system()

        lines = [
            f"Operating System: {os_name}",
            f"Copy Tool: {self.tool.name}",
            f"Status: {'Installed' if installed else 'NOT INSTALLED'}",
        ]

        if IS_LINUX:
            lines.append(f"Package Manager: {package_manager or 'Not detected'}")

        if installed:
            lines.append(f"Version: {version or 'Unknown'}")
        else:
            lines.append(
                f"'{self.tool.name}' is not available "
                "on this system. Click [Install] to install it."
            )

        lines.append(
            "Live Progress: "
            + (
                "Enabled (via psutil)"
                if HAS_PSUTIL
                else "Disabled — install psutil for a live progress "
                "bar (pip install psutil). Without it, progress "
                "only jumps to 100% once the operation finishes."
            )
        )

        self.info_label.setText("\n".join(lines))
        self.btn_install.setEnabled(not installed)
        self.btn_update.setEnabled(installed)

    def _run_bg(self, func, title):
        self.btn_install.setEnabled(False)
        self.btn_update.setEnabled(False)
        self.info_label.setText("Processing, please wait...")

        self._action_worker = ActionWorker(func)

        def on_result(ok, message):
            if ok:
                QMessageBox.information(self, title, message)
            else:
                QMessageBox.critical(self, title, message)
            self.refresh()

        self._action_worker.result.connect(on_result)
        self._action_worker.start()

    def do_install(self):
        self._run_bg(self.tool.install, "Install")

    def do_update(self):
        self._run_bg(self.tool.update, "Update")


# --------------------------------------------------------------------------- #
# Application entry point
# --------------------------------------------------------------------------- #
def main():
    app = QApplication(sys.argv)
    app.setStyleSheet(build_stylesheet("dark"))

    window = MainWindow(theme_name="dark")
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
