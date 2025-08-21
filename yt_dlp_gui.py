import sys
import os
import subprocess
import shlex
import json
import uuid # For unique job IDs
import datetime # For history timestamps
import re
import logging # Nytt för strukturerad loggning
from pathlib import Path # Nytt för bättre sökvägshantering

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

# --- Stylesheets for Themes (oförändrade) ---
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
logger.setLevel(logging.DEBUG) # Sätt önskad loggnivå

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
    """Hanterar applikationsinställningar."""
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
    """Representerar ett nedladdningsjobb."""
    def __init__(self, job_id: str, url: str, args_list: list, title: str = "Okänd Titel", output_path: str = "", added_time: datetime.datetime | None = None):
        self.id = job_id
        self.url = url
        self.args_list = args_list
        self.full_command_args: list[str] = []
        self.title = title
        self.status = STATUS_WAITING
        self.progress = 0
        self.log = "" # Behålls för individuell jobbloggvisning
        self.added_time = added_time if added_time else datetime.datetime.now()
        self.output_path = Path(output_path) if output_path else Path.cwd() # Använd Path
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
            # Om output_path är satt och final_filename är relativt
            if self.output_path:
                 return str(self.output_path / self.final_filename)
            return str(final_path) # Fallback om output_path inte är satt men final_filename är relativ
        return ""


class SettingsDialog(QDialog):
    """Dialog för applikationsinställningar."""
    def __init__(self, app_config: AppConfig, parent=None):
        super().__init__(parent)
        self.app_config = app_config
        self.setWindowTitle(QCoreApplication.translate("SettingsDialog", "Inställningar"))
        self.setMinimumWidth(400)

        layout = QVBoxLayout(self)
        form_layout = QFormLayout()

        self.ytdlp_path_edit = QLineEdit(self.app_config.get_ytdlp_path())
        self.ytdlp_path_edit.setToolTip(
            QCoreApplication.translate("SettingsDialog", "Sökvägen till din yt-dlp exekverbara fil.\n"
                                       "T.ex. C:\\path\\to\\yt-dlp.exe eller /usr/local/bin/yt-dlp.\n"
                                       "Om den är i systemets PATH, räcker det oftast med 'yt-dlp'.")
        )
        browse_ytdlp_button = QPushButton(QCoreApplication.translate("SettingsDialog", "Bläddra..."))
        browse_ytdlp_button.clicked.connect(self.browse_ytdlp_path)
        path_layout = QHBoxLayout()
        path_layout.addWidget(self.ytdlp_path_edit)
        path_layout.addWidget(browse_ytdlp_button)
        form_layout.addRow(QCoreApplication.translate("SettingsDialog", "Sökväg till yt-dlp:"), path_layout)

        layout.addLayout(form_layout)

        button_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        button_box.accepted.connect(self.accept)
        button_box.rejected.connect(self.reject)
        layout.addWidget(button_box)

    def browse_ytdlp_path(self):
        current_path_str = self.ytdlp_path_edit.text()
        current_path = Path(current_path_str)
        directory = str(current_path.parent) if current_path_str and current_path.is_file() else str(Path.cwd())

        filter_str = QCoreApplication.translate("SettingsDialog", "Programfiler (yt-dlp.exe *.exe);;Alla filer (*)") if os.name == 'nt' \
                     else QCoreApplication.translate("SettingsDialog", "Programfiler (yt-dlp *);;Alla filer (*)")

        file_name, _ = QFileDialog.getOpenFileName(self,
                                                   QCoreApplication.translate("SettingsDialog", "Välj yt-dlp exekverbar fil"),
                                                   directory,
                                                   filter_str)
        if file_name:
            self.ytdlp_path_edit.setText(file_name)

    def accept(self):
        self.app_config.set_ytdlp_path(self.ytdlp_path_edit.text())
        super().accept()


class ThemeManager:
    """Hanterar teman för applikationen."""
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
    """Dialog för att visa loggen för ett specifikt jobb."""
    def __init__(self, job_title: str, job_log: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"{QCoreApplication.translate('JobLogDialog', 'Logg för')} '{job_title}'")
        self.setMinimumSize(600, 400)

        layout = QVBoxLayout(self)
        self.log_text_edit = QTextEdit()
        self.log_text_edit.setReadOnly(True)
        self.log_text_edit.setFont(QFont("Monospace", 9))
        self.log_text_edit.setPlainText(job_log) # Använder den sparade individuella jobbloggen
        layout.addWidget(self.log_text_edit)

        button_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        button_box.rejected.connect(self.reject)
        layout.addWidget(button_box)


