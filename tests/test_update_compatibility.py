"""The renamed maintenance installer remains visible to existing users."""
import io
import json
import pytest


@pytest.mark.parametrize("installed,available", [("1.3.0", True), ("1.3.1", False)])
def test_update_feed_accepts_renamed_installer(monkeypatch, installed, available):
    import update_checker
    download = 'https://github.com/ihrammal/media-transcriber/releases/download/v1.3.1/AccessibleMediaTranscriber_Setup_1.3.1.exe'
    feed = {'tag_name': 'v1.3.1', 'body': 'Maintenance fixes',
            'assets': [{'name': 'SHA256SUMS-1.3.1.txt'},
                       {'name': 'AccessibleMediaTranscriber_Setup_1.3.1_QA.exe', 'browser_download_url': 'https://example.com/qa.exe'},
                       {'name': 'AccessibleMediaTranscriber_Setup_1.3.1.exe', 'browser_download_url': download}]}
    monkeypatch.setattr(update_checker, 'APP_VERSION', installed)
    monkeypatch.setattr(update_checker.urllib.request, 'urlopen', lambda *a, **k: io.BytesIO(json.dumps(feed).encode()))
    result = update_checker.check_for_update()
    assert result['available'] is available
    assert result['download_url'] == download
    assert result['latest'] == '1.3.1'


def test_update_feed_detects_four_part_bugfix_release(monkeypatch):
    import update_checker
    digest = 'a' * 64
    download = 'https://github.com/ihrammal/media-transcriber/releases/download/v1.4.0.1/AccessibleMediaTranscriber_Setup_1.4.0.1.exe'
    feed = {'tag_name': 'v1.4.0.1', 'body': 'Bug fix',
            'assets': [{'name': 'AccessibleMediaTranscriber_Setup_1.4.0.1.exe',
                        'browser_download_url': download,
                        'digest': f'sha256:{digest}', 'size': 42}]}
    monkeypatch.setattr(update_checker, 'APP_VERSION', '1.4.0')
    monkeypatch.setattr(update_checker.urllib.request, 'urlopen', lambda *a, **k: io.BytesIO(json.dumps(feed).encode()))
    result = update_checker.check_for_update()
    assert result['available'] is True
    assert result['latest'] == '1.4.0.1'
    assert result['sha256'] == digest
    assert result['size'] == 42
    assert result['can_verify'] is True


def test_download_update_verifies_sha256_and_discards_mismatch(tmp_path, monkeypatch):
    import hashlib
    import update_checker

    class FakeResponse:
        def __init__(self, chunks, status=200):
            self._chunks = list(chunks)
            self.status = status
        def read(self, _size=-1):
            return self._chunks.pop(0) if self._chunks else b""
        def __enter__(self):
            return self
        def __exit__(self, *_args):
            return False

    body = b"installer-" + b"bytes"
    digest = hashlib.sha256(body).hexdigest()
    info = {'download_url': 'https://example.com/setup.exe', 'sha256': digest}
    target = tmp_path / 'setup.exe'
    monkeypatch.setattr(update_checker.urllib.request, 'urlopen', lambda *a, **k: FakeResponse([b'installer-', b'bytes']))
    assert update_checker.download_update(info, target) == str(target)
    assert target.read_bytes() == body
    assert not (tmp_path / 'setup.exe.part').exists()

    bad = tmp_path / 'bad.exe'
    monkeypatch.setattr(update_checker.urllib.request, 'urlopen', lambda *a, **k: FakeResponse([b'wrong']))
    with pytest.raises(RuntimeError, match='SHA-256'):
        update_checker.download_update(info, bad)
    assert not bad.exists()
    assert not (tmp_path / 'bad.exe.part').exists()


def test_startup_check_respects_saved_choice_and_daily_interval(profile, monkeypatch):
    import update_checker
    monkeypatch.setattr(update_checker.time, 'time', lambda: 200000)
    update_checker.save_settings({'auto_check': False, 'last_check': 0})
    assert not update_checker.should_auto_check()
    update_checker.set_auto_check(True)
    assert update_checker.should_auto_check()
    update_checker.mark_checked()
    assert not update_checker.should_auto_check()


def test_update_feed_uses_the_renamed_repository():
    import update_checker
    assert update_checker.GITHUB_REPO == "media-transcriber"
    assert "video-transcriber/" not in update_checker.API_URL


def test_old_log_file_is_removed(profile):
    import os
    import vt_bootstrap
    old = os.path.join(vt_bootstrap.app_data_dir(), "vidtrans.log")
    os.makedirs(os.path.dirname(old), exist_ok=True)
    open(old, "w").close()
    vt_bootstrap._remove_legacy_logs()
    assert not os.path.exists(old)
    assert vt_bootstrap.log_path().endswith("media-transcriber.log")


def test_launch_installer_silent_passes_relaunch_flags(tmp_path, monkeypatch):
    from unittest import mock
    import update_checker

    installer = tmp_path / "AccessibleMediaTranscriber_Setup_1.4.1.exe"
    installer.write_bytes(b"exe")
    log_path = tmp_path / "logs" / "update.log"
    with mock.patch("update_checker.subprocess.Popen") as popen:
        update_checker.launch_installer(installer, silent=True, relaunch=True, log_path=log_path)
    args = popen.call_args.args[0]
    assert args[0] == str(installer)
    for flag in ("/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/CLOSEAPPLICATIONS", "/RELAUNCH=1"):
        assert flag in args
    assert f"/LOG={log_path}" in args
