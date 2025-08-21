YtDlpGUI

Summary
A graphical user interface for the powerful command-line tool yt-dlp. This application allows users to easily download videos from various websites by providing a user-friendly interface to manage URLs, set download options, and track progress without needing to use the terminal.

About The Project
This application provides a comprehensive graphical interface for yt-dlp, designed to simplify the process of downloading video and audio content. It's built for users who prefer a visual workflow over command-line operations.

The interface allows for managing a download queue, customizing a wide range of yt-dlp parameters through an organized tabbed menu, and viewing download history. It supports features like format selection, subtitle downloads, post-processing (e.g., audio extraction), and network configuration. The application is built with Python and the PyQt6 framework, offering a robust and cross-platform user experience.

Key Features
Queue Management: Add multiple URLs to a download queue, view progress, and manage jobs.

History Tracking: Keeps a log of completed and failed downloads, with options to retry failed jobs.

Comprehensive Options: Access a wide array of yt-dlp's features through a user-friendly interface, including:

Format Selection: Choose specific video and audio formats.

Subtitle Downloads: Select and embed subtitles in various languages.

Post-Processing: Extract audio to formats like MP3 or remux video into containers like MKV/MP4.

Filesystem Control: Define output templates for filenames and download paths.

Network Settings: Configure proxies, rate limits, and retries.

Configuration Management: Save and load different sets of download settings as configuration files.

Import/Export: Import lists of URLs from text files and export your download queue or history.

Theming: Switch between light and dark themes to suit your preference.

Dependencies
This program is built with Python and requires the following libraries:

PyQt6: The GUI framework used to build the application.

yt-dlp: The core command-line program that this GUI wraps. It must be installed and accessible in the system's PATH or specified directly in the application's settings.
