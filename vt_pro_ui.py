"""vt_pro_ui.py -- the Pro menu, its dialogs, the licence window and the trial.

Accessibility rules followed by every dialog here, the same as the rest of
the program:

* every control has a visible label tied to it (buddy) and an accessible
  name and description in the interface language;
* Arabic dialogs are laid out right to left;
* every result is announced through the main window's status line, so a
  screen reader hears it without the focus being moved;
* no dialog relies on colour, and Escape always closes without changes.
"""

from __future__ import annotations

import logging
import os

from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtGui import QDesktopServices, QTextCursor
from PySide6.QtCore import QUrl
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

import vt_license
import vt_pro
from vt_i18n import tr

log = logging.getLogger("amt.pro_ui")

FEATURE_KEYS = (
    "pro_feat_formats",
    "pro_feat_find",
    "pro_feat_glossary",
    "pro_feat_timing",
    "pro_feat_lines",
    "pro_feat_style",
    "pro_feat_check",
    "pro_feat_batch",
)


def _lang(window) -> str:
    return getattr(window, "current_lang", "en") or "en"


def _t(window, key, **kwargs) -> str:
    return tr(_lang(window), key, **kwargs)


def _announce(window, text):
    if hasattr(window, "announce"):
        window.announce(text)


def _prepare(dialog: QDialog, window, title: str):
    dialog.setWindowTitle(title)
    dialog.setAccessibleName(title)
    dialog.setModal(True)
    if _lang(window) == "ar":
        dialog.setLayoutDirection(Qt.LayoutDirection.RightToLeft)


def _text_direction(edit: QPlainTextEdit, window):
    """Arabic text areas: right-to-left paragraphs aligned to the right."""
    if _lang(window) != "ar":
        return
    option = edit.document().defaultTextOption()
    option.setTextDirection(Qt.LayoutDirection.RightToLeft)
    option.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignAbsolute)
    edit.document().setDefaultTextOption(option)


def _finish(dialog: QDialog):
    try:
        from vt_a11y import apply_descriptions

        apply_descriptions(dialog)
    except Exception:  # noqa: BLE001 - descriptions are optional
        pass


def _button(text, name=None, description=""):
    button = QPushButton(text)
    button.setAccessibleName((name or text).replace("&", ""))
    if description:
        button.setAccessibleDescription(description)
    button.setAutoDefault(False)
    return button


def _labelled(form: QFormLayout, label_text: str, widget: QWidget, description: str = ""):
    label = QLabel(label_text)
    label.setBuddy(widget)
    widget.setAccessibleName(label_text.replace("&", "").rstrip(":："))
    if description:
        widget.setAccessibleDescription(description)
    form.addRow(label, widget)
    return label


# ------------------------------------------------------------------ status
def status_text(lang: str, status: dict | None = None) -> str:
    status = status or vt_license.status()
    state = status["state"]
    if state == vt_license.STATE_PRO:
        if status.get("expires"):
            return tr(lang, "pro_status_pro_until", name=status["name"] or "-",
                      date=status["expires"].isoformat())
        return tr(lang, "pro_status_pro", name=status["name"] or "-")
    if state == vt_license.STATE_TRIAL:
        return tr(lang, "pro_status_trial", days=status["days_left"])
    if state == vt_license.STATE_TRIAL_ENDED:
        return tr(lang, "pro_status_trial_ended")
    if status.get("problem") == "expired":
        return tr(lang, "pro_status_license_expired")
    return tr(lang, "pro_status_free", days=vt_license.TRIAL_DAYS)


def edition_suffix(lang: str) -> str:
    """Added to the window title, so the edition is read with the title."""
    try:
        status = vt_license.status()
    except Exception:  # noqa: BLE001
        return ""
    if status["state"] == vt_license.STATE_PRO:
        return tr(lang, "pro_title_pro")
    if status["state"] == vt_license.STATE_TRIAL:
        return tr(lang, "pro_title_trial", days=status["days_left"])
    return ""


def features_text(lang: str) -> str:
    lines = [tr(lang, "pro_features_heading")]
    # A right-to-left mark keeps the dash on the right of an Arabic line.
    bullet = "‏- " if lang == "ar" else "- "
    lines.extend(bullet + tr(lang, key) for key in FEATURE_KEYS)
    lines.append(tr(lang, "pro_features_free_note"))
    return "\n".join(lines)


def _refresh_window(window):
    if hasattr(window, "refresh_edition"):
        window.refresh_edition()


def open_purchase(window) -> bool:
    url = QUrl(vt_license.purchase_target(_lang(window)))
    opened = QDesktopServices.openUrl(url)
    _announce(window, _t(window, "pro_buy_opened" if opened else "pro_buy_failed",
                         email=vt_license.PURCHASE_EMAIL))
    return opened


def start_trial(window, parent=None) -> bool:
    parent = parent or window
    if vt_license.start_trial():
        message = _t(window, "pro_trial_started", days=vt_license.TRIAL_DAYS)
        _refresh_window(window)
        if hasattr(window, "feedback"):
            window.feedback("ok")
        _announce(window, message)
        QMessageBox.information(parent, _t(window, "pro_trial_title"), message)
        return True
    QMessageBox.information(parent, _t(window, "pro_trial_title"), _t(window, "pro_trial_used"))
    return False


