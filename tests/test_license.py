"""License texts: the non-commercial clause must be present in both."""

from __future__ import annotations

import io
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]


def test_english_license_is_non_commercial():
    text = io.open(ROOT / "resources" / "agreement_en.txt", encoding="utf-8").read()
    assert "NON-COMMERCIAL" in text
    assert "commercial purposes of any kind" in text
    assert "Copyright (c) Iman Rammal" in text


def test_arabic_license_is_non_commercial():
    text = io.open(ROOT / "resources" / "agreement_ar.txt", encoding="utf-8").read()
    assert "غير تجاري" in text
    assert "لأي غرض تجاري" in text
    assert "إيمان رمّال" in text


def test_agreement_versions_match_release():
    from vt_bootstrap import APP_VERSION
    for lang in ("en", "ar"):
        text = (ROOT / "resources" / ("agreement_" + lang + ".txt")).read_text(encoding="utf-8")
        assert APP_VERSION in text.splitlines()[2]
        assert "iman.rammal@gmail.com" in text


def test_installer_ships_both_licenses():
    iss = io.open(ROOT / "installer.iss", encoding="utf-8").read()
    assert "agreement_en.txt" in iss
    assert "agreement_ar.txt" in iss
    assert "LicenseFile" in iss


def test_agreements_carry_the_current_contact_details():
    current = ("iman.rammal@gmail.com", "https://www.youtube.com/@ihrammal", "https://t.me/ihrammal",
               "https://www.facebook.com/sawaaccess", "https://x.com/ihrammal", "https://www.tiktok.com/@ihrammal")
    retired = ("linkedin.com", "pretty.ammoona", "instagram.com", "x.com/imanrammal",
               "Welcome2Sawa", "t.me/ImanSawa", "+974")
    for lang in ("en", "ar"):
        text = (ROOT / "resources" / ("agreement_" + lang + ".txt")).read_text(encoding="utf-8")
        for value in current:
            assert value in text, (lang, value)
        for value in retired:
            assert value not in text, (lang, value)
