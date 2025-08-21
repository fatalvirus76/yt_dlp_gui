import sys
import os
import subprocess
import shlex
import json
import uuid # For unique job IDs
import datetime # For history timestamps
import re
import logging # New for structured logging
from pathlib import Path # New for better path handling

from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QFormLayout,
    QPushButton, QLabel, QLineEdit, QTextEdit, QComboBox, QStatusBar, QCheckBox,
    QFileDialog, QMessageBox, QTabWidget, QGroupBox, QTableWidget, QTableWidgetItem,
    QHeaderView, QAbstractItemView, QProgressBar, QSizePolicy, QButtonGroup, QSpinBox,
    QMenu, QDialog, QDialogButtonBox, QStyle
)
from PyQt6.QtGui import QAction, QIcon, QTextCursor, QFont, QDesktopServices
from PyQt6.QtCore import QProcess, Qt, QCoreApplication, QSettings, QTimer, QUrl, QStandardPaths, QLibraryInfo

# --- Application Constants ---
APP_NAME = "YtDlpGUI"
ORG_NAME = "YourOrg"
APP_VERSION = "1.1.5" # Version incremented

# --- Status Constants ---
STATUS_WAITING = "STATUS_WAITING"
STATUS_STARTING = "STATUS_STARTING"
STATUS_RUNNING = "STATUS_RUNNING"
STATUS_COMPLETED = "STATUS_COMPLETED"
STATUS_CANCELLED = "STATUS_CANCELLED"
STATUS_CANCELLING = "STATUS_CANCELLING"
STATUS_ERROR_STARTFAIL = "STATUS_ERROR_STARTFAIL"
STATUS_ERROR_EXCEPTION = "STATUS_ERROR_EXCEPTION"
STATUS_ERROR_CRASH = "STATUS_ERROR_CRASH"
STATUS_ERROR_PROCESS = "STATUS_ERROR_PROCESS"
STATUS_ERROR_YTDLP = "STATUS_ERROR_YTDLP"
STATUS_ALREADY_DOWNLOADED = "STATUS_ALREADY_DOWNLOADED"
STATUS_MERGING = "STATUS_MERGING"
STATUS_POSTPROCESSING = "STATUS_POSTPROCESSING"

# --- Stylesheets for Themes (unchanged) ---
COMPACT_STYLE_BASE = """
    QTabWidget::pane { border-top: 1px solid #C0C0C0; }
    QTabBar::tab { padding: 4px 8px; min-width: 7ex; }
    QPushButton { padding: 4px 8px; min-height: 18px; }
    QLineEdit, QComboBox, QSpinBox { padding: 2px; min-height: 18px; }
    QTextEdit { padding: 2px; }
    QGroupBox { margin-top: 8px; padding: 6px 4px 4px 4px; }
    QGroupBox::title { padding: 0 2px 0 2px; left: 8px; }
    QHeaderView::section { padding: 3px; }
    QProgressBar { min-height: 16px; font-size: 9pt; text-align: center; }
"""
DEFAULT_STYLE = COMPACT_STYLE_BASE + """
    QWidget { font-size: 9pt; } QTableWidget { gridline-color: #D0D0D0; }
    QSpinBox { border: 1px solid #B0B0B0; background-color: #FFFFFF; color: #000000; }
    QProgressBar { border: 1px solid #B0B0B0; background-color: #F0F0F0; color: #333333; }
    QProgressBar::chunk { background-color: #0078D7; width: 9px; margin: 0.5px; }
"""
DARK_STYLE = COMPACT_STYLE_BASE + """
    QWidget { background-color: #222222; color: #e8e8e8; font-size: 9pt; }
    QMainWindow { background-color: #1e1e1e; }
    QTabWidget::pane { border-top: 1px solid #3a3a3a; background-color: #2a2a2a; }
    QTabBar::tab { background: #333333; color: #e8e8e8; border: 1px solid #404040; border-bottom-color: #3a3a3a; border-top-left-radius: 3px; border-top-right-radius: 3px; }
    QTabBar::tab:selected { background: #2a2a2a; border-color: #3a3a3a; border-bottom-color: #2a2a2a; color: #ffffff; }
    QTabBar::tab:!selected:hover { background: #404040; }
    QLineEdit, QTextEdit, QComboBox, QTableWidget, QSpinBox { background-color: #2c2c2c; color: #e8e8e8; border: 1px solid #484848; border-radius: 2px; gridline-color: #3a3a3a; }
    QTextEdit { border: 1px solid #3f3f3f; }
    QLineEdit:focus, QTextEdit:focus, QComboBox:focus, QTableWidget:focus, QSpinBox:focus { border: 1px solid #0078d7; }
    QHeaderView::section { background-color: #404040; color: #e8e8e8; border: 1px solid #3a3a3a; }
    QPushButton { background-color: #404040; color: #e8e8e8; border: 1px solid #505050; border-radius: 2px; }
    QPushButton:hover { background-color: #4d4d4d; } QPushButton:pressed { background-color: #383838; }
    QPushButton:disabled { background-color: #2f2f2f; color: #606060; }
    QCheckBox::indicator { width: 12px; height: 12px; border-radius: 2px; background-color: #2c2c2c; border: 1px solid #484848; }
    QCheckBox::indicator:checked { background-color: #0078d7; }
    QGroupBox { background-color: #2a2a2a; border: 1px solid #3a3a3a; border-radius: 3px; }
    QStatusBar { background-color: #1e1e1e; color: #e8e8e8; }
    QProgressBar { border: 1px solid #484848; border-radius: 2px; background-color: #2c2c2c; color: #e8e8e8; }
    QProgressBar::chunk { background-color: #0078D7; width: 9px; margin: 0.5px; }
    QScrollBar:vertical, QScrollBar:horizontal { border: 1px solid #3a3a3a; background: #2c2c2c; width: 14px; height: 14px; margin: 14px 0 14px 0; border-radius: 2px; }
    QScrollBar::handle:vertical, QScrollBar::handle:horizontal { background: #505050; min-height: 18px; min-width: 18px; border-radius: 2px; }
    QScrollBar::add-line, QScrollBar::sub-line { height: 13px; width: 13px; }
"""
# ---------------------

# --- Logger Setup ---
logger = logging.getLogger(APP_NAME)
logger.setLevel(logging.DEBUG) # Set desired log level

class QTextEditHandler(logging.Handler):
    def __init__(self, text_edit: QTextEdit):
        super().__init__()
        self.text_edit = text_edit
        self.setFormatter(logging.Formatter('%(asctime)s - %(levelname)s - %(message)s'))

    def emit(self, record):
        msg = self.format(record)
        self.text_edit.moveCursor(QTextCursor.MoveOperation.End)
        self.text_edit.insertPlainText(msg + '\n')
        self.text_edit.moveCursor(QTextCursor.MoveOperation.End)

# --------------------

class AppConfig:
    """Manages application settings."""
    def __init__(self):
        self.settings = QSettings(ORG_NAME, APP_NAME)
        self.default_ytdlp_path = "yt-dlp"

    def get_ytdlp_path(self) -> str:
        return self.settings.value("ytdlp_path", self.default_ytdlp_path)

    def set_ytdlp_path(self, path: str):
        self.settings.setValue("ytdlp_path", path)

    def get_theme(self) -> str:
        return self.settings.value("theme", "default")

    def set_theme(self, theme_name: str):
        self.settings.setValue("theme", theme_name)

    def get_max_parallel_downloads(self) -> int:
        return self.settings.value("max_parallel_downloads_ytdlp", 1, type=int)

    def set_max_parallel_downloads(self, value: int):
        self.settings.setValue("max_parallel_downloads_ytdlp", value)

    def get_last_config_dir(self) -> str:
        return self.settings.value("last_config_dir", QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation))

    def set_last_config_dir(self, directory: str):
        self.settings.setValue("last_config_dir", directory)

    def get_last_import_export_dir(self) -> str:
        return self.settings.value("last_import_export_dir", QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation))

    def set_last_import_export_dir(self, directory: str):
        self.settings.setValue("last_import_export_dir", directory)


class DownloadJob:
    """Represents a download job."""
    def __init__(self, job_id: str, url: str, args_list: list, title: str = "Unknown Title", output_path: str = "", added_time: datetime.datetime | None = None):
        self.id = job_id
        self.url = url
        self.args_list = args_list
        self.full_command_args: list[str] = []
        self.title = title
        self.status = STATUS_WAITING
        self.progress = 0
        self.log = "" # Retained for individual job log viewing
        self.added_time = added_time if added_time else datetime.datetime.now()
        self.output_path = Path(output_path) if output_path else Path.cwd() # Use Path
        self.final_filename = ""
        self.process: QProcess | None = None
        self.pid: int | None = None
        self.postprocessor_name: str | None = None

    def get_display_url(self) -> str:
        return self.url[:47] + "..." if len(self.url) > 50 else self.url

    def get_full_output_path(self) -> str:
        if self.final_filename:
            final_path = Path(self.final_filename)
            if final_path.is_absolute():
                return str(final_path)
            # If output_path is set and final_filename is relative
            if self.output_path:
                 return str(self.output_path / self.final_filename)
            return str(final_path) # Fallback if output_path is not set but final_filename is relative
        return ""


class SettingsDialog(QDialog):
    """Dialog for application settings."""
    def __init__(self, app_config: AppConfig, parent=None):
        super().__init__(parent)
        self.app_config = app_config
        self.setWindowTitle(QCoreApplication.translate("SettingsDialog", "Settings"))
        self.setMinimumWidth(400)

        layout = QVBoxLayout(self)
        form_layout = QFormLayout()

        self.ytdlp_path_edit = QLineEdit(self.app_config.get_ytdlp_path())
        self.ytdlp_path_edit.setToolTip(
            QCoreApplication.translate("SettingsDialog", "The path to your yt-dlp executable.\n"
                                       "E.g., C:\\path\\to\\yt-dlp.exe or /usr/local/bin/yt-dlp.\n"
                                       "If it's in the system's PATH, 'yt-dlp' is usually sufficient.")
        )
        browse_ytdlp_button = QPushButton(QCoreApplication.translate("SettingsDialog", "Browse..."))
        browse_ytdlp_button.clicked.connect(self.browse_ytdlp_path)
        path_layout = QHBoxLayout()
        path_layout.addWidget(self.ytdlp_path_edit)
        path_layout.addWidget(browse_ytdlp_button)
        form_layout.addRow(QCoreApplication.translate("SettingsDialog", "Path to yt-dlp:"), path_layout)

        layout.addLayout(form_layout)

        button_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        button_box.accepted.connect(self.accept)
        button_box.rejected.connect(self.reject)
        layout.addWidget(button_box)

    def browse_ytdlp_path(self):
        current_path_str = self.ytdlp_path_edit.text()
        current_path = Path(current_path_str)
        directory = str(current_path.parent) if current_path_str and current_path.is_file() else str(Path.cwd())

        filter_str = QCoreApplication.translate("SettingsDialog", "Executables (yt-dlp.exe *.exe);;All files (*)") if os.name == 'nt' \
                     else QCoreApplication.translate("SettingsDialog", "Executables (yt-dlp *);;All files (*)")

        file_name, _ = QFileDialog.getOpenFileName(self,
                                                   QCoreApplication.translate("SettingsDialog", "Select yt-dlp executable"),
                                                   directory,
                                                   filter_str)
        if file_name:
            self.ytdlp_path_edit.setText(file_name)

    def accept(self):
        self.app_config.set_ytdlp_path(self.ytdlp_path_edit.text())
        super().accept()


class ThemeManager:
    """Manages themes for the application."""
    def __init__(self, app: QApplication, app_config: AppConfig, main_window: QMainWindow):
        self.app = app
        self.app_config = app_config
        self.main_window = main_window

    def load_theme(self):
        theme = self.app_config.get_theme()
        self.apply_theme(theme, save_preference=False)

    def apply_theme(self, theme_name: str, save_preference: bool = True):
        if theme_name == "dark":
            self.app.setStyleSheet(DARK_STYLE)
            if hasattr(self.main_window, 'dark_theme_action'): self.main_window.dark_theme_action.setChecked(True)
            if hasattr(self.main_window, 'default_theme_action'): self.main_window.default_theme_action.setChecked(False)
        else: # Default theme
            self.app.setStyleSheet(DEFAULT_STYLE)
            if hasattr(self.main_window, 'default_theme_action'): self.main_window.default_theme_action.setChecked(True)
            if hasattr(self.main_window, 'dark_theme_action'): self.main_window.dark_theme_action.setChecked(False)
            theme_name = "default"

        if save_preference:
            self.app_config.set_theme(theme_name)

class JobLogDialog(QDialog):
    """Dialog for displaying the log of a specific job."""
    def __init__(self, job_title: str, job_log: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"{QCoreApplication.translate('JobLogDialog', 'Log for')} '{job_title}'")
        self.setMinimumSize(600, 400)

        layout = QVBoxLayout(self)
        self.log_text_edit = QTextEdit()
        self.log_text_edit.setReadOnly(True)
        self.log_text_edit.setFont(QFont("Monospace", 9))
        self.log_text_edit.setPlainText(job_log) # Uses the saved individual job log
        layout.addWidget(self.log_text_edit)

        button_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        button_box.rejected.connect(self.reject)
        layout.addWidget(button_box)


class UrlInputLineEdit(QLineEdit):
    """ Custom QLineEdit to handle drag-and-drop of URLs. (Unchanged) """
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.setPlaceholderText(QCoreApplication.translate("YtDlpGui", "Enter video/playlist URL(s) here, or drag and drop..."))

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            super().dragEnterEvent(event)

    def dragMoveEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            super().dragMoveEvent(event)

    def dropEvent(self, event):
        if event.mimeData().hasUrls():
            urls = [url.toString() for url in event.mimeData().urls()]
            current_text = self.text().strip()
            if current_text:
                self.setText(f"{current_text} {' '.join(urls)}")
            else:
                self.setText(" ".join(urls))
            event.acceptProposedAction()
        else:
            super().dropEvent(event)