# --------------------------------------------------------------- the gate
class UpgradeDialog(QDialog):
    """Shown when a Pro feature is chosen without a licence or a running trial."""

    def __init__(self, window, feature_key: str):
        super().__init__(window)
        self.window_ref = window
        self.result_action = ""
        title = _t(window, "pro_upgrade_title")
        _prepare(self, window, title)
        layout = QVBoxLayout(self)
        status = vt_license.status()
        if status["state"] == vt_license.STATE_TRIAL_ENDED:
            body = _t(window, "pro_upgrade_body_ended", feature=_t(window, feature_key))
        else:
            body = _t(window, "pro_upgrade_body", feature=_t(window, feature_key),
                      days=vt_license.TRIAL_DAYS)
        self.message = QLabel(body)
        self.message.setWordWrap(True)
        self.message.setAccessibleName(body)
        self.message.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByKeyboard
                                             | Qt.TextInteractionFlag.TextSelectableByMouse)
        self.message.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        layout.addWidget(self.message)
        row = QHBoxLayout()
        self.trial_button = _button(_t(window, "pro_btn_trial", days=vt_license.TRIAL_DAYS))
        self.key_button = _button(_t(window, "pro_btn_enter_key"))
        self.buy_button = _button(_t(window, "pro_btn_buy"))
        self.close_button = _button(_t(window, "pro_btn_not_now"))
        self.trial_button.setEnabled(not vt_license.trial_started())
        self.trial_button.clicked.connect(lambda: self._done("trial"))
        self.key_button.clicked.connect(lambda: self._done("key"))
        self.buy_button.clicked.connect(lambda: self._done("buy"))
        self.close_button.clicked.connect(self.reject)
        for button in (self.trial_button, self.key_button, self.buy_button, self.close_button):
            row.addWidget(button)
        layout.addLayout(row)
        first = self.trial_button if self.trial_button.isEnabled() else self.key_button
        first.setDefault(True)
        # The message gets the focus first, so a screen reader reads it; Enter
        # still runs the default button and Tab reaches the choices.
        self.message.setFocus()
        _finish(self)

    def _done(self, action):
        self.result_action = action
        self.accept()


def require_pro(window, feature_key: str) -> bool:
    """True when the feature may run; otherwise offer the trial or a key."""
    if vt_license.is_pro():
        return True
    dialog = UpgradeDialog(window, feature_key)
    dialog.exec()
    action = dialog.result_action
    dialog.deleteLater()
    if action == "trial":
        return start_trial(window)
    if action == "key":
        show_license_dialog(window)
        return vt_license.is_pro()
    if action == "buy":
        open_purchase(window)
    return False


# ---------------------------------------------------------- licence dialog
class _EnterActivates(QObject):
    """Enter in the multi-line key box activates instead of adding a line."""

    def __init__(self, dialog):
        super().__init__(dialog)
        self.dialog = dialog

    def eventFilter(self, obj, event):  # noqa: N802 - Qt API name
        if (event.type() == QEvent.Type.KeyPress
                and event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter)
                and not event.modifiers() & Qt.KeyboardModifier.ShiftModifier):
            self.dialog.activate()
            return True
        return False


