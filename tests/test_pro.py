"""Pro edition: licence keys, the trial, and the Pro features."""

from __future__ import annotations

import datetime as dt
import io
import json
import os
import re
import zipfile
from datetime import timedelta

import pytest
import srt

import vt_ed25519
import vt_license
import vt_pro

# A throw-away signing key used only by these tests.
TEST_SECRET = bytes(range(32))
TEST_PUBLIC = vt_ed25519.public_key(TEST_SECRET).hex()


@pytest.fixture()
def test_key(monkeypatch):
    """Make the program trust the test signing key instead of the real one."""
    real_parse = vt_license.parse_key
    monkeypatch.setattr(vt_license, "parse_key",
                        lambda key, public_key_hex=TEST_PUBLIC: real_parse(key, public_key_hex))
    return lambda name="Tester", **kw: vt_license.make_key(TEST_SECRET, name, **kw)


def _subs(*items):
    return [srt.Subtitle(i, timedelta(seconds=a), timedelta(seconds=b), text)
            for i, (a, b, text) in enumerate(items, start=1)]


# ------------------------------------------------------------------ crypto
def test_ed25519_matches_rfc8032_vector():
    secret = bytes.fromhex("9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60")
    public = bytes.fromhex("d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a")
    assert vt_ed25519.public_key(secret) == public
    signature = vt_ed25519.sign(secret, b"")
    assert vt_ed25519.verify(public, b"", signature)
    assert not vt_ed25519.verify(public, b"x", signature)


def test_the_program_ships_only_a_public_key():
    import pathlib

    root = pathlib.Path(__file__).resolve().parents[1]
    for path in root.glob("*.py"):
        text = path.read_text(encoding="utf-8")
        assert "private_key_hex" not in text, path.name
    assert len(bytes.fromhex(vt_license.PUBLIC_KEY_HEX)) == 32


# -------------------------------------------------------------------- keys
def test_a_key_round_trips_with_an_arabic_name(test_key):
    key = test_key("إيمان رمّال", serial=42)
    assert key.startswith("AMTP-")
    info = vt_license.parse_key(key)
    assert info["name"] == "إيمان رمّال"
    assert info["serial"] == 42
    assert info["expires"] is None


def test_pasted_keys_with_spaces_and_line_breaks_are_accepted(test_key):
    key = test_key().lower().replace("-", " ")
    messy = "  " + key[:60] + "\n" + key[60:] + " "
    assert vt_license.parse_key(messy)["name"] == "Tester"


def test_tampered_foreign_and_garbage_keys_are_rejected(test_key):
    key = test_key()
    flipped = key[:-3] + ("A" if key[-3] != "A" else "B") + key[-2:]
    with pytest.raises(vt_license.LicenseError) as error:
        vt_license.parse_key(flipped)
    assert error.value.code == "signature"
    other = vt_license.make_key(bytes(32), "Someone")
    with pytest.raises(vt_license.LicenseError) as error:
        vt_license.parse_key(other)
    assert error.value.code == "signature"
    with pytest.raises(vt_license.LicenseError) as error:
        vt_license.parse_key("hello")
    assert error.value.code == "format"


def test_real_public_key_rejects_test_keys():
    key = vt_license.make_key(TEST_SECRET, "Tester")
    with pytest.raises(vt_license.LicenseError):
        vt_license.parse_key(key)


def test_expiring_keys(test_key, monkeypatch):
    key = test_key(license_type=vt_license.TYPE_EXPIRING, expires=dt.date(2030, 1, 1))
    assert vt_license.parse_key(key)["expires"] == dt.date(2030, 1, 1)
    monkeypatch.setattr(vt_license, "_today", lambda: dt.date(2030, 1, 2))
    with pytest.raises(vt_license.LicenseError) as error:
        vt_license.parse_key(key)
    assert error.value.code == "expired"
    with pytest.raises(ValueError):
        test_key(license_type=vt_license.TYPE_EXPIRING, expires=dt.date(2023, 1, 1))