class UrlInputLineEdit(QLineEdit):
    """ Anpassad QLineEdit för att hantera drag-och-släpp av URL:er. (Oförändrad) """
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.setPlaceholderText(QCoreApplication.translate("YtDlpGui", "Ange video/spellist-URL(er) här, eller dra och släpp..."))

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
        self.all_configurable_widgets = [] # Kommer att fyllas av SettingsManager

        self.create_actions()
        self.create_menus()
        self.create_main_ui() # Skapar output_log här

        # Konfigurera loggning till QTextEdit
        if hasattr(self.ui_manager, 'output_log'):
            gui_handler = QTextEditHandler(self.ui_manager.output_log)
            logger.addHandler(gui_handler)
        else:
            # Fallback om output_log inte är redo, bör inte hända med nuvarande ordning
            print("VARNING: output_log är inte tillgänglig för logghanteraren.")


        self.theme_manager.load_theme()
        self.job_manager.update_queue_table()
        self.job_manager.update_history_table()
        self.update_gui_states()

        self.check_ytdlp_path()


    def check_ytdlp_path(self):
        ytdlp_path = self.app_config.get_ytdlp_path()
        if not ytdlp_path:
            self.show_ytdlp_path_warning("", QCoreApplication.translate("YtDlpGui", "Sökväg till yt-dlp är inte satt."))
            return

        try:
            process = QProcess(self)
            process.start(ytdlp_path, ["--version"])

            if not process.waitForStarted(2000):
                logger.warning(f"Kunde inte starta yt-dlp från: {ytdlp_path} (timeout vid start)")
                self.show_ytdlp_path_warning(ytdlp_path, QCoreApplication.translate("YtDlpGui", "Kunde inte starta yt-dlp (timeout)."))
                return

            if not process.waitForFinished(3000):
                process.kill()
                process.waitForFinished(1000) # Ge tid för processen att dö
                logger.warning(f"yt-dlp svarade inte från: {ytdlp_path} (timeout vid körning)")
                self.show_ytdlp_path_warning(ytdlp_path, QCoreApplication.translate("YtDlpGui", "yt-dlp svarade inte (timeout)."))
                return

            exit_status = process.exitStatus()
            exit_code = process.exitCode()

            if exit_status == QProcess.ExitStatus.CrashExit or exit_code != 0:
                error_output = bytes(process.readAllStandardError()).decode('utf-8', errors='ignore').strip()
                logger.error(f"yt-dlp på '{ytdlp_path}' avslutades med felkod {exit_code}. Status: {exit_status}. Stderr: {error_output}")
                self.show_ytdlp_path_warning(ytdlp_path, f"{QCoreApplication.translate('YtDlpGui', 'yt-dlp avslutades med felkod:')} {exit_code}\nOutput:\n{error_output}")
                return

            version_output = bytes(process.readAllStandardOutput()).decode('utf-8', errors='ignore').strip()
            logger.info(f"yt-dlp version verifierad: {version_output} från {ytdlp_path}")
            self.status_bar.showMessage(f"yt-dlp version: {version_output}", 10000)

        except Exception as e: # Mer specifik felhantering kan läggas till vid behov
            logger.exception(f"Ett oväntat fel inträffade vid kontroll av yt-dlp-sökväg '{ytdlp_path}': {e}")
            self.show_ytdlp_path_warning(ytdlp_path, str(e))


    def show_ytdlp_path_warning(self, path: str, error_details: str = ""):
        msg_box = QMessageBox(self)
        msg_box.setIcon(QMessageBox.Icon.Warning)
        msg_box.setWindowTitle(QCoreApplication.translate("YtDlpGui", "Varning: yt-dlp problem"))
        msg_box.setText(QCoreApplication.translate("YtDlpGui",
            f"Kunde inte verifiera yt-dlp på sökvägen: '{path}'.\n"
            f"Detaljer: {error_details}\n\n"
            "Kontrollera sökvägen i Arkiv -> Inställningar eller se till att yt-dlp är i systemets PATH.\n"
            "Vissa funktioner kanske inte fungerar korrekt."))
        msg_box.setStandardButtons(QMessageBox.StandardButton.Ok | QMessageBox.StandardButton.OpenSettings)
        open_settings_button = msg_box.button(QMessageBox.StandardButton.OpenSettings)
        open_settings_button.setText(QCoreApplication.translate("YtDlpGui", "Öppna Inställningar"))

        if msg_box.exec() == QMessageBox.StandardButton.OpenSettings:
            self.show_settings_dialog()


    def create_main_ui(self):
        main_widget = QWidget()
        self.setCentralWidget(main_widget)
        main_layout = QVBoxLayout(main_widget)
        main_layout.setSpacing(6)

        url_layout = QHBoxLayout()
        url_layout.addWidget(QLabel(QCoreApplication.translate("YtDlpGui", "URL(er):")))
        self.url_input = UrlInputLineEdit()
        self.url_input.setObjectName("url_input")
        url_layout.addWidget(self.url_input, 1)
        self.inline_add_button = QPushButton(QCoreApplication.translate("YtDlpGui", "Lägg till"))
        self.inline_add_button.setObjectName("inline_add_button")
        self.inline_add_button.setToolTip(QCoreApplication.translate("YtDlpGui", "Lägg till URL(er) ovan i nedladdningskön"))
        self.inline_add_button.clicked.connect(self.add_current_to_queue)
        url_layout.addWidget(self.inline_add_button)
        main_layout.addLayout(url_layout)

        self.settings_tabs = QTabWidget()
        self.settings_manager = SettingsManager(self.settings_tabs, self, self.app_config, self.job_manager)
        self.all_configurable_widgets = self.settings_manager.get_all_configurable_widgets()
        main_layout.addWidget(self.settings_tabs)

        self.info_tabs = QTabWidget()
        main_layout.addWidget(self.info_tabs)
        self.ui_manager = UIManager(self, self.info_tabs, self.job_manager) # Skickar self (YtDlpGui)
        self.ui_manager.create_log_tab() # Skapar output_log här
        self.ui_manager.create_queue_tab()
        self.ui_manager.create_history_tab()

        action_layout = QHBoxLayout()
        action_layout.setSpacing(6)
        self.list_formats_button = QPushButton(QCoreApplication.translate("YtDlpGui", "Lista Format (-F)"))
        self.list_formats_button.clicked.connect(lambda: self.job_manager.run_direct_action(['-F'], QCoreApplication.translate("YtDlpGui", "Listar format...")))
        self.stop_button = QPushButton(QCoreApplication.translate("YtDlpGui", "Avbryt Alla Aktiva Jobb"))
        self.stop_button.setEnabled(False)
        self.stop_button.clicked.connect(self.job_manager.stop_all_active_processes)

        action_layout.addWidget(self.list_formats_button)
        action_layout.addStretch()
        action_layout.addWidget(self.stop_button)
        main_layout.addLayout(action_layout)

        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_bar.showMessage(QCoreApplication.translate("YtDlpGui", "Redo"))

    def create_actions(self):
        self.settings_action = QAction(QCoreApplication.translate("YtDlpGui", "&Inställningar..."), self)
        self.settings_action.triggered.connect(self.show_settings_dialog)

        self.save_config_action = QAction(QCoreApplication.translate("YtDlpGui", "Spara &konfiguration..."), self)
        self.save_config_action.triggered.connect(self.save_gui_configuration)
        self.load_config_action = QAction(QCoreApplication.translate("YtDlpGui", "Ladda &konfiguration..."), self)
        self.load_config_action.triggered.connect(self.load_gui_configuration)

        self.import_urls_action = QAction(QCoreApplication.translate("YtDlpGui", "&Importera URL:er från fil..."), self)
        self.import_urls_action.triggered.connect(self.import_urls_from_file)

        self.export_queue_action = QAction(QCoreApplication.translate("YtDlpGui", "Exportera &kö..."), self)
        self.export_queue_action.triggered.connect(lambda: self.export_job_list_to_file(self.job_manager.download_queue, "kö"))

        self.import_queue_action = QAction(QCoreApplication.translate("YtDlpGui", "Importera &Kö från fil..."), self)
        self.import_queue_action.triggered.connect(self.import_queue_from_file)

        self.export_history_action = QAction(QCoreApplication.translate("YtDlpGui", "Exportera &historik..."), self)
        self.export_history_action.triggered.connect(lambda: self.export_job_list_to_file(self.job_manager.download_history, "historik"))


        self.quit_action = QAction(QCoreApplication.translate("YtDlpGui", "&Avsluta"), self)
        self.quit_action.setShortcut("Ctrl+Q")
        self.quit_action.triggered.connect(self.close)

        self.default_theme_action = QAction(QCoreApplication.translate("YtDlpGui", "&Ljust Tema"), self, checkable=True)
        self.default_theme_action.triggered.connect(lambda: self.theme_manager.apply_theme("default"))
        self.dark_theme_action = QAction(QCoreApplication.translate("YtDlpGui", "&Mörkt Tema"), self, checkable=True)
        self.dark_theme_action.triggered.connect(lambda: self.theme_manager.apply_theme("dark"))

        self.about_action = QAction(QCoreApplication.translate("YtDlpGui", "&Om..."), self)
        self.about_action.triggered.connect(self.show_about_dialog)

    def create_menus(self):
        menu_bar = self.menuBar()
        file_menu = menu_bar.addMenu(QCoreApplication.translate("YtDlpGui", "&Arkiv"))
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

        view_menu = menu_bar.addMenu(QCoreApplication.translate("YtDlpGui", "&Visa"))
        theme_menu = view_menu.addMenu(QCoreApplication.translate("YtDlpGui", "Teman"))
        theme_menu.addAction(self.default_theme_action)
        theme_menu.addAction(self.dark_theme_action)

        help_menu = menu_bar.addMenu(QCoreApplication.translate("YtDlpGui", "&Hjälp"))
        help_menu.addAction(self.about_action)

    def show_settings_dialog(self):
        dialog = SettingsDialog(self.app_config, self)
        if dialog.exec():
            self.status_bar.showMessage(QCoreApplication.translate("YtDlpGui", "Applikationsinställningar sparade."), 3000)
            logger.info("Applikationsinställningar sparade via dialog.")
            self.check_ytdlp_path() # Kontrollera sökvägen igen om den ändrats

    def save_gui_configuration(self):
        last_dir = Path(self.app_config.get_last_config_dir())
        file_path_str, _ = QFileDialog.getSaveFileName(self,
                                                   QCoreApplication.translate("YtDlpGui", "Spara konfiguration"),
                                                   str(last_dir), # QFileDialog behöver sträng
                                                   QCoreApplication.translate("YtDlpGui", "Konfigurationsfiler (*.json);;Alla filer (*)"))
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
            self.status_bar.showMessage(f"{QCoreApplication.translate('YtDlpGui', 'Konfiguration sparad:')} {file_path.name}", 5000)
            logger.info(f"GUI-konfiguration sparad till: {file_path}")
        except Exception as e:
            logger.error(f"Fel vid sparning av konfiguration till {file_path}: {e}", exc_info=True)
            QMessageBox.critical(self, QCoreApplication.translate("YtDlpGui", "Fel vid Sparning"),
                                 f"{QCoreApplication.translate('YtDlpGui', 'Kunde inte spara konfiguration:')}\n{e}")

    def load_gui_configuration(self):
        last_dir = Path(self.app_config.get_last_config_dir())
        file_path_str, _ = QFileDialog.getOpenFileName(self,
                                                   QCoreApplication.translate("YtDlpGui", "Ladda konfiguration"),
                                                   str(last_dir),
                                                   QCoreApplication.translate("YtDlpGui", "Konfigurationsfiler (*.json);;Alla filer (*)"))
        if not file_path_str:
            return

        file_path = Path(file_path_str)
        self.app_config.set_last_config_dir(str(file_path.parent))
        try:
            with file_path.open('r', encoding='utf-8') as f:
                config_data = json.load(f)
        except Exception as e:
            logger.error(f"Fel vid laddning av konfiguration från {file_path}: {e}", exc_info=True)
            QMessageBox.critical(self, QCoreApplication.translate("YtDlpGui", "Fel vid Laddning"),
                                 f"{QCoreApplication.translate('YtDlpGui', 'Kunde inte ladda konfiguration:')}\n{e}")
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
                 self.app_config.set_max_parallel_downloads(val) # Säkerställ att AppConfig också uppdateras

        self.status_bar.showMessage(f"{QCoreApplication.translate('YtDlpGui', 'Konfiguration laddad:')} {file_path.name}", 5000)
        logger.info(f"GUI-konfiguration laddad från: {file_path}")


    def import_urls_from_file(self):
        last_dir = Path(self.app_config.get_last_import_export_dir())
        file_path_str, _ = QFileDialog.getOpenFileName(self,
                                                   QCoreApplication.translate("YtDlpGui", "Importera URL:er från fil"),
                                                   str(last_dir),
                                                   QCoreApplication.translate("YtDlpGui", "Textfiler (*.txt);;Alla filer (*)"))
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
                self.status_bar.showMessage(f"{len(urls)} {QCoreApplication.translate('YtDlpGui', 'URL:er importerade från fil.')}", 5000)
                logger.info(f"{len(urls)} URL:er importerade från {file_path}")
            else:
                QMessageBox.information(self, QCoreApplication.translate("YtDlpGui", "Inga URL:er"), QCoreApplication.translate("YtDlpGui", "Filen innehöll inga giltiga URL:er."))
                logger.info(f"Inga URL:er hittades i {file_path} vid import.")
        except Exception as e:
            logger.error(f"Fel vid import av URL:er från {file_path}: {e}", exc_info=True)
            QMessageBox.critical(self, QCoreApplication.translate("YtDlpGui", "Fel vid import"), f"{QCoreApplication.translate('YtDlpGui', 'Kunde inte importera URL:er:')}\n{e}")

    def import_queue_from_file(self):
        last_dir = Path(self.app_config.get_last_import_export_dir())
        file_path_str, _ = QFileDialog.getOpenFileName(self,
                                                       QCoreApplication.translate("YtDlpGui", "Importera Kö från fil"),
                                                       str(last_dir),
                                                       QCoreApplication.translate("YtDlpGui", "Textfiler (*.txt);;Alla filer (*)"))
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
                            logger.warning(f"Fel vid tolkning av Args på rad {line_num} i {file_path}: {e}")
                            current_job_data['args_list'] = []
                    elif line.startswith("Added: "):
                        try:
                            current_job_data['added_time_str'] = line[len("Added: "):].strip()
                        except ValueError:
                             logger.warning(f"Kunde inte tolka 'Added' tid på rad {line_num} i {file_path}")
                    elif line.startswith("-----"):
                        if current_job_data and 'url' in current_job_data:
                            self._create_and_add_imported_job(current_job_data)
                            imported_jobs_count += 1
                        current_job_data = {}

                if current_job_data and 'url' in current_job_data:
                    self._create_and_add_imported_job(current_job_data)
                    imported_jobs_count += 1

            if imported_jobs_count > 0:
                self.status_bar.showMessage(f"{imported_jobs_count} {QCoreApplication.translate('YtDlpGui', 'jobb importerade från fil till kön.')}", 5000)
                logger.info(f"{imported_jobs_count} jobb importerade från {file_path} till kön.")
                self.job_manager.process_next_in_queue()
            else:
                QMessageBox.information(self, QCoreApplication.translate("YtDlpGui", "Inga jobb"), QCoreApplication.translate("YtDlpGui", "Filen innehöll inga giltiga jobb att importera."))
                logger.info(f"Inga jobb importerades från {file_path}.")
        except Exception as e:
            logger.error(f"Fel vid import av kö från {file_path}: {e}", exc_info=True)
            QMessageBox.critical(self, QCoreApplication.translate("YtDlpGui", "Fel vid import av kö"), f"{QCoreApplication.translate('YtDlpGui', 'Kunde inte importera kö:')}\n{e}")
        finally:
            self.job_manager.update_queue_table()
            self.update_gui_states()

    def _create_and_add_imported_job(self, job_data: dict):
        if not job_data.get('url'):
            logger.warning(f"Försökte importera jobb utan URL: {job_data}")
            return

        title = job_data.get('title', QCoreApplication.translate("YtDlpGui", "Okänd Titel (Importerad)"))
        args_list = job_data.get('args_list', [])
        output_path_str = job_data.get('output_path', self.settings_manager.output_path_edit.text().strip() or str(Path.cwd()))

        added_time_dt = None
        if 'added_time_str' in job_data:
            try:
                added_time_dt = datetime.datetime.strptime(job_data['added_time_str'], '%Y-%m-%d %H:%M:%S')
            except ValueError:
                logger.warning(f"Kunde inte tolka importerad tid '{job_data['added_time_str']}', använder aktuell tid.")

        job = DownloadJob(job_id=str(uuid.uuid4()),
                          url=job_data['url'],
                          args_list=args_list,
                          title=title,
                          output_path=output_path_str,
                          added_time=added_time_dt)
        self.job_manager.add_job_to_queue(job)
        logger.debug(f"Importerat jobb tillagt i kön: {job.id} - {job.title}")

    def export_job_list_to_file(self, job_list: list[DownloadJob], list_name: str):
        if not job_list:
            QMessageBox.information(self, QCoreApplication.translate("YtDlpGui", f"Tom {list_name}"), QCoreApplication.translate("YtDlpGui", f"{list_name.capitalize()} är tom. Inget att exportera."))
            return

        last_dir = Path(self.app_config.get_last_import_export_dir())
        default_filename = f"yt_dlp_gui_{list_name}_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
        file_path_str, _ = QFileDialog.getSaveFileName(self,
                                                       QCoreApplication.translate("YtDlpGui", f"Exportera {list_name}"),
                                                       str(last_dir / default_filename),
                                                       QCoreApplication.translate("YtDlpGui", "Textfiler (*.txt);;Alla filer (*)"))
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
                    if job.output_path: # output_path är nu ett Path-objekt
                         f.write(f"Output Path: {str(job.output_path)}\n")
                    f.write(f"Added: {job.added_time.strftime('%Y-%m-%d %H:%M:%S')}\n")
                    f.write(f"Args: {' '.join(shlex.quote(arg) for arg in job.args_list)}\n")
                    f.write("-" * 20 + "\n")
            self.status_bar.showMessage(f"{len(job_list)} {QCoreApplication.translate('YtDlpGui', 'jobb exporterade till')} {file_path.name}", 5000)
            logger.info(f"{len(job_list)} jobb exporterade från '{list_name}' till {file_path}")
        except Exception as e:
            logger.error(f"Fel vid export av {list_name} till {file_path}: {e}", exc_info=True)
            QMessageBox.critical(self, QCoreApplication.translate("YtDlpGui", "Fel vid export"), f"{QCoreApplication.translate('YtDlpGui', 'Kunde inte exportera')} {list_name}:\n{e}")


    def show_about_dialog(self):
        QMessageBox.about(self, QCoreApplication.translate("YtDlpGui", "Om YtDlpGUI"),
                          f"<p>{APP_NAME} v{APP_VERSION}</p>"
                          f"<p>{QCoreApplication.translate('YtDlpGui', 'Ett grafiskt användargränssnitt för yt-dlp.')}</p>"
                          f"<p>{QCoreApplication.translate('YtDlpGui', 'Denna applikation är fri programvara och kommer utan garantier.')}</p>"
                          f"<p>{QCoreApplication.translate('YtDlpGui', 'Besök yt-dlp på GitHub för mer information om det underliggande verktyget.')}</p>")

    def add_current_to_queue(self):
        urls_text = self.url_input.text().strip()
        if not urls_text:
            QMessageBox.warning(self, QCoreApplication.translate("YtDlpGui", "URL Saknas"),
                                QCoreApplication.translate("YtDlpGui", "Ange minst en URL att lägga till i kön."))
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
                                               QCoreApplication.translate("YtDlpGui", "URL i Arkiv"),
                                               QCoreApplication.translate("YtDlpGui",
                                                   f"URL:en '{url_str[:50]}...' verkar redan finnas i din arkivfil.\n"
                                                   "Vill du lägga till den i kön ändå?"),
                                               QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                               QMessageBox.StandardButton.No)
                if reply == QMessageBox.StandardButton.No:
                    skipped_due_to_archive +=1
                    logger.info(f"URL '{url_str}' hoppades över, fanns i arkivfilen: {archive_file}")
                    continue

            try:
                # Försök extrahera en vettig titel från URL:en
                parsed_url = QUrl(url_str)
                path_part = Path(parsed_url.path())
                title_candidate = path_part.name if path_part.name else QCoreApplication.translate("YtDlpGui", "Okänd URL")
                if not title_candidate and "://" in url_str: # Fallback om path är tom
                    title_candidate = url_str.split("://")[1].split("/")[0] # Domännamn
            except Exception:
                title_candidate = QCoreApplication.translate("YtDlpGui", "Okänd URL")


            job = DownloadJob(job_id=str(uuid.uuid4()),
                              url=url_str,
                              args_list=list(base_config_args), # Skapa en kopia
                              title=title_candidate,
                              output_path=output_path_str)
            self.job_manager.add_job_to_queue(job)
            added_jobs_count += 1
            logger.debug(f"Jobb tillagt i kön: {job.id} - {job.title} för URL: {url_str}")


        status_messages = []
        if added_jobs_count > 0:
            self.url_input.clear()
            status_messages.append(f"{added_jobs_count} {QCoreApplication.translate('YtDlpGui', 'jobb tillagda i kön.')}")
            self.job_manager.process_next_in_queue()
        if skipped_due_to_archive > 0:
            status_messages.append(f"{skipped_due_to_archive} {QCoreApplication.translate('YtDlpGui', 'URL:er hoppades över (fanns i arkiv).')}")

        if status_messages:
            self.status_bar.showMessage(" ".join(status_messages), 5000)
        elif not individual_urls:
             QMessageBox.information(self, QCoreApplication.translate("YtDlpGui", "Info"),
                                    QCoreApplication.translate("YtDlpGui", "Inga giltiga URL:er att lägga till."))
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
            self.stop_button.setText(QCoreApplication.translate("YtDlpGui", "Avbryt {0} Jobb").format(num_active_processes))
        elif is_direct_command_running:
            self.stop_button.setText(QCoreApplication.translate("YtDlpGui", "Avbryt Kommando"))
        else:
            self.stop_button.setText(QCoreApplication.translate("YtDlpGui", "Avbryt Alla Aktiva Jobb"))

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
            reply = QMessageBox.question(self, QCoreApplication.translate("YtDlpGui", "Bekräfta Stängning"),
                                         QCoreApplication.translate("YtDlpGui", "Processer körs. Avbryta och stänga?"),
                                         QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                         QMessageBox.StandardButton.No)
            if reply == QMessageBox.StandardButton.Yes:
                logger.info("Användaren valde att avbryta pågående processer och stänga.")
                self.job_manager.stop_all_active_processes(confirm=False)
                QTimer.singleShot(500, lambda: self.perform_close(event)) # Ge tid för processer att avslutas
                event.ignore()
            else:
                logger.info("Användaren valde att inte stänga applikationen p.g.a. pågående processer.")
                event.ignore()
        else:
            self.perform_close(event)

    def perform_close(self, event):
        logger.info("Applikationen stängs.")
        event.accept()


