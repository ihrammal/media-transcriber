"""Keyboard navigation and optional descriptions in unified settings."""
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
import pytest


@pytest.mark.parametrize("lang", ["en", "ar"])
def test_settings_pages_do_not_trap_keyboard_on_groupings(qapp, profile, lang):
    from vt_settings import SettingsDialog
    dialog = SettingsDialog(lang)
    dialog.show()
    qapp.processEvents()
    for index in range(dialog.tabs.count()):
        scroll = dialog.tabs.widget(index)
        assert scroll.focusPolicy() == Qt.FocusPolicy.NoFocus
        assert scroll.accessibleName() == dialog.tabs.tabText(index)
        assert scroll.widget().accessibleName() == dialog.tabs.tabText(index)
    dialog.tabs.setCurrentIndex(0)
    dialog.tabs.tabBar().setFocus()
    QTest.keyClick(dialog.tabs.tabBar(), Qt.Key.Key_Tab)
    assert dialog.focusWidget() == dialog.interface_choice
    assert ("updates" if lang == "en" else "تحديثات") in dialog.auto_update_choice.accessibleName()
    dialog.close()


def test_pages_and_keyboard_navigation(qapp, profile, fake_secrets):
    from vt_settings import SettingsDialog
    dialog = SettingsDialog()
    dialog.show()
    qapp.processEvents()
    assert dialog.tabs.count() == 4
    dialog.interface_choice.setFocus()
    QTest.keyClick(dialog.interface_choice, Qt.Key.Key_Tab, Qt.KeyboardModifier.ControlModifier)
    assert dialog.tabs.currentIndex() == 1
    QTest.keyClick(dialog.tabs, Qt.Key.Key_Tab, Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier)
    assert dialog.tabs.currentIndex() == 0
    dialog.tabs.tabBar().setFocus()
    QTest.keyClick(dialog.tabs.tabBar(), Qt.Key.Key_Right)
    assert dialog.tabs.currentIndex() == 1
    dialog.close()


def test_hints_remain_off_after_translation_and_progress(qapp, profile):
    import vt_a11y
    from PySide6.QtGui import QAccessible
    from media_transcriber_app import MainWindow
    vt_a11y.update(read_hints=False)
    window = MainWindow("en")
    assert window.open_button.accessibleName()
    assert window.open_button.accessibleDescription() == ""
    assert window.open_button.toolTip() == ""
    assert QAccessible.queryAccessibleInterface(window.open_button).text(QAccessible.Text.Description) == ""
    window.on_progress(25)
    window.interface_combo.setCurrentIndex(1)
    assert window.open_button.accessibleName()
    assert window.open_button.accessibleDescription() == ""
    assert window.progress_bar.accessibleDescription() == ""
    assert window.open_button.toolTip() == ""
    assert window.editor.placeholderText() == window.t("editor_placeholder")
    vt_a11y.update(read_hints=True)
    vt_a11y.apply(window)
    assert window.open_button.accessibleDescription()
    assert window.open_button.toolTip() == window.t("shortcut_hint", keys="Ctrl+O")
    window.deleteLater()
    qapp.processEvents()


def test_save_preferences_and_reopen(qapp, profile, fake_secrets):
    import vt_a11y
    import vt_prefs
    import update_checker
    from vt_settings import SettingsDialog
    dialog = SettingsDialog()
    dialog.accessibility_checks["read_hints"].setChecked(False)
    dialog.auto_update_choice.setChecked(False)
    dialog.timestamps_choice.setChecked(False)
    dialog._on_save()
    assert vt_a11y.load()["read_hints"] is False
    assert vt_prefs.load()["show_timestamps"] == "false"
    assert update_checker.load_settings()["auto_check"] is False
    reopened = SettingsDialog()
    assert reopened.accessibility_checks["read_hints"].isChecked() is False
    assert reopened.save_button.accessibleName()
    assert reopened.save_button.accessibleDescription() == ""
    reopened.close()


def test_switching_to_arabic_updates_group_and_menu_descriptions(qapp, profile):
    import re
    from media_transcriber_app import MainWindow
    from PySide6.QtWidgets import QDialogButtonBox
    window = MainWindow("en")
    window.interface_combo.setCurrentIndex(1)
    for widget, _ in window._title_map:
        assert not re.search(r"[A-Za-z]", widget.accessibleName())
        assert widget.accessibleName()
    assert "إمكانية الوصول" in window.menuBar().accessibleDescription()
    assert "Accessible Video Transcriber" not in window.windowTitle()
    assert window.interface_combo.itemText(0) == "الإنجليزية"
    assert window.drop_hint.accessibleName() == window.t("lbl_drop_hint")
    buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
    assert not re.search(r"[A-Za-z]", buttons.button(QDialogButtonBox.StandardButton.Cancel).text())
    window.deleteLater()
    qapp.processEvents()


def test_arabic_welcome_contains_no_english(qapp, profile):
    import re
    import vt_setup
    dialog = vt_setup._WelcomePanel("ar")
    assert not re.search(r"[A-Za-z]", dialog.message.text())
    assert not re.search(r"[A-Za-z]", dialog.continue_button.accessibleDescription())
    assert vt_setup.tr("ar", "farewell_message") != vt_setup.FAREWELL_TEXT
    dialog.deleteLater()
    qapp.processEvents()


def test_saved_preferences_update_main_window_and_menus(qapp, profile, fake_secrets):
    import vt_setup
    from media_transcriber_app import MainWindow
    from vt_settings import SettingsDialog
    window = MainWindow("en")
    dialog = SettingsDialog(parent=window)
    dialog.interface_choice.setCurrentIndex(1)
    dialog.timestamps_choice.setChecked(False)
    dialog.auto_update_choice.setChecked(False)
    dialog.accessibility_checks["read_hints"].setChecked(False)
    dialog._on_save()
    assert window.current_lang == "ar"
    assert vt_setup.saved_language() == "ar"
    assert window.timestamps_check.isChecked() is False
    assert window._auto_update_action.isChecked() is False
    assert window.open_button.accessibleDescription() == ""
    window.deleteLater()
    qapp.processEvents()


def test_credential_error_keeps_settings_open_and_shows_localized_message(qapp, profile, monkeypatch):
    from unittest.mock import Mock
    from PySide6.QtWidgets import QMessageBox
    import vt_prefs
    from vt_settings import SettingsDialog

    dialog = SettingsDialog(lang="ar")
    warn = Mock()
    monkeypatch.setattr(QMessageBox, "warning", warn)
    monkeypatch.setattr(vt_prefs, "save", Mock(side_effect=vt_prefs.CredentialSaveError))
    dialog._on_save()
    warn.assert_called_once_with(dialog, dialog.t("title_settings_error"), dialog.t("err_secure_prefs_save"))
    assert not getattr(dialog, "saved_data", None)
    dialog.close()