def test_activation_status_and_removal(test_key, profile):
    assert vt_license.status()["state"] == vt_license.STATE_FREE
    assert not vt_license.is_pro()
    vt_license.activate(test_key("Buyer"))
    status = vt_license.status()
    assert status["state"] == vt_license.STATE_PRO and status["name"] == "Buyer"
    assert vt_license.is_pro()
    vt_license.deactivate()
    assert not vt_license.is_pro()


def test_the_licence_survives_a_deleted_data_file(test_key, profile):
    vt_license.activate(test_key("Buyer"))
    os.remove(vt_license.license_path())
    assert vt_license.is_pro()


# ------------------------------------------------------------------- trial
def test_trial_runs_for_fourteen_days_once(profile, monkeypatch):
    today = dt.date(2026, 11, 17)
    monkeypatch.setattr(vt_license, "_today", lambda: today)
    assert vt_license.start_trial()
    assert not vt_license.start_trial()
    assert vt_license.status()["days_left"] == 14
    monkeypatch.setattr(vt_license, "_today", lambda: today + timedelta(days=13))
    assert vt_license.is_pro()
    monkeypatch.setattr(vt_license, "_today", lambda: today + timedelta(days=14))
    assert not vt_license.is_pro()
    assert vt_license.status()["state"] == vt_license.STATE_TRIAL_ENDED


def test_deleting_the_file_does_not_restart_the_trial(profile, monkeypatch):
    monkeypatch.setattr(vt_license, "_today", lambda: dt.date(2026, 1, 1))
    vt_license.start_trial()
    os.remove(vt_license.license_path())
    monkeypatch.setattr(vt_license, "_today", lambda: dt.date(2026, 3, 1))
    assert not vt_license.start_trial()
    assert vt_license.status()["state"] == vt_license.STATE_TRIAL_ENDED


def test_moving_the_clock_back_ends_the_trial(profile, monkeypatch):
    monkeypatch.setattr(vt_license, "_today", lambda: dt.date(2026, 1, 1))
    vt_license.start_trial()
    monkeypatch.setattr(vt_license, "_today", lambda: dt.date(2026, 1, 10))
    assert vt_license.is_pro()  # records "last seen" = 10 January
    monkeypatch.setattr(vt_license, "_today", lambda: dt.date(2026, 1, 3))
    assert not vt_license.is_pro()


# ---------------------------------------------------------------- features
def test_exports_write_every_format(tmp_path):
    subs = _subs((0, 2, "Hello world"), (2, 4.5, "مرحبا بالعالم"))
    written = vt_pro.export_many(str(tmp_path), "talk", vt_pro.EXPORT_FORMATS, subs, title="Talk")
    assert sorted(p.rsplit(".", 1)[1] for p in written) == sorted(vt_pro.EXPORT_FORMATS)
    vtt = (tmp_path / "talk.vtt").read_text(encoding="utf-8")
    assert vtt.startswith("WEBVTT") and "00:00:02.000 --> 00:00:04.500" in vtt
    html_text = (tmp_path / "talk.html").read_text(encoding="utf-8")
    assert "<h1>Talk</h1>" in html_text and "lang=" in html_text and "<ol>" in html_text
    data = json.loads((tmp_path / "talk.json").read_text(encoding="utf-8"))
    assert data["captions"][1]["text"] == "مرحبا بالعالم"
    assert (tmp_path / "talk.csv").read_bytes().startswith(b"\xef\xbb\xbf")
    with zipfile.ZipFile(tmp_path / "talk.docx") as package:
        document = package.read("word/document.xml").decode("utf-8")
        assert "w:pStyle w:val=\"Title\"" in document and "مرحبا بالعالم" in document
        assert "word/styles.xml" in package.namelist()


def test_arabic_html_and_word_are_right_to_left():
    subs = _subs((0, 1, "مرحبا"), (1, 2, "بالعالم"))
    assert "dir=\"rtl\"" in vt_pro.to_html(subs)
    with zipfile.ZipFile(io.BytesIO(vt_pro.to_docx(subs))) as package:
        assert "<w:bidi/>" in package.read("word/document.xml").decode("utf-8")