class SettingsManager:
    """Hanterar skapandet av inställningsflikar och argumentbyggande."""
    def __init__(self, settings_tabs_widget: QTabWidget, main_window: YtDlpGui, app_config: AppConfig, job_manager):
        self.tabs_widget = settings_tabs_widget
        self.main_window = main_window
        self.app_config = app_config
        self.job_manager = job_manager # job_manager skickas med men används inte direkt här, kan tas bort om onödigt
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
        if widget.objectName(): # Säkerställ att widgeten har ett objectName för att kunna sparas/laddas
            self._all_configurable_widgets.append(widget)

    def get_all_configurable_widgets(self) -> list[QWidget]:
        return self._all_configurable_widgets

    def _create_general_files_tab(self):
        tab = QWidget()
        layout = QFormLayout()
        self._configure_form_layout(layout)
        tab.setLayout(layout)
        self.tabs_widget.addTab(tab, QCoreApplication.translate("SettingsManager", "Allmänt & Fil"))

        # Filsystem & Sökvägar
        fs_group = QGroupBox(QCoreApplication.translate("SettingsManager", "Filsystem & Sökvägar"))
        fs_layout = QFormLayout(fs_group)
        self._configure_form_layout(fs_layout)

        output_path_layout = QHBoxLayout()
        output_path_layout.setSpacing(4)
        self.output_path_edit = QLineEdit(str(Path.cwd())) # Standard till aktuell mapp
        self.output_path_edit.setObjectName("output_path_edit_ytdlp")
        self.output_path_edit.setPlaceholderText(QCoreApplication.translate("SettingsManager", "Lämna tomt för aktuell mapp"))
        self.output_path_edit.setToolTip(QCoreApplication.translate("SettingsManager", "Mappen där nedladdade filer kommer att sparas.\nOm inget anges används programmets nuvarande arbetskatalog."))
        self._add_configurable_widget(self.output_path_edit)
        browse_button = QPushButton(QCoreApplication.translate("SettingsManager", "Bläddra..."))
        browse_button.clicked.connect(self._browse_output_path)
        output_path_layout.addWidget(self.output_path_edit)
        output_path_layout.addWidget(browse_button)
        fs_layout.addRow(QCoreApplication.translate("SettingsManager", "Spara till mapp (-P):"), output_path_layout)

        self.output_template_edit = QLineEdit()
        self.output_template_edit.setObjectName("output_template_edit_ytdlp")
        self.output_template_edit.setPlaceholderText("%(title)s [%(id)s].%(ext)s")
        self.output_template_edit.setToolTip(
            QCoreApplication.translate("SettingsManager", "Mall för hur filnamn ska genereras.\nExempel:\n  %(title)s, %(id)s, %(uploader)s, %(upload_date)s, %(playlist_title)s, %(playlist_index)s, %(ext)s")
        )
        self._add_configurable_widget(self.output_template_edit)
        fs_layout.addRow(QCoreApplication.translate("SettingsManager", "Filnamnsmall (-o):"), self.output_template_edit)

        # ... (resten av _create_general_files_tab oförändrad förutom _add_configurable_widget)
        overwrite_layout = QHBoxLayout()
        overwrite_layout.setSpacing(6)
        self.no_overwrites_check = QCheckBox(QCoreApplication.translate("SettingsManager", "Skriv ej över (-w)"))
        self.no_overwrites_check.setObjectName("no_overwrites_check_ytdlp")
        self._add_configurable_widget(self.no_overwrites_check)
        self.force_overwrites_check = QCheckBox(QCoreApplication.translate("SettingsManager", "Tvinga överskrivning (--force-overwrites)"))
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
        fs_layout.addRow(QCoreApplication.translate("SettingsManager", "Överskrivning:"), overwrite_layout)

        self.continue_check = QCheckBox(QCoreApplication.translate("SettingsManager", "Återuppta (-c, standard)"))
        self.continue_check.setObjectName("continue_check_ytdlp")
        self.continue_check.setChecked(True)
        self._add_configurable_widget(self.continue_check)
        fs_layout.addRow(self.continue_check)

        self.write_info_check = QCheckBox(QCoreApplication.translate("SettingsManager", "Spara metadata (.info.json)"))
        self.write_info_check.setObjectName("write_info_check_ytdlp")
        self._add_configurable_widget(self.write_info_check)
        fs_layout.addRow(self.write_info_check)

        self.write_thumb_check = QCheckBox(QCoreApplication.translate("SettingsManager", "Spara miniatyrbild"))
        self.write_thumb_check.setObjectName("write_thumb_check_ytdlp")
        self._add_configurable_widget(self.write_thumb_check)
        fs_layout.addRow(self.write_thumb_check)

        self.write_description_check = QCheckBox(QCoreApplication.translate("SettingsManager", "Spara beskrivning (.description)"))
        self.write_description_check.setObjectName("write_description_check_ytdlp")
        self._add_configurable_widget(self.write_description_check)
        fs_layout.addRow(self.write_description_check)
        layout.addRow(fs_group)

        general_group = QGroupBox(QCoreApplication.translate("SettingsManager", "Felhantering & Arkiv"))
        general_layout = QFormLayout(general_group)
        self._configure_form_layout(general_layout)
        # ... (resten av widgets här med _add_configurable_widget)
        self.ignore_errors_check = QCheckBox(QCoreApplication.translate("SettingsManager", "Ignorera fel (-i)"))
        self.ignore_errors_check.setObjectName("ignore_errors_check_ytdlp")
        self._add_configurable_widget(self.ignore_errors_check)
        self.abort_on_error_check = QCheckBox(QCoreApplication.translate("SettingsManager", "Avbryt vid fel (--abort-on-error)"))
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
        general_layout.addRow(QCoreApplication.translate("SettingsManager", "Felhantering:"), error_hl)

        archive_layout = QHBoxLayout()
        archive_layout.setSpacing(4)
        self.download_archive_edit = QLineEdit()
        self.download_archive_edit.setObjectName("download_archive_edit_ytdlp")
        self._add_configurable_widget(self.download_archive_edit)
        archive_browse_button = QPushButton(QCoreApplication.translate("SettingsManager", "Bläddra..."))
        archive_browse_button.clicked.connect(lambda: self._select_file_for_lineedit(self.download_archive_edit, QCoreApplication.translate("SettingsManager", "Välj arkivfil")))
        archive_layout.addWidget(self.download_archive_edit)
        archive_layout.addWidget(archive_browse_button)
        general_layout.addRow(QCoreApplication.translate("SettingsManager", "Nedladdningsarkiv:"), archive_layout)
        layout.addRow(general_group)


        verbosity_group = QGroupBox(QCoreApplication.translate("SettingsManager", "Detaljnivå & Simulering"))
        verb_layout = QFormLayout(verbosity_group)
        self._configure_form_layout(verb_layout)
        # ... (resten av widgets här med _add_configurable_widget)
        self.quiet_check = QCheckBox(QCoreApplication.translate("SettingsManager", "Tyst läge (-q)"))
        self.quiet_check.setObjectName("quiet_check_ytdlp")
        self._add_configurable_widget(self.quiet_check)
        self.verbose_check = QCheckBox(QCoreApplication.translate("SettingsManager", "Utförlig output (-v)"))
        self.verbose_check.setObjectName("verbose_check_ytdlp")
        self._add_configurable_widget(self.verbose_check)
        verb_hl1 = QHBoxLayout()
        verb_hl1.addWidget(self.quiet_check)
        verb_hl1.addWidget(self.verbose_check)
        verb_hl1.addStretch()
        verb_layout.addRow(verb_hl1)

        self.simulate_check = QCheckBox(QCoreApplication.translate("SettingsManager", "Simulera (-s)"))
        self.simulate_check.setObjectName("simulate_check_ytdlp")
        self._add_configurable_widget(self.simulate_check)
        self.no_progress_check = QCheckBox(QCoreApplication.translate("SettingsManager", "Ingen progressbar (--no-progress)"))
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
        self.tabs_widget.addTab(tab, QCoreApplication.translate("SettingsManager", "Videoformat"))

        self.format_edit = QLineEdit()
        self.format_edit.setObjectName("format_edit_ytdlp")
        self.format_edit.setPlaceholderText(QCoreApplication.translate("SettingsManager", "t.ex. bv*+ba/b, 22, best[height<=720]"))
        self._add_configurable_widget(self.format_edit)
        layout.addRow(QCoreApplication.translate("SettingsManager", "Formatval (-f/-S):"), self.format_edit)

        merge_layout = QHBoxLayout()
        merge_layout.setSpacing(6)
        self.merge_output_format_label = QLabel(QCoreApplication.translate("SettingsManager", "Slå ihop till format:"))
        self.merge_output_format_combo = QComboBox()
        self.merge_output_format_combo.setObjectName("merge_output_format_combo_ytdlp")
        self.merge_output_format_combo.addItems([QCoreApplication.translate("SettingsManager", "(Standard)"), "mkv", "mp4", "webm", "mov", "avi", "flv"])
        self._add_configurable_widget(self.merge_output_format_combo)
        merge_layout.addWidget(self.merge_output_format_label)
        merge_layout.addWidget(self.merge_output_format_combo)
        merge_layout.addStretch()
        layout.addRow(merge_layout)

        self.prefer_free_formats_check = QCheckBox(QCoreApplication.translate("SettingsManager", "Föredra fria format"))
        self.prefer_free_formats_check.setObjectName("prefer_free_formats_check_ytdlp")
        self._add_configurable_widget(self.prefer_free_formats_check)
        layout.addRow(self.prefer_free_formats_check)

    def _create_download_network_tab(self):
        tab = QWidget()
        layout = QFormLayout()
        self._configure_form_layout(layout)
        tab.setLayout(layout)
        self.tabs_widget.addTab(tab, QCoreApplication.translate("SettingsManager", "Nedladdning & Nätverk"))

        dl_group = QGroupBox(QCoreApplication.translate("SettingsManager", "Nedladdningsalternativ"))
        dl_layout = QFormLayout(dl_group)
        self._configure_form_layout(dl_layout)
        self.concurrent_fragments_spinbox = QSpinBox()
        self.concurrent_fragments_spinbox.setObjectName("concurrent_fragments_spinbox_ytdlp")
        self.concurrent_fragments_spinbox.setMinimum(1); self.concurrent_fragments_spinbox.setMaximum(16); self.concurrent_fragments_spinbox.setValue(1)
        self._add_configurable_widget(self.concurrent_fragments_spinbox)
        dl_layout.addRow(QCoreApplication.translate("SettingsManager", "Samtidiga fragment (-N):"), self.concurrent_fragments_spinbox)

        self.limit_rate_edit = QLineEdit()
        self.limit_rate_edit.setObjectName("limit_rate_edit_ytdlp")
        self._add_configurable_widget(self.limit_rate_edit)
        dl_layout.addRow(QCoreApplication.translate("SettingsManager", "Hastighetsgräns (-r):"), self.limit_rate_edit)

        self.retries_edit = QLineEdit("10")
        self.retries_edit.setObjectName("retries_edit_ytdlp")
        self._add_configurable_widget(self.retries_edit)
        dl_layout.addRow(QCoreApplication.translate("SettingsManager", "Antal försök (-R):"), self.retries_edit)
        layout.addRow(dl_group)

        net_group = QGroupBox(QCoreApplication.translate("SettingsManager", "Nätverksalternativ"))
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
        net_layout.addRow(QCoreApplication.translate("SettingsManager", "Källadress:"), self.source_address_edit)

        self.ipv4_check_ytdlp = QCheckBox(QCoreApplication.translate("SettingsManager", "Tvinga IPv4 (-4)"))
        self.ipv4_check_ytdlp.setObjectName("ipv4_check_ytdlp")
        self._add_configurable_widget(self.ipv4_check_ytdlp)
        self.ipv6_check_ytdlp = QCheckBox(QCoreApplication.translate("SettingsManager", "Tvinga IPv6 (-6)"))
        self.ipv6_check_ytdlp.setObjectName("ipv6_check_ytdlp")
        self._add_configurable_widget(self.ipv6_check_ytdlp)
        self.ip_protocol_group_ytdlp = QButtonGroup(self.main_window) # parent
        self.ip_protocol_group_ytdlp.setExclusive(True)
        self.ip_protocol_group_ytdlp.addButton(self.ipv4_check_ytdlp)
        self.ip_protocol_group_ytdlp.addButton(self.ipv6_check_ytdlp)
        ip_layout = QHBoxLayout(); ip_layout.setSpacing(6)
        ip_layout.addWidget(self.ipv4_check_ytdlp); ip_layout.addWidget(self.ipv6_check_ytdlp); ip_layout.addStretch()
        net_layout.addRow(QCoreApplication.translate("SettingsManager", "IP Protokoll:"), ip_layout)
        layout.addRow(net_group)

        parallel_group = QGroupBox(QCoreApplication.translate("SettingsManager", "Parallella Nedladdningar"))
        parallel_layout = QFormLayout(parallel_group)
        self._configure_form_layout(parallel_layout)
        self.max_parallel_downloads_spinbox_ytdlp = QSpinBox()
        self.max_parallel_downloads_spinbox_ytdlp.setObjectName("max_parallel_downloads_spinbox_ytdlp")
        self.max_parallel_downloads_spinbox_ytdlp.setMinimum(1); self.max_parallel_downloads_spinbox_ytdlp.setMaximum(10)
        self.max_parallel_downloads_spinbox_ytdlp.setValue(self.app_config.get_max_parallel_downloads())
        self.max_parallel_downloads_spinbox_ytdlp.valueChanged.connect(self.app_config.set_max_parallel_downloads)
        self.max_parallel_downloads_spinbox_ytdlp.valueChanged.connect(self.job_manager.process_next_in_queue) # Anslut till JobManager
        self._add_configurable_widget(self.max_parallel_downloads_spinbox_ytdlp)
        parallel_layout.addRow(QCoreApplication.translate("SettingsManager", "Max samtidiga jobb:"), self.max_parallel_downloads_spinbox_ytdlp)
        layout.addRow(parallel_group)

    def _create_subtitle_tab(self):
        tab = QWidget()
        v_layout = QVBoxLayout(); v_layout.setSpacing(4); v_layout.setContentsMargins(6, 6, 6, 6)
        tab.setLayout(v_layout)
        self.tabs_widget.addTab(tab, QCoreApplication.translate("SettingsManager", "Undertexter"))

        self.write_subs_check_ytdlp = QCheckBox(QCoreApplication.translate("SettingsManager", "Ladda ner undertexter (--write-subs)"))
        self.write_subs_check_ytdlp.setObjectName("write_subs_check_ytdlp")
        self._add_configurable_widget(self.write_subs_check_ytdlp)
        self.write_auto_subs_check_ytdlp = QCheckBox(QCoreApplication.translate("SettingsManager", "Ladda ner auto-genererade (--write-auto-subs)"))
        self.write_auto_subs_check_ytdlp.setObjectName("write_auto_subs_check_ytdlp")
        self._add_configurable_widget(self.write_auto_subs_check_ytdlp)
        subs_toggle_layout = QHBoxLayout(); subs_toggle_layout.setSpacing(6)
        subs_toggle_layout.addWidget(self.write_subs_check_ytdlp); subs_toggle_layout.addWidget(self.write_auto_subs_check_ytdlp); subs_toggle_layout.addStretch()
        v_layout.addLayout(subs_toggle_layout)

        self.list_subs_button_ytdlp = QPushButton(QCoreApplication.translate("SettingsManager", "Lista tillgängliga undertexter (--list-subs)"))
        self.list_subs_button_ytdlp.setObjectName("list_subs_button_ytdlp")
        self.list_subs_button_ytdlp.clicked.connect(lambda: self.job_manager.run_direct_action(['--list-subs'], QCoreApplication.translate("SettingsManager", "Listar undertexter...")))
        # _add_configurable_widget(self.list_subs_button_ytdlp) # Detta är en knapp, inte en inställning som sparas
        v_layout.addWidget(self.list_subs_button_ytdlp)


        sub_options_layout = QFormLayout()
        self._configure_form_layout(sub_options_layout)
        self.sub_langs_edit_ytdlp = QLineEdit()
        self.sub_langs_edit_ytdlp.setObjectName("sub_langs_edit_ytdlp")
        self._add_configurable_widget(self.sub_langs_edit_ytdlp)
        sub_options_layout.addRow(QCoreApplication.translate("SettingsManager", "Språk (--sub-langs):"), self.sub_langs_edit_ytdlp)

        self.sub_format_edit_ytdlp = QLineEdit("best")
        self.sub_format_edit_ytdlp.setObjectName("sub_format_edit_ytdlp")
        self._add_configurable_widget(self.sub_format_edit_ytdlp)
        sub_options_layout.addRow(QCoreApplication.translate("SettingsManager", "Format (--sub-format):"), self.sub_format_edit_ytdlp)
        v_layout.addLayout(sub_options_layout)

        self.embed_subs_check_ytdlp = QCheckBox(QCoreApplication.translate("SettingsManager", "Bädda in undertexter (--embed-subs)"))
        self.embed_subs_check_ytdlp.setObjectName("embed_subs_check_ytdlp")
        self._add_configurable_widget(self.embed_subs_check_ytdlp)
        v_layout.addWidget(self.embed_subs_check_ytdlp)
        v_layout.addStretch()

    def _create_postprocessing_auth_tab(self):
        tab = QWidget()
        layout = QFormLayout()
        self._configure_form_layout(layout)
        tab.setLayout(layout)
        self.tabs_widget.addTab(tab, QCoreApplication.translate("SettingsManager", "Efterbehandling & Autentisering"))

        pp_group = QGroupBox(QCoreApplication.translate("SettingsManager", "Efterbehandling"))
        pp_layout = QFormLayout(pp_group)
        self._configure_form_layout(pp_layout)
        self.extract_audio_check_ytdlp = QCheckBox(QCoreApplication.translate("SettingsManager", "Extrahera endast ljud (-x)"))
        self.extract_audio_check_ytdlp.setObjectName("extract_audio_check_ytdlp")
        self._add_configurable_widget(self.extract_audio_check_ytdlp)
        self.extract_audio_check_ytdlp.stateChanged.connect(self._toggle_audio_options)
        pp_layout.addRow(self.extract_audio_check_ytdlp)

        self.audio_format_combo_ytdlp = QComboBox()
        self.audio_format_combo_ytdlp.setObjectName("audio_format_combo_ytdlp")
        self.audio_format_combo_ytdlp.addItems(["best", "aac", "flac", "mp3", "m4a", "opus", "vorbis", "wav"])
        self.audio_format_combo_ytdlp.setEnabled(False)
        self._add_configurable_widget(self.audio_format_combo_ytdlp)
        pp_layout.addRow(QCoreApplication.translate("SettingsManager", "Ljudformat (--audio-format):"), self.audio_format_combo_ytdlp)

        self.audio_quality_edit_ytdlp = QLineEdit("5")
        self.audio_quality_edit_ytdlp.setObjectName("audio_quality_edit_ytdlp")
        self.audio_quality_edit_ytdlp.setEnabled(False)
        self._add_configurable_widget(self.audio_quality_edit_ytdlp)
        pp_layout.addRow(QCoreApplication.translate("SettingsManager", "Ljudkvalitet (--audio-quality):"), self.audio_quality_edit_ytdlp)

        self.remux_video_edit = QLineEdit()
        self.remux_video_edit.setObjectName("remux_video_edit_ytdlp")
        self._add_configurable_widget(self.remux_video_edit)
        pp_layout.addRow(QCoreApplication.translate("SettingsManager", "Remuxa video (--remux-video):"), self.remux_video_edit)

        self.recode_video_edit = QLineEdit()
        self.recode_video_edit.setObjectName("recode_video_edit_ytdlp")
        self._add_configurable_widget(self.recode_video_edit)
        pp_layout.addRow(QCoreApplication.translate("SettingsManager", "Omkoda video (--recode-video):"), self.recode_video_edit)

        self.keep_video_check_ytdlp = QCheckBox(QCoreApplication.translate("SettingsManager", "Behåll videofil (-k)"))
        self.keep_video_check_ytdlp.setObjectName("keep_video_check_ytdlp")
        self.keep_video_check_ytdlp.setEnabled(False)
        self._add_configurable_widget(self.keep_video_check_ytdlp)
        pp_layout.addRow(self.keep_video_check_ytdlp)

        embed_layout = QHBoxLayout(); embed_layout.setSpacing(6)
        self.embed_metadata_check = QCheckBox(QCoreApplication.translate("SettingsManager", "Bädda in metadata"))
        self.embed_metadata_check.setObjectName("embed_metadata_check_ytdlp")
        self._add_configurable_widget(self.embed_metadata_check)
        embed_layout.addWidget(self.embed_metadata_check)
        self.embed_chapters_check = QCheckBox(QCoreApplication.translate("SettingsManager", "Bädda in kapitel"))
        self.embed_chapters_check.setObjectName("embed_chapters_check_ytdlp")
        self._add_configurable_widget(self.embed_chapters_check)
        embed_layout.addWidget(self.embed_chapters_check); embed_layout.addStretch()
        pp_layout.addRow(embed_layout)
        layout.addRow(pp_group)

        auth_group = QGroupBox(QCoreApplication.translate("SettingsManager", "Autentisering"))
        auth_layout = QFormLayout(auth_group)
        self._configure_form_layout(auth_layout)
        self.username_edit_ytdlp = QLineEdit()
        self.username_edit_ytdlp.setObjectName("username_edit_ytdlp")
        self._add_configurable_widget(self.username_edit_ytdlp)
        auth_layout.addRow(QCoreApplication.translate("SettingsManager", "Användarnamn (-u):"), self.username_edit_ytdlp)

        self.password_edit_ytdlp = QLineEdit()
        self.password_edit_ytdlp.setObjectName("password_edit_ytdlp")
        self.password_edit_ytdlp.setEchoMode(QLineEdit.EchoMode.Password)
        self._add_configurable_widget(self.password_edit_ytdlp)
        auth_layout.addRow(QCoreApplication.translate("SettingsManager", "Lösenord (-p):"), self.password_edit_ytdlp)

        self.netrc_check_ytdlp = QCheckBox(QCoreApplication.translate("SettingsManager", "Använd .netrc (-n)"))
        self.netrc_check_ytdlp.setObjectName("netrc_check_ytdlp")
        self._add_configurable_widget(self.netrc_check_ytdlp)
        auth_layout.addRow(self.netrc_check_ytdlp)

        cookie_layout = QHBoxLayout(); cookie_layout.setSpacing(4)
        self.cookies_file_edit_ytdlp = QLineEdit()
        self.cookies_file_edit_ytdlp.setObjectName("cookies_file_edit_ytdlp")
        self._add_configurable_widget(self.cookies_file_edit_ytdlp)
        cookie_button = QPushButton(QCoreApplication.translate("SettingsManager", "Bläddra..."))
        cookie_button.clicked.connect(lambda: self._select_file_for_lineedit(self.cookies_file_edit_ytdlp, QCoreApplication.translate("SettingsManager", "Välj cookie-fil")))
        cookie_layout.addWidget(self.cookies_file_edit_ytdlp); cookie_layout.addWidget(cookie_button)
        auth_layout.addRow(QCoreApplication.translate("SettingsManager", "Cookie-fil (--cookies):"), cookie_layout)
        layout.addRow(auth_group)


    def _toggle_audio_options(self, state):
        is_checked = (state == Qt.CheckState.Checked.value)
        self.audio_format_combo_ytdlp.setEnabled(is_checked)
        self.audio_quality_edit_ytdlp.setEnabled(is_checked)
        self.keep_video_check_ytdlp.setEnabled(is_checked)

    def _browse_output_path(self):
        current_path = self.output_path_edit.text() or str(Path.cwd())
        directory = QFileDialog.getExistingDirectory(self.main_window,
                                                     QCoreApplication.translate("SettingsManager", "Välj mapp att spara i"),
                                                     current_path) # QFileDialog hanterar Path-objekt eller strängar
        if directory:
            self.output_path_edit.setText(directory)

    def _select_file_for_lineedit(self, line_edit_widget: QLineEdit, dialog_title: str = "Välj fil"):
        current_path_str = line_edit_widget.text()
        start_dir = str(Path(current_path_str).parent) if current_path_str and (Path(current_path_str).is_file() or Path(current_path_str).is_dir()) else str(Path.cwd())

        file_name, _ = QFileDialog.getOpenFileName(self.main_window,
                                                   dialog_title,
                                                   start_dir,
                                                   QCoreApplication.translate("SettingsManager", "Alla filer (*);;Textfiler (*.txt)"))
        if file_name:
            line_edit_widget.setText(file_name)

    # --- Start refaktorering av build_current_config_args ---
    def _add_filesystem_args(self, args: list[str]):
        if self.output_path_edit.text().strip(): args.extend(["-P", self.output_path_edit.text().strip()])
        if self.output_template_edit.text().strip(): args.extend(["-o", self.output_template_edit.text().strip()])
        if self.no_overwrites_check.isChecked(): args.append("-w")
        elif self.force_overwrites_check.isChecked(): args.append("--force-overwrites")
        if not self.continue_check.isChecked(): args.append("--no-continue") # yt-dlp är -c som standard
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
        if self.merge_output_format_combo.currentIndex() > 0: # Index 0 är "(Standard)"
            args.extend(["--merge-output-format", current_merge_format.lower()])
        if self.prefer_free_formats_check.isChecked(): args.append("--prefer-free-formats")

    def _add_download_network_args(self, args: list[str]):
        if self.concurrent_fragments_spinbox.value() > 1: args.extend(["-N", str(self.concurrent_fragments_spinbox.value())])
        if self.limit_rate_edit.text().strip(): args.extend(["-r", self.limit_rate_edit.text().strip()])
        if self.retries_edit.text().strip().lower() != "10": args.extend(["-R", self.retries_edit.text().strip()]) # yt-dlp default är 10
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
            if current_audio_quality and current_audio_quality != "5": args.extend(["--audio-quality", current_audio_quality]) # yt-dlp default är 5
            if self.keep_video_check_ytdlp.isChecked(): args.append("-k")
        if self.remux_video_edit.text().strip(): args.extend(["--remux-video", self.remux_video_edit.text().strip()])
        if self.recode_video_edit.text().strip(): args.extend(["--recode-video", self.recode_video_edit.text().strip()])
        if self.embed_metadata_check.isChecked(): args.append("--embed-metadata")
        if self.embed_chapters_check.isChecked(): args.append("--embed-chapters")

    def _add_authentication_args(self, args: list[str]):
        if self.username_edit_ytdlp.text().strip(): args.extend(["-u", self.username_edit_ytdlp.text().strip()])
        if self.password_edit_ytdlp.text(): args.extend(["-p", self.password_edit_ytdlp.text()]) # Lösenord kan vara tomt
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

        # Ta bort argument som inte är relevanta för listningslägen
        if list_formats_mode or list_subs_mode:
            flags_with_params_to_remove = { # Flaggor som tar ett efterföljande argument
                '-o', '-P', '--merge-output-format', '--remux-video', '--recode-video',
                '--download-archive', '--audio-format', '--audio-quality',
                '--sub-langs', '--sub-format', '--cookies',
                # Nätverksargument som kan påverka listning (t.ex. proxy) behålls oftast
            }
            simple_flags_to_remove = { # Flaggor utan efterföljande argument
                '-x', '-k', '--write-thumbnail', '--write-description', '--write-info-json',
                '--embed-subs', '--embed-metadata', '--embed-chapters',
                '--no-continue', '-w', '--force-overwrites',
            }

            new_args = []
            i = 0
            while i < len(args):
                arg = args[i]
                if arg in flags_with_params_to_remove:
                    i += 1 # Hoppa över flaggan och dess parameter
                elif arg in simple_flags_to_remove:
                    pass # Hoppa bara över flaggan
                else:
                    new_args.append(arg)
                i += 1
            args = new_args

            # Säkerställ att listningsflaggan finns
            if list_formats_mode and "-F" not in args: args.append("-F")
            if list_subs_mode and "--list-subs" not in args: args.append("--list-subs")
        return args
    # --- Slut refaktorering av build_current_config_args ---