class YtDlpGui(QMainWindow):
    def __init__(self):
        super().__init__()
        self.app_config = AppConfig()
        self.theme_manager = ThemeManager(QApplication.instance(), self.app_config, self)

        self.setWindowTitle(f"{APP_NAME} v{APP_VERSION}")
        self.setGeometry(100, 100, 1350, 920)

        icon_to_try = "SP_MediaPlay"
        fallback_icon_enum = QStyle.StandardPixmap.SP_DriveDVDIcon
        standard_icon = self.style().standardIcon(getattr(QStyle.StandardPixmap, icon_to_try, fallback_icon_enum))
        self.setWindowIcon(standard_icon)

        self.job_manager = JobManager(self, self.app_config)
        self.all_configurable_widgets = [] # Will be populated by SettingsManager

        self.create_actions()
        self.create_menus()
        self.create_main_ui() # Creates output_log here

        # Configure logging to QTextEdit
        if hasattr(self.ui_manager, 'output_log'):
            gui_handler = QTextEditHandler(self.ui_manager.output_log)
            logger.addHandler(gui_handler)
        else:
            # Fallback if output_log is not ready, should not happen with the current order
            print("WARNING: output_log is not available for the log handler.")


        self.theme_manager.load_theme()
        self.job_manager.update_queue_table()
        self.job_manager.update_history_table()
        self.update_gui_states()

        self.check_ytdlp_path()


    def check_ytdlp_path(self):
        ytdlp_path = self.app_config.get_ytdlp_path()
        if not ytdlp_path:
            self.show_ytdlp_path_warning("", QCoreApplication.translate("YtDlpGui", "Path to yt-dlp is not set."))
            return

        try:
            process = QProcess(self)
            process.start(ytdlp_path, ["--version"])

            if not process.waitForStarted(2000):
                logger.warning(f"Could not start yt-dlp from: {ytdlp_path} (timeout on start)")
                self.show_ytdlp_path_warning(ytdlp_path, QCoreApplication.translate("YtDlpGui", "Could not start yt-dlp (timeout)."))
                return

            if not process.waitForFinished(3000):
                process.kill()
                process.waitForFinished(1000) # Give time for the process to die
                logger.warning(f"yt-dlp did not respond from: {ytdlp_path} (timeout on execution)")
                self.show_ytdlp_path_warning(ytdlp_path, QCoreApplication.translate("YtDlpGui", "yt-dlp did not respond (timeout)."))
                return

            exit_status = process.exitStatus()
            exit_code = process.exitCode()

            if exit_status == QProcess.ExitStatus.CrashExit or exit_code != 0:
                error_output = bytes(process.readAllStandardError()).decode('utf-8', errors='ignore').strip()
                logger.error(f"yt-dlp at '{ytdlp_path}' exited with error code {exit_code}. Status: {exit_status}. Stderr: {error_output}")
                self.show_ytdlp_path_warning(ytdlp_path, f"{QCoreApplication.translate('YtDlpGui', 'yt-dlp exited with error code:')} {exit_code}\nOutput:\n{error_output}")
                return

            version_output = bytes(process.readAllStandardOutput()).decode('utf-8', errors='ignore').strip()
            logger.info(f"yt-dlp version verified: {version_output} from {ytdlp_path}")
            self.status_bar.showMessage(f"yt-dlp version: {version_output}", 10000)

        except Exception as e: # More specific error handling can be added if needed
            logger.exception(f"An unexpected error occurred while checking yt-dlp path '{ytdlp_path}': {e}")
            self.show_ytdlp_path_warning(ytdlp_path, str(e))


    def show_ytdlp_path_warning(self, path: str, error_details: str = ""):
        msg_box = QMessageBox(self)
        msg_box.setIcon(QMessageBox.Icon.Warning)
        msg_box.setWindowTitle(QCoreApplication.translate("YtDlpGui", "Warning: yt-dlp problem"))
        msg_box.setText(QCoreApplication.translate("YtDlpGui",
            f"Could not verify yt-dlp at path: '{path}'.\n"
            f"Details: {error_details}\n\n"
            "Check the path in File -> Settings or make sure yt-dlp is in the system's PATH.\n"
            "Some features may not work correctly."))
        msg_box.setStandardButtons(QMessageBox.StandardButton.Ok | QMessageBox.StandardButton.OpenSettings)
        open_settings_button = msg_box.button(QMessageBox.StandardButton.OpenSettings)
        open_settings_button.setText(QCoreApplication.translate("YtDlpGui", "Open Settings"))

        if msg_box.exec() == QMessageBox.StandardButton.OpenSettings:
            self.show_settings_dialog()


    def create_main_ui(self):
        main_widget = QWidget()
        self.setCentralWidget(main_widget)
        main_layout = QVBoxLayout(main_widget)
        main_layout.setSpacing(6)

        url_layout = QHBoxLayout()
        url_layout.addWidget(QLabel(QCoreApplication.translate("YtDlpGui", "URL(s):")))
        self.url_input = UrlInputLineEdit()
        self.url_input.setObjectName("url_input")
        url_layout.addWidget(self.url_input, 1)
        self.inline_add_button = QPushButton(QCoreApplication.translate("YtDlpGui", "Add"))
        self.inline_add_button.setObjectName("inline_add_button")
        self.inline_add_button.setToolTip(QCoreApplication.translate("YtDlpGui", "Add URL(s) above to the download queue"))
        self.inline_add_button.clicked.connect(self.add_current_to_queue)
        url_layout.addWidget(self.inline_add_button)
        main_layout.addLayout(url_layout)

        self.settings_tabs = QTabWidget()
        self.settings_manager = SettingsManager(self.settings_tabs, self, self.app_config, self.job_manager)
        self.all_configurable_widgets = self.settings_manager.get_all_configurable_widgets()
        main_layout.addWidget(self.settings_tabs)

        self.info_tabs = QTabWidget()
        main_layout.addWidget(self.info_tabs)
        self.ui_manager = UIManager(self, self.info_tabs, self.job_manager) # Pass self (YtDlpGui)
        self.ui_manager.create_log_tab() # Creates output_log here
        self.ui_manager.create_queue_tab()
        self.ui_manager.create_history_tab()

        action_layout = QHBoxLayout()
        action_layout.setSpacing(6)
        self.list_formats_button = QPushButton(QCoreApplication.translate("YtDlpGui", "List Formats (-F)"))
        self.list_formats_button.clicked.connect(lambda: self.job_manager.run_direct_action(['-F'], QCoreApplication.translate("YtDlpGui", "Listing formats...")))
        self.stop_button = QPushButton(QCoreApplication.translate("YtDlpGui", "Cancel All Active Jobs"))
        self.stop_button.setEnabled(False)
        self.stop_button.clicked.connect(self.job_manager.stop_all_active_processes)

        action_layout.addWidget(self.list_formats_button)
        action_layout.addStretch()
        action_layout.addWidget(self.stop_button)
        main_layout.addLayout(action_layout)

        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_bar.showMessage(QCoreApplication.translate("YtDlpGui", "Ready"))

    def create_actions(self):
        self.settings_action = QAction(QCoreApplication.translate("YtDlpGui", "&Settings..."), self)
        self.settings_action.triggered.connect(self.show_settings_dialog)

        self.save_config_action = QAction(QCoreApplication.translate("YtDlpGui", "Save &Configuration..."), self)
        self.save_config_action.triggered.connect(self.save_gui_configuration)
        self.load_config_action = QAction(QCoreApplication.translate("YtDlpGui", "Load C&onfiguration..."), self)
        self.load_config_action.triggered.connect(self.load_gui_configuration)

        self.import_urls_action = QAction(QCoreApplication.translate("YtDlpGui", "&Import URLs from File..."), self)
        self.import_urls_action.triggered.connect(self.import_urls_from_file)

        self.export_queue_action = QAction(QCoreApplication.translate("YtDlpGui", "Export &Queue..."), self)
        self.export_queue_action.triggered.connect(lambda: self.export_job_list_to_file(self.job_manager.download_queue, "queue"))

        self.import_queue_action = QAction(QCoreApplication.translate("YtDlpGui", "Import &Queue from File..."), self)
        self.import_queue_action.triggered.connect(self.import_queue_from_file)

        self.export_history_action = QAction(QCoreApplication.translate("YtDlpGui", "Export &History..."), self)
        self.export_history_action.triggered.connect(lambda: self.export_job_list_to_file(self.job_manager.download_history, "history"))


        self.quit_action = QAction(QCoreApplication.translate("YtDlpGui", "&Quit"), self)
        self.quit_action.setShortcut("Ctrl+Q")
        self.quit_action.triggered.connect(self.close)

        self.default_theme_action = QAction(QCoreApplication.translate("YtDlpGui", "&Light Theme"), self, checkable=True)
        self.default_theme_action.triggered.connect(lambda: self.theme_manager.apply_theme("default"))
        self.dark_theme_action = QAction(QCoreApplication.translate("YtDlpGui", "&Dark Theme"), self, checkable=True)
        self.dark_theme_action.triggered.connect(lambda: self.theme_manager.apply_theme("dark"))

        self.about_action = QAction(QCoreApplication.translate("YtDlpGui", "&About..."), self)
        self.about_action.triggered.connect(self.show_about_dialog)

    def create_menus(self):
        menu_bar = self.menuBar()
        file_menu = menu_bar.addMenu(QCoreApplication.translate("YtDlpGui", "&File"))
        file_menu.addAction(self.settings_action)
        file_menu.addSeparator()
        file_menu.addAction(self.save_config_action)
        file_menu.addAction(self.load_config_action)
        file_menu.addSeparator()
        file_menu.addAction(self.import_urls_action)
        file_menu.addAction(self.import_queue_action)
        file_menu.addSeparator()
        file_menu.addAction(self.export_queue_action)
        file_menu.addAction(self.export_history_action)
        file_menu.addSeparator()
        file_menu.addAction(self.quit_action)

        view_menu = menu_bar.addMenu(QCoreApplication.translate("YtDlpGui", "&View"))
        theme_menu = view_menu.addMenu(QCoreApplication.translate("YtDlpGui", "Themes"))
        theme_menu.addAction(self.default_theme_action)
        theme_menu.addAction(self.dark_theme_action)

        help_menu = menu_bar.addMenu(QCoreApplication.translate("YtDlpGui", "&Help"))
        help_menu.addAction(self.about_action)

    def show_settings_dialog(self):
        dialog = SettingsDialog(self.app_config, self)
        if dialog.exec():
            self.status_bar.showMessage(QCoreApplication.translate("YtDlpGui", "Application settings saved."), 3000)
            logger.info("Application settings saved via dialog.")
            self.check_ytdlp_path() # Check the path again if it was changed

    def save_gui_configuration(self):
        last_dir = Path(self.app_config.get_last_config_dir())
        file_path_str, _ = QFileDialog.getSaveFileName(self,
                                                   QCoreApplication.translate("YtDlpGui", "Save Configuration"),
                                                   str(last_dir), # QFileDialog needs a string
                                                   QCoreApplication.translate("YtDlpGui", "Configuration files (*.json);;All files (*)"))
        if not file_path_str:
            return

        file_path = Path(file_path_str)
        self.app_config.set_last_config_dir(str(file_path.parent))
        config_data = {}
        for widget in self.all_configurable_widgets:
            key = widget.objectName()
            if not key: continue

            if isinstance(widget, QLineEdit): config_data[key] = widget.text()
            elif isinstance(widget, QCheckBox): config_data[key] = widget.isChecked()
            elif isinstance(widget, QComboBox): config_data[key] = widget.currentIndex()
            elif isinstance(widget, QSpinBox): config_data[key] = widget.value()

        config_data["max_parallel_downloads_spinbox_ytdlp"] = self.app_config.get_max_parallel_downloads()

        try:
            with file_path.open('w', encoding='utf-8') as f:
                json.dump(config_data, f, indent=4)
            self.status_bar.showMessage(f"{QCoreApplication.translate('YtDlpGui', 'Configuration saved:')} {file_path.name}", 5000)
            logger.info(f"GUI configuration saved to: {file_path}")
        except Exception as e:
            logger.error(f"Error saving configuration to {file_path}: {e}", exc_info=True)
            QMessageBox.critical(self, QCoreApplication.translate("YtDlpGui", "Error Saving"),
                                 f"{QCoreApplication.translate('YtDlpGui', 'Could not save configuration:')}\n{e}")

    def load_gui_configuration(self):
        last_dir = Path(self.app_config.get_last_config_dir())
        file_path_str, _ = QFileDialog.getOpenFileName(self,
                                                   QCoreApplication.translate("YtDlpGui", "Load Configuration"),
                                                   str(last_dir),
                                                   QCoreApplication.translate("YtDlpGui", "Configuration files (*.json);;All files (*)"))
        if not file_path_str:
            return

        file_path = Path(file_path_str)
        self.app_config.set_last_config_dir(str(file_path.parent))
        try:
            with file_path.open('r', encoding='utf-8') as f:
                config_data = json.load(f)
        except Exception as e:
            logger.error(f"Error loading configuration from {file_path}: {e}", exc_info=True)
            QMessageBox.critical(self, QCoreApplication.translate("YtDlpGui", "Error Loading"),
                                 f"{QCoreApplication.translate('YtDlpGui', 'Could not load configuration:')}\n{e}")
            return

        for widget in self.all_configurable_widgets:
            key = widget.objectName()
            if not key: continue

            if key in config_data:
                value = config_data[key]
                if isinstance(widget, QLineEdit): widget.setText(str(value))
                elif isinstance(widget, QCheckBox): widget.setChecked(bool(value))
                elif isinstance(widget, QComboBox):
                    if isinstance(value, int) and value < widget.count():
                        widget.setCurrentIndex(value)
                    elif isinstance(value, str):
                        index = widget.findText(value)
                        if index != -1: widget.setCurrentIndex(index)
                elif isinstance(widget, QSpinBox):
                    if isinstance(value, int): widget.setValue(value)

        if "max_parallel_downloads_spinbox_ytdlp" in config_data:
            val = config_data["max_parallel_downloads_spinbox_ytdlp"]
            if isinstance(val, int) and hasattr(self.settings_manager, 'max_parallel_downloads_spinbox_ytdlp'):
                 self.settings_manager.max_parallel_downloads_spinbox_ytdlp.setValue(val)
                 self.app_config.set_max_parallel_downloads(val) # Ensure AppConfig is also updated

        self.status_bar.showMessage(f"{QCoreApplication.translate('YtDlpGui', 'Configuration loaded:')} {file_path.name}", 5000)
        logger.info(f"GUI configuration loaded from: {file_path}")


    def import_urls_from_file(self):
        last_dir = Path(self.app_config.get_last_import_export_dir())
        file_path_str, _ = QFileDialog.getOpenFileName(self,
                                                   QCoreApplication.translate("YtDlpGui", "Import URLs from File"),
                                                   str(last_dir),
                                                   QCoreApplication.translate("YtDlpGui", "Text files (*.txt);;All files (*)"))
        if not file_path_str:
            return

        file_path = Path(file_path_str)
        self.app_config.set_last_import_export_dir(str(file_path.parent))
        try:
            with file_path.open('r', encoding='utf-8') as f:
                urls = [line.strip() for line in f if line.strip() and not line.startswith("#")]
            if urls:
                current_text = self.url_input.text().strip()
                urls_to_add = current_text.split() + urls if current_text else urls
                self.url_input.setText(" ".join(urls_to_add))
                self.status_bar.showMessage(f"{len(urls)} {QCoreApplication.translate('YtDlpGui', 'URLs imported from file.')}", 5000)
                logger.info(f"{len(urls)} URLs imported from {file_path}")
            else:
                QMessageBox.information(self, QCoreApplication.translate("YtDlpGui", "No URLs"), QCoreApplication.translate("YtDlpGui", "The file contained no valid URLs."))
                logger.info(f"No URLs found in {file_path} on import.")
        except Exception as e:
            logger.error(f"Error importing URLs from {file_path}: {e}", exc_info=True)
            QMessageBox.critical(self, QCoreApplication.translate("YtDlpGui", "Import Error"), f"{QCoreApplication.translate('YtDlpGui', 'Could not import URLs:')}\n{e}")

    def import_queue_from_file(self):
        last_dir = Path(self.app_config.get_last_import_export_dir())
        file_path_str, _ = QFileDialog.getOpenFileName(self,
                                                       QCoreApplication.translate("YtDlpGui", "Import Queue from File"),
                                                       str(last_dir),
                                                       QCoreApplication.translate("YtDlpGui", "Text files (*.txt);;All files (*)"))
        if not file_path_str:
            return
        file_path = Path(file_path_str)
        self.app_config.set_last_import_export_dir(str(file_path.parent))

        imported_jobs_count = 0
        current_job_data = {}
        try:
            with file_path.open('r', encoding='utf-8') as f:
                for line_num, line in enumerate(f, 1):
                    line = line.strip()
                    if not line or line.startswith("#"):
                        continue

                    if line.startswith("URL: "):
                        if current_job_data:
                            self._create_and_add_imported_job(current_job_data)
                            imported_jobs_count += 1
                            current_job_data = {}
                        current_job_data['url'] = line[len("URL: "):].strip()
                    elif line.startswith("Title: "):
                        current_job_data['title'] = line[len("Title: "):].strip()
                    elif line.startswith("Output Path: "):
                        current_job_data['output_path'] = line[len("Output Path: "):].strip()
                    elif line.startswith("Args: "):
                        args_str = line[len("Args: "):].strip()
                        try:
                            current_job_data['args_list'] = shlex.split(args_str)
                        except ValueError as e:
                            logger.warning(f"Error parsing Args on line {line_num} in {file_path}: {e}")
                            current_job_data['args_list'] = []
                    elif line.startswith("Added: "):
                        try:
                            current_job_data['added_time_str'] = line[len("Added: "):].strip()
                        except ValueError:
                             logger.warning(f"Could not parse 'Added' time on line {line_num} in {file_path}")
                    elif line.startswith("-----"):
                        if current_job_data and 'url' in current_job_data:
                            self._create_and_add_imported_job(current_job_data)
                            imported_jobs_count += 1
                        current_job_data = {}

                if current_job_data and 'url' in current_job_data:
                    self._create_and_add_imported_job(current_job_data)
                    imported_jobs_count += 1

            if imported_jobs_count > 0:
                self.status_bar.showMessage(f"{imported_jobs_count} {QCoreApplication.translate('YtDlpGui', 'jobs imported from file to queue.')}", 5000)
                logger.info(f"{imported_jobs_count} jobs imported from {file_path} to queue.")
                self.job_manager.process_next_in_queue()
            else:
                QMessageBox.information(self, QCoreApplication.translate("YtDlpGui", "No Jobs"), QCoreApplication.translate("YtDlpGui", "The file contained no valid jobs to import."))
                logger.info(f"No jobs were imported from {file_path}.")
        except Exception as e:
            logger.error(f"Error importing queue from {file_path}: {e}", exc_info=True)
            QMessageBox.critical(self, QCoreApplication.translate("YtDlpGui", "Queue Import Error"), f"{QCoreApplication.translate('YtDlpGui', 'Could not import queue:')}\n{e}")
        finally:
            self.job_manager.update_queue_table()
            self.update_gui_states()

    def _create_and_add_imported_job(self, job_data: dict):
        if not job_data.get('url'):
            logger.warning(f"Attempted to import a job without a URL: {job_data}")
            return

        title = job_data.get('title', QCoreApplication.translate("YtDlpGui", "Unknown Title (Imported)"))
        args_list = job_data.get('args_list', [])
        output_path_str = job_data.get('output_path', self.settings_manager.output_path_edit.text().strip() or str(Path.cwd()))

        added_time_dt = None
        if 'added_time_str' in job_data:
            try:
                added_time_dt = datetime.datetime.strptime(job_data['added_time_str'], '%Y-%m-%d %H:%M:%S')
            except ValueError:
                logger.warning(f"Could not parse imported time '{job_data['added_time_str']}', using current time.")

        job = DownloadJob(job_id=str(uuid.uuid4()),
                          url=job_data['url'],
                          args_list=args_list,
                          title=title,
                          output_path=output_path_str,
                          added_time=added_time_dt)
        self.job_manager.add_job_to_queue(job)
        logger.debug(f"Imported job added to queue: {job.id} - {job.title}")

    def export_job_list_to_file(self, job_list: list[DownloadJob], list_name: str):
        if not job_list:
            QMessageBox.information(self, QCoreApplication.translate("YtDlpGui", f"Empty {list_name}"), QCoreApplication.translate("YtDlpGui", f"The {list_name.capitalize()} is empty. Nothing to export."))
            return

        last_dir = Path(self.app_config.get_last_import_export_dir())
        default_filename = f"yt_dlp_gui_{list_name}_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
        file_path_str, _ = QFileDialog.getSaveFileName(self,
                                                       QCoreApplication.translate("YtDlpGui", f"Export {list_name}"),
                                                       str(last_dir / default_filename),
                                                       QCoreApplication.translate("YtDlpGui", "Text files (*.txt);;All files (*)"))
        if not file_path_str:
            return

        file_path = Path(file_path_str)
        self.app_config.set_last_import_export_dir(str(file_path.parent))
        try:
            with file_path.open('w', encoding='utf-8') as f:
                f.write(f"# {APP_NAME} - {list_name.capitalize()} - Exported on {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
                for job in job_list:
                    f.write(f"URL: {job.url}\n")
                    f.write(f"Title: {job.title}\n")
                    f.write(f"Status: {self.job_manager.get_display_status(job)}\n")
                    if job.final_filename:
                        f.write(f"Filename: {job.final_filename}\n")
                    if job.output_path: # output_path is now a Path object
                         f.write(f"Output Path: {str(job.output_path)}\n")
                    f.write(f"Added: {job.added_time.strftime('%Y-%m-%d %H:%M:%S')}\n")
                    f.write(f"Args: {' '.join(shlex.quote(arg) for arg in job.args_list)}\n")
                    f.write("-" * 20 + "\n")
            self.status_bar.showMessage(f"{len(job_list)} {QCoreApplication.translate('YtDlpGui', 'jobs exported to')} {file_path.name}", 5000)
            logger.info(f"{len(job_list)} jobs exported from '{list_name}' to {file_path}")
        except Exception as e:
            logger.error(f"Error exporting {list_name} to {file_path}: {e}", exc_info=True)
            QMessageBox.critical(self, QCoreApplication.translate("YtDlpGui", "Export Error"), f"{QCoreApplication.translate('YtDlpGui', 'Could not export')} {list_name}:\n{e}")


    def show_about_dialog(self):
        QMessageBox.about(self, QCoreApplication.translate("YtDlpGui", "About YtDlpGUI"),
                          f"<p>{APP_NAME} v{APP_VERSION}</p>"
                          f"<p>{QCoreApplication.translate('YtDlpGui', 'A graphical user interface for yt-dlp.')}</p>"
                          f"<p>{QCoreApplication.translate('YtDlpGui', 'This application is free software and comes with no warranty.')}</p>"
                          f"<p>{QCoreApplication.translate('YtDlpGui', 'Visit yt-dlp on GitHub for more information about the underlying tool.')}</p>")

    def add_current_to_queue(self):
        urls_text = self.url_input.text().strip()
        if not urls_text:
            QMessageBox.warning(self, QCoreApplication.translate("YtDlpGui", "URL Missing"),
                                QCoreApplication.translate("YtDlpGui", "Please enter at least one URL to add to the queue."))
            return

        base_config_args = self.settings_manager.build_current_config_args()
        output_path_str = self.settings_manager.output_path_edit.text().strip() or str(Path.cwd())
        archive_file_str = self.settings_manager.download_archive_edit.text().strip()
        archive_file = Path(archive_file_str) if archive_file_str else None

        individual_urls = urls_text.split()
        added_jobs_count = 0
        skipped_due_to_archive = 0

        for url_str_raw in individual_urls:
            url_str = url_str_raw.strip()
            if not url_str:
                continue

            if archive_file and self.job_manager.is_url_in_archive(url_str, archive_file):
                reply = QMessageBox.information(self,
                                               QCoreApplication.translate("YtDlpGui", "URL in Archive"),
                                               QCoreApplication.translate("YtDlpGui",
                                                   f"The URL '{url_str[:50]}...' already seems to be in your archive file.\n"
                                                   "Do you want to add it to the queue anyway?"),
                                               QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                               QMessageBox.StandardButton.No)
                if reply == QMessageBox.StandardButton.No:
                    skipped_due_to_archive +=1
                    logger.info(f"URL '{url_str}' skipped, found in archive file: {archive_file}")
                    continue

            try:
                # Try to extract a reasonable title from the URL
                parsed_url = QUrl(url_str)
                path_part = Path(parsed_url.path())
                title_candidate = path_part.name if path_part.name else QCoreApplication.translate("YtDlpGui", "Unknown URL")
                if not title_candidate and "://" in url_str: # Fallback if path is empty
                    title_candidate = url_str.split("://")[1].split("/")[0] # Domain name
            except Exception:
                title_candidate = QCoreApplication.translate("YtDlpGui", "Unknown URL")


            job = DownloadJob(job_id=str(uuid.uuid4()),
                              url=url_str,
                              args_list=list(base_config_args), # Create a copy
                              title=title_candidate,
                              output_path=output_path_str)
            self.job_manager.add_job_to_queue(job)
            added_jobs_count += 1
            logger.debug(f"Job added to queue: {job.id} - {job.title} for URL: {url_str}")


        status_messages = []
        if added_jobs_count > 0:
            self.url_input.clear()
            status_messages.append(f"{added_jobs_count} {QCoreApplication.translate('YtDlpGui', 'jobs added to queue.')}")
            self.job_manager.process_next_in_queue()
        if skipped_due_to_archive > 0:
            status_messages.append(f"{skipped_due_to_archive} {QCoreApplication.translate('YtDlpGui', 'URLs skipped (found in archive).')}")

        if status_messages:
            self.status_bar.showMessage(" ".join(status_messages), 5000)
        elif not individual_urls:
             QMessageBox.information(self, QCoreApplication.translate("YtDlpGui", "Info"),
                                    QCoreApplication.translate("YtDlpGui", "No valid URLs to add."))
        self.update_gui_states()


    def update_gui_states(self):
        num_active_processes = self.job_manager.get_active_process_count()
        is_direct_command_running = self.job_manager.is_direct_command_running()

        can_run_direct_cmd = num_active_processes == 0 and not is_direct_command_running
        self.list_formats_button.setEnabled(can_run_direct_cmd)
        if hasattr(self.settings_manager, 'list_subs_button_ytdlp'):
            self.settings_manager.list_subs_button_ytdlp.setEnabled(can_run_direct_cmd)

        self.stop_button.setEnabled(num_active_processes > 0 or is_direct_command_running)
        if num_active_processes > 0:
            self.stop_button.setText(QCoreApplication.translate("YtDlpGui", "Cancel {0} Jobs").format(num_active_processes))
        elif is_direct_command_running:
            self.stop_button.setText(QCoreApplication.translate("YtDlpGui", "Cancel Command"))
        else:
            self.stop_button.setText(QCoreApplication.translate("YtDlpGui", "Cancel All Active Jobs"))

        if hasattr(self.ui_manager, 'move_up_button') and hasattr(self.ui_manager, 'queue_table'):
            queue_has_items = len(self.job_manager.download_queue) > 0
            queue_has_selection = bool(self.ui_manager.queue_table.selectedItems())

            self.ui_manager.move_up_button.setEnabled(len(self.job_manager.download_queue) > 1 and queue_has_selection)
            self.ui_manager.move_down_button.setEnabled(len(self.job_manager.download_queue) > 1 and queue_has_selection)
            self.ui_manager.remove_from_queue_button.setEnabled(queue_has_items and queue_has_selection)
            self.ui_manager.clear_queue_button.setEnabled(queue_has_items and num_active_processes == 0)

        if hasattr(self.ui_manager, 'clear_history_button'):
            self.ui_manager.clear_history_button.setEnabled(len(self.job_manager.download_history) > 0)


    def closeEvent(self, event):
        if self.job_manager.get_active_process_count() > 0 or self.job_manager.is_direct_command_running():
            reply = QMessageBox.question(self, QCoreApplication.translate("YtDlpGui", "Confirm Close"),
                                         QCoreApplication.translate("YtDlpGui", "Processes are running. Cancel and close?"),
                                         QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                         QMessageBox.StandardButton.No)
            if reply == QMessageBox.StandardButton.Yes:
                logger.info("User chose to cancel running processes and close.")
                self.job_manager.stop_all_active_processes(confirm=False)
                QTimer.singleShot(500, lambda: self.perform_close(event)) # Allow time for processes to terminate
                event.ignore()
            else:
                logger.info("User chose not to close the application due to running processes.")
                event.ignore()
        else:
            self.perform_close(event)

    def perform_close(self, event):
        logger.info("Application is closing.")
        event.accept()


class SettingsManager:
    """Manages the creation of settings tabs and argument building."""
    def __init__(self, settings_tabs_widget: QTabWidget, main_window: YtDlpGui, app_config: AppConfig, job_manager):
        self.tabs_widget = settings_tabs_widget
        self.main_window = main_window
        self.app_config = app_config
        self.job_manager = job_manager # job_manager is passed but not used directly here, can be removed if unnecessary
        self._all_configurable_widgets: list[QWidget] = []

        self._create_general_files_tab()
        self._create_format_selection_tab()
        self._create_download_network_tab()
        self._create_subtitle_tab()
        self._create_postprocessing_auth_tab()

    def _configure_form_layout(self, layout: QFormLayout):
        layout.setSpacing(4)
        layout.setContentsMargins(6, 6, 6, 6)

    def _add_configurable_widget(self, widget: QWidget):
        if widget.objectName(): # Ensure the widget has an objectName to be saved/loaded
            self._all_configurable_widgets.append(widget)

    def get_all_configurable_widgets(self) -> list[QWidget]:
        return self._all_configurable_widgets

    def _create_general_files_tab(self):
        tab = QWidget()
        layout = QFormLayout()
        self._configure_form_layout(layout)
        tab.setLayout(layout)
        self.tabs_widget.addTab(tab, QCoreApplication.translate("SettingsManager", "General & File"))

        # Filesystem & Paths
        fs_group = QGroupBox(QCoreApplication.translate("SettingsManager", "Filesystem & Paths"))
        fs_layout = QFormLayout(fs_group)
        self._configure_form_layout(fs_layout)

        output_path_layout = QHBoxLayout()
        output_path_layout.setSpacing(4)
        self.output_path_edit = QLineEdit(str(Path.cwd())) # Default to current directory
        self.output_path_edit.setObjectName("output_path_edit_ytdlp")
        self.output_path_edit.setPlaceholderText(QCoreApplication.translate("SettingsManager", "Leave empty for current directory"))
        self.output_path_edit.setToolTip(QCoreApplication.translate("SettingsManager", "The folder where downloaded files will be saved.\nIf not specified, the program's current working directory is used."))
        self._add_configurable_widget(self.output_path_edit)
        browse_button = QPushButton(QCoreApplication.translate("SettingsManager", "Browse..."))
        browse_button.clicked.connect(self._browse_output_path)
        output_path_layout.addWidget(self.output_path_edit)
        output_path_layout.addWidget(browse_button)
        fs_layout.addRow(QCoreApplication.translate("SettingsManager", "Save to folder (-P):"), output_path_layout)

        self.output_template_edit = QLineEdit()
        self.output_template_edit.setObjectName("output_template_edit_ytdlp")
        self.output_template_edit.setPlaceholderText("%(title)s [%(id)s].%(ext)s")
        self.output_template_edit.setToolTip(
            QCoreApplication.translate("SettingsManager", "Template for how filenames should be generated.\nExamples:\n  %(title)s, %(id)s, %(uploader)s, %(upload_date)s, %(playlist_title)s, %(playlist_index)s, %(ext)s")
        )
        self._add_configurable_widget(self.output_template_edit)
        fs_layout.addRow(QCoreApplication.translate("SettingsManager", "Filename template (-o):"), self.output_template_edit)

        # ... (rest of _create_general_files_tab unchanged except for _add_configurable_widget)
        overwrite_layout = QHBoxLayout()
        overwrite_layout.setSpacing(6)
        self.no_overwrites_check = QCheckBox(QCoreApplication.translate("SettingsManager", "Do not overwrite (-w)"))
        self.no_overwrites_check.setObjectName("no_overwrites_check_ytdlp")
        self._add_configurable_widget(self.no_overwrites_check)
        self.force_overwrites_check = QCheckBox(QCoreApplication.translate("SettingsManager", "Force overwrite (--force-overwrites)"))
        self.force_overwrites_check.setObjectName("force_overwrites_check_ytdlp")
        self._add_configurable_widget(self.force_overwrites_check)
        # ... (QButtonGroup etc.)
        overwrite_group_btn = QButtonGroup(self.main_window) # parent
        overwrite_group_btn.setExclusive(True)
        overwrite_group_btn.addButton(self.no_overwrites_check)
        overwrite_group_btn.addButton(self.force_overwrites_check)
        overwrite_layout.addWidget(self.no_overwrites_check)
        overwrite_layout.addWidget(self.force_overwrites_check)
        overwrite_layout.addStretch()
        fs_layout.addRow(QCoreApplication.translate("SettingsManager", "Overwrite:"), overwrite_layout)

        self.continue_check = QCheckBox(QCoreApplication.translate("SettingsManager", "Resume (-c, default)"))
        self.continue_check.setObjectName("continue_check_ytdlp")
        self.continue_check.setChecked(True)
        self._add_configurable_widget(self.continue_check)
        fs_layout.addRow(self.continue_check)

        self.write_info_check = QCheckBox(QCoreApplication.translate("SettingsManager", "Save metadata (.info.json)"))
        self.write_info_check.setObjectName("write_info_check_ytdlp")
        self._add_configurable_widget(self.write_info_check)
        fs_layout.addRow(self.write_info_check)

        self.write_thumb_check = QCheckBox(QCoreApplication.translate("SettingsManager", "Save thumbnail"))
        self.write_thumb_check.setObjectName("write_thumb_check_ytdlp")
        self._add_configurable_widget(self.write_thumb_check)
        fs_layout.addRow(self.write_thumb_check)

        self.write_description_check = QCheckBox(QCoreApplication.translate("SettingsManager", "Save description (.description)"))
        self.write_description_check.setObjectName("write_description_check_ytdlp")
        self._add_configurable_widget(self.write_description_check)
        fs_layout.addRow(self.write_description_check)
        layout.addRow(fs_group)

        general_group = QGroupBox(QCoreApplication.translate("SettingsManager", "Error Handling & Archive"))
        general_layout = QFormLayout(general_group)
        self._configure_form_layout(general_layout)
        # ... (rest of widgets here with _add_configurable_widget)
        self.ignore_errors_check = QCheckBox(QCoreApplication.translate("SettingsManager", "Ignore errors (-i)"))
        self.ignore_errors_check.setObjectName("ignore_errors_check_ytdlp")
        self._add_configurable_widget(self.ignore_errors_check)
        self.abort_on_error_check = QCheckBox(QCoreApplication.translate("SettingsManager", "Abort on error (--abort-on-error)"))
        self.abort_on_error_check.setObjectName("abort_on_error_check_ytdlp")
        self._add_configurable_widget(self.abort_on_error_check)
        error_handling_group_btn = QButtonGroup(self.main_window) # parent
        error_handling_group_btn.setExclusive(True)
        error_handling_group_btn.addButton(self.ignore_errors_check)
        error_handling_group_btn.addButton(self.abort_on_error_check)
        error_hl = QHBoxLayout()
        error_hl.addWidget(self.ignore_errors_check)
        error_hl.addWidget(self.abort_on_error_check)
        error_hl.addStretch()
        general_layout.addRow(QCoreApplication.translate("SettingsManager", "Error Handling:"), error_hl)

        archive_layout = QHBoxLayout()
        archive_layout.setSpacing(4)
        self.download_archive_edit = QLineEdit()
        self.download_archive_edit.setObjectName("download_archive_edit_ytdlp")
        self._add_configurable_widget(self.download_archive_edit)
        archive_browse_button = QPushButton(QCoreApplication.translate("SettingsManager", "Browse..."))
        archive_browse_button.clicked.connect(lambda: self._select_file_for_lineedit(self.download_archive_edit, QCoreApplication.translate("SettingsManager", "Select archive file")))
        archive_layout.addWidget(self.download_archive_edit)
        archive_layout.addWidget(archive_browse_button)
        general_layout.addRow(QCoreApplication.translate("SettingsManager", "Download archive:"), archive_layout)
        layout.addRow(general_group)


        verbosity_group = QGroupBox(QCoreApplication.translate("SettingsManager", "Verbosity & Simulation"))
        verb_layout = QFormLayout(verbosity_group)
        self._configure_form_layout(verb_layout)
        # ... (rest of widgets here with _add_configurable_widget)
        self.quiet_check = QCheckBox(QCoreApplication.translate("SettingsManager", "Quiet mode (-q)"))
        self.quiet_check.setObjectName("quiet_check_ytdlp")
        self._add_configurable_widget(self.quiet_check)
        self.verbose_check = QCheckBox(QCoreApplication.translate("SettingsManager", "Verbose output (-v)"))
        self.verbose_check.setObjectName("verbose_check_ytdlp")
        self._add_configurable_widget(self.verbose_check)
        verb_hl1 = QHBoxLayout()
        verb_hl1.addWidget(self.quiet_check)
        verb_hl1.addWidget(self.verbose_check)
        verb_hl1.addStretch()
        verb_layout.addRow(verb_hl1)

        self.simulate_check = QCheckBox(QCoreApplication.translate("SettingsManager", "Simulate (-s)"))
        self.simulate_check.setObjectName("simulate_check_ytdlp")
        self._add_configurable_widget(self.simulate_check)
        self.no_progress_check = QCheckBox(QCoreApplication.translate("SettingsManager", "No progress bar (--no-progress)"))
        self.no_progress_check.setObjectName("no_progress_check_ytdlp")
        self._add_configurable_widget(self.no_progress_check)
        verb_hl2 = QHBoxLayout()
        verb_hl2.addWidget(self.simulate_check)
        verb_hl2.addWidget(self.no_progress_check)
        verb_hl2.addStretch()
        verb_layout.addRow(verb_hl2)
        layout.addRow(verbosity_group)


    def _create_format_selection_tab(self):
        tab = QWidget()
        layout = QFormLayout()
        self._configure_form_layout(layout)
        tab.setLayout(layout)
        self.tabs_widget.addTab(tab, QCoreApplication.translate("SettingsManager", "Video Format"))

        self.format_edit = QLineEdit()
        self.format_edit.setObjectName("format_edit_ytdlp")
        self.format_edit.setPlaceholderText(QCoreApplication.translate("SettingsManager", "e.g., bv*+ba/b, 22, best[height<=720]"))
        self._add_configurable_widget(self.format_edit)
        layout.addRow(QCoreApplication.translate("SettingsManager", "Format selection (-f/-S):"), self.format_edit)

        merge_layout = QHBoxLayout()
        merge_layout.setSpacing(6)
        self.merge_output_format_label = QLabel(QCoreApplication.translate("SettingsManager", "Merge to format:"))
        self.merge_output_format_combo = QComboBox()
        self.merge_output_format_combo.setObjectName("merge_output_format_combo_ytdlp")
        self.merge_output_format_combo.addItems([QCoreApplication.translate("SettingsManager", "(Default)"), "mkv", "mp4", "webm", "mov", "avi", "flv"])
        self._add_configurable_widget(self.merge_output_format_combo)
        merge_layout.addWidget(self.merge_output_format_label)
        merge_layout.addWidget(self.merge_output_format_combo)
        merge_layout.addStretch()
        layout.addRow(merge_layout)

        self.prefer_free_formats_check = QCheckBox(QCoreApplication.translate("SettingsManager", "Prefer free formats"))
        self.prefer_free_formats_check.setObjectName("prefer_free_formats_check_ytdlp")
        self._add_configurable_widget(self.prefer_free_formats_check)
        layout.addRow(self.prefer_free_formats_check)

    def _create_download_network_tab(self):
        tab = QWidget()
        layout = QFormLayout()
        self._configure_form_layout(layout)
        tab.setLayout(layout)
        self.tabs_widget.addTab(tab, QCoreApplication.translate("SettingsManager", "Download & Network"))

        dl_group = QGroupBox(QCoreApplication.translate("SettingsManager", "Download Options"))
        dl_layout = QFormLayout(dl_group)
        self._configure_form_layout(dl_layout)
        self.concurrent_fragments_spinbox = QSpinBox()
        self.concurrent_fragments_spinbox.setObjectName("concurrent_fragments_spinbox_ytdlp")
        self.concurrent_fragments_spinbox.setMinimum(1); self.concurrent_fragments_spinbox.setMaximum(16); self.concurrent_fragments_spinbox.setValue(1)
        self._add_configurable_widget(self.concurrent_fragments_spinbox)
        dl_layout.addRow(QCoreApplication.translate("SettingsManager", "Concurrent fragments (-N):"), self.concurrent_fragments_spinbox)

        self.limit_rate_edit = QLineEdit()
        self.limit_rate_edit.setObjectName("limit_rate_edit_ytdlp")
        self._add_configurable_widget(self.limit_rate_edit)
        dl_layout.addRow(QCoreApplication.translate("SettingsManager", "Rate limit (-r):"), self.limit_rate_edit)

        self.retries_edit = QLineEdit("10")
        self.retries_edit.setObjectName("retries_edit_ytdlp")
        self._add_configurable_widget(self.retries_edit)
        dl_layout.addRow(QCoreApplication.translate("SettingsManager", "Number of retries (-R):"), self.retries_edit)
        layout.addRow(dl_group)

        net_group = QGroupBox(QCoreApplication.translate("SettingsManager", "Network Options"))
        net_layout = QFormLayout(net_group)
        self._configure_form_layout(net_layout)
        self.proxy_edit = QLineEdit()
        self.proxy_edit.setObjectName("proxy_edit_ytdlp")
        self._add_configurable_widget(self.proxy_edit)
        net_layout.addRow(QCoreApplication.translate("SettingsManager", "Proxy (--proxy):"), self.proxy_edit)

        self.socket_timeout_edit = QLineEdit()
        self.socket_timeout_edit.setObjectName("socket_timeout_edit_ytdlp")
        self._add_configurable_widget(self.socket_timeout_edit)
        net_layout.addRow(QCoreApplication.translate("SettingsManager", "Socket Timeout:"), self.socket_timeout_edit)

        self.source_address_edit = QLineEdit()
        self.source_address_edit.setObjectName("source_address_edit_ytdlp")
        self._add_configurable_widget(self.source_address_edit)
        net_layout.addRow(QCoreApplication.translate("SettingsManager", "Source Address:"), self.source_address_edit)

        self.ipv4_check_ytdlp = QCheckBox(QCoreApplication.translate("SettingsManager", "Force IPv4 (-4)"))
        self.ipv4_check_ytdlp.setObjectName("ipv4_check_ytdlp")
        self._add_configurable_widget(self.ipv4_check_ytdlp)
        self.ipv6_check_ytdlp = QCheckBox(QCoreApplication.translate("SettingsManager", "Force IPv6 (-6)"))
        self.ipv6_check_ytdlp.setObjectName("ipv6_check_ytdlp")
        self._add_configurable_widget(self.ipv6_check_ytdlp)
        self.ip_protocol_group_ytdlp = QButtonGroup(self.main_window) # parent
        self.ip_protocol_group_ytdlp.setExclusive(True)
        self.ip_protocol_group_ytdlp.addButton(self.ipv4_check_ytdlp)
        self.ip_protocol_group_ytdlp.addButton(self.ipv6_check_ytdlp)
        ip_layout = QHBoxLayout(); ip_layout.setSpacing(6)
        ip_layout.addWidget(self.ipv4_check_ytdlp); ip_layout.addWidget(self.ipv6_check_ytdlp); ip_layout.addStretch()
        net_layout.addRow(QCoreApplication.translate("SettingsManager", "IP Protocol:"), ip_layout)
        layout.addRow(net_group)

        parallel_group = QGroupBox(QCoreApplication.translate("SettingsManager", "Parallel Downloads"))
        parallel_layout = QFormLayout(parallel_group)
        self._configure_form_layout(parallel_layout)
        self.max_parallel_downloads_spinbox_ytdlp = QSpinBox()
        self.max_parallel_downloads_spinbox_ytdlp.setObjectName("max_parallel_downloads_spinbox_ytdlp")
        self.max_parallel_downloads_spinbox_ytdlp.setMinimum(1); self.max_parallel_downloads_spinbox_ytdlp.setMaximum(10)
        self.max_parallel_downloads_spinbox_ytdlp.setValue(self.app_config.get_max_parallel_downloads())
        self.max_parallel_downloads_spinbox_ytdlp.valueChanged.connect(self.app_config.set_max_parallel_downloads)
        self.max_parallel_downloads_spinbox_ytdlp.valueChanged.connect(self.job_manager.process_next_in_queue) # Connect to JobManager
        self._add_configurable_widget(self.max_parallel_downloads_spinbox_ytdlp)
        parallel_layout.addRow(QCoreApplication.translate("SettingsManager", "Max concurrent jobs:"), self.max_parallel_downloads_spinbox_ytdlp)
        layout.addRow(parallel_group)

    def _create_subtitle_tab(self):
        tab = QWidget()
        v_layout = QVBoxLayout(); v_layout.setSpacing(4); v_layout.setContentsMargins(6, 6, 6, 6)
        tab.setLayout(v_layout)
        self.tabs_widget.addTab(tab, QCoreApplication.translate("SettingsManager", "Subtitles"))

        self.write_subs_check_ytdlp = QCheckBox(QCoreApplication.translate("SettingsManager", "Download subtitles (--write-subs)"))
        self.write_subs_check_ytdlp.setObjectName("write_subs_check_ytdlp")
        self._add_configurable_widget(self.write_subs_check_ytdlp)
        self.write_auto_subs_check_ytdlp = QCheckBox(QCoreApplication.translate("SettingsManager", "Download auto-generated (--write-auto-subs)"))
        self.write_auto_subs_check_ytdlp.setObjectName("write_auto_subs_check_ytdlp")
        self._add_configurable_widget(self.write_auto_subs_check_ytdlp)
        subs_toggle_layout = QHBoxLayout(); subs_toggle_layout.setSpacing(6)
        subs_toggle_layout.addWidget(self.write_subs_check_ytdlp); subs_toggle_layout.addWidget(self.write_auto_subs_check_ytdlp); subs_toggle_layout.addStretch()
        v_layout.addLayout(subs_toggle_layout)

        self.list_subs_button_ytdlp = QPushButton(QCoreApplication.translate("SettingsManager", "List available subtitles (--list-subs)"))
        self.list_subs_button_ytdlp.setObjectName("list_subs_button_ytdlp")
        self.list_subs_button_ytdlp.clicked.connect(lambda: self.job_manager.run_direct_action(['--list-subs'], QCoreApplication.translate("SettingsManager", "Listing subtitles...")))
        # _add_configurable_widget(self.list_subs_button_ytdlp) # This is a button, not a setting to be saved
        v_layout.addWidget(self.list_subs_button_ytdlp)


        sub_options_layout = QFormLayout()
        self._configure_form_layout(sub_options_layout)
        self.sub_langs_edit_ytdlp = QLineEdit()
        self.sub_langs_edit_ytdlp.setObjectName("sub_langs_edit_ytdlp")
        self._add_configurable_widget(self.sub_langs_edit_ytdlp)
        sub_options_layout.addRow(QCoreApplication.translate("SettingsManager", "Languages (--sub-langs):"), self.sub_langs_edit_ytdlp)

        self.sub_format_edit_ytdlp = QLineEdit("best")
        self.sub_format_edit_ytdlp.setObjectName("sub_format_edit_ytdlp")
        self._add_configurable_widget(self.sub_format_edit_ytdlp)
        sub_options_layout.addRow(QCoreApplication.translate("SettingsManager", "Format (--sub-format):"), self.sub_format_edit_ytdlp)
        v_layout.addLayout(sub_options_layout)

        self.embed_subs_check_ytdlp = QCheckBox(QCoreApplication.translate("SettingsManager", "Embed subtitles (--embed-subs)"))
        self.embed_subs_check_ytdlp.setObjectName("embed_subs_check_ytdlp")
        self._add_configurable_widget(self.embed_subs_check_ytdlp)
        v_layout.addWidget(self.embed_subs_check_ytdlp)
        v_layout.addStretch()

    def _create_postprocessing_auth_tab(self):
        tab = QWidget()
        layout = QFormLayout()
        self._configure_form_layout(layout)
        tab.setLayout(layout)
        self.tabs_widget.addTab(tab, QCoreApplication.translate("SettingsManager", "Post-processing & Authentication"))

        pp_group = QGroupBox(QCoreApplication.translate("SettingsManager", "Post-processing"))
        pp_layout = QFormLayout(pp_group)
        self._configure_form_layout(pp_layout)
        self.extract_audio_check_ytdlp = QCheckBox(QCoreApplication.translate("SettingsManager", "Extract audio only (-x)"))
        self.extract_audio_check_ytdlp.setObjectName("extract_audio_check_ytdlp")
        self._add_configurable_widget(self.extract_audio_check_ytdlp)
        self.extract_audio_check_ytdlp.stateChanged.connect(self._toggle_audio_options)
        pp_layout.addRow(self.extract_audio_check_ytdlp)

        self.audio_format_combo_ytdlp = QComboBox()
        self.audio_format_combo_ytdlp.setObjectName("audio_format_combo_ytdlp")
        self.audio_format_combo_ytdlp.addItems(["best", "aac", "flac", "mp3", "m4a", "opus", "vorbis", "wav"])
        self.audio_format_combo_ytdlp.setEnabled(False)
        self._add_configurable_widget(self.audio_format_combo_ytdlp)
        pp_layout.addRow(QCoreApplication.translate("SettingsManager", "Audio format (--audio-format):"), self.audio_format_combo_ytdlp)

        self.audio_quality_edit_ytdlp = QLineEdit("5")
        self.audio_quality_edit_ytdlp.setObjectName("audio_quality_edit_ytdlp")
        self.audio_quality_edit_ytdlp.setEnabled(False)
        self._add_configurable_widget(self.audio_quality_edit_ytdlp)
        pp_layout.addRow(QCoreApplication.translate("SettingsManager", "Audio quality (--audio-quality):"), self.audio_quality_edit_ytdlp)

        self.remux_video_edit = QLineEdit()
        self.remux_video_edit.setObjectName("remux_video_edit_ytdlp")
        self._add_configurable_widget(self.remux_video_edit)
        pp_layout.addRow(QCoreApplication.translate("SettingsManager", "Remux video (--remux-video):"), self.remux_video_edit)

        self.recode_video_edit = QLineEdit()
        self.recode_video_edit.setObjectName("recode_video_edit_ytdlp")
        self._add_configurable_widget(self.recode_video_edit)
        pp_layout.addRow(QCoreApplication.translate("SettingsManager", "Recode video (--recode-video):"), self.recode_video_edit)

        self.keep_video_check_ytdlp = QCheckBox(QCoreApplication.translate("SettingsManager", "Keep video file (-k)"))
        self.keep_video_check_ytdlp.setObjectName("keep_video_check_ytdlp")
        self.keep_video_check_ytdlp.setEnabled(False)
        self._add_configurable_widget(self.keep_video_check_ytdlp)
        pp_layout.addRow(self.keep_video_check_ytdlp)

        embed_layout = QHBoxLayout(); embed_layout.setSpacing(6)
        self.embed_metadata_check = QCheckBox(QCoreApplication.translate("SettingsManager", "Embed metadata"))
        self.embed_metadata_check.setObjectName("embed_metadata_check_ytdlp")
        self._add_configurable_widget(self.embed_metadata_check)
        embed_layout.addWidget(self.embed_metadata_check)
        self.embed_chapters_check = QCheckBox(QCoreApplication.translate("SettingsManager", "Embed chapters"))
        self.embed_chapters_check.setObjectName("embed_chapters_check_ytdlp")
        self._add_configurable_widget(self.embed_chapters_check)
        embed_layout.addWidget(self.embed_chapters_check); embed_layout.addStretch()
        pp_layout.addRow(embed_layout)
        layout.addRow(pp_group)

        auth_group = QGroupBox(QCoreApplication.translate("SettingsManager", "Authentication"))
        auth_layout = QFormLayout(auth_group)
        self._configure_form_layout(auth_layout)
        self.username_edit_ytdlp = QLineEdit()
        self.username_edit_ytdlp.setObjectName("username_edit_ytdlp")
        self._add_configurable_widget(self.username_edit_ytdlp)
        auth_layout.addRow(QCoreApplication.translate("SettingsManager", "Username (-u):"), self.username_edit_ytdlp)

        self.password_edit_ytdlp = QLineEdit()
        self.password_edit_ytdlp.setObjectName("password_edit_ytdlp")
        self.password_edit_ytdlp.setEchoMode(QLineEdit.EchoMode.Password)
        self._add_configurable_widget(self.password_edit_ytdlp)
        auth_layout.addRow(QCoreApplication.translate("SettingsManager", "Password (-p):"), self.password_edit_ytdlp)

        self.netrc_check_ytdlp = QCheckBox(QCoreApplication.translate("SettingsManager", "Use .netrc (-n)"))
        self.netrc_check_ytdlp.setObjectName("netrc_check_ytdlp")
        self._add_configurable_widget(self.netrc_check_ytdlp)
        auth_layout.addRow(self.netrc_check_ytdlp)

        cookie_layout = QHBoxLayout(); cookie_layout.setSpacing(4)
        self.cookies_file_edit_ytdlp = QLineEdit()
        self.cookies_file_edit_ytdlp.setObjectName("cookies_file_edit_ytdlp")
        self._add_configurable_widget(self.cookies_file_edit_ytdlp)
        cookie_button = QPushButton(QCoreApplication.translate("SettingsManager", "Browse..."))
        cookie_button.clicked.connect(lambda: self._select_file_for_lineedit(self.cookies_file_edit_ytdlp, QCoreApplication.translate("SettingsManager", "Select cookie file")))
        cookie_layout.addWidget(self.cookies_file_edit_ytdlp); cookie_layout.addWidget(cookie_button)
        auth_layout.addRow(QCoreApplication.translate("SettingsManager", "Cookie file (--cookies):"), cookie_layout)
        layout.addRow(auth_group)


    def _toggle_audio_options(self, state):
        is_checked = (state == Qt.CheckState.Checked.value)
        self.audio_format_combo_ytdlp.setEnabled(is_checked)
        self.audio_quality_edit_ytdlp.setEnabled(is_checked)
        self.keep_video_check_ytdlp.setEnabled(is_checked)

    def _browse_output_path(self):
        current_path = self.output_path_edit.text() or str(Path.cwd())
        directory = QFileDialog.getExistingDirectory(self.main_window,
                                                     QCoreApplication.translate("SettingsManager", "Select folder to save in"),
                                                     current_path) # QFileDialog handles Path objects or strings
        if directory:
            self.output_path_edit.setText(directory)

    def _select_file_for_lineedit(self, line_edit_widget: QLineEdit, dialog_title: str = "Select file"):
        current_path_str = line_edit_widget.text()
        start_dir = str(Path(current_path_str).parent) if current_path_str and (Path(current_path_str).is_file() or Path(current_path_str).is_dir()) else str(Path.cwd())

        file_name, _ = QFileDialog.getOpenFileName(self.main_window,
                                                   dialog_title,
                                                   start_dir,
                                                   QCoreApplication.translate("SettingsManager", "All files (*);;Text files (*.txt)"))
        if file_name:
            line_edit_widget.setText(file_name)

    # --- Start refactoring of build_current_config_args ---
    def _add_filesystem_args(self, args: list[str]):
        if self.output_path_edit.text().strip(): args.extend(["-P", self.output_path_edit.text().strip()])
        if self.output_template_edit.text().strip(): args.extend(["-o", self.output_template_edit.text().strip()])
        if self.no_overwrites_check.isChecked(): args.append("-w")
        elif self.force_overwrites_check.isChecked(): args.append("--force-overwrites")
        if not self.continue_check.isChecked(): args.append("--no-continue") # yt-dlp is -c by default
        if self.write_info_check.isChecked(): args.append("--write-info-json")
        if self.write_thumb_check.isChecked(): args.append("--write-thumbnail")
        if self.write_description_check.isChecked(): args.append("--write-description")

    def _add_general_behavior_args(self, args: list[str], list_formats_mode: bool, list_subs_mode: bool):
        if self.ignore_errors_check.isChecked(): args.append("-i")
        elif self.abort_on_error_check.isChecked(): args.append("--abort-on-error")
        if self.download_archive_edit.text().strip(): args.extend(["--download-archive", self.download_archive_edit.text().strip()])
        if self.quiet_check.isChecked(): args.append("-q")
        if self.verbose_check.isChecked(): args.append("-v")
        if self.simulate_check.isChecked() and not (list_formats_mode or list_subs_mode): args.append("-s")
        if self.no_progress_check.isChecked(): args.append("--no-progress")

    def _add_format_selection_args(self, args: list[str]):
        if self.format_edit.text().strip(): args.extend(["-f", self.format_edit.text().strip()])
        current_merge_format = self.merge_output_format_combo.currentText()
        if self.merge_output_format_combo.currentIndex() > 0: # Index 0 is "(Default)"
            args.extend(["--merge-output-format", current_merge_format.lower()])
        if self.prefer_free_formats_check.isChecked(): args.append("--prefer-free-formats")

    def _add_download_network_args(self, args: list[str]):
        if self.concurrent_fragments_spinbox.value() > 1: args.extend(["-N", str(self.concurrent_fragments_spinbox.value())])
        if self.limit_rate_edit.text().strip(): args.extend(["-r", self.limit_rate_edit.text().strip()])
        if self.retries_edit.text().strip().lower() != "10": args.extend(["-R", self.retries_edit.text().strip()]) # yt-dlp default is 10
        if self.proxy_edit.text().strip(): args.extend(["--proxy", self.proxy_edit.text().strip()])
        if self.socket_timeout_edit.text().strip(): args.extend(["--socket-timeout", self.socket_timeout_edit.text().strip()])
        if self.source_address_edit.text().strip(): args.extend(["--source-address", self.source_address_edit.text().strip()])
        if self.ipv4_check_ytdlp.isChecked(): args.append("-4")
        elif self.ipv6_check_ytdlp.isChecked(): args.append("-6")

    def _add_subtitle_args(self, args: list[str]):
        if self.write_subs_check_ytdlp.isChecked(): args.append("--write-subs")
        if self.write_auto_subs_check_ytdlp.isChecked(): args.append("--write-auto-subs")
        if self.write_subs_check_ytdlp.isChecked() or self.write_auto_subs_check_ytdlp.isChecked():
            if self.sub_langs_edit_ytdlp.text().strip(): args.extend(["--sub-langs", self.sub_langs_edit_ytdlp.text().strip()])
            current_sub_format = self.sub_format_edit_ytdlp.text().strip().lower()
            if current_sub_format and current_sub_format != "best": args.extend(["--sub-format", current_sub_format])
        if self.embed_subs_check_ytdlp.isChecked(): args.append("--embed-subs")

    def _add_postprocessing_args(self, args: list[str]):
        if self.extract_audio_check_ytdlp.isChecked():
            args.append("-x")
            current_audio_format = self.audio_format_combo_ytdlp.currentText()
            if current_audio_format.lower() != "best": args.extend(["--audio-format", current_audio_format.lower()])
            current_audio_quality = self.audio_quality_edit_ytdlp.text().strip()
            if current_audio_quality and current_audio_quality != "5": args.extend(["--audio-quality", current_audio_quality]) # yt-dlp default is 5
            if self.keep_video_check_ytdlp.isChecked(): args.append("-k")
        if self.remux_video_edit.text().strip(): args.extend(["--remux-video", self.remux_video_edit.text().strip()])
        if self.recode_video_edit.text().strip(): args.extend(["--recode-video", self.recode_video_edit.text().strip()])
        if self.embed_metadata_check.isChecked(): args.append("--embed-metadata")
        if self.embed_chapters_check.isChecked(): args.append("--embed-chapters")

    def _add_authentication_args(self, args: list[str]):
        if self.username_edit_ytdlp.text().strip(): args.extend(["-u", self.username_edit_ytdlp.text().strip()])
        if self.password_edit_ytdlp.text(): args.extend(["-p", self.password_edit_ytdlp.text()]) # Password can be empty
        if self.netrc_check_ytdlp.isChecked(): args.append("-n")
        if self.cookies_file_edit_ytdlp.text().strip(): args.extend(["--cookies", self.cookies_file_edit_ytdlp.text().strip()])

    def build_current_config_args(self, list_formats_mode: bool = False, list_subs_mode: bool = False) -> list[str]:
        args: list[str] = []
        self._add_filesystem_args(args)
        self._add_general_behavior_args(args, list_formats_mode, list_subs_mode)
        self._add_format_selection_args(args)
        self._add_download_network_args(args)
        self._add_subtitle_args(args)
        self._add_postprocessing_args(args)
        self._add_authentication_args(args)

        # Remove arguments not relevant for listing modes
        if list_formats_mode or list_subs_mode:
            flags_with_params_to_remove = { # Flags that take a subsequent argument
                '-o', '-P', '--merge-output-format', '--remux-video', '--recode-video',
                '--download-archive', '--audio-format', '--audio-quality',
                '--sub-langs', '--sub-format', '--cookies',
                # Network arguments that might affect listing (e.g., proxy) are usually kept
            }
            simple_flags_to_remove = { # Flags without a subsequent argument
                '-x', '-k', '--write-thumbnail', '--write-description', '--write-info-json',
                '--embed-subs', '--embed-metadata', '--embed-chapters',
                '--no-continue', '-w', '--force-overwrites',
            }

            new_args = []
            i = 0
            while i < len(args):
                arg = args[i]
                if arg in flags_with_params_to_remove:
                    i += 1 # Skip the flag and its parameter
                elif arg in simple_flags_to_remove:
                    pass # Just skip the flag
                else:
                    new_args.append(arg)
                i += 1
            args = new_args

            # Ensure the listing flag is present
            if list_formats_mode and "-F" not in args: args.append("-F")
            if list_subs_mode and "--list-subs" not in args: args.append("--list-subs")
        return args
    # --- End refactoring of build_current_config_args ---


class JobManager:
    """Manages download jobs, processes, and output."""

    STATUS_DISPLAY_MAP = {
        STATUS_WAITING: QCoreApplication.translate("DownloadJob", "Waiting"),
        STATUS_STARTING: QCoreApplication.translate("DownloadJob", "Starting..."),
        STATUS_RUNNING: QCoreApplication.translate("DownloadJob", "Running"),
        STATUS_COMPLETED: QCoreApplication.translate("DownloadJob", "Completed"),
        STATUS_CANCELLED: QCoreApplication.translate("DownloadJob", "Cancelled"),
        STATUS_CANCELLING: QCoreApplication.translate("DownloadJob", "Cancelling..."),
        STATUS_ERROR_STARTFAIL: QCoreApplication.translate("DownloadJob", "Error (Start Fail)"),
        STATUS_ERROR_EXCEPTION: QCoreApplication.translate("DownloadJob", "Error (Exception)"),
        STATUS_ERROR_CRASH: QCoreApplication.translate("DownloadJob", "Error (Crash)"),
        STATUS_ERROR_PROCESS: QCoreApplication.translate("DownloadJob", "Error (Process)"),
        STATUS_ERROR_YTDLP: QCoreApplication.translate("DownloadJob", "Error (yt-dlp)"),
        STATUS_ALREADY_DOWNLOADED: QCoreApplication.translate("DownloadJob", "Already downloaded"),
        STATUS_MERGING: QCoreApplication.translate("DownloadJob", "Merging..."),
        STATUS_POSTPROCESSING: QCoreApplication.translate("DownloadJob", "Post-processing..."),
    }

    def get_display_status(self, job: DownloadJob) -> str:
        internal_status = job.status
        if internal_status == STATUS_POSTPROCESSING and job.postprocessor_name:
            return QCoreApplication.translate("DownloadJob", "Post-processing ({0})...").format(job.postprocessor_name)
        return self.STATUS_DISPLAY_MAP.get(internal_status, internal_status)


    def __init__(self, main_window: YtDlpGui, app_config: AppConfig):
        self.main_window = main_window
        self.app_config = app_config
        self.download_queue: list[DownloadJob] = []
        self.download_history: list[DownloadJob] = []
        self.active_processes_jobs: dict[QProcess, str] = {} # process_obj -> job_id
        self.direct_command_process: QProcess | None = None

        # Precompiled regex for performance
        self.yt_dlp_percentage_regex = re.compile(r"\[download\]\s*([\d\.]+)\s*%")
        self.yt_dlp_fragment_regex = re.compile(r"\[fragment\s+(\d+)/(\d+)\]")
        self.generic_segment_regex = re.compile(r"^\s*\[\s*(\d+)\s*/\s*(\d+)\s*\]") # For general segments like [ 1/10 ]
        self.destination_regex = re.compile(r"\[download\] Destination:\s*(.+)")
        self.already_downloaded_regex = re.compile(r"\[download\]\s*(.+?)\s*has already been downloaded")
        self.merging_into_regex = re.compile(r"\[(?:Merger|FixupM3u8)\] Merging formats into \"(.+?)\"") # Added FixupM3u8
        self.postprocessor_regex = re.compile(r"\[(\w+)\] Destination: (.+)") # E.g., [ffmpeg] Destination: ...
        self.info_outfile_regex = re.compile(r"\[info\] Writing video metadata as JSON to: (.+)")
        self.yt_dlp_title_regex = re.compile(r"\[info\]\s*(?:Resolving|Extracting)\s*URL:\s*(.+)") # Tries to capture initial title
        self.downloading_webpage_regex = re.compile(r"\[download\] Downloading item \d+ of \d+: (.+)") # For playlists
        self.youtube_id_regex = re.compile(r"(?:youtube\.com/(?:watch\?v=|embed/|shorts/)|youtu\.be/)([a-zA-Z0-9_-]{11})")


    def _extract_video_id(self, url: str) -> str | None:
        """Tries to extract a video ID from a URL. Focuses on YouTube but with a fallback."""
        match = self.youtube_id_regex.search(url)
        if match:
            return match.group(1)
        try:
            # Generic fallback: try to take the last part of the path if it looks like an ID
            parsed_url = QUrl(url)
            path_segments = Path(parsed_url.path()).parts
            if path_segments:
                last_segment = path_segments[-1]
                # Heuristic: 8-15 characters, alphanumeric with dash/underscore
                if 8 <= len(last_segment) <= 15 and re.fullmatch(r"[a-zA-Z0-9_-]+", last_segment):
                    return last_segment
        except Exception as e:
            logger.debug(f"Could not extract generic ID from URL '{url}': {e}")
        return None

    def is_url_in_archive(self, url: str, archive_file_path: Path) -> bool:
        if not archive_file_path.exists():
            return False

        video_id_to_check = self._extract_video_id(url)
        # If we can't get an ID, we can't safely check the archive this way.
        # yt-dlp will still handle it correctly with --download-archive.
        if not video_id_to_check:
            logger.debug(f"Could not extract video ID from URL '{url}' for archive check.")
            return False
        try:
            with archive_file_path.open('r', encoding='utf-8') as f:
                for line in f:
                    # yt-dlp archive format is usually "extractor_key video_id"
                    parts = line.strip().split(maxsplit=1)
                    if len(parts) == 2:
                        archive_video_id = parts[1]
                        if video_id_to_check == archive_video_id:
                            return True
                    elif video_id_to_check in line: # Fallback if the format is unexpected but the ID is present
                        logger.debug(f"Video ID '{video_id_to_check}' found via fallback in archive line: {line.strip()}")
                        return True
        except Exception as e:
            logger.error(f"Error reading archive file {archive_file_path}: {e}", exc_info=True)
            return False # If we can't read the file, assume the URL is not present
        return False


    def add_job_to_queue(self, job: DownloadJob):
        self.download_queue.append(job)
        self.update_queue_table()
        logger.info(f"Job {job.id} added to queue: {job.title}")

    def find_job_by_id(self, job_id: str | None) -> DownloadJob | None:
        if not job_id: return None
        for job_obj in self.download_queue:
            if job_obj.id == job_id: return job_obj
        for job_obj in self.download_history:
            if job_obj.id == job_id: return job_obj
        return None

    def get_active_process_count(self) -> int:
        return len(self.active_processes_jobs)

    def is_direct_command_running(self) -> bool:
        return self.direct_command_process is not None and self.direct_command_process.state() == QProcess.ProcessState.Running

    def process_next_in_queue(self):
        if self.is_direct_command_running():
            logger.debug("Direct command is running, waiting to start next job in queue.")
            self.main_window.update_gui_states()
            return

        max_allowed = self.app_config.get_max_parallel_downloads()
        while len(self.active_processes_jobs) < max_allowed:
            job_to_process = next((job for job in self.download_queue if job.status == STATUS_WAITING), None)
            if not job_to_process:
                break # No more waiting jobs

            job_to_process.status = STATUS_STARTING
            self.update_queue_table_specific_row(job_to_process)

            new_process = QProcess(self.main_window) # Set parent for automatic cleanup
            job_to_process.process = new_process
            self.active_processes_jobs[new_process] = job_to_process.id

            # Connect signals
            new_process.readyReadStandardOutput.connect(lambda p=new_process: self._handle_stdout(p))
            new_process.readyReadStandardError.connect(lambda p=new_process: self._handle_stderr(p))
            new_process.finished.connect(lambda exitCode, exitStatus, p=new_process: self._process_finished(p, exitCode, exitStatus))
            new_process.errorOccurred.connect(lambda error, p=new_process: self._process_error(p, error))

            job_to_process.log = "" # Reset individual log for the job
            job_to_process.progress = 0

            ytdlp_executable = self.app_config.get_ytdlp_path()
            # Build the full command string for logging and potential debugging
            job_to_process.full_command_args = [ytdlp_executable] + job_to_process.args_list + [job_to_process.url]
            command_str_display = f"{shlex.quote(ytdlp_executable)} {' '.join(shlex.quote(arg) for arg in job_to_process.args_list)} {shlex.quote(job_to_process.url)}"

            logger.info(f"Starting job ID: {job_to_process.id[-6:]} - {job_to_process.title}")
            logger.debug(f"Command: {command_str_display}")
            self.main_window.status_bar.showMessage(f"{QCoreApplication.translate('JobManager', 'Starting:')} {job_to_process.title}...")

            try:
                new_process.start(ytdlp_executable, job_to_process.args_list + [job_to_process.url])
                if new_process.waitForStarted(3000): # Wait max 3 seconds for the process to start
                    job_to_process.status = STATUS_RUNNING
                    job_to_process.pid = new_process.processId()
                    logger.debug(f"Job {job_to_process.id} started with PID {job_to_process.pid}")
                else:
                    job_to_process.status = STATUS_ERROR_STARTFAIL
                    error_msg = QCoreApplication.translate('JobManager', 'ERROR: The process failed to start (timeout).')
                    job_to_process.log += f"\n{error_msg}"
                    logger.error(f"Job {job_to_process.id} failed to start (timeout). Command: {command_str_display}")
                    self._process_finished(new_process, -1, QProcess.ExitStatus.CrashExit) # Handle as a crash
            except Exception as e:
                job_to_process.status = STATUS_ERROR_EXCEPTION
                error_msg = f"{QCoreApplication.translate('JobManager', 'ERROR: Could not start the process:')} {e}"
                job_to_process.log += f"\n{error_msg}"
                logger.error(f"Job {job_to_process.id} failed to start (exception): {e}. Command: {command_str_display}", exc_info=True)
                self._process_finished(new_process, -1, QProcess.ExitStatus.CrashExit) # Handle as a crash

            self.update_queue_table_specific_row(job_to_process)
        self.main_window.update_gui_states()

    def _handle_stdout(self, process_object: QProcess):
        job_id = self.active_processes_jobs.get(process_object)
        job = self.find_job_by_id(job_id)
        data = process_object.readAllStandardOutput()
        text = bytes(data).decode('utf-8', errors='replace')

        logger.debug(f"STDOUT (Job ID {job_id[-6:] if job_id else 'N/A'}): {text.strip()}") # Log to the app log
        if job:
            job.log += text # Add to the job's individual log

            # Try to update title if it's unknown
            is_unknown_title = job.title in [
                QCoreApplication.translate("YtDlpGui", "Unknown URL"),
                QCoreApplication.translate("DownloadJob", "Unknown Title"),
                QCoreApplication.translate("YtDlpGui", "Unknown Title (Imported)")
            ] or "Imported" in job.title

            if is_unknown_title:
                title_match = self.yt_dlp_title_regex.search(text)
                if title_match:
                    potential_title = title_match.group(1).strip()
                    if potential_title and len(potential_title) < 100 : # Sanity check
                        job.title = potential_title
                        logger.info(f"Job {job.id} title updated to (from stdout): {job.title}")
                        self.update_queue_table_specific_row(job)
                else:
                    playlist_item_match = self.downloading_webpage_regex.search(text)
                    if playlist_item_match:
                        potential_title = playlist_item_match.group(1).strip()
                        if potential_title and len(potential_title) < 100:
                            job.title = potential_title
                            logger.info(f"Job {job.id} title updated to (playlist, from stdout): {job.title}")
                            self.update_queue_table_specific_row(job)

            # Handle filename extraction
            dest_match = self.destination_regex.search(text)
            if dest_match:
                filename = Path(dest_match.group(1).strip())
                if filename.suffix not in [".part", ".ytdl", ".tmp"]:
                    job.final_filename = filename.name
                    logger.debug(f"Job {job.id} final_filename set to (from stdout Destination): {job.final_filename}")

            post_match = self.postprocessor_regex.search(text)
            if post_match:
                 filename = Path(post_match.group(2).strip())
                 if filename.suffix not in [".part", ".ytdl", ".tmp"]:
                    job.final_filename = filename.name
                    logger.debug(f"Job {job.id} final_filename set to (from stdout Postprocessor): {job.final_filename}")

        # QCoreApplication.processEvents() # Can be needed if the GUI freezes, but use sparingly

    def _handle_stderr(self, process_object: QProcess):
        job_id = self.active_processes_jobs.get(process_object)
        job = self.find_job_by_id(job_id)
        data = process_object.readAllStandardError()
        text_line = bytes(data).decode('utf-8', errors='replace')

        # Log to the app log, prefix if not already formatted by yt-dlp
        log_prefix = "STDERR: "
        is_yt_dlp_formatted = any(text_line.strip().startswith(p) for p in ["[", "ERROR:", "WARNING:", "INFO:"])
        log_message_for_app = f"{log_prefix}{text_line.strip()}" if not is_yt_dlp_formatted else text_line.strip()
        logger.debug(f"(Job ID {job_id[-6:] if job_id else 'N/A'}): {log_message_for_app}")

        if job:
            job.log += text_line # Add to the job's individual log
            stripped_line = text_line.strip().replace("STDERR: ", "").strip() # For regex matching

            progress_updated_this_call = False

            # Try to parse percentage
            percent_match = self.yt_dlp_percentage_regex.search(stripped_line)
            if percent_match:
                try:
                    new_progress = int(float(percent_match.group(1)))
                    if job.progress != new_progress or job.status != STATUS_RUNNING:
                        job.progress = new_progress
                        job.status = STATUS_RUNNING
                        self.update_queue_table_specific_row(job)
                        progress_updated_this_call = True
                except (ValueError, IndexError): pass

            # Try to parse fragment/segment if percentage was not found
            if not progress_updated_this_call:
                for regex_pattern in [self.yt_dlp_fragment_regex, self.generic_segment_regex]:
                    match = regex_pattern.search(stripped_line)
                    if match:
                        try:
                            current, total = int(match.group(1)), int(match.group(2))
                            if total > 0:
                                new_progress = int((current / total) * 100)
                                if job.progress != new_progress or job.status != STATUS_RUNNING:
                                    job.progress = new_progress
                                    job.status = STATUS_RUNNING
                                    self.update_queue_table_specific_row(job)
                                    progress_updated_this_call = True
                                break # Break if match and update occurred
                        except (ValueError, IndexError): pass
                    if progress_updated_this_call: break


            # Handle filename and status updates
            dest_match = self.destination_regex.search(stripped_line)
            if dest_match:
                filename = Path(dest_match.group(1).strip())
                if filename.suffix not in [".part", ".ytdl", ".tmp"]:
                     job.final_filename = filename.name
                     logger.debug(f"Job {job.id} final_filename set to (from stderr Destination): {job.final_filename}")


            already_match = self.already_downloaded_regex.search(stripped_line)
            if already_match:
                filename = Path(already_match.group(1).strip())
                job.final_filename = filename.name
                if job.progress != 100: job.progress = 100
                if job.status not in [STATUS_COMPLETED, STATUS_ALREADY_DOWNLOADED, STATUS_CANCELLED, STATUS_CANCELLING]:
                    job.status = STATUS_ALREADY_DOWNLOADED
                    logger.info(f"Job {job.id} marked as already downloaded: {job.final_filename}")
                self.update_queue_table_specific_row(job)

            merge_match = self.merging_into_regex.search(stripped_line)
            if merge_match:
                filename = Path(merge_match.group(1).strip())
                job.final_filename = filename.name
                job.status = STATUS_MERGING
                logger.info(f"Job {job.id} merging into: {job.final_filename}")
                self.update_queue_table_specific_row(job)

            post_match = self.postprocessor_regex.search(stripped_line)
            if post_match:
                 processor_name = post_match.group(1)
                 filename = Path(post_match.group(2).strip())
                 job.final_filename = filename.name
                 job.status = STATUS_POSTPROCESSING
                 job.postprocessor_name = processor_name
                 logger.info(f"Job {job.id} post-processing ({processor_name}) to: {job.final_filename}")
                 self.update_queue_table_specific_row(job)

        # QCoreApplication.processEvents() # Use sparingly

    def _process_finished(self, process_object: QProcess, exitCode: int, exitStatus: QProcess.ExitStatus):
        job_id = self.active_processes_jobs.pop(process_object, None)

        if not job_id:
            if self.direct_command_process == process_object:
                self._direct_process_finished(exitCode, exitStatus) # Handled by a separate method
            else:
                logger.warning(f"Unknown process finished. ExitCode: {exitCode}, ExitStatus: {exitStatus}")
            self.main_window.update_gui_states()
            QTimer.singleShot(100, self.process_next_in_queue) # Try to start the next job
            return

        job = self.find_job_by_id(job_id)
        if not job:
            logger.error(f"Job ID {job_id} not found after process finished.")
            self.main_window.update_gui_states()
            QTimer.singleShot(100, self.process_next_in_queue)
            return

        job.process = None # Clear reference to the QProcess object
        job.pid = None

        final_job_state = job.status # Keep current status if already set (e.g., ALREADY_DOWNLOADED, CANCELLED)
        status_bar_message = ""

        if exitStatus == QProcess.ExitStatus.CrashExit:
            if job.status not in [STATUS_CANCELLING, STATUS_CANCELLED]:
                final_job_state = STATUS_ERROR_CRASH
            status_bar_message = QCoreApplication.translate("JobManager", "Job '{0}' crashed!").format(job.title)
            logger.error(f"Job {job.id} ('{job.title}') crashed. ExitCode: {exitCode}")
        elif job.status == STATUS_CANCELLING: # If we actively cancelled it
            final_job_state = STATUS_CANCELLED
            status_bar_message = QCoreApplication.translate("JobManager", "Job '{0}' cancelled.").format(job.title)
            logger.info(f"Job {job.id} ('{job.title}') cancelled by user.")
        elif exitCode == 0:
            if job.status not in [STATUS_ALREADY_DOWNLOADED, STATUS_COMPLETED]:
                 final_job_state = STATUS_COMPLETED
            if not job.final_filename and self.main_window.settings_manager.output_template_edit.text().strip():
                # Try to guess filename if it's missing (less likely now with better regex)
                # This logic can be simplified or removed if filename is always captured.
                template = self.main_window.settings_manager.output_template_edit.text().strip()
                if "%(title)s" in template and "%(ext)s" in template and job.title != QCoreApplication.translate("DownloadJob", "Unknown Title"):
                    guessed_ext = "mp4" # Default guess
                    # Try to derive extension from arguments if possible
                    try:
                        if "-x" in job.args_list and "--audio-format" in job.args_list:
                            af_idx = job.args_list.index("--audio-format")
                            guessed_ext = job.args_list[af_idx + 1]
                        elif "--recode-video" in job.args_list:
                            rv_idx = job.args_list.index("--recode-video")
                            guessed_ext = job.args_list[rv_idx + 1]
                        elif "--remux-video" in job.args_list:
                             rm_idx = job.args_list.index("--remux-video")
                             guessed_ext = job.args_list[rm_idx + 1]
                    except (ValueError, IndexError): pass
                    safe_title = re.sub(r'[\\/*?:"<>|]', "_", job.title) # Make the title filesystem-safe
                    job.final_filename = template.replace("%(title)s", safe_title).replace("%(id)s", "some_id").replace("%(ext)s", guessed_ext)
                    job.final_filename = job.final_filename.split('[some_id]')[0].strip() + "." + guessed_ext # Simplified guess
                    logger.debug(f"Guessed filename for job {job.id}: {job.final_filename}")


            status_bar_message = QCoreApplication.translate("JobManager", "Job '{0}' finished!").format(job.title)
            if job.progress != 100: job.progress = 100
            logger.info(f"Job {job.id} ('{job.title}') completed. File: {job.final_filename or 'Unknown'}")
        else: # Non-zero exit code, not cancelled
            if job.status not in [STATUS_CANCELLED, STATUS_CANCELLING]:
                final_job_state = STATUS_ERROR_YTDLP
            status_bar_message = QCoreApplication.translate("JobManager", "Job '{0}' failed (code: {1}).").format(job.title, exitCode)
            logger.warning(f"Job {job.id} ('{job.title}') failed with yt-dlp exit code {exitCode}.")

        job.status = final_job_state
        job.log += f"\n--- {self.get_display_status(job).upper()} ---\n" # Add final status to the job's log

        # Move the job from the queue to history
        if job in self.download_queue:
            try:
                self.download_queue.remove(job)
            except ValueError: # If it was already removed for some reason
                logger.warning(f"Job {job.id} was not in the queue during _process_finished.")
        if job not in self.download_history: # Avoid duplicates
            self.download_history.insert(0, job) # Newest first

        self.update_queue_table()
        self.update_history_table()
        self.main_window.status_bar.showMessage(status_bar_message, 7000)
        self.main_window.update_gui_states()
        QTimer.singleShot(50, self.process_next_in_queue) # Try to start the next job

    def _process_error(self, process_object: QProcess, error: QProcess.ProcessError):
        error_map = {
            QProcess.ProcessError.FailedToStart: QCoreApplication.translate("JobManager", "Failed to start."),
            QProcess.ProcessError.Crashed: QCoreApplication.translate("JobManager", "Crashed."),
            QProcess.ProcessError.Timedout: QCoreApplication.translate("JobManager", "Timed out."),
            QProcess.ProcessError.ReadError: QCoreApplication.translate("JobManager", "Read error."),
            QProcess.ProcessError.WriteError: QCoreApplication.translate("JobManager", "Write error."),
            QProcess.ProcessError.UnknownError: QCoreApplication.translate("JobManager", "Unknown error.")
        }
        error_string = error_map.get(error, f"{QCoreApplication.translate('JobManager', 'Unknown QProcess.Error:')} {error}")

        job_id = self.active_processes_jobs.pop(process_object, None)
        if not job_id:
            if self.direct_command_process == process_object:
                self._direct_process_error(error) # Handled by a separate method
            else:
                logger.error(f"Unknown QProcess error occurred: {error_string} (Error enum: {error})")
            self.main_window.update_gui_states()
            QTimer.singleShot(100, self.process_next_in_queue)
            return

        job = self.find_job_by_id(job_id)
        if job:
            job.process = None
            job.pid = None
            job.log += f"\n{QCoreApplication.translate('JobManager', 'PROCESS ERROR (QProcess):')} {error_string}\n"
            logger.error(f"QProcess error for job {job.id} ('{job.title}'): {error_string} (Error enum: {error})")

            if job.status not in [STATUS_CANCELLING, STATUS_CANCELLED]: # If not already being cancelled
                job.status = STATUS_ERROR_PROCESS
                if job in self.download_queue:
                    try: self.download_queue.remove(job)
                    except ValueError: pass
                if job not in self.download_history: self.download_history.insert(0, job)
                self.update_queue_table(); self.update_history_table()
        else:
            logger.error(f"Job ID {job_id} not found after QProcess error: {error_string}")


        self.main_window.status_bar.showMessage(f"{QCoreApplication.translate('JobManager', 'Process error:')} {error_string}", 5000)
        self.main_window.update_gui_states()
        QTimer.singleShot(100, self.process_next_in_queue) # Try to start the next one

    def stop_all_active_processes(self, confirm: bool = True):
        if self.direct_command_process and self.direct_command_process.state() == QProcess.ProcessState.Running:
            if confirm:
                reply = QMessageBox.question(self.main_window, QCoreApplication.translate("JobManager", "Cancel Command"),
                                             QCoreApplication.translate("JobManager", "A direct command is running. Do you want to cancel it?"),
                                             QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.Yes)
                if reply == QMessageBox.StandardButton.No: return

            logger.info("Attempting to cancel direct command...")
            self.direct_command_process.kill()
            # _direct_process_finished will handle the rest
            return

        if not self.active_processes_jobs:
            self.main_window.status_bar.showMessage(QCoreApplication.translate("JobManager", "No active jobs to cancel."), 3000)
            return

        active_count = len(self.active_processes_jobs)
        if confirm:
            reply = QMessageBox.question(self.main_window, QCoreApplication.translate("JobManager", "Cancel Jobs"),
                                         QCoreApplication.translate("JobManager", "Do you really want to cancel {0} active jobs?").format(active_count),
                                         QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.Yes)
            if reply == QMessageBox.StandardButton.No: return

        logger.info(f"Attempting to cancel {active_count} active jobs...")
        for process, job_id in list(self.active_processes_jobs.items()): # list() to copy, as the dict is modified
            job = self.find_job_by_id(job_id)
            if job:
                job.status = STATUS_CANCELLING
                self.update_queue_table_specific_row(job)
                logger.debug(f"Job {job.id} ('{job.title}') marked as STATUS_CANCELLING.")
            if process.state() == QProcess.ProcessState.Running:
                process.kill()
                logger.debug(f"Sent KILL signal to process for job {job_id}.")
        self.main_window.status_bar.showMessage(QCoreApplication.translate("JobManager", "Attempting to cancel {0} jobs...").format(active_count), 3000)
        # _process_finished will handle the rest for each job as they terminate


    def run_direct_action(self, action_flags: list[str], status_message: str):
        urls_text = self.main_window.url_input.text().strip()
        # Some commands (e.g., --version) don't need a URL
        needs_url = not any(flag in action_flags for flag in ['--list-extractors', '--extractor-descriptions', '--version'])

        if needs_url and not urls_text:
            QMessageBox.warning(self.main_window, QCoreApplication.translate("JobManager", "URL Missing"),
                                QCoreApplication.translate("JobManager", "Please provide a URL to run '{0}'.").format(action_flags[0]))
            return

        url_to_use = urls_text.split()[0] if urls_text else None # Take the first URL if multiple are provided

        if self.is_direct_command_running():
            QMessageBox.warning(self.main_window, QCoreApplication.translate("JobManager", "Busy"),
                                QCoreApplication.translate("JobManager", "A listing command is already running."))
            return
        if self.get_active_process_count() > 0:
            QMessageBox.warning(self.main_window, QCoreApplication.translate("JobManager", "Busy"),
                                QCoreApplication.translate("JobManager", "Downloads are in progress. Please wait for them to finish."))
            return

        is_listing_formats = '-F' in action_flags
        is_listing_subs = '--list-subs' in action_flags

        base_args = self.main_window.settings_manager.build_current_config_args(
            list_formats_mode=is_listing_formats,
            list_subs_mode=is_listing_subs
        )

        final_args = list(base_args) # Copy
        final_args.extend(action_flags) # Add the specific flags for this command
        if url_to_use:
            final_args.append(url_to_use)

        # Clear the main log and switch to the log tab
        if hasattr(self.main_window.ui_manager, 'output_log'):
            self.main_window.ui_manager.output_log.clear()
        if hasattr(self.main_window.ui_manager, 'log_tab'):
            self.main_window.info_tabs.setCurrentWidget(self.main_window.ui_manager.log_tab)


        ytdlp_executable = self.app_config.get_ytdlp_path()
        command_str_display = f"{shlex.quote(ytdlp_executable)} {' '.join(shlex.quote(arg) for arg in final_args)}"

        logger.info(f"Running direct command: {status_message}")
        logger.debug(f"Direct command: {command_str_display}")
        self.main_window.status_bar.showMessage(status_message)


        self.direct_command_process = QProcess(self.main_window) # Parent
        self.direct_command_process.readyReadStandardOutput.connect(self._handle_direct_stdout)
        self.direct_command_process.readyReadStandardError.connect(self._handle_direct_stderr)
        self.direct_command_process.finished.connect(
            lambda exitCode, exitStatus: self._direct_process_finished(exitCode, exitStatus)
        )
        self.direct_command_process.errorOccurred.connect(
            lambda error: self._direct_process_error(error)
        )

        self.main_window.update_gui_states() # Update buttons etc.
        try:
            self.direct_command_process.start(ytdlp_executable, final_args)
            if not self.direct_command_process.waitForStarted(3000):
                logger.error(f"Direct command failed to start (timeout). Command: {command_str_display}")
                self._direct_process_error(QProcess.ProcessError.FailedToStart) # Handle the error
        except Exception as e:
            logger.error(f"Exception while starting direct command: {e}. Command: {command_str_display}", exc_info=True)
            self.main_window.status_bar.showMessage(QCoreApplication.translate("JobManager", "Error starting command!"))
            self._direct_process_finished(-1, QProcess.ExitStatus.CrashExit) # Handle as a crash

    def _handle_direct_stdout(self):
        if self.direct_command_process:
            data = self.direct_command_process.readAllStandardOutput()
            text = bytes(data).decode('utf-8', errors='replace')
            logger.debug(f"Direct command STDOUT: {text.strip()}") # Log to the app log
            # QCoreApplication.processEvents() # Use sparingly

    def _handle_direct_stderr(self):
        if self.direct_command_process:
            data = self.direct_command_process.readAllStandardError()
            text_line = bytes(data).decode('utf-8', errors='replace')
            log_prefix = "STDERR: "
            is_yt_dlp_formatted = any(text_line.strip().startswith(p) for p in ["[", "ERROR:", "WARNING:", "INFO:"])
            log_message_for_app = f"{log_prefix}{text_line.strip()}" if not is_yt_dlp_formatted else text_line.strip()
            logger.debug(f"Direct command {log_message_for_app}")
            # QCoreApplication.processEvents() # Use sparingly

    def _direct_process_finished(self, exitCode: int, exitStatus: QProcess.ExitStatus):
        if not self.direct_command_process: return # If already handled/cleared

        final_msg = "Direct command completed."

        if exitStatus == QProcess.ExitStatus.CrashExit:
            final_msg = "Direct command crashed!"
            logger.error(f"Direct command crashed. ExitCode: {exitCode}")
        elif exitCode != 0:
            final_msg = f"Direct command failed (code: {exitCode})."
            logger.warning(f"Direct command failed with exit code {exitCode}.")
        else:
            logger.info("Direct command completed successfully.")

        logger.info(f"--- {final_msg.upper()} ---") # Also log to the app log
        self.main_window.status_bar.showMessage(final_msg, 5000)

        self.direct_command_process = None # Clear reference
        self.main_window.update_gui_states()
        QTimer.singleShot(100, self.process_next_in_queue) # Check if there are jobs in the queue

    def _direct_process_error(self, error: QProcess.ProcessError):
        if not self.direct_command_process: return

        error_map = {
            QProcess.ProcessError.FailedToStart: QCoreApplication.translate("JobManager", "Failed to start."),
            QProcess.ProcessError.Crashed: QCoreApplication.translate("JobManager", "Crashed."),
            QProcess.ProcessError.Timedout: QCoreApplication.translate("JobManager", "Timed out."),
            QProcess.ProcessError.ReadError: QCoreApplication.translate("JobManager", "Read error."),
            QProcess.ProcessError.WriteError: QCoreApplication.translate("JobManager", "Write error."),
            QProcess.ProcessError.UnknownError: QCoreApplication.translate("JobManager", "Unknown error.")
        }
        error_string = error_map.get(error, f"{QCoreApplication.translate('JobManager', 'Unknown QProcess.Error:')} {error}")

        logger.error(f"QProcess error for direct command: {error_string} (Error enum: {error})")
        self.main_window.status_bar.showMessage(f"{QCoreApplication.translate('JobManager', 'Process error for command:')} {error_string}", 5000)

        self.direct_command_process = None
        self.main_window.update_gui_states()
        QTimer.singleShot(100, self.process_next_in_queue)

    def update_queue_table(self):
        if not hasattr(self.main_window.ui_manager, 'queue_table'): return
        table = self.main_window.ui_manager.queue_table
        table.setRowCount(0) # Clear the table first
        for row, job in enumerate(self.download_queue):
            table.insertRow(row)
            table.setItem(row, 0, QTableWidgetItem(job.get_display_url()))
            table.setItem(row, 1, QTableWidgetItem(job.title))
            table.setItem(row, 2, QTableWidgetItem(self.get_display_status(job)))

            progress_bar = QProgressBar()
            progress_bar.setValue(job.progress)
            progress_bar.setTextVisible(True) # Ensure text is visible

            # Set progress bar format based on status
            pb_text = f"{job.progress}%" if job.status == STATUS_RUNNING else self.get_display_status(job)
            if job.status == STATUS_WAITING : pb_text = self.get_display_status(job)
            # For other statuses, the status name is shown directly by get_display_status

            progress_bar.setFormat(pb_text)
            table.setCellWidget(row, 3, progress_bar)
        table.resizeRowsToContents()
        self.main_window.update_gui_states()


    def update_queue_table_specific_row(self, job_to_update: DownloadJob):
        if not hasattr(self.main_window.ui_manager, 'queue_table'): return
        table = self.main_window.ui_manager.queue_table
        try:
            # Find the row index for the specific job
            row_index = self.download_queue.index(job_to_update)
        except ValueError:
            logger.warning(f"Attempted to update specific row for job {job_to_update.id} which is not in the queue.")
            return # The job is no longer in the queue

        if 0 <= row_index < table.rowCount():
            # Update the cells
            table.item(row_index, 0).setText(job_to_update.get_display_url())
            table.item(row_index, 1).setText(job_to_update.title)
            table.item(row_index, 2).setText(self.get_display_status(job_to_update))

            # Update the progress bar
            progress_bar_widget = table.cellWidget(row_index, 3)
            if isinstance(progress_bar_widget, QProgressBar):
                progress_bar_widget.setValue(job_to_update.progress)
                pb_text = f"{job_to_update.progress}%" if job_to_update.status == STATUS_RUNNING else self.get_display_status(job_to_update)
                if job_to_update.status == STATUS_WAITING: pb_text = self.get_display_status(job_to_update)
                progress_bar_widget.setFormat(pb_text)
        else:
            logger.warning(f"Invalid row index {row_index} when trying to update job {job_to_update.id} in the queue table.")

        self.main_window.update_gui_states() # Update GUI state after change


    def update_history_table(self):
        if not hasattr(self.main_window.ui_manager, 'history_table'): return
        table = self.main_window.ui_manager.history_table
        table.setRowCount(0) # Clear the table
        for row, job in enumerate(self.download_history):
            table.insertRow(row)
            table.setItem(row, 0, QTableWidgetItem(job.get_display_url()))
            table.setItem(row, 1, QTableWidgetItem(job.title))
            table.setItem(row, 2, QTableWidgetItem(self.get_display_status(job)))
            table.setItem(row, 3, QTableWidgetItem(job.final_filename or QCoreApplication.translate("JobManager", "N/A")))
            table.setItem(row, 4, QTableWidgetItem(job.added_time.strftime("%Y-%m-%d %H:%M")))
        table.resizeRowsToContents()
        self.main_window.update_gui_states()

    def retry_failed_job(self, job_to_retry: DownloadJob):
        if job_to_retry not in self.download_history:
            logger.warning(f"Attempted to retry job {job_to_retry.id} which is not in history.")
            return

        new_job_id = str(uuid.uuid4())
        # Create a copy of the argument list
        new_args_list = list(job_to_retry.args_list)

        new_job = DownloadJob(job_id=new_job_id,
                              url=job_to_retry.url,
                              args_list=new_args_list,
                              title=f"{job_to_retry.title} {QCoreApplication.translate('JobManager', '(Retry)')}",
                              output_path=str(job_to_retry.output_path), # Convert Path to string
                              added_time=datetime.datetime.now())

        self.add_job_to_queue(new_job)
        self.main_window.status_bar.showMessage(QCoreApplication.translate("JobManager", "Job '{0}' added to queue for retry.").format(job_to_retry.title), 3000)
        logger.info(f"Job {job_to_retry.id} ('{job_to_retry.title}') added to queue again as new job {new_job.id}.")
        self.process_next_in_queue()


class UIManager:
    """Manages the creation of UI elements like log, queue, and history tables."""
    def __init__(self, main_window: YtDlpGui, info_tabs_widget: QTabWidget, job_manager: JobManager):
        self.main_window = main_window
        self.info_tabs = info_tabs_widget
        self.job_manager = job_manager
        # Declare attributes that will be initialized in the create_* methods
        self.log_tab: QWidget | None = None
        self.output_log: QTextEdit | None = None
        self.queue_tab: QWidget | None = None
        self.queue_table: QTableWidget | None = None
        self.move_up_button: QPushButton | None = None
        self.move_down_button: QPushButton | None = None
        self.remove_from_queue_button: QPushButton | None = None
        self.clear_queue_button: QPushButton | None = None
        self.history_tab: QWidget | None = None
        self.history_table: QTableWidget | None = None
        self.clear_history_button: QPushButton | None = None


    def create_log_tab(self):
        self.log_tab = QWidget()
        layout = QVBoxLayout(self.log_tab)
        layout.setContentsMargins(4, 4, 4, 4)
        self.output_log = QTextEdit()
        self.output_log.setReadOnly(True)
        self.output_log.setFont(QFont("Monospace", 9))
        self.output_log.setPlaceholderText(QCoreApplication.translate("UIManager", "yt-dlp output and application logs will be shown here..."))
        layout.addWidget(self.output_log)
        self.info_tabs.addTab(self.log_tab, QCoreApplication.translate("UIManager", "Log"))

    def create_queue_tab(self):
        self.queue_tab = QWidget()
        layout = QVBoxLayout(self.queue_tab)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(4)

        self.queue_table = QTableWidget()
        self.queue_table.setColumnCount(4)
        self.queue_table.setHorizontalHeaderLabels([
            QCoreApplication.translate("UIManager", "URL"),
            QCoreApplication.translate("UIManager", "Title"),
            QCoreApplication.translate("UIManager", "Status"),
            QCoreApplication.translate("UIManager", "Progress")
        ])
        self.queue_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.queue_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.queue_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.queue_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Interactive) # Keep interactive for progress
        self.queue_table.setColumnWidth(3, 120) # Reasonable width for progress bar
        self.queue_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.queue_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.queue_table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.queue_table.customContextMenuRequested.connect(self.show_queue_context_menu)
        layout.addWidget(self.queue_table)

        queue_actions_layout = QHBoxLayout()
        queue_actions_layout.setSpacing(4)
        self.move_up_button = QPushButton(QCoreApplication.translate("UIManager", "Up"))
        self.move_up_button.clicked.connect(self.move_job_up)
        self.move_down_button = QPushButton(QCoreApplication.translate("UIManager", "Down"))
        self.move_down_button.clicked.connect(self.move_job_down)
        self.remove_from_queue_button = QPushButton(QCoreApplication.translate("UIManager", "Remove"))
        self.remove_from_queue_button.clicked.connect(self.remove_selected_from_queue)
        self.clear_queue_button = QPushButton(QCoreApplication.translate("UIManager", "Clear Queue"))
        self.clear_queue_button.clicked.connect(self.clear_queue)

        queue_actions_layout.addWidget(self.move_up_button)
        queue_actions_layout.addWidget(self.move_down_button)
        queue_actions_layout.addWidget(self.remove_from_queue_button)
        queue_actions_layout.addStretch()
        queue_actions_layout.addWidget(self.clear_queue_button)
        layout.addLayout(queue_actions_layout)
        self.info_tabs.addTab(self.queue_tab, QCoreApplication.translate("UIManager", "Queue"))

    def create_history_tab(self):
        self.history_tab = QWidget()
        layout = QVBoxLayout(self.history_tab)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(4)

        self.history_table = QTableWidget()
        self.history_table.setColumnCount(5)
        self.history_table.setHorizontalHeaderLabels([
            QCoreApplication.translate("UIManager", "URL"),
            QCoreApplication.translate("UIManager", "Title"),
            QCoreApplication.translate("UIManager", "Final Status"),
            QCoreApplication.translate("UIManager", "Filename"),
            QCoreApplication.translate("UIManager", "Date")
        ])
        self.history_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.history_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.history_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.history_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.history_table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        self.history_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.history_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.history_table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.history_table.customContextMenuRequested.connect(self.show_history_context_menu)
        layout.addWidget(self.history_table)

        history_actions_layout = QHBoxLayout()
        history_actions_layout.setSpacing(4)
        self.clear_history_button = QPushButton(QCoreApplication.translate("UIManager", "Clear History"))
        self.clear_history_button.clicked.connect(self.clear_history)
        history_actions_layout.addStretch()
        history_actions_layout.addWidget(self.clear_history_button)
        layout.addLayout(history_actions_layout)
        self.info_tabs.addTab(self.history_tab, QCoreApplication.translate("UIManager", "History"))

    def show_queue_context_menu(self, position):
        if not self.queue_table: return
        selected_items = self.queue_table.selectedItems()
        if not selected_items: return

        selected_row = selected_items[0].row()
        if not (0 <= selected_row < len(self.job_manager.download_queue)):
            logger.warning(f"Invalid row {selected_row} selected in queue context menu.")
            return
        job = self.job_manager.download_queue[selected_row]

        menu = QMenu()
        view_log_action = menu.addAction(QCoreApplication.translate("UIManager", "View log"))
        open_folder_action = menu.addAction(QCoreApplication.translate("UIManager", "Open download folder"))

        full_output_path_str = job.get_full_output_path()
        can_open_folder = job.status == STATUS_COMPLETED and bool(full_output_path_str) and Path(full_output_path_str).parent.exists()
        open_folder_action.setEnabled(can_open_folder)

        menu.addSeparator()
        move_up_action = menu.addAction(QCoreApplication.translate("UIManager", "Move up"))
        move_down_action = menu.addAction(QCoreApplication.translate("UIManager", "Move down"))
        remove_action = menu.addAction(QCoreApplication.translate("UIManager", "Remove from queue"))

        # Logic to enable/disable menu items
        can_move_up = job.status == STATUS_WAITING and selected_row > 0 and \
                      (self.job_manager.download_queue[selected_row - 1].status == STATUS_WAITING if selected_row > 0 else False)
        can_move_down = job.status == STATUS_WAITING and selected_row < len(self.job_manager.download_queue) - 1 and \
                        (self.job_manager.download_queue[selected_row + 1].status == STATUS_WAITING if selected_row < len(self.job_manager.download_queue) -1 else False)

        move_up_action.setEnabled(can_move_up)
        move_down_action.setEnabled(can_move_down)
        remove_action.setEnabled(job.status not in [STATUS_RUNNING, STATUS_STARTING, STATUS_CANCELLING, STATUS_MERGING, STATUS_POSTPROCESSING])


        action = menu.exec(self.queue_table.mapToGlobal(position))
        if action == view_log_action:
            log_dialog = JobLogDialog(job.title, job.log, self.main_window)
            log_dialog.exec()
        elif action == open_folder_action:
            if full_output_path_str:
                output_dir = Path(full_output_path_str).parent
                if output_dir.exists():
                    QDesktopServices.openUrl(QUrl.fromLocalFile(str(output_dir)))
                    logger.info(f"Opened folder: {output_dir} for job {job.id}")
                else:
                    QMessageBox.warning(self.main_window, QCoreApplication.translate("UIManager", "Folder missing"),
                                         QCoreApplication.translate("UIManager", "The folder '{0}' no longer seems to exist.").format(str(output_dir)))
                    logger.warning(f"Attempted to open non-existent folder: {output_dir} for job {job.id}")
            else:
                 QMessageBox.warning(self.main_window, QCoreApplication.translate("UIManager", "Path missing"), QCoreApplication.translate("UIManager", "Cannot determine the path to the downloaded file."))
        elif action == move_up_action:
            self.move_job_up(specific_row=selected_row)
        elif action == move_down_action:
            self.move_job_down(specific_row=selected_row)
        elif action == remove_action:
            self.remove_selected_from_queue(specific_row=selected_row)


    def show_history_context_menu(self, position):
        if not self.history_table: return
        selected_items = self.history_table.selectedItems()
        if not selected_items: return

        selected_row = selected_items[0].row()
        if not (0 <= selected_row < len(self.job_manager.download_history)):
            logger.warning(f"Invalid row {selected_row} selected in history context menu.")
            return
        job = self.job_manager.download_history[selected_row]

        menu = QMenu()
        view_log_action = menu.addAction(QCoreApplication.translate("UIManager", "View log"))
        retry_action = menu.addAction(QCoreApplication.translate("UIManager", "Retry"))
        # Can retry jobs that are not completed or already running/waiting
        retry_action.setEnabled(job.status not in [STATUS_COMPLETED, STATUS_ALREADY_DOWNLOADED, STATUS_RUNNING, STATUS_STARTING, STATUS_WAITING, STATUS_CANCELLING])

        open_folder_action = menu.addAction(QCoreApplication.translate("UIManager", "Open download folder"))
        full_output_path_str = job.get_full_output_path()
        can_open_folder = job.status in [STATUS_COMPLETED, STATUS_ALREADY_DOWNLOADED] and \
                          bool(full_output_path_str) and Path(full_output_path_str).parent.exists()
        open_folder_action.setEnabled(can_open_folder)

        menu.addSeparator()
        remove_action = menu.addAction(QCoreApplication.translate("UIManager", "Remove from history"))

        action = menu.exec(self.history_table.mapToGlobal(position))
        if action == view_log_action:
            log_dialog = JobLogDialog(job.title, job.log, self.main_window)
            log_dialog.exec()
        elif action == retry_action:
            self.job_manager.retry_failed_job(job)
        elif action == open_folder_action:
            if full_output_path_str:
                output_dir = Path(full_output_path_str).parent
                if output_dir.exists():
                    QDesktopServices.openUrl(QUrl.fromLocalFile(str(output_dir)))
                    logger.info(f"Opened folder: {output_dir} for history job {job.id}")
                else:
                    QMessageBox.warning(self.main_window, QCoreApplication.translate("UIManager", "Folder missing"),
                                         QCoreApplication.translate("UIManager", "The folder '{0}' no longer seems to exist.").format(str(output_dir)))
                    logger.warning(f"Attempted to open non-existent folder: {output_dir} for history job {job.id}")
            else:
                 QMessageBox.warning(self.main_window, QCoreApplication.translate("UIManager", "Path missing"), QCoreApplication.translate("UIManager", "Cannot determine the path."))

        elif action == remove_action:
            logger.info(f"Removing job {job.id} ('{job.title}') from history.")
            self.job_manager.download_history.pop(selected_row)
            self.job_manager.update_history_table()


    def move_job_up(self, specific_row: int | None = None):
        if not self.queue_table: return
        if specific_row is None:
            selected_rows = sorted(list(set(index.row() for index in self.queue_table.selectedIndexes())), reverse=True)
            if not selected_rows: return
            row_idx_to_move = selected_rows[0] # Move the topmost of the selected items
        else:
            row_idx_to_move = specific_row

        if row_idx_to_move > 0: # Cannot move the top job up
            job_to_move = self.job_manager.download_queue[row_idx_to_move]
            job_above = self.job_manager.download_queue[row_idx_to_move - 1]
            # Only move if both jobs are waiting
            if job_to_move.status == STATUS_WAITING and job_above.status == STATUS_WAITING:
                self.job_manager.download_queue.insert(row_idx_to_move - 1, self.job_manager.download_queue.pop(row_idx_to_move))
                self.job_manager.update_queue_table()
                self.queue_table.selectRow(row_idx_to_move - 1) # Select the moved job at its new position
                logger.debug(f"Job {job_to_move.id} moved up to position {row_idx_to_move - 1}.")


    def move_job_down(self, specific_row: int | None = None):
        if not self.queue_table: return
        if specific_row is None:
            selected_rows = sorted(list(set(index.row() for index in self.queue_table.selectedIndexes())))
            if not selected_rows: return
            row_idx_to_move = selected_rows[-1] # Move the bottommost of the selected items
        else:
            row_idx_to_move = specific_row

        if row_idx_to_move < len(self.job_manager.download_queue) - 1: # Cannot move the last job down
            job_to_move = self.job_manager.download_queue[row_idx_to_move]
            job_below = self.job_manager.download_queue[row_idx_to_move + 1]
            if job_to_move.status == STATUS_WAITING and job_below.status == STATUS_WAITING:
                self.job_manager.download_queue.insert(row_idx_to_move + 1, self.job_manager.download_queue.pop(row_idx_to_move))
                self.job_manager.update_queue_table()
                self.queue_table.selectRow(row_idx_to_move + 1)
                logger.debug(f"Job {job_to_move.id} moved down to position {row_idx_to_move + 1}.")


    def remove_selected_from_queue(self, specific_row: int | None = None):
        if not self.queue_table: return
        if specific_row is None:
            selected_rows = sorted(list(set(index.row() for index in self.queue_table.selectedIndexes())), reverse=True)
            if not selected_rows: return
        else:
            selected_rows = [specific_row] # Handle a single row

        removed_count = 0
        for row in selected_rows:
            if 0 <= row < len(self.job_manager.download_queue):
                job_to_remove = self.job_manager.download_queue[row]
                # Allow removal only if the job is not active
                if job_to_remove.status in [STATUS_RUNNING, STATUS_STARTING, STATUS_CANCELLING, STATUS_MERGING, STATUS_POSTPROCESSING]:
                    QMessageBox.warning(self.main_window, QCoreApplication.translate("UIManager", "Cannot Remove"),
                                        QCoreApplication.translate("UIManager", "Job '{0}' is running or being processed. Please cancel it first.").format(job_to_remove.title))
                    continue
                removed_job = self.job_manager.download_queue.pop(row)
                logger.info(f"Job {removed_job.id} ('{removed_job.title}') removed from queue.")
                removed_count += 1
            else:
                logger.warning(f"Attempted to remove invalid row {row} from queue.")


        if removed_count > 0:
            self.job_manager.update_queue_table()

    def clear_queue(self):
        if self.job_manager.get_active_process_count() > 0:
            QMessageBox.warning(self.main_window, QCoreApplication.translate("UIManager", "Cannot Clear"),
                                QCoreApplication.translate("UIManager", "Cannot clear the queue while jobs are running. Please cancel them first."))
            return
        # Filter out only the non-active jobs in the queue
        non_active_jobs_in_queue = [job for job in self.job_manager.download_queue if job.status not in [STATUS_RUNNING, STATUS_STARTING, STATUS_CANCELLING, STATUS_MERGING, STATUS_POSTPROCESSING]]

        if not non_active_jobs_in_queue:
             QMessageBox.information(self.main_window, QCoreApplication.translate("UIManager", "Empty Queue"),
                                    QCoreApplication.translate("UIManager", "There are no jobs to clear from the queue (or all are active)."))
             return


        if QMessageBox.question(self.main_window, QCoreApplication.translate("UIManager", "Clear Queue"),
                                QCoreApplication.translate("UIManager", "Remove all waiting/finished jobs from the queue? ({0} jobs)").format(len(non_active_jobs_in_queue)),
                                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes:
            # Keep active jobs, remove the rest
            self.job_manager.download_queue = [job for job in self.job_manager.download_queue if job.status in [STATUS_RUNNING, STATUS_STARTING, STATUS_CANCELLING, STATUS_MERGING, STATUS_POSTPROCESSING]]
            self.job_manager.update_queue_table()
            logger.info(f"Cleared {len(non_active_jobs_in_queue)} jobs from the queue.")


    def clear_history(self):
        if not self.job_manager.download_history:
            QMessageBox.information(self.main_window, QCoreApplication.translate("UIManager", "Empty History"),
                                    QCoreApplication.translate("UIManager", "The download history is already empty."))
            return

        if QMessageBox.question(self.main_window, QCoreApplication.translate("UIManager", "Clear History"),
                                QCoreApplication.translate("UIManager", "Clear the entire download history? ({0} jobs)").format(len(self.job_manager.download_history)),
                                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes:
            num_cleared = len(self.job_manager.download_history)
            self.job_manager.download_history.clear()
            self.job_manager.update_history_table()
            logger.info(f"Cleared {num_cleared} jobs from history.")


if __name__ == '__main__':
    QCoreApplication.setOrganizationName(ORG_NAME)
    QCoreApplication.setApplicationName(APP_NAME)

    # Basic configuration for the root logger if no other is configured
    # This can be useful for capturing early logs before the GUI handler is in place.
    logging.basicConfig(level=logging.WARNING, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')


    app = QApplication(sys.argv)
    main_window = YtDlpGui() # The UI and log handler are connected in YtDlpGui.__init__
    main_window.show()
    logger.info(f"{APP_NAME} v{APP_VERSION} started.")
    sys.exit(app.exec())