def test_replace_all_never_touches_timestamps():
    text = "[00:00:01,000 --> 00:00:02,000] the 00 cat\n[00:00:02,000 --> 00:00:03,000] The dog"
    new, count = vt_pro.replace_all(text, "00", "X")
    assert count == 1 and new.startswith("[00:00:01,000 --> 00:00:02,000] the X cat")
    _new, count = vt_pro.replace_all(text, "the", "a", whole_word=True)
    assert count == 2
    _new, count = vt_pro.replace_all(text, "the", "a", whole_word=True, match_case=True)
    assert count == 1
    with pytest.raises(re.error):
        vt_pro.build_pattern("(", use_regex=True)


def test_find_next_wraps_and_goes_backwards():
    text = "one two one"
    assert vt_pro.find_next(text, "one", 1) == (8, 11)
    assert vt_pro.find_next(text, "one", 9) == (0, 3)
    assert vt_pro.find_next(text, "one", 8, backwards=True) == (0, 3)
    assert vt_pro.find_next(text, "zzz", 0) is None


def test_glossary_corrections_are_whole_words_in_any_case():
    subs = _subs((0, 1, "iman ramal said Ramal"), (1, 2, "Ramallah stays"))
    fixed, count = vt_pro.apply_replacements(subs, vt_pro.parse_replacements("ramal = Rammal\nbad line"))
    assert count == 2
    assert fixed[0].content == "iman Rammal said Rammal"
    assert fixed[1].content == "Ramallah stays"
    assert vt_pro.parse_terms("NVDA, JAWS\nBraille\nNVDA") == ["NVDA", "JAWS", "Braille"]
    assert len(vt_pro.glossary_prompt(["x" * 100] * 20)) <= 600


def test_shift_and_reformat():
    subs = _subs((0.5, 2, "a"), (3, 4, "b"))
    shifted, dropped = vt_pro.shift_subtitles(subs, -2.5)
    assert dropped == 1 and shifted[0].start == timedelta(seconds=0.5) and shifted[0].index == 1
    long_caption = _subs((0, 9, " ".join(["word"] * 40)))
    result, split = vt_pro.reformat_subtitles(long_caption, 42, 2)
    assert split == 1 and len(result) > 1
    assert result[0].start == timedelta(0) and result[-1].end == timedelta(seconds=9)
    assert all(len(line) <= 42 for sub in result for line in sub.content.split("\n"))
    assert all(len(sub.content.split("\n")) <= 2 for sub in result)
    assert all(a.end == b.start for a, b in zip(result, result[1:]))


def test_caption_check_finds_problems():
    subs = _subs((0, 0.5, "x" * 50), (0.4, 1.5, "ok"), (2, 12, "slow"))
    kinds = {kind for _num, kind, _value in vt_pro.statistics(subs)["issues"]}
    assert {"fast", "short", "wide", "overlap", "long"} <= kinds


def test_pro_settings_are_validated(profile):
    vt_pro.save({"max_chars": 500, "style_color": "pink", "export_formats": ["vtt", "exe"]})
    settings = vt_pro.load()
    assert settings["max_chars"] == 80
    assert settings["style_color"] == "white"
    assert settings["export_formats"] == ["vtt"]
    style = vt_pro.render_style(settings)
    assert style["color"] == "#FFFFFF" and style["position"] == "bottom"


def test_caption_style_reaches_the_rendered_caption(qapp):
    import vt_render

    plain = vt_render.caption_clip("Hello", 30, 300)
    big = vt_render.caption_clip("Hello", 45, 300, style={"background": 0, "color": "#FFFF00", "outline": 3})
    assert big.h > plain.h
    assert big.w == plain.w == 300