class LicenseDialog(QDialog):
    def __init__(self, window):
        super().__init__(window)
        self.window_ref = window
        title = _t(window, "pro_license_title")
        _prepare(self, window, title)
        layout = QVBoxLayout(self)

        self.status_label = QLabel(_t(window, "pro_lbl_status"))
        self.status_view = QPlainTextEdit()
        self.status_view.setReadOnly(True)
        self.status_view.setTabChangesFocus(True)
        _text_direction(self.status_view, window)
        self.status_view.setAccessibleName(_t(window, "pro_lbl_status").replace("&", "").rstrip(":"))
        self.status_label.setBuddy(self.status_view)
        layout.addWidget(self.status_label)
        layout.addWidget(self.status_view, 1)

        key_label = QLabel(_t(window, "pro_lbl_key"))
        self.key_edit = QPlainTextEdit()
        self.key_edit.setTabChangesFocus(True)
        self.key_edit.setAccessibleName(_t(window, "pro_lbl_key").replace("&", "").rstrip(":"))
        self.key_edit.setAccessibleDescription(_t(window, "pro_key_d"))
        self.key_edit.setPlaceholderText("AMTP-XXXXX-XXXXX-...")
        self.key_edit.setFixedHeight(90)
        self.key_edit.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        key_label.setBuddy(self.key_edit)
        self._enter_filter = _EnterActivates(self)
        self.key_edit.installEventFilter(self._enter_filter)
        layout.addWidget(key_label)
        layout.addWidget(self.key_edit)

        row = QHBoxLayout()
        self.paste_button = _button(_t(window, "pro_btn_paste_key"))
        self.paste_button.setAccessibleDescription(_t(window, "pro_paste_key_d"))
        self.paste_button.clicked.connect(self.paste_and_activate)
        row.addWidget(self.paste_button)
        self.activate_button = _button(_t(window, "pro_btn_activate"))
        self.file_button = _button(_t(window, "pro_btn_key_file"))
        self.trial_button = _button(_t(window, "pro_btn_trial", days=vt_license.TRIAL_DAYS))
        self.buy_button = _button(_t(window, "pro_btn_buy"))
        self.remove_button = _button(_t(window, "pro_btn_remove"))
        self.close_button = _button(_t(window, "btn_close"))
        self.activate_button.clicked.connect(self.activate)
        self.file_button.clicked.connect(self.load_file)
        self.trial_button.clicked.connect(self.trial)
        self.buy_button.clicked.connect(lambda: open_purchase(self.window_ref))
        self.remove_button.clicked.connect(self.remove)
        self.close_button.clicked.connect(self.accept)
        for button in (self.activate_button, self.file_button, self.trial_button,
                       self.buy_button, self.remove_button, self.close_button):
            row.addWidget(button)
        layout.addLayout(row)
        self.resize(760, 520)
        self.refresh()
        self.status_view.setFocus()
        _finish(self)

    def refresh(self):
        lang = _lang(self.window_ref)
        status = vt_license.status()
        text = status_text(lang, status)
        if status["problem"] == "signature":
            text += "\n" + tr(lang, "pro_err_signature")
        self.status_view.setPlainText(text + "\n\n" + features_text(lang))
        is_licensed = status["state"] == vt_license.STATE_PRO
        self.trial_button.setEnabled(not vt_license.trial_started() and not is_licensed)
        self.remove_button.setEnabled(bool(vt_license.stored_key()))
        _refresh_window(self.window_ref)

    def activate(self):
        key = self.key_edit.toPlainText().strip()
        window = self.window_ref
        if not key:
            QMessageBox.warning(self, _t(window, "pro_license_title"), _t(window, "pro_err_empty"))
            self.key_edit.setFocus()
            return False
        try:
            info = vt_license.activate(key)
        except vt_license.LicenseError as exc:
            message = _t(window, "pro_err_" + exc.code)
            if hasattr(window, "feedback"):
                window.feedback("error")
            QMessageBox.warning(self, _t(window, "pro_license_title"), message)
            self.key_edit.setFocus()
            return False
        self.key_edit.clear()
        self.refresh()
        message = _t(window, "pro_activated", name=info["name"] or "-")
        if hasattr(window, "feedback"):
            window.feedback("ok")
        _announce(window, message)
        QMessageBox.information(self, _t(window, "pro_license_title"), message)
        self.status_view.setFocus()
        return True

    def paste_and_activate(self):
        """Put the clipboard text in the key box and activate it in one step."""
        text = QApplication.clipboard().text().strip()
        if not text:
            window = self.window_ref
            QMessageBox.warning(self, _t(window, "pro_license_title"), _t(window, "pro_err_clipboard_empty"))
            self.paste_button.setFocus()
            return False
        self.key_edit.setPlainText(text)
        return self.activate()

    def load_file(self):
        window = self.window_ref
        path, _ = QFileDialog.getOpenFileName(self, _t(window, "pro_btn_key_file").replace("&", ""),
                                              "", _t(window, "pro_key_filter"))
        if not path:
            return
        try:
            with open(path, "r", encoding="utf-8-sig", errors="replace") as handle:
                text = handle.read(20000)
        except OSError as exc:
            QMessageBox.warning(self, _t(window, "pro_license_title"), str(exc))
            return
        self.key_edit.setPlainText(text.strip())
        self.activate()

    def trial(self):
        start_trial(self.window_ref, self)
        self.refresh()

    def remove(self):
        window = self.window_ref
        answer = QMessageBox.question(
            self, _t(window, "pro_license_title"), _t(window, "pro_remove_confirm"),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        vt_license.deactivate()
        self.refresh()
        _announce(window, _t(window, "pro_removed"))


def show_license_dialog(window):
    dialog = LicenseDialog(window)
    dialog.exec()
    dialog.deleteLater()


# ----------------------------------------------------------- shared helpers
def _subtitles_or_warn(window):
    """Read the editor (asking about a changed line count) or explain why not."""
    try:
        subtitles = window.read_subtitles_from_editor()
    except ValueError as exc:
        QMessageBox.warning(window, window.t("title_invalid"), str(exc))
        return None
    if subtitles is None:
        return None
    if not subtitles:
        QMessageBox.warning(window, window.t("title_nothing_export"), window.t("body_nothing_export"))
        return None
    return subtitles


def _busy(window) -> bool:
    guard = getattr(window, "_settings_busy_guard", None)
    return bool(guard and guard())


def _set_subtitles(window, subtitles):
    window.subtitles = subtitles
    window.populate_editor()
    window._transcript_dirty = True
    if getattr(window, "_recover_enabled", False):
        window._recovery_timer.start()


def _ok_cancel(window, layout, ok_key="pro_btn_save"):
    row = QHBoxLayout()
    ok = _button(_t(window, ok_key))
    cancel = _button(_t(window, "btn_cancel"))
    ok.setDefault(True)
    row.addStretch(1)
    row.addWidget(ok)
    row.addWidget(cancel)
    layout.addLayout(row)
    return ok, cancel


# --------------------------------------------------------------- exports
class ExportDialog(QDialog):
    LABELS = {
        "srt": "pro_fmt_srt", "txt": "pro_fmt_txt", "vtt": "pro_fmt_vtt",
        "docx": "pro_fmt_docx", "html": "pro_fmt_html", "csv": "pro_fmt_csv",
        "json": "pro_fmt_json",
    }

    def __init__(self, window):
        super().__init__(window)
        settings = vt_pro.load()
        _prepare(self, window, _t(window, "pro_export_title"))
        layout = QVBoxLayout(self)
        intro = QLabel(_t(window, "pro_export_intro"))
        intro.setWordWrap(True)
        layout.addWidget(intro)
        self.checks = {}
        for fmt in vt_pro.EXPORT_FORMATS:
            check = QCheckBox(_t(window, self.LABELS[fmt]))
            check.setAccessibleName(_t(window, self.LABELS[fmt]).replace("&", ""))
            check.setChecked(fmt in settings["export_formats"])
            layout.addWidget(check)
            self.checks[fmt] = check
        self.timestamps = QCheckBox(_t(window, "pro_export_timestamps"))
        self.timestamps.setAccessibleName(_t(window, "pro_export_timestamps").replace("&", ""))
        self.timestamps.setChecked(bool(settings["export_timestamps"]))
        layout.addWidget(self.timestamps)
        self.batch = QCheckBox(_t(window, "pro_export_batch"))
        self.batch.setAccessibleName(_t(window, "pro_export_batch").replace("&", ""))
        self.batch.setChecked(bool(settings["batch_formats"]))
        layout.addWidget(self.batch)
        self.ok, cancel = _ok_cancel(window, layout, "pro_btn_choose_folder")
        self.ok.clicked.connect(self.accept)
        cancel.clicked.connect(self.reject)
        self.checks[vt_pro.EXPORT_FORMATS[0]].setFocus()
        _finish(self)

    def chosen(self):
        return [fmt for fmt, check in self.checks.items() if check.isChecked()]


def export_formats(window):
    if not require_pro(window, "pro_feat_formats") or _busy(window):
        return
    subtitles = _subtitles_or_warn(window)
    if subtitles is None:
        return
    dialog = ExportDialog(window)
    accepted = dialog.exec() == QDialog.DialogCode.Accepted
    formats = dialog.chosen()
    timestamps = dialog.timestamps.isChecked()
    batch = dialog.batch.isChecked()
    dialog.deleteLater()
    if not accepted:
        _announce(window, _t(window, "msg_task_cancelled"))
        return
    vt_pro.save({"export_formats": formats, "export_timestamps": timestamps, "batch_formats": batch})
    if not formats:
        QMessageBox.warning(window, _t(window, "pro_export_title"), _t(window, "pro_export_none"))
        return
    start = getattr(window, "last_output_folder", "") or (
        os.path.dirname(window.video_path) if window.video_path else os.path.expanduser("~"))
    folder = QFileDialog.getExistingDirectory(window, _t(window, "pro_export_folder"), start)
    if not folder:
        _announce(window, _t(window, "msg_task_cancelled"))
        return
    stem = os.path.splitext(os.path.basename(window.video_path))[0] if window.video_path else "transcript"
    existing = [stem + "." + fmt for fmt in formats if os.path.exists(os.path.join(folder, stem + "." + fmt))]
    if existing:
        answer = QMessageBox.question(
            window, _t(window, "pro_export_title"),
            _t(window, "pro_export_overwrite", files=", ".join(existing)),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            _announce(window, _t(window, "msg_task_cancelled"))
            return
    language = getattr(window, "detected_language", "") or ""
    try:
        written = vt_pro.export_many(folder, stem, formats, subtitles, title=stem,
                                     language=language, timestamps=timestamps)
    except OSError as exc:
        QMessageBox.warning(window, window.t("title_export_failed"), str(exc))
        return
    window.last_output_folder = folder
    if hasattr(window, "_mark_exported"):
        window._mark_exported()
    names = ", ".join(os.path.basename(path) for path in written)
    window.announce(_t(window, "pro_export_done", count=len(written), folder=folder, files=names),
                    show_box=True)


def batch_extras(subtitles, folder, stem, language=""):
    """Used by the batch queue: corrections and the chosen Pro formats.

    Returns ``(subtitles, written_paths)``; does nothing without Pro.
    """
    if not vt_license.is_pro():
        return subtitles, []
    settings = vt_pro.load()
    subtitles, _count = vt_pro.apply_replacements(subtitles, settings["replacements"])
    written = []
    if settings["batch_formats"]:
        extra = [fmt for fmt in settings["export_formats"] if fmt not in ("srt", "txt")]
        written = vt_pro.export_many(folder, stem, extra, subtitles, title=stem,
                                     language=language, timestamps=settings["export_timestamps"])
    return subtitles, written


# ---------------------------------------------------------- find/replace
class FindReplaceDialog(QDialog):
    """Modeless, like Notepad's: the editor stays usable while it is open."""

    def __init__(self, window, replace=False):
        super().__init__(window)
        self.window_ref = window
        _prepare(self, window, _t(window, "pro_find_title"))
        self.setModal(False)
        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.find_edit = QLineEdit()
        self.replace_edit = QLineEdit()
        _labelled(form, _t(window, "pro_lbl_find"), self.find_edit)
        _labelled(form, _t(window, "pro_lbl_replace"), self.replace_edit,
                  _t(window, "pro_replace_d"))
        layout.addLayout(form)
        options = QHBoxLayout()
        self.case = QCheckBox(_t(window, "pro_chk_case"))
        self.words = QCheckBox(_t(window, "pro_chk_words"))
        self.regex = QCheckBox(_t(window, "pro_chk_regex"))
        for check in (self.case, self.words, self.regex):
            check.setAccessibleName(check.text().replace("&", ""))
            options.addWidget(check)
        layout.addLayout(options)
        self.result = QLabel("")
        self.result.setWordWrap(True)
        self.result.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.result.setAccessibleName(_t(window, "pro_find_result"))
        layout.addWidget(self.result)
        row = QHBoxLayout()
        self.next_button = _button(_t(window, "pro_btn_find_next"))
        self.prev_button = _button(_t(window, "pro_btn_find_prev"))
        self.replace_button = _button(_t(window, "pro_btn_replace"))
        self.all_button = _button(_t(window, "pro_btn_replace_all"))
        self.close_button = _button(_t(window, "btn_close"))
        self.next_button.clicked.connect(lambda: self.find(False))
        self.prev_button.clicked.connect(lambda: self.find(True))
        self.replace_button.clicked.connect(self.replace_one)
        self.all_button.clicked.connect(self.replace_all)
        self.close_button.clicked.connect(self.close)
        for button in (self.next_button, self.prev_button, self.replace_button,
                       self.all_button, self.close_button):
            row.addWidget(button)
        layout.addLayout(row)
        # No default button: Enter in either box is handled below, so a
        # default button would run the search a second time.
        self.find_edit.returnPressed.connect(lambda: self.find(False))
        self.replace_edit.returnPressed.connect(self.replace_one)
        _finish(self)
        self.focus_for(replace)

    def focus_for(self, replace=False):
        editor = self.window_ref.editor
        selected = editor.textCursor().selectedText()
        if selected and " " not in selected and len(selected) < 200:
            self.find_edit.setText(selected)
        target = self.replace_edit if replace and self.find_edit.text() else self.find_edit
        target.setFocus()
        target.selectAll()

    def options(self):
        return {"match_case": self.case.isChecked(), "whole_word": self.words.isChecked(),
                "use_regex": self.regex.isChecked()}

    def _say(self, text):
        self.result.setText(text)
        self.result.setAccessibleName(_t(self.window_ref, "pro_find_result") + ": " + text)
        _announce(self.window_ref, text)

    def _pattern_ok(self):
        try:
            vt_pro.build_pattern(self.find_edit.text() or "x", **self.options())
            return True
        except Exception as exc:  # noqa: BLE001 - re.error and friends
            self._say(_t(self.window_ref, "pro_find_bad_regex", error=str(exc)))
            return False

    def find(self, backwards=False):
        return find_in_editor(self.window_ref, self.find_edit.text(), backwards,
                              say=self._say, **self.options()) if self._pattern_ok() else False

    def replace_one(self):
        window = self.window_ref
        if not self.find_edit.text() or not self._pattern_ok() or not window.editor.isEnabled():
            return
        cursor = window.editor.textCursor()
        selected = cursor.selectedText()
        pattern = vt_pro.build_pattern(self.find_edit.text(), **self.options())
        if selected and pattern.fullmatch(selected):
            if self.regex.isChecked():
                replacement = pattern.sub(self.replace_edit.text(), selected, count=1)
            else:
                replacement = self.replace_edit.text()
            cursor.insertText(replacement)
            window.editor.setTextCursor(cursor)
        self.find(False)

    def replace_all(self):
        window = self.window_ref
        if not self.find_edit.text() or not self._pattern_ok() or not window.editor.isEnabled():
            return
        text = window.editor.toPlainText()
        try:
            new_text, count = vt_pro.replace_all(text, self.find_edit.text(),
                                                 self.replace_edit.text(), **self.options())
        except Exception as exc:  # noqa: BLE001 - a bad \\1 group in the replacement
            self._say(_t(window, "pro_find_bad_regex", error=str(exc)))
            return
        if count:
            # One edit block: a single Ctrl+Z undoes the whole replacement.
            cursor = QTextCursor(window.editor.document())
            cursor.beginEditBlock()
            cursor.select(QTextCursor.SelectionType.Document)
            cursor.insertText(new_text)
            cursor.endEditBlock()
        self._say(_t(window, "pro_replaced", count=count))

    def closeEvent(self, event):
        window = self.window_ref
        window._find_state = (self.find_edit.text(), self.options())
        super().closeEvent(event)
        window.editor.setFocus()


def find_in_editor(window, text, backwards=False, say=None, **options):
    """Select the next match in the editor and read out its caption line."""
    say = say or (lambda message: _announce(window, message))
    if not text:
        say(_t(window, "pro_find_empty"))
        return False
    window._find_state = (text, options)
    editor = window.editor
    cursor = editor.textCursor()
    position = cursor.selectionStart() if backwards else cursor.selectionEnd()
    found = vt_pro.find_next(editor.toPlainText(), text, position, backwards, **options)
    if found is None:
        say(_t(window, "pro_find_none", text=text))
        return False
    start, end = found
    cursor.setPosition(start)
    cursor.setPosition(end, QTextCursor.MoveMode.KeepAnchor)
    editor.setTextCursor(cursor)
    editor.ensureCursorVisible()
    block = editor.document().findBlock(start)
    say(_t(window, "pro_find_found", line=block.blockNumber() + 1, text=block.text()[:160]))
    return True


def open_find(window, replace=False):
    if not require_pro(window, "pro_feat_find"):
        return
    dialog = getattr(window, "_find_dialog", None)
    if dialog is None:
        dialog = FindReplaceDialog(window, replace)
        window._find_dialog = dialog
        state = getattr(window, "_find_state", None)
        if state and not dialog.find_edit.text():
            dialog.find_edit.setText(state[0])
            dialog.case.setChecked(state[1].get("match_case", False))
            dialog.words.setChecked(state[1].get("whole_word", False))
            dialog.regex.setChecked(state[1].get("use_regex", False))
        dialog.focus_for(replace)
    else:
        dialog.focus_for(replace)
    dialog.show()
    dialog.raise_()
    dialog.activateWindow()


def find_again(window, backwards=False):
    if not require_pro(window, "pro_feat_find"):
        return
    state = getattr(window, "_find_state", None)
    if not state or not state[0]:
        open_find(window)
        return
    find_in_editor(window, state[0], backwards, **state[1])


# ---------------------------------------------------------------- glossary
class GlossaryDialog(QDialog):
    def __init__(self, window):
        super().__init__(window)
        settings = vt_pro.load()
        _prepare(self, window, _t(window, "pro_glossary_title"))
        layout = QVBoxLayout(self)
        intro = QLabel(_t(window, "pro_glossary_intro"))
        intro.setWordWrap(True)
        layout.addWidget(intro)
        terms_label = QLabel(_t(window, "pro_lbl_terms"))
        self.terms = QPlainTextEdit("\n".join(settings["glossary_terms"]))
        self.terms.setTabChangesFocus(True)
        _text_direction(self.terms, window)
        self.terms.setAccessibleName(_t(window, "pro_lbl_terms").replace("&", "").rstrip(":"))
        self.terms.setAccessibleDescription(_t(window, "pro_terms_d"))
        terms_label.setBuddy(self.terms)
        layout.addWidget(terms_label)
        layout.addWidget(self.terms, 1)
        fixes_label = QLabel(_t(window, "pro_lbl_fixes"))
        self.fixes = QPlainTextEdit(vt_pro.format_replacements(settings["replacements"]))
        self.fixes.setTabChangesFocus(True)
        _text_direction(self.fixes, window)
        self.fixes.setAccessibleName(_t(window, "pro_lbl_fixes").replace("&", "").rstrip(":"))
        self.fixes.setAccessibleDescription(_t(window, "pro_fixes_d"))
        fixes_label.setBuddy(self.fixes)
        layout.addWidget(fixes_label)
        layout.addWidget(self.fixes, 1)
        self.apply_now = QCheckBox(_t(window, "pro_chk_apply_now"))
        self.apply_now.setAccessibleName(_t(window, "pro_chk_apply_now").replace("&", ""))
        self.apply_now.setEnabled(bool(window.editor.toPlainText().strip()))
        layout.addWidget(self.apply_now)
        ok, cancel = _ok_cancel(window, layout)
        ok.clicked.connect(self.accept)
        cancel.clicked.connect(self.reject)
        self.resize(640, 560)
        self.terms.setFocus()
        _finish(self)


def open_glossary(window):
    if not require_pro(window, "pro_feat_glossary") or _busy(window):
        return
    dialog = GlossaryDialog(window)
    accepted = dialog.exec() == QDialog.DialogCode.Accepted
    terms = vt_pro.parse_terms(dialog.terms.toPlainText())
    pairs = vt_pro.parse_replacements(dialog.fixes.toPlainText())
    apply_now = dialog.apply_now.isChecked()
    dialog.deleteLater()
    if not accepted:
        _announce(window, _t(window, "msg_task_cancelled"))
        return
    vt_pro.save({"glossary_terms": terms, "replacements": pairs})
    message = _t(window, "pro_glossary_saved", terms=len(terms), fixes=len(pairs))
    if apply_now:
        subtitles = _subtitles_or_warn(window)
        if subtitles is not None:
            subtitles, count = vt_pro.apply_replacements(subtitles, pairs)
            _set_subtitles(window, subtitles)
            message += " " + _t(window, "pro_corrections_applied", count=count)
    _announce(window, message)


def glossary_prompt() -> str:
    """Recogniser hint for a transcription that is about to start ('' without Pro)."""
    if not vt_license.is_pro():
        return ""
    return vt_pro.glossary_prompt(vt_pro.load()["glossary_terms"])


def apply_corrections(window, subtitles):
    """After transcription or translation: the automatic corrections (Pro)."""
    if not vt_license.is_pro():
        return subtitles, 0
    pairs = vt_pro.load()["replacements"]
    if not pairs:
        return subtitles, 0
    return vt_pro.apply_replacements(subtitles, pairs)


# ------------------------------------------------------------ timing tools
def shift_timing(window):
    if not require_pro(window, "pro_feat_timing") or _busy(window):
        return
    subtitles = _subtitles_or_warn(window)
    if subtitles is None:
        return
    dialog = QDialog(window)
    _prepare(dialog, window, _t(window, "pro_shift_title"))
    layout = QVBoxLayout(dialog)
    form = QFormLayout()
    spin = QDoubleSpinBox()
    spin.setRange(-36000.0, 36000.0)
    spin.setDecimals(2)
    spin.setSingleStep(0.1)
    spin.setValue(0.0)
    _labelled(form, _t(window, "pro_lbl_shift"), spin, _t(window, "pro_shift_d"))
    layout.addLayout(form)
    ok, cancel = _ok_cancel(window, layout, "pro_btn_apply")
    ok.clicked.connect(dialog.accept)
    cancel.clicked.connect(dialog.reject)
    spin.setFocus()
    spin.selectAll()
    _finish(dialog)
    accepted = dialog.exec() == QDialog.DialogCode.Accepted
    seconds = spin.value()
    dialog.deleteLater()
    if not accepted or not seconds:
        _announce(window, _t(window, "msg_task_cancelled"))
        return
    shifted, dropped = vt_pro.shift_subtitles(subtitles, seconds)
    _set_subtitles(window, shifted)
    message = _t(window, "pro_shift_done", seconds="%+.2f" % seconds, count=len(shifted))
    if dropped:
        message += " " + _t(window, "pro_shift_dropped", count=dropped)
    _announce(window, message)


def reformat_lines(window):
    if not require_pro(window, "pro_feat_lines") or _busy(window):
        return
    subtitles = _subtitles_or_warn(window)
    if subtitles is None:
        return
    settings = vt_pro.load()
    dialog = QDialog(window)
    _prepare(dialog, window, _t(window, "pro_lines_title"))
    layout = QVBoxLayout(dialog)
    intro = QLabel(_t(window, "pro_lines_intro"))
    intro.setWordWrap(True)
    layout.addWidget(intro)
    form = QFormLayout()
    chars = QSpinBox()
    chars.setRange(20, 80)
    chars.setValue(settings["max_chars"])
    lines = QSpinBox()
    lines.setRange(1, 3)
    lines.setValue(settings["max_lines"])
    _labelled(form, _t(window, "pro_lbl_chars"), chars)
    _labelled(form, _t(window, "pro_lbl_lines"), lines)
    layout.addLayout(form)
    ok, cancel = _ok_cancel(window, layout, "pro_btn_apply")
    ok.clicked.connect(dialog.accept)
    cancel.clicked.connect(dialog.reject)
    chars.setFocus()
    _finish(dialog)
    accepted = dialog.exec() == QDialog.DialogCode.Accepted
    max_chars, max_lines = chars.value(), lines.value()
    dialog.deleteLater()
    if not accepted:
        _announce(window, _t(window, "msg_task_cancelled"))
        return
    vt_pro.save({"max_chars": max_chars, "max_lines": max_lines})
    if not window.show_timestamps:
        # Several lines per caption need the timestamp layout to stay readable.
        window.timestamps_check.setChecked(True)
    result, split = vt_pro.reformat_subtitles(subtitles, max_chars, max_lines)
    _set_subtitles(window, result)
    _announce(window, _t(window, "pro_lines_done", count=len(result), split=split))


# ---------------------------------------------------------- caption style
def caption_style(window):
    if not require_pro(window, "pro_feat_style"):
        return
    settings = vt_pro.load()
    dialog = QDialog(window)
    _prepare(dialog, window, _t(window, "pro_style_title"))
    layout = QVBoxLayout(dialog)
    intro = QLabel(_t(window, "pro_style_intro"))
    intro.setWordWrap(True)
    layout.addWidget(intro)
    form = QFormLayout()
    combos = {}
    for key, options, label in (
        ("style_size", tuple(vt_pro.STYLE_SIZES), "pro_lbl_size"),
        ("style_color", tuple(vt_pro.STYLE_COLORS), "pro_lbl_color"),
        ("style_background", tuple(vt_pro.STYLE_BACKGROUNDS), "pro_lbl_background"),
        ("style_position", vt_pro.STYLE_POSITIONS, "pro_lbl_position"),
    ):
        combo = QComboBox()
        for option in options:
            combo.addItem(_t(window, "pro_style_" + option), option)
        combo.setCurrentIndex(max(0, combo.findData(settings[key])))
        _labelled(form, _t(window, label), combo)
        combos[key] = combo
    layout.addLayout(form)
    ok, cancel = _ok_cancel(window, layout)
    ok.clicked.connect(dialog.accept)
    cancel.clicked.connect(dialog.reject)
    combos["style_size"].setFocus()
    _finish(dialog)
    accepted = dialog.exec() == QDialog.DialogCode.Accepted
    values = {key: combo.currentData() for key, combo in combos.items()}
    dialog.deleteLater()
    if not accepted:
        _announce(window, _t(window, "msg_task_cancelled"))
        return
    vt_pro.save(values)
    _announce(window, _t(window, "pro_style_saved"))


def render_style():
    """Caption style for a render that is about to start (None without Pro)."""
    if not vt_license.is_pro():
        return None
    return vt_pro.render_style()


# ------------------------------------------------------------ caption check
def caption_report(lang: str, subtitles, settings=None) -> str:
    settings = settings or vt_pro.load()
    stats = vt_pro.statistics(subtitles, settings["max_chars"], settings["max_lines"])
    lines = [
        tr(lang, "pro_stats_captions", count=stats["captions"]),
        tr(lang, "pro_stats_words", count=stats["words"]),
        tr(lang, "pro_stats_chars", count=stats["characters"]),
        tr(lang, "pro_stats_span", time=vt_pro.clock(stats["span_seconds"])),
        tr(lang, "pro_stats_speaking", time=vt_pro.clock(stats["speaking_seconds"])),
        tr(lang, "pro_stats_wpm", count=stats["words_per_minute"]),
        tr(lang, "pro_stats_average", seconds=stats["average_seconds"]),
        "",
    ]
    issues = stats["issues"]
    if not issues:
        lines.append(tr(lang, "pro_check_ok"))
    else:
        lines.append(tr(lang, "pro_check_heading", count=len(issues)))
        for number, kind, value in issues:
            lines.append(tr(lang, "pro_issue_" + kind, num=number, value=value,
                            limit={"fast": vt_pro.READING_SPEED_CPS, "short": vt_pro.MIN_DURATION,
                                   "long": vt_pro.MAX_DURATION, "wide": settings["max_chars"],
                                   "lines": settings["max_lines"], "overlap": 0}[kind]))
    return "\n".join(lines)


def show_statistics(window):
    if not require_pro(window, "pro_feat_check"):
        return
    subtitles = _subtitles_or_warn(window)
    if subtitles is None:
        return
    report = caption_report(_lang(window), subtitles)
    dialog = QDialog(window)
    _prepare(dialog, window, _t(window, "pro_check_title"))
    layout = QVBoxLayout(dialog)
    label = QLabel(_t(window, "pro_lbl_report"))
    view = QPlainTextEdit(report)
    view.setReadOnly(True)
    view.setTabChangesFocus(True)
    _text_direction(view, window)
    view.setAccessibleName(_t(window, "pro_lbl_report").replace("&", "").rstrip(":"))
    label.setBuddy(view)
    layout.addWidget(label)
    layout.addWidget(view, 1)
    row = QHBoxLayout()
    copy = _button(_t(window, "pro_btn_copy_report"))
    close = _button(_t(window, "btn_close"))
    close.setDefault(True)

    def do_copy():
        QApplication.clipboard().setText(report)
        _announce(window, _t(window, "pro_report_copied"))

    copy.clicked.connect(do_copy)
    close.clicked.connect(dialog.accept)
    row.addStretch(1)
    row.addWidget(copy)
    row.addWidget(close)
    layout.addLayout(row)
    dialog.resize(700, 520)
    view.setFocus()
    _finish(dialog)
    dialog.exec()
    dialog.deleteLater()


# -------------------------------------------------------------------- menu
def build_pro_menu(window, top_menu):
    """The Pro menu: every item works for Free users too -- it offers the trial."""
    menu = top_menu("menu_pro")
    make = window._make_action
    make(menu, "act_pro_export", lambda: export_formats(window), "Ctrl+Shift+F")
    menu.addSeparator()
    make(menu, "act_pro_find", lambda: open_find(window, False), "Ctrl+F")
    make(menu, "act_pro_replace", lambda: open_find(window, True), "Ctrl+H")
    make(menu, "act_pro_find_next", lambda: find_again(window, False), "F3")
    make(menu, "act_pro_find_prev", lambda: find_again(window, True), "Shift+F3")
    menu.addSeparator()
    make(menu, "act_pro_glossary", lambda: open_glossary(window), "Ctrl+Shift+K")
    make(menu, "act_pro_shift", lambda: shift_timing(window), "Ctrl+J")
    make(menu, "act_pro_lines", lambda: reformat_lines(window), "Ctrl+L")
    make(menu, "act_pro_style", lambda: caption_style(window), "Ctrl+Shift+O")
    make(menu, "act_pro_check", lambda: show_statistics(window), "Ctrl+Shift+I")
    return menu


def startup_notice(window):
    """Quiet status-line reminder; never a pop-up at start-up."""
    try:
        status = vt_license.status()
    except Exception:  # noqa: BLE001
        return
    if status["state"] == vt_license.STATE_TRIAL and status["days_left"] <= 3:
        _announce(window, _t(window, "pro_trial_ending", days=status["days_left"]))
    elif status["state"] == vt_license.STATE_TRIAL_ENDED:
        window.statusBar().showMessage(_t(window, "pro_status_trial_ended"))


__all__ = [
    "build_pro_menu", "require_pro", "show_license_dialog", "edition_suffix",
    "glossary_prompt", "apply_corrections", "render_style", "batch_extras",
    "startup_notice",
]