class JobManager:
    """Hanterar nedladdningsjobb, processer och output."""

    STATUS_DISPLAY_MAP = {
        STATUS_WAITING: QCoreApplication.translate("DownloadJob", "Väntar"),
        STATUS_STARTING: QCoreApplication.translate("DownloadJob", "Startar..."),
        STATUS_RUNNING: QCoreApplication.translate("DownloadJob", "Körs"),
        STATUS_COMPLETED: QCoreApplication.translate("DownloadJob", "Klar"),
        STATUS_CANCELLED: QCoreApplication.translate("DownloadJob", "Avbruten"),
        STATUS_CANCELLING: QCoreApplication.translate("DownloadJob", "Avbryter..."),
        STATUS_ERROR_STARTFAIL: QCoreApplication.translate("DownloadJob", "Fel (Startfel)"),
        STATUS_ERROR_EXCEPTION: QCoreApplication.translate("DownloadJob", "Fel (Exception)"),
        STATUS_ERROR_CRASH: QCoreApplication.translate("DownloadJob", "Fel (Krasch)"),
        STATUS_ERROR_PROCESS: QCoreApplication.translate("DownloadJob", "Fel (Process)"),
        STATUS_ERROR_YTDLP: QCoreApplication.translate("DownloadJob", "Fel (yt-dlp)"),
        STATUS_ALREADY_DOWNLOADED: QCoreApplication.translate("DownloadJob", "Redan nedladdad"),
        STATUS_MERGING: QCoreApplication.translate("DownloadJob", "Sammanfogar..."),
        STATUS_POSTPROCESSING: QCoreApplication.translate("DownloadJob", "Efterbehandlar..."),
    }

    def get_display_status(self, job: DownloadJob) -> str:
        internal_status = job.status
        if internal_status == STATUS_POSTPROCESSING and job.postprocessor_name:
            return QCoreApplication.translate("DownloadJob", "Efterbehandlar ({0})...").format(job.postprocessor_name)
        return self.STATUS_DISPLAY_MAP.get(internal_status, internal_status)


    def __init__(self, main_window: YtDlpGui, app_config: AppConfig):
        self.main_window = main_window
        self.app_config = app_config
        self.download_queue: list[DownloadJob] = []
        self.download_history: list[DownloadJob] = []
        self.active_processes_jobs: dict[QProcess, str] = {} # process_obj -> job_id
        self.direct_command_process: QProcess | None = None

        # Förkompilerade regex för prestanda
        self.yt_dlp_percentage_regex = re.compile(r"\[download\]\s*([\d\.]+)\s*%")
        self.yt_dlp_fragment_regex = re.compile(r"\[fragment\s+(\d+)/(\d+)\]")
        self.generic_segment_regex = re.compile(r"^\s*\[\s*(\d+)\s*/\s*(\d+)\s*\]") # För allmänna segment som [ 1/10 ]
        self.destination_regex = re.compile(r"\[download\] Destination:\s*(.+)")
        self.already_downloaded_regex = re.compile(r"\[download\]\s*(.+?)\s*has already been downloaded")
        self.merging_into_regex = re.compile(r"\[(?:Merger|FixupM3u8)\] Merging formats into \"(.+?)\"") # Lade till FixupM3u8
        self.postprocessor_regex = re.compile(r"\[(\w+)\] Destination: (.+)") # T.ex. [ffmpeg] Destination: ...
        self.info_outfile_regex = re.compile(r"\[info\] Writing video metadata as JSON to: (.+)")
        self.yt_dlp_title_regex = re.compile(r"\[info\]\s*(?:Resolving|Extracting)\s*URL:\s*(.+)") # Försöker fånga initial titel
        self.downloading_webpage_regex = re.compile(r"\[download\] Downloading item \d+ of \d+: (.+)") # För spellistor
        self.youtube_id_regex = re.compile(r"(?:youtube\.com/(?:watch\?v=|embed/|shorts/)|youtu\.be/)([a-zA-Z0-9_-]{11})")


    def _extract_video_id(self, url: str) -> str | None:
        """Försöker extrahera ett video-ID från en URL. Fokuserar på YouTube men med en fallback."""
        match = self.youtube_id_regex.search(url)
        if match:
            return match.group(1)
        try:
            # Generisk fallback: försök ta sista delen av sökvägen om den ser ut som ett ID
            parsed_url = QUrl(url)
            path_segments = Path(parsed_url.path()).parts
            if path_segments:
                last_segment = path_segments[-1]
                # Heuristik: 8-15 tecken, alfanumerisk med bindestreck/understreck
                if 8 <= len(last_segment) <= 15 and re.fullmatch(r"[a-zA-Z0-9_-]+", last_segment):
                    return last_segment
        except Exception as e:
            logger.debug(f"Kunde inte extrahera generiskt ID från URL '{url}': {e}")
        return None

    def is_url_in_archive(self, url: str, archive_file_path: Path) -> bool:
        if not archive_file_path.exists():
            return False

        video_id_to_check = self._extract_video_id(url)
        # Om vi inte kan få ett ID, kan vi inte säkert kolla arkivet på detta sätt.
        # yt-dlp kommer fortfarande att hantera det korrekt med --download-archive.
        if not video_id_to_check:
            logger.debug(f"Kunde inte extrahera video-ID från URL '{url}' för arkivkontroll.")
            return False
        try:
            with archive_file_path.open('r', encoding='utf-8') as f:
                for line in f:
                    # yt-dlp arkivformat är oftast "extractor_key video_id"
                    parts = line.strip().split(maxsplit=1)
                    if len(parts) == 2:
                        archive_video_id = parts[1]
                        if video_id_to_check == archive_video_id:
                            return True
                    elif video_id_to_check in line: # Fallback om formatet är oväntat men ID:t finns
                        logger.debug(f"Video ID '{video_id_to_check}' hittades via fallback i arkivrad: {line.strip()}")
                        return True
        except Exception as e:
            logger.error(f"Fel vid läsning av arkivfil {archive_file_path}: {e}", exc_info=True)
            return False # Om vi inte kan läsa filen, anta att URL:en inte finns
        return False


    def add_job_to_queue(self, job: DownloadJob):
        self.download_queue.append(job)
        self.update_queue_table()
        logger.info(f"Jobb {job.id} tillagt i kön: {job.title}")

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
            logger.debug("Direktkommando körs, väntar med att starta nästa jobb i kön.")
            self.main_window.update_gui_states()
            return

        max_allowed = self.app_config.get_max_parallel_downloads()
        while len(self.active_processes_jobs) < max_allowed:
            job_to_process = next((job for job in self.download_queue if job.status == STATUS_WAITING), None)
            if not job_to_process:
                break # Inga fler jobb som väntar

            job_to_process.status = STATUS_STARTING
            self.update_queue_table_specific_row(job_to_process)

            new_process = QProcess(self.main_window) # Sätt parent för automatisk cleanup
            job_to_process.process = new_process
            self.active_processes_jobs[new_process] = job_to_process.id

            # Anslut signaler
            new_process.readyReadStandardOutput.connect(lambda p=new_process: self._handle_stdout(p))
            new_process.readyReadStandardError.connect(lambda p=new_process: self._handle_stderr(p))
            new_process.finished.connect(lambda exitCode, exitStatus, p=new_process: self._process_finished(p, exitCode, exitStatus))
            new_process.errorOccurred.connect(lambda error, p=new_process: self._process_error(p, error))

            job_to_process.log = "" # Återställ individuell logg för jobbet
            job_to_process.progress = 0

            ytdlp_executable = self.app_config.get_ytdlp_path()
            # Bygg hela kommandosträngen för loggning och potentiell felsökning
            job_to_process.full_command_args = [ytdlp_executable] + job_to_process.args_list + [job_to_process.url]
            command_str_display = f"{shlex.quote(ytdlp_executable)} {' '.join(shlex.quote(arg) for arg in job_to_process.args_list)} {shlex.quote(job_to_process.url)}"

            logger.info(f"Startar jobb ID: {job_to_process.id[-6:]} - {job_to_process.title}")
            logger.debug(f"Kommando: {command_str_display}")
            self.main_window.status_bar.showMessage(f"{QCoreApplication.translate('JobManager', 'Startar:')} {job_to_process.title}...")

            try:
                new_process.start(ytdlp_executable, job_to_process.args_list + [job_to_process.url])
                if new_process.waitForStarted(3000): # Vänta max 3 sekunder på att processen startar
                    job_to_process.status = STATUS_RUNNING
                    job_to_process.pid = new_process.processId()
                    logger.debug(f"Jobb {job_to_process.id} startat med PID {job_to_process.pid}")
                else:
                    job_to_process.status = STATUS_ERROR_STARTFAIL
                    error_msg = QCoreApplication.translate('JobManager', 'FEL: Processen misslyckades att starta (timeout).')
                    job_to_process.log += f"\n{error_msg}"
                    logger.error(f"Jobb {job_to_process.id} misslyckades att starta (timeout). Kommando: {command_str_display}")
                    self._process_finished(new_process, -1, QProcess.ExitStatus.CrashExit) # Hantera som krasch
            except Exception as e:
                job_to_process.status = STATUS_ERROR_EXCEPTION
                error_msg = f"{QCoreApplication.translate('JobManager', 'FEL: Kunde inte starta processen:')} {e}"
                job_to_process.log += f"\n{error_msg}"
                logger.error(f"Jobb {job_to_process.id} misslyckades att starta (exception): {e}. Kommando: {command_str_display}", exc_info=True)
                self._process_finished(new_process, -1, QProcess.ExitStatus.CrashExit) # Hantera som krasch

            self.update_queue_table_specific_row(job_to_process)
        self.main_window.update_gui_states()

    def _handle_stdout(self, process_object: QProcess):
        job_id = self.active_processes_jobs.get(process_object)
        job = self.find_job_by_id(job_id)
        data = process_object.readAllStandardOutput()
        text = bytes(data).decode('utf-8', errors='replace')

        logger.debug(f"STDOUT (Job ID {job_id[-6:] if job_id else 'N/A'}): {text.strip()}") # Logga till app-loggen
        if job:
            job.log += text # Lägg till i jobbets individuella logg

            # Försök uppdatera titel om den är okänd
            is_unknown_title = job.title in [
                QCoreApplication.translate("YtDlpGui", "Okänd URL"),
                QCoreApplication.translate("DownloadJob", "Okänd Titel"),
                QCoreApplication.translate("YtDlpGui", "Okänd Titel (Importerad)")
            ] or "Importerad" in job.title

            if is_unknown_title:
                title_match = self.yt_dlp_title_regex.search(text)
                if title_match:
                    potential_title = title_match.group(1).strip()
                    if potential_title and len(potential_title) < 100 : # Rimlighetskontroll
                        job.title = potential_title
                        logger.info(f"Jobb {job.id} titel uppdaterad till (från stdout): {job.title}")
                        self.update_queue_table_specific_row(job)
                else:
                    playlist_item_match = self.downloading_webpage_regex.search(text)
                    if playlist_item_match:
                        potential_title = playlist_item_match.group(1).strip()
                        if potential_title and len(potential_title) < 100:
                            job.title = potential_title
                            logger.info(f"Jobb {job.id} titel uppdaterad till (spellista, från stdout): {job.title}")
                            self.update_queue_table_specific_row(job)

            # Hantera filnamnsextrahering
            dest_match = self.destination_regex.search(text)
            if dest_match:
                filename = Path(dest_match.group(1).strip())
                if filename.suffix not in [".part", ".ytdl", ".tmp"]:
                    job.final_filename = filename.name
                    logger.debug(f"Jobb {job.id} final_filename satt till (från stdout Destination): {job.final_filename}")

            post_match = self.postprocessor_regex.search(text)
            if post_match:
                 filename = Path(post_match.group(2).strip())
                 if filename.suffix not in [".part", ".ytdl", ".tmp"]:
                    job.final_filename = filename.name
                    logger.debug(f"Jobb {job.id} final_filename satt till (från stdout Postprocessor): {job.final_filename}")

        # QCoreApplication.processEvents() # Kan behövas om GUI fryser, men använd sparsamt

    def _handle_stderr(self, process_object: QProcess):
        job_id = self.active_processes_jobs.get(process_object)
        job = self.find_job_by_id(job_id)
        data = process_object.readAllStandardError()
        text_line = bytes(data).decode('utf-8', errors='replace')

        # Logga till app-loggen, prefixa om det inte redan är formaterat av yt-dlp
        log_prefix = "STDERR: "
        is_yt_dlp_formatted = any(text_line.strip().startswith(p) for p in ["[", "ERROR:", "WARNING:", "INFO:"])
        log_message_for_app = f"{log_prefix}{text_line.strip()}" if not is_yt_dlp_formatted else text_line.strip()
        logger.debug(f"(Job ID {job_id[-6:] if job_id else 'N/A'}): {log_message_for_app}")

        if job:
            job.log += text_line # Lägg till i jobbets individuella logg
            stripped_line = text_line.strip().replace("STDERR: ", "").strip() # För regex-matchning

            progress_updated_this_call = False

            # Försök tolka procent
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

            # Försök tolka fragment/segment om procent inte hittades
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
                                break # Bryt om matchning och uppdatering skett
                        except (ValueError, IndexError): pass
                    if progress_updated_this_call: break


            # Hantera filnamn och statusuppdateringar
            dest_match = self.destination_regex.search(stripped_line)
            if dest_match:
                filename = Path(dest_match.group(1).strip())
                if filename.suffix not in [".part", ".ytdl", ".tmp"]:
                     job.final_filename = filename.name
                     logger.debug(f"Jobb {job.id} final_filename satt till (från stderr Destination): {job.final_filename}")


            already_match = self.already_downloaded_regex.search(stripped_line)
            if already_match:
                filename = Path(already_match.group(1).strip())
                job.final_filename = filename.name
                if job.progress != 100: job.progress = 100
                if job.status not in [STATUS_COMPLETED, STATUS_ALREADY_DOWNLOADED, STATUS_CANCELLED, STATUS_CANCELLING]:
                    job.status = STATUS_ALREADY_DOWNLOADED
                    logger.info(f"Jobb {job.id} markerat som redan nedladdat: {job.final_filename}")
                self.update_queue_table_specific_row(job)

            merge_match = self.merging_into_regex.search(stripped_line)
            if merge_match:
                filename = Path(merge_match.group(1).strip())
                job.final_filename = filename.name
                job.status = STATUS_MERGING
                logger.info(f"Jobb {job.id} sammanfogar till: {job.final_filename}")
                self.update_queue_table_specific_row(job)

            post_match = self.postprocessor_regex.search(stripped_line)
            if post_match:
                 processor_name = post_match.group(1)
                 filename = Path(post_match.group(2).strip())
                 job.final_filename = filename.name
                 job.status = STATUS_POSTPROCESSING
                 job.postprocessor_name = processor_name
                 logger.info(f"Jobb {job.id} efterbehandlar ({processor_name}) till: {job.final_filename}")
                 self.update_queue_table_specific_row(job)

        # QCoreApplication.processEvents() # Använd sparsamt

    def _process_finished(self, process_object: QProcess, exitCode: int, exitStatus: QProcess.ExitStatus):
        job_id = self.active_processes_jobs.pop(process_object, None)

        if not job_id:
            if self.direct_command_process == process_object:
                self._direct_process_finished(exitCode, exitStatus) # Hanteras av separat metod
            else:
                logger.warning(f"Okänd process avslutad. ExitCode: {exitCode}, ExitStatus: {exitStatus}")
            self.main_window.update_gui_states()
            QTimer.singleShot(100, self.process_next_in_queue) # Försök starta nästa jobb
            return

        job = self.find_job_by_id(job_id)
        if not job:
            logger.error(f"Jobb ID {job_id} hittades ej efter att processen avslutats.")
            self.main_window.update_gui_states()
            QTimer.singleShot(100, self.process_next_in_queue)
            return

        job.process = None # Rensa referens till QProcess-objektet
        job.pid = None

        final_job_state = job.status # Behåll aktuell status om den redan är satt (t.ex. ALREADY_DOWNLOADED, CANCELLED)
        status_bar_message = ""

        if exitStatus == QProcess.ExitStatus.CrashExit:
            if job.status not in [STATUS_CANCELLING, STATUS_CANCELLED]:
                final_job_state = STATUS_ERROR_CRASH
            status_bar_message = QCoreApplication.translate("JobManager", "Jobb '{0}' kraschade!").format(job.title)
            logger.error(f"Jobb {job.id} ('{job.title}') kraschade. ExitCode: {exitCode}")
        elif job.status == STATUS_CANCELLING: # Om vi aktivt avbröt det
            final_job_state = STATUS_CANCELLED
            status_bar_message = QCoreApplication.translate("JobManager", "Jobb '{0}' avbrutet.").format(job.title)
            logger.info(f"Jobb {job.id} ('{job.title}') avbrutet av användaren.")
        elif exitCode == 0:
            if job.status not in [STATUS_ALREADY_DOWNLOADED, STATUS_COMPLETED]:
                 final_job_state = STATUS_COMPLETED
            if not job.final_filename and self.main_window.settings_manager.output_template_edit.text().strip():
                # Försök gissa filnamn om det saknas (mindre troligt nu med bättre regex)
                # Denna logik kan förenklas eller tas bort om filnamn alltid fångas upp.
                template = self.main_window.settings_manager.output_template_edit.text().strip()
                if "%(title)s" in template and "%(ext)s" in template and job.title != QCoreApplication.translate("DownloadJob", "Okänd Titel"):
                    guessed_ext = "mp4" # Standardgissning
                    # Försök härleda filändelse från argument om möjligt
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
                    safe_title = re.sub(r'[\\/*?:"<>|]', "_", job.title) # Gör titeln filsäker
                    job.final_filename = template.replace("%(title)s", safe_title).replace("%(id)s", "some_id").replace("%(ext)s", guessed_ext)
                    job.final_filename = job.final_filename.split('[some_id]')[0].strip() + "." + guessed_ext # Förenklad gissning
                    logger.debug(f"Gissat filnamn för jobb {job.id}: {job.final_filename}")


            status_bar_message = QCoreApplication.translate("JobManager", "Jobb '{0}' klart!").format(job.title)
            if job.progress != 100: job.progress = 100
            logger.info(f"Jobb {job.id} ('{job.title}') slutfört. Fil: {job.final_filename or 'Okänt'}")
        else: # Non-zero exit code, inte avbrutet
            if job.status not in [STATUS_CANCELLED, STATUS_CANCELLING]:
                final_job_state = STATUS_ERROR_YTDLP
            status_bar_message = QCoreApplication.translate("JobManager", "Jobb '{0}' misslyckades (kod: {1}).").format(job.title, exitCode)
            logger.warning(f"Jobb {job.id} ('{job.title}') misslyckades med yt-dlp exit code {exitCode}.")

        job.status = final_job_state
        job.log += f"\n--- {self.get_display_status(job).upper()} ---\n" # Lägg till slutstatus i jobbets logg

        # Flytta jobbet från kön till historiken
        if job in self.download_queue:
            try:
                self.download_queue.remove(job)
            except ValueError: # Om det redan tagits bort av någon anledning
                logger.warning(f"Jobb {job.id} fanns inte i kön vid _process_finished.")
        if job not in self.download_history: # Undvik dubbletter
            self.download_history.insert(0, job) # Nyaste först

        self.update_queue_table()
        self.update_history_table()
        self.main_window.status_bar.showMessage(status_bar_message, 7000)
        self.main_window.update_gui_states()
        QTimer.singleShot(50, self.process_next_in_queue) # Försök starta nästa jobb

    def _process_error(self, process_object: QProcess, error: QProcess.ProcessError):
        error_map = {
            QProcess.ProcessError.FailedToStart: QCoreApplication.translate("JobManager", "Startfel."),
            QProcess.ProcessError.Crashed: QCoreApplication.translate("JobManager", "Krasch."),
            QProcess.ProcessError.Timedout: QCoreApplication.translate("JobManager", "Timeout."),
            QProcess.ProcessError.ReadError: QCoreApplication.translate("JobManager", "Läsfel."),
            QProcess.ProcessError.WriteError: QCoreApplication.translate("JobManager", "Skrivfel."),
            QProcess.ProcessError.UnknownError: QCoreApplication.translate("JobManager", "Okänt fel.")
        }
        error_string = error_map.get(error, f"{QCoreApplication.translate('JobManager', 'Okänt QProcess.Error:')} {error}")

        job_id = self.active_processes_jobs.pop(process_object, None)
        if not job_id:
            if self.direct_command_process == process_object:
                self._direct_process_error(error) # Hanteras av separat metod
            else:
                logger.error(f"Okänt QProcess-fel inträffade: {error_string} (Error enum: {error})")
            self.main_window.update_gui_states()
            QTimer.singleShot(100, self.process_next_in_queue)
            return

        job = self.find_job_by_id(job_id)
        if job:
            job.process = None
            job.pid = None
            job.log += f"\n{QCoreApplication.translate('JobManager', 'PROCESSFEL (QProcess):')} {error_string}\n"
            logger.error(f"QProcess-fel för jobb {job.id} ('{job.title}'): {error_string} (Error enum: {error})")

            if job.status not in [STATUS_CANCELLING, STATUS_CANCELLED]: # Om inte redan på väg att avbrytas
                job.status = STATUS_ERROR_PROCESS
                if job in self.download_queue:
                    try: self.download_queue.remove(job)
                    except ValueError: pass
                if job not in self.download_history: self.download_history.insert(0, job)
                self.update_queue_table(); self.update_history_table()
        else:
            logger.error(f"Jobb ID {job_id} hittades ej efter QProcess-fel: {error_string}")


        self.main_window.status_bar.showMessage(f"{QCoreApplication.translate('JobManager', 'Processfel:')} {error_string}", 5000)
        self.main_window.update_gui_states()
        QTimer.singleShot(100, self.process_next_in_queue) # Försök starta nästa

    def stop_all_active_processes(self, confirm: bool = True):
        if self.direct_command_process and self.direct_command_process.state() == QProcess.ProcessState.Running:
            if confirm:
                reply = QMessageBox.question(self.main_window, QCoreApplication.translate("JobManager", "Avbryt Kommando"),
                                             QCoreApplication.translate("JobManager", "Ett direktkommando körs. Vill du avbryta det?"),
                                             QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.Yes)
                if reply == QMessageBox.StandardButton.No: return

            logger.info("Försöker avbryta direktkommando...")
            self.direct_command_process.kill()
            # _direct_process_finished kommer att hantera resten
            return

        if not self.active_processes_jobs:
            self.main_window.status_bar.showMessage(QCoreApplication.translate("JobManager", "Inga aktiva jobb att avbryta."), 3000)
            return

        active_count = len(self.active_processes_jobs)
        if confirm:
            reply = QMessageBox.question(self.main_window, QCoreApplication.translate("JobManager", "Avbryt Jobb"),
                                         QCoreApplication.translate("JobManager", "Vill du verkligen avbryta {0} aktiva jobb?").format(active_count),
                                         QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.Yes)
            if reply == QMessageBox.StandardButton.No: return

        logger.info(f"Försöker avbryta {active_count} aktiva jobb...")
        for process, job_id in list(self.active_processes_jobs.items()): # list() för att kopiera, då dicten modifieras
            job = self.find_job_by_id(job_id)
            if job:
                job.status = STATUS_CANCELLING
                self.update_queue_table_specific_row(job)
                logger.debug(f"Jobb {job.id} ('{job.title}') markeras som STATUS_CANCELLING.")
            if process.state() == QProcess.ProcessState.Running:
                process.kill()
                logger.debug(f"Skickade KILL-signal till process för jobb {job_id}.")
        self.main_window.status_bar.showMessage(QCoreApplication.translate("JobManager", "Försöker avbryta {0} jobb...").format(active_count), 3000)
        # _process_finished kommer att hantera resten för varje jobb när de avslutas


    def run_direct_action(self, action_flags: list[str], status_message: str):
        urls_text = self.main_window.url_input.text().strip()
        # Vissa kommandon (t.ex. --version) behöver inte URL
        needs_url = not any(flag in action_flags for flag in ['--list-extractors', '--extractor-descriptions', '--version'])

        if needs_url and not urls_text:
            QMessageBox.warning(self.main_window, QCoreApplication.translate("JobManager", "URL Saknas"),
                                QCoreApplication.translate("JobManager", "Ange en URL för att köra '{0}'.").format(action_flags[0]))
            return

        url_to_use = urls_text.split()[0] if urls_text else None # Ta första URL:en om flera anges

        if self.is_direct_command_running():
            QMessageBox.warning(self.main_window, QCoreApplication.translate("JobManager", "Upptagen"),
                                QCoreApplication.translate("JobManager", "Ett listningskommando körs redan."))
            return
        if self.get_active_process_count() > 0:
            QMessageBox.warning(self.main_window, QCoreApplication.translate("JobManager", "Upptagen"),
                                QCoreApplication.translate("JobManager", "Nedladdningar pågår. Vänta tills de är klara."))
            return

        is_listing_formats = '-F' in action_flags
        is_listing_subs = '--list-subs' in action_flags

        base_args = self.main_window.settings_manager.build_current_config_args(
            list_formats_mode=is_listing_formats,
            list_subs_mode=is_listing_subs
        )

        final_args = list(base_args) # Kopiera
        final_args.extend(action_flags) # Lägg till de specifika flaggorna för detta kommando
        if url_to_use:
            final_args.append(url_to_use)

        # Rensa huvudloggen och byt till loggfliken
        if hasattr(self.main_window.ui_manager, 'output_log'):
            self.main_window.ui_manager.output_log.clear()
        if hasattr(self.main_window.ui_manager, 'log_tab'):
            self.main_window.info_tabs.setCurrentWidget(self.main_window.ui_manager.log_tab)


        ytdlp_executable = self.app_config.get_ytdlp_path()
        command_str_display = f"{shlex.quote(ytdlp_executable)} {' '.join(shlex.quote(arg) for arg in final_args)}"

        logger.info(f"Kör direktkommando: {status_message}")
        logger.debug(f"Direktkommando: {command_str_display}")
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

        self.main_window.update_gui_states() # Uppdatera knappar etc.
        try:
            self.direct_command_process.start(ytdlp_executable, final_args)
            if not self.direct_command_process.waitForStarted(3000):
                logger.error(f"Direktkommando misslyckades att starta (timeout). Kommando: {command_str_display}")
                self._direct_process_error(QProcess.ProcessError.FailedToStart) # Hantera felet
        except Exception as e:
            logger.error(f"Undantag vid start av direktkommando: {e}. Kommando: {command_str_display}", exc_info=True)
            self.main_window.status_bar.showMessage(QCoreApplication.translate("JobManager", "Fel vid start av kommando!"))
            self._direct_process_finished(-1, QProcess.ExitStatus.CrashExit) # Hantera som krasch

    def _handle_direct_stdout(self):
        if self.direct_command_process:
            data = self.direct_command_process.readAllStandardOutput()
            text = bytes(data).decode('utf-8', errors='replace')
            logger.debug(f"Direktkommando STDOUT: {text.strip()}") # Logga till app-loggen
            # QCoreApplication.processEvents() # Använd sparsamt

    def _handle_direct_stderr(self):
        if self.direct_command_process:
            data = self.direct_command_process.readAllStandardError()
            text_line = bytes(data).decode('utf-8', errors='replace')
            log_prefix = "STDERR: "
            is_yt_dlp_formatted = any(text_line.strip().startswith(p) for p in ["[", "ERROR:", "WARNING:", "INFO:"])
            log_message_for_app = f"{log_prefix}{text_line.strip()}" if not is_yt_dlp_formatted else text_line.strip()
            logger.debug(f"Direktkommando {log_message_for_app}")
            # QCoreApplication.processEvents() # Använd sparsamt

    def _direct_process_finished(self, exitCode: int, exitStatus: QProcess.ExitStatus):
        if not self.direct_command_process: return # Om redan hanterad/rensad

        final_msg_key = "JobManager.directCommandComplete"
        status_arg = ""

        if exitStatus == QProcess.ExitStatus.CrashExit:
            final_msg_key = "JobManager.directCommandCrashed"
            logger.error(f"Direktkommando kraschade. ExitCode: {exitCode}")
        elif exitCode != 0:
            final_msg_key = "JobManager.directCommandFailed"
            status_arg = str(exitCode)
            logger.warning(f"Direktkommando misslyckades med exit code {exitCode}.")
        else:
            logger.info("Direktkommando slutfört framgångsrikt.")

        # Använd QCoreApplication.translate för att få rätt översättning
        if status_arg:
            final_msg_display = QCoreApplication.translate("JobManager", final_msg_key).format(status_arg)
        else:
            final_msg_display = QCoreApplication.translate("JobManager", final_msg_key)


        logger.info(f"--- {final_msg_display.upper()} ---") # Logga även till app-loggen
        self.main_window.status_bar.showMessage(final_msg_display, 5000)

        self.direct_command_process = None # Rensa referens
        self.main_window.update_gui_states()
        QTimer.singleShot(100, self.process_next_in_queue) # Kolla om det finns jobb i kön

    def _direct_process_error(self, error: QProcess.ProcessError):
        if not self.direct_command_process: return

        error_map = {
            QProcess.ProcessError.FailedToStart: QCoreApplication.translate("JobManager", "Startfel."),
            QProcess.ProcessError.Crashed: QCoreApplication.translate("JobManager", "Krasch."),
            QProcess.ProcessError.Timedout: QCoreApplication.translate("JobManager", "Timeout."),
            QProcess.ProcessError.ReadError: QCoreApplication.translate("JobManager", "Läsfel."),
            QProcess.ProcessError.WriteError: QCoreApplication.translate("JobManager", "Skrivfel."),
            QProcess.ProcessError.UnknownError: QCoreApplication.translate("JobManager", "Okänt fel.")
        }
        error_string = error_map.get(error, f"{QCoreApplication.translate('JobManager', 'Okänt QProcess.Error:')} {error}")

        logger.error(f"QProcess-fel för direktkommando: {error_string} (Error enum: {error})")
        self.main_window.status_bar.showMessage(f"{QCoreApplication.translate('JobManager', 'Processfel för kommando:')} {error_string}", 5000)

        self.direct_command_process = None
        self.main_window.update_gui_states()
        QTimer.singleShot(100, self.process_next_in_queue)

    def update_queue_table(self):
        if not hasattr(self.main_window.ui_manager, 'queue_table'): return
        table = self.main_window.ui_manager.queue_table
        table.setRowCount(0) # Rensa tabellen först
        for row, job in enumerate(self.download_queue):
            table.insertRow(row)
            table.setItem(row, 0, QTableWidgetItem(job.get_display_url()))
            table.setItem(row, 1, QTableWidgetItem(job.title))
            table.setItem(row, 2, QTableWidgetItem(self.get_display_status(job)))

            progress_bar = QProgressBar()
            progress_bar.setValue(job.progress)
            progress_bar.setTextVisible(True) # Se till att texten syns

            # Sätt format på progressbar baserat på status
            pb_text = f"{job.progress}%" if job.status == STATUS_RUNNING else self.get_display_status(job)
            if job.status == STATUS_WAITING : pb_text = self.get_display_status(job)
            # För andra statusar visas statusnamnet direkt av get_display_status

            progress_bar.setFormat(pb_text)
            table.setCellWidget(row, 3, progress_bar)
        table.resizeRowsToContents()
        self.main_window.update_gui_states()


    def update_queue_table_specific_row(self, job_to_update: DownloadJob):
        if not hasattr(self.main_window.ui_manager, 'queue_table'): return
        table = self.main_window.ui_manager.queue_table
        try:
            # Hitta radindex för det specifika jobbet
            row_index = self.download_queue.index(job_to_update)
        except ValueError:
            logger.warning(f"Försökte uppdatera specifik rad för jobb {job_to_update.id} som inte finns i kön.")
            return # Jobbet finns inte längre i kön

        if 0 <= row_index < table.rowCount():
            # Uppdatera cellerna
            table.item(row_index, 0).setText(job_to_update.get_display_url())
            table.item(row_index, 1).setText(job_to_update.title)
            table.item(row_index, 2).setText(self.get_display_status(job_to_update))

            # Uppdatera progressbar
            progress_bar_widget = table.cellWidget(row_index, 3)
            if isinstance(progress_bar_widget, QProgressBar):
                progress_bar_widget.setValue(job_to_update.progress)
                pb_text = f"{job_to_update.progress}%" if job_to_update.status == STATUS_RUNNING else self.get_display_status(job_to_update)
                if job_to_update.status == STATUS_WAITING: pb_text = self.get_display_status(job_to_update)
                progress_bar_widget.setFormat(pb_text)
        else:
            logger.warning(f"Ogiltigt radindex {row_index} vid försök att uppdatera jobb {job_to_update.id} i kötabellen.")

        self.main_window.update_gui_states() # Uppdatera GUI-status efter ändring


    def update_history_table(self):
        if not hasattr(self.main_window.ui_manager, 'history_table'): return
        table = self.main_window.ui_manager.history_table
        table.setRowCount(0) # Rensa tabellen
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
            logger.warning(f"Försökte köra om jobb {job_to_retry.id} som inte finns i historiken.")
            return

        new_job_id = str(uuid.uuid4())
        # Skapa en kopia av argumentlistan
        new_args_list = list(job_to_retry.args_list)

        new_job = DownloadJob(job_id=new_job_id,
                              url=job_to_retry.url,
                              args_list=new_args_list,
                              title=f"{job_to_retry.title} {QCoreApplication.translate('JobManager', '(Försök igen)')}",
                              output_path=str(job_to_retry.output_path), # Konvertera Path till sträng
                              added_time=datetime.datetime.now())

        self.add_job_to_queue(new_job)
        self.main_window.status_bar.showMessage(QCoreApplication.translate("JobManager", "Jobb '{0}' lagt till i kön för nytt försök.").format(job_to_retry.title), 3000)
        logger.info(f"Jobb {job_to_retry.id} ('{job_to_retry.title}') lagt till i kön igen som nytt jobb {new_job.id}.")
        self.process_next_in_queue()