# ------------------------------------------------------------- integration
def test_free_users_are_offered_the_trial_not_the_feature(qapp, profile, monkeypatch):
    import vt_pro_ui
    import media_transcriber_app

    win = media_transcriber_app.MainWindow("en")
    try:
        offered = []

        class FakeUpgrade:
            def __init__(self, window, feature):
                offered.append(feature)
                self.result_action = ""

            def exec(self):
                return 0

            def deleteLater(self):
                pass

        monkeypatch.setattr(vt_pro_ui, "UpgradeDialog", FakeUpgrade)
        assert vt_pro_ui.require_pro(win, "pro_feat_find") is False
        assert offered == ["pro_feat_find"]
        assert vt_pro_ui.glossary_prompt() == ""
        assert vt_pro_ui.render_style() is None
        assert "Pro" not in win.windowTitle()
    finally:
        win.deleteLater()
        qapp.processEvents()


def test_the_trial_unlocks_pro_and_shows_in_the_title(qapp, profile, monkeypatch):
    import vt_pro_ui
    import media_transcriber_app
    from PySide6.QtWidgets import QMessageBox

    monkeypatch.setattr(QMessageBox, "information", lambda *a, **k: QMessageBox.StandardButton.Ok)
    win = media_transcriber_app.MainWindow("en")
    try:
        assert vt_pro_ui.start_trial(win)
        assert vt_license.is_pro()
        assert "Pro trial" in win.windowTitle()
        vt_pro.save({"glossary_terms": ["NVDA"], "replacements": [["ramal", "Rammal"]]})
        assert vt_pro_ui.glossary_prompt() == "NVDA"
        assert vt_pro_ui.render_style()["color"] == "#FFFFFF"
        win._on_transcribe_done(_subs((0, 1, "hello ramal")), "en", "")
        assert "Rammal" in win.editor.toPlainText()
    finally:
        win._transcript_dirty = False
        win.deleteLater()
        qapp.processEvents()


def test_pro_menu_and_dialogs_have_accessible_names(qapp, profile):
    import vt_pro_ui
    import media_transcriber_app
    from PySide6.QtWidgets import QAbstractButton, QLineEdit, QPlainTextEdit

    for lang in ("en", "ar"):
        win = media_transcriber_app.MainWindow(lang)
        try:
            titles = [a.text() for a in win.menuBar().actions()]
            assert win.t("menu_pro") in titles
            for dialog in (vt_pro_ui.LicenseDialog(win), vt_pro_ui.FindReplaceDialog(win),
                           vt_pro_ui.GlossaryDialog(win), vt_pro_ui.ExportDialog(win),
                           vt_pro_ui.UpgradeDialog(win, "pro_feat_find")):
                assert dialog.windowTitle()
                if lang == "ar":
                    assert dialog.layoutDirection().name == "RightToLeft"
                for kind in (QAbstractButton, QLineEdit, QPlainTextEdit):
                    for widget in dialog.findChildren(kind):
                        assert widget.accessibleName().strip(), (lang, type(dialog).__name__, widget)
                dialog.deleteLater()
        finally:
            win.deleteLater()
            qapp.processEvents()


def test_find_selects_the_match_in_the_editor(qapp, profile):
    import vt_pro_ui
    import media_transcriber_app

    win = media_transcriber_app.MainWindow("en")
    try:
        win.editor.setPlainText("first line\nsecond target line")
        said = []
        assert vt_pro_ui.find_in_editor(win, "target", say=said.append)
        assert win.editor.textCursor().selectedText() == "target"
        assert said == ["Line 2: second target line"]
    finally:
        win._transcript_dirty = False
        win.deleteLater()
        qapp.processEvents()


def test_batch_writes_pro_formats_only_with_pro(tmp_path, profile, monkeypatch):
    import vt_pro_ui

    subs = _subs((0, 1, "hello ramal"))
    vt_pro.save({"replacements": [["ramal", "Rammal"]], "export_formats": ["vtt", "srt"]})
    same, written = vt_pro_ui.batch_extras(subs, str(tmp_path), "001_a")
    assert written == [] and same[0].content == "hello ramal"
    monkeypatch.setattr(vt_license, "is_pro", lambda: True)
    fixed, written = vt_pro_ui.batch_extras(subs, str(tmp_path), "001_a")
    assert fixed[0].content == "hello Rammal"
    assert [os.path.basename(p) for p in written] == ["001_a.vtt"]


