"""Settings has App Settings and Accessibility Settings; Help follows the same
order as TextBridge and holds Licence and Activation; Alt letters never clash."""

import re

import pytest


def _menus(win):
    found = {}
    for menu_action in win.menuBar().actions():
        menu = menu_action.menu()
        if menu is not None:
            found[menu_action.text()] = menu
    return found


def _items(menu):
    return [a for a in menu.actions() if not a.isSeparator()]


@pytest.mark.parametrize("lang", ["en", "ar"])
def test_settings_and_help_menus(qapp, profile, lang):
    import media_transcriber_app

    win = media_transcriber_app.MainWindow(lang)
    try:
        menus = _menus(win)
        settings = _items(menus[win.t("menu_settings")])
        texts = [a.text() for a in settings]
        assert texts[:2] == [win.t("act_preferences"), win.t("act_a11y_settings")]
        assert win.t("act_iface_en") in texts and win.t("act_iface_ar") in texts

        help_items = [a.text() for a in _items(menus[win.t("menu_help")])]
        expected = ["act_user_guide", "act_shortcuts", "act_help_accessibility",
                    "act_help_troubleshooting", "act_open_log", "act_report_problem", "act_contact",
                    "act_check_updates", "act_release_notes", "act_licence_activation",
                    "act_license", "act_about"]
        assert help_items == [win.t(k) for k in expected]

        pro_items = [a.text() for a in _items(menus[win.t("menu_pro")])]
        assert win.t("act_pro_license") not in pro_items

        # Ctrl+F12 belongs to exactly one action, so the shortcut always fires.
        owners = [a for a in win.findChildren(type(settings[0]))
                  if a.shortcut().toString() == "Ctrl+F12"]
        assert len(owners) == 1

        for title, menu in menus.items():
            letters = []
            for action in _items(menu):
                m = re.search(r"&(.)", action.text())
                if m:
                    letters.append(m.group(1).lower())
            assert len(letters) == len(set(letters)), (title, letters)
    finally:
        win.deleteLater()
        qapp.processEvents()


def test_help_topics_open_from_the_menu(qapp, profile, opened_help_pages):
    """Like TextBridge: each Help item opens its own page in the browser."""
    import media_transcriber_app

    win = media_transcriber_app.MainWindow("en")
    try:
        help_menu = _menus(win)[win.t("menu_help")]
        for key, page in (("act_user_guide", "index.html"),
                          ("act_shortcuts", "shortcuts.html"),
                          ("act_help_accessibility", "accessibility.html"),
                          ("act_help_troubleshooting", "troubleshooting.html"),
                          ("act_contact", "contact.html")):
            action = next(a for a in _items(help_menu) if a.text() == win.t(key))
            action.trigger()
            qapp.processEvents()
            assert opened_help_pages[-1].endswith(page), key
    finally:
        win.deleteLater()
        qapp.processEvents()


def test_about_has_project_and_contact_links(qapp, profile):
    import media_transcriber_app

    for lang in ("en", "ar"):
        win = media_transcriber_app.MainWindow(lang)
        try:
            text = win.t("help_about")
            for url in ("https://github.com/ihrammal/media-transcriber",
                        "mailto:iman.rammal@gmail.com", "https://www.youtube.com/@ihrammal",
                        "https://t.me/ihrammal", "https://www.facebook.com/sawaaccess",
                        "https://x.com/ihrammal", "https://www.tiktok.com/@ihrammal"):
                assert 'href="%s"' % url in text, (lang, url)
        finally:
            win.deleteLater()
            qapp.processEvents()
