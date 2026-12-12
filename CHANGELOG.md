# Changelog

All notable changes to Accessible Media Transcriber are listed here.
The format follows Keep a Changelog, and the project uses Calendar Versioning
numbers of the form major.minor.patch.

## Unreleased

### Changed
- Settings menu: App Settings (Ctrl+,) and Accessibility Settings
  (Ctrl+Shift+A) are separate items, followed by the interface language.
- Help menu in the same order as TextBridge: Help Contents, Keyboard
  Shortcuts, Accessibility Guide (Shift+F1), Troubleshooting (Ctrl+F1), Open
  Log Folder, Report a Problem, Check for Updates, Release Notes, Licence and
  Activation (Ctrl+F12, moved from the Pro menu), License Agreement, About.
- Every menu item has its own Alt letter in English and Arabic.
- Buttons no longer say "button" twice with a screen reader.
- About and the contact help topics link to the project page on GitHub.

## 1.4.0 - 2026-11-17

### Added
- Pro edition in the same program, with a 14-day free trial (once per computer)
  and offline Ed25519-signed licence keys. New Pro menu (Alt+P) and Pro licence
  and trial window (Ctrl+F12). Every free feature stays free.
- Pro: export to WebVTT, Word, accessible HTML, CSV and JSON (Ctrl+Shift+F);
  find and replace (Ctrl+F, Ctrl+H, F3, Shift+F3); glossary and automatic
  corrections (Ctrl+Shift+K); shift all timings (Ctrl+J); line length and long
  caption splitting (Ctrl+L); caption style for video (Ctrl+Shift+O); caption
  check and statistics (Ctrl+Shift+I); Pro formats and corrections in batch.
- Pro help topic and guide chapter in English and Arabic; Pro licence terms
  (section 2A) in both user agreements.

### Fixed
- Download progress for the Medium, Large v3 and Turbo models.
- The per-session working folder (extracted audio) is removed on exit.
- Open Output Folder reports an error instead of crashing.
- The HTML guide opens in Arabic when the interface is Arabic.
- Visible focus outline on text boxes, number fields and lists in both themes.
- Removed unused duplicate worker classes from the main module.
- The per-user data folder now carries the product name:
  %LOCALAPPDATA%\Accessible Media Transcriber. The old
  "Accessible Video Transcriber" folder is renamed on first start, so settings,
  the licence and downloaded models are kept.
- Removed the obsolete 1.1 installer script (installer\VidTrans.iss).

## 1.3.1 - 2026-10-26

- Named Settings pages and removed scroll containers from keyboard focus.
- Clarified update checking and Settings navigation in English and Arabic.
- Updated help for audio/video, centralized terminology and simplified menus.
- Added audio rendering, model choices, custom setup, recovery and batch transcription.
- Preserved installation identity, user profiles and automatic update discovery.

## 1.3.0 - 2026-10-12

- Unified General, Speech and translation, API keys and Accessibility settings.
- Arrow navigation on tabs and Ctrl+Tab/Ctrl+Shift+Tab across settings pages.
- Optional screen-reader control hints, with essential labels preserved.
- Saved language, timestamp, accessibility and automatic-update preferences.
- Removed duplicate API-key result announcements.
- English and Arabic release notes in RELEASE_NOTES.md.
- Arabic-only welcome, farewell and update dialogs, translated standard Qt
  buttons, refreshed group descriptions and consistent accessibility terminology.
- Updated agreement versions and contact links, removed phone references,
  and corrected a bundled DLL conflict that prevented Qt startup.

## 1.2 - 2026-10-07

Release tag: v1.2.0. Installer: AccessibleVideoTranscriber_Setup_1.2.0.exe.

### Added

- Check for Updates. The Help menu now checks the GitHub Releases page for a
  newer version, shows a clear message when the program is up to date, and
  offers to download a newer version when one exists (Ctrl+U).
- Check Automatically at Startup (Ctrl+Shift+U). When it is on, the program
  checks for a new version quietly once a day, a few seconds after the window
  opens, so startup is never slowed down and the screen reader is not
  interrupted. The setting can be turned off from the same menu.
- Installation in the Program Files folder. The new Inno Setup installer
  installs into the 64-bit Program Files folder and asks whether to install
  for all users or for the current user only.
- Removal of the older AppData copy. Setup finds the previous per-user
  installation, offers to remove it, and removes it through its own
  uninstaller so no old copy is left behind. Settings and saved files in the
  user data folder are kept.
- Reorganized Help menu. The items now appear in a fixed order: User Guide,
  Keyboard Shortcuts, Check for Updates, Check Automatically at Startup,
  Release Notes on GitHub, Report a Problem, License Agreement, About, then
  Open Guide File, Open Shortcut File and Open Log Folder. Every item has a
  different access letter and works with the keyboard alone.
- Combined help guide. The long user guide and the full shortcut list are
  merged into one document, help/user_guide.html with its Arabic twin
  help/user_guide_ar.html, with a table of contents at the
  top, a section for checking for updates, the automatic update setting,
  the installation options and the organized Help menu.

### Changed

- The version is now 1.2 (1.2.0 in the installer, the executable and the
  update checker).
- User Guide (F1), Keyboard Shortcuts (Ctrl+/) and License Agreement
  (Ctrl+Shift+G) open the right section of the combined help guide.
- Release Notes on GitHub (Ctrl+Shift+R) and Report a Problem (Ctrl+Shift+B)
  open the project's release and issue pages.
- Settings, accessibility flags, logs and the update preference are kept in
  one user data folder, %LOCALAPPDATA%\Accessible Video Transcriber, which is
  writable for normal users. Version 1.1 settings are read from their old
  location and moved there, so nothing is lost when upgrading.
- Downloaded Whisper models are stored under the user data folder instead of
  any program folder.
- The program is built as a folder build, so the help folder, Whisper, the
  libraries and ffmpeg travel together inside dist\AccessibleVideoTranscriber.

### Notes

- The program stays free for noncommercial use only. See the License
  Agreement in the Help menu.