def test_pro_strings_exist_in_both_languages():
    from vt_i18n_pro import PRO_TR

    assert set(PRO_TR["en"]) == set(PRO_TR["ar"])
    for key, english in PRO_TR["en"].items():
        found = set(re.findall(r"\{(\w+)\}", english))
        assert found == set(re.findall(r"\{(\w+)\}", PRO_TR["ar"][key])), key


def test_switching_the_interface_language_translates_the_pro_menu(qapp, profile, monkeypatch):
    import media_transcriber_app
    import vt_setup

    monkeypatch.setattr(vt_setup, "save_setup", lambda lang: None)
    win = media_transcriber_app.MainWindow("en")
    try:
        win._find_dialog = __import__("vt_pro_ui").FindReplaceDialog(win)
        titles = [a.text() for a in win.menuBar().actions()]
        assert "&Pro" in titles
        win.interface_combo.setCurrentIndex(1)  # Arabic
        qapp.processEvents()
        titles = [a.text() for a in win.menuBar().actions()]
        assert "ا&حترافي" in titles and "&Pro" not in titles
        texts = [act.text() for act, key in win._action_map if key.startswith("act_pro_")]
        assert texts and all(any("؀" <= ch <= "ۿ" for ch in text) for text in texts)
        assert win._find_dialog is None
        assert win.layoutDirection().name == "RightToLeft"
    finally:
        win._transcript_dirty = False
        win.deleteLater()
        qapp.processEvents()


def test_a_key_inside_a_pasted_email_is_found(test_key):
    key = test_key()
    for text in ("Hello,\nYour licence key is: " + key + "\nThank you!\nIman",
                 "Your key: " + key + ". Keep this email.",
                 "مرحبًا، مفتاح الترخيص: " + key + " شكرًا لك"):
        assert vt_license.parse_key(text)["name"] == "Tester"
    with pytest.raises(vt_license.LicenseError):
        vt_license.parse_key("Your key: " + key[:-6] + "\nThanks")


def test_paste_button_and_enter_activate_in_both_languages(qapp, profile, test_key, monkeypatch):
    import vt_pro_ui
    import media_transcriber_app
    from PySide6.QtCore import QEvent, Qt
    from PySide6.QtGui import QKeyEvent
    from PySide6.QtWidgets import QApplication, QMessageBox

    monkeypatch.setattr(QMessageBox, "information", lambda *a, **k: QMessageBox.StandardButton.Ok)
    warnings = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: warnings.append(a[2]))
    for lang in ("en", "ar"):
        win = media_transcriber_app.MainWindow(lang)
        try:
            dialog = vt_pro_ui.LicenseDialog(win)
            mnemonics = [b.text().split("&")[1][0].lower() for b in
                         (dialog.paste_button, dialog.activate_button, dialog.file_button,
                          dialog.trial_button, dialog.buy_button, dialog.remove_button)
                         if "&" in b.text()]
            assert len(mnemonics) == len(set(mnemonics)), (lang, mnemonics)
            QApplication.clipboard().setText("")
            assert not dialog.paste_and_activate()
            assert warnings and win.t("pro_license_title")
            QApplication.clipboard().setText("Your key is:\n" + test_key("Paste " + lang) + "\nThanks")
            assert dialog.paste_and_activate()
            assert vt_license.status()["name"] == "Paste " + lang
            vt_license.deactivate()
            dialog.key_edit.setPlainText(test_key("Enter " + lang))
            enter = QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Return, Qt.KeyboardModifier.NoModifier)
            QApplication.sendEvent(dialog.key_edit, enter)
            assert vt_license.status()["name"] == "Enter " + lang
            vt_license.deactivate()
            dialog.deleteLater()
        finally:
            win.deleteLater()
            qapp.processEvents()