class UIManager:
    """Hanterar skapandet av UI-element som logg, kö och historiktabeller."""
    def __init__(self, main_window: YtDlpGui, info_tabs_widget: QTabWidget, job_manager: JobManager):
        self.main_window = main_window
        self.info_tabs = info_tabs_widget
        self.job_manager = job_manager
        # Deklarera attribut som kommer att initieras i create_*-metoderna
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
        self.output_log.setPlaceholderText(QCoreApplication.translate("UIManager", "yt-dlp output och programloggar visas här..."))
        layout.addWidget(self.output_log)
        self.info_tabs.addTab(self.log_tab, QCoreApplication.translate("UIManager", "Logg"))

    def create_queue_tab(self):
        self.queue_tab = QWidget()
        layout = QVBoxLayout(self.queue_tab)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(4)

        self.queue_table = QTableWidget()
        self.queue_table.setColumnCount(4)
        self.queue_table.setHorizontalHeaderLabels([
            QCoreApplication.translate("UIManager", "URL"),
            QCoreApplication.translate("UIManager", "Titel"),
            QCoreApplication.translate("UIManager", "Status"),
            QCoreApplication.translate("UIManager", "Framsteg")
        ])
        self.queue_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.queue_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.queue_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.queue_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Interactive) # Behåll interaktiv för progress
        self.queue_table.setColumnWidth(3, 120) # Rimlig bredd för progressbar
        self.queue_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.queue_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.queue_table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.queue_table.customContextMenuRequested.connect(self.show_queue_context_menu)
        layout.addWidget(self.queue_table)

        queue_actions_layout = QHBoxLayout()
        queue_actions_layout.setSpacing(4)
        self.move_up_button = QPushButton(QCoreApplication.translate("UIManager", "Upp"))
        self.move_up_button.clicked.connect(self.move_job_up)
        self.move_down_button = QPushButton(QCoreApplication.translate("UIManager", "Ner"))
        self.move_down_button.clicked.connect(self.move_job_down)
        self.remove_from_queue_button = QPushButton(QCoreApplication.translate("UIManager", "Ta Bort"))
        self.remove_from_queue_button.clicked.connect(self.remove_selected_from_queue)
        self.clear_queue_button = QPushButton(QCoreApplication.translate("UIManager", "Rensa Kö"))
        self.clear_queue_button.clicked.connect(self.clear_queue)

        queue_actions_layout.addWidget(self.move_up_button)
        queue_actions_layout.addWidget(self.move_down_button)
        queue_actions_layout.addWidget(self.remove_from_queue_button)
        queue_actions_layout.addStretch()
        queue_actions_layout.addWidget(self.clear_queue_button)
        layout.addLayout(queue_actions_layout)
        self.info_tabs.addTab(self.queue_tab, QCoreApplication.translate("UIManager", "Kö"))

    def create_history_tab(self):
        self.history_tab = QWidget()
        layout = QVBoxLayout(self.history_tab)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(4)

        self.history_table = QTableWidget()
        self.history_table.setColumnCount(5)
        self.history_table.setHorizontalHeaderLabels([
            QCoreApplication.translate("UIManager", "URL"),
            QCoreApplication.translate("UIManager", "Titel"),
            QCoreApplication.translate("UIManager", "Slutstatus"),
            QCoreApplication.translate("UIManager", "Filnamn"),
            QCoreApplication.translate("UIManager", "Datum")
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
        self.clear_history_button = QPushButton(QCoreApplication.translate("UIManager", "Rensa Historik"))
        self.clear_history_button.clicked.connect(self.clear_history)
        history_actions_layout.addStretch()
        history_actions_layout.addWidget(self.clear_history_button)
        layout.addLayout(history_actions_layout)
        self.info_tabs.addTab(self.history_tab, QCoreApplication.translate("UIManager", "Historik"))

    def show_queue_context_menu(self, position):
        if not self.queue_table: return
        selected_items = self.queue_table.selectedItems()
        if not selected_items: return

        selected_row = selected_items[0].row()
        if not (0 <= selected_row < len(self.job_manager.download_queue)):
            logger.warning(f"Ogiltig rad {selected_row} vald i kö-kontextmeny.")
            return
        job = self.job_manager.download_queue[selected_row]

        menu = QMenu()
        view_log_action = menu.addAction(QCoreApplication.translate("UIManager", "Visa logg"))
        open_folder_action = menu.addAction(QCoreApplication.translate("UIManager", "Öppna nedladdningsmapp"))

        full_output_path_str = job.get_full_output_path()
        can_open_folder = job.status == STATUS_COMPLETED and bool(full_output_path_str) and Path(full_output_path_str).parent.exists()
        open_folder_action.setEnabled(can_open_folder)

        menu.addSeparator()
        move_up_action = menu.addAction(QCoreApplication.translate("UIManager", "Flytta upp"))
        move_down_action = menu.addAction(QCoreApplication.translate("UIManager", "Flytta ner"))
        remove_action = menu.addAction(QCoreApplication.translate("UIManager", "Ta bort från kön"))

        # Logik för att aktivera/inaktivera menyalternativ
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
                    logger.info(f"Öppnade mapp: {output_dir} för jobb {job.id}")
                else:
                    QMessageBox.warning(self.main_window, QCoreApplication.translate("UIManager", "Mapp saknas"),
                                         QCoreApplication.translate("UIManager", "Mappen '{0}' verkar inte finnas längre.").format(str(output_dir)))
                    logger.warning(f"Försökte öppna mapp som inte finns: {output_dir} för jobb {job.id}")
            else:
                 QMessageBox.warning(self.main_window, QCoreApplication.translate("UIManager", "Sökväg saknas"), QCoreApplication.translate("UIManager", "Kan inte fastställa sökvägen till den nedladdade filen."))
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
            logger.warning(f"Ogiltig rad {selected_row} vald i historik-kontextmeny.")
            return
        job = self.job_manager.download_history[selected_row]

        menu = QMenu()
        view_log_action = menu.addAction(QCoreApplication.translate("UIManager", "Visa logg"))
        retry_action = menu.addAction(QCoreApplication.translate("UIManager", "Försök igen"))
        # Kan köra om jobb som inte är klara eller redan körs/väntar
        retry_action.setEnabled(job.status not in [STATUS_COMPLETED, STATUS_ALREADY_DOWNLOADED, STATUS_RUNNING, STATUS_STARTING, STATUS_WAITING, STATUS_CANCELLING])

        open_folder_action = menu.addAction(QCoreApplication.translate("UIManager", "Öppna nedladdningsmapp"))
        full_output_path_str = job.get_full_output_path()
        can_open_folder = job.status in [STATUS_COMPLETED, STATUS_ALREADY_DOWNLOADED] and \
                          bool(full_output_path_str) and Path(full_output_path_str).parent.exists()
        open_folder_action.setEnabled(can_open_folder)

        menu.addSeparator()
        remove_action = menu.addAction(QCoreApplication.translate("UIManager", "Ta bort från historik"))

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
                    logger.info(f"Öppnade mapp: {output_dir} för historikjobb {job.id}")
                else:
                    QMessageBox.warning(self.main_window, QCoreApplication.translate("UIManager", "Mapp saknas"),
                                         QCoreApplication.translate("UIManager", "Mappen '{0}' verkar inte finnas längre.").format(str(output_dir)))
                    logger.warning(f"Försökte öppna mapp som inte finns: {output_dir} för historikjobb {job.id}")
            else:
                 QMessageBox.warning(self.main_window, QCoreApplication.translate("UIManager", "Sökväg saknas"), QCoreApplication.translate("UIManager", "Kan inte fastställa sökvägen."))

        elif action == remove_action:
            logger.info(f"Tar bort jobb {job.id} ('{job.title}') från historiken.")
            self.job_manager.download_history.pop(selected_row)
            self.job_manager.update_history_table()


    def move_job_up(self, specific_row: int | None = None):
        if not self.queue_table: return
        if specific_row is None:
            selected_rows = sorted(list(set(index.row() for index in self.queue_table.selectedIndexes())), reverse=True)
            if not selected_rows: return
            row_idx_to_move = selected_rows[0] # Flytta den översta av de markerade
        else:
            row_idx_to_move = specific_row

        if row_idx_to_move > 0: # Kan inte flytta upp det översta jobbet
            job_to_move = self.job_manager.download_queue[row_idx_to_move]
            job_above = self.job_manager.download_queue[row_idx_to_move - 1]
            # Flytta bara om båda jobben väntar
            if job_to_move.status == STATUS_WAITING and job_above.status == STATUS_WAITING:
                self.job_manager.download_queue.insert(row_idx_to_move - 1, self.job_manager.download_queue.pop(row_idx_to_move))
                self.job_manager.update_queue_table()
                self.queue_table.selectRow(row_idx_to_move - 1) # Markera det flyttade jobbet på dess nya position
                logger.debug(f"Jobb {job_to_move.id} flyttat upp till position {row_idx_to_move - 1}.")


    def move_job_down(self, specific_row: int | None = None):
        if not self.queue_table: return
        if specific_row is None:
            selected_rows = sorted(list(set(index.row() for index in self.queue_table.selectedIndexes())))
            if not selected_rows: return
            row_idx_to_move = selected_rows[-1] # Flytta den nedersta av de markerade
        else:
            row_idx_to_move = specific_row

        if row_idx_to_move < len(self.job_manager.download_queue) - 1: # Kan inte flytta ner det sista jobbet
            job_to_move = self.job_manager.download_queue[row_idx_to_move]
            job_below = self.job_manager.download_queue[row_idx_to_move + 1]
            if job_to_move.status == STATUS_WAITING and job_below.status == STATUS_WAITING:
                self.job_manager.download_queue.insert(row_idx_to_move + 1, self.job_manager.download_queue.pop(row_idx_to_move))
                self.job_manager.update_queue_table()
                self.queue_table.selectRow(row_idx_to_move + 1)
                logger.debug(f"Jobb {job_to_move.id} flyttat ner till position {row_idx_to_move + 1}.")


    def remove_selected_from_queue(self, specific_row: int | None = None):
        if not self.queue_table: return
        if specific_row is None:
            selected_rows = sorted(list(set(index.row() for index in self.queue_table.selectedIndexes())), reverse=True)
            if not selected_rows: return
        else:
            selected_rows = [specific_row] # Hantera enskild rad

        removed_count = 0
        for row in selected_rows:
            if 0 <= row < len(self.job_manager.download_queue):
                job_to_remove = self.job_manager.download_queue[row]
                # Tillåt borttagning endast om jobbet inte är aktivt
                if job_to_remove.status in [STATUS_RUNNING, STATUS_STARTING, STATUS_CANCELLING, STATUS_MERGING, STATUS_POSTPROCESSING]:
                    QMessageBox.warning(self.main_window, QCoreApplication.translate("UIManager", "Kan inte ta bort"),
                                        QCoreApplication.translate("UIManager", "Jobb '{0}' körs eller bearbetas. Avbryt det först.").format(job_to_remove.title))
                    continue
                removed_job = self.job_manager.download_queue.pop(row)
                logger.info(f"Jobb {removed_job.id} ('{removed_job.title}') borttaget från kön.")
                removed_count += 1
            else:
                logger.warning(f"Försökte ta bort ogiltig rad {row} från kön.")


        if removed_count > 0:
            self.job_manager.update_queue_table()

    def clear_queue(self):
        if self.job_manager.get_active_process_count() > 0:
            QMessageBox.warning(self.main_window, QCoreApplication.translate("UIManager", "Kan inte rensa"),
                                QCoreApplication.translate("UIManager", "Kan inte rensa kön medan jobb körs. Avbryt dem först."))
            return
        # Filtrera ut endast de jobb som inte är aktiva
        non_active_jobs_in_queue = [job for job in self.job_manager.download_queue if job.status not in [STATUS_RUNNING, STATUS_STARTING, STATUS_CANCELLING, STATUS_MERGING, STATUS_POSTPROCESSING]]

        if not non_active_jobs_in_queue:
             QMessageBox.information(self.main_window, QCoreApplication.translate("UIManager", "Tom kö"),
                                    QCoreApplication.translate("UIManager", "Det finns inga jobb att rensa från kön (eller alla är aktiva)."))
             return


        if QMessageBox.question(self.main_window, QCoreApplication.translate("UIManager", "Rensa Kö"),
                                QCoreApplication.translate("UIManager", "Ta bort alla väntande/avslutade jobb från kön? ({0} jobb)").format(len(non_active_jobs_in_queue)),
                                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes:
            # Behåll aktiva jobb, ta bort resten
            self.job_manager.download_queue = [job for job in self.job_manager.download_queue if job.status in [STATUS_RUNNING, STATUS_STARTING, STATUS_CANCELLING, STATUS_MERGING, STATUS_POSTPROCESSING]]
            self.job_manager.update_queue_table()
            logger.info(f"Rensade {len(non_active_jobs_in_queue)} jobb från kön.")


    def clear_history(self):
        if not self.job_manager.download_history:
            QMessageBox.information(self.main_window, QCoreApplication.translate("UIManager", "Tom historik"),
                                    QCoreApplication.translate("UIManager", "Nedladdningshistoriken är redan tom."))
            return

        if QMessageBox.question(self.main_window, QCoreApplication.translate("UIManager", "Rensa Historik"),
                                QCoreApplication.translate("UIManager", "Rensa hela nedladdningshistoriken? ({0} jobb)").format(len(self.job_manager.download_history)),
                                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes:
            num_cleared = len(self.job_manager.download_history)
            self.job_manager.download_history.clear()
            self.job_manager.update_history_table()
            logger.info(f"Rensade {num_cleared} jobb från historiken.")


if __name__ == '__main__':
    QCoreApplication.setOrganizationName(ORG_NAME)
    QCoreApplication.setApplicationName(APP_NAME)

    # Grundläggande konfiguration för root-loggern om ingen annan konfigurerats
    # Detta kan vara användbart för att fånga tidiga loggar innan GUI-hanteraren är på plats.
    logging.basicConfig(level=logging.WARNING, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')


    app = QApplication(sys.argv)
    main_window = YtDlpGui() # Här skapas UI och logghanteraren kopplas i YtDlpGui.__init__
    main_window.show()
    logger.info(f"{APP_NAME} v{APP_VERSION} startad.")
    sys.exit(app.exec())
