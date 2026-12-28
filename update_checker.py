"""
update_checker.py
Checks the latest GitHub Release of the program and supports streaming
SHA-256-verified installer downloads. No GUI code in this file, and no
extra libraries are needed. Works for a public repository without a key.

Before each release:
  1. Raise APP_VERSION in vt_bootstrap.py (and installer.iss).
  2. Build the exe and installer.
  3. On GitHub, create a Release whose tag matches (for example v1.4.1)
     and attach the installer .exe file to it.
"""

import hashlib
import json
import os
import re
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request

from vt_bootstrap import APP_DISPLAY_NAME, APP_VERSION, app_data_dir

GITHUB_OWNER = "ihrammal"
GITHUB_REPO = "media-transcriber"

API_URL = f"https://api.github.com/repos/{GITHUB_OWNER}/{GITHUB_REPO}/releases/latest"
RELEASES_PAGE = f"https://github.com/{GITHUB_OWNER}/{GITHUB_REPO}/releases"
ISSUES_PAGE = f"https://github.com/{GITHUB_OWNER}/{GITHUB_REPO}/issues"
CHECK_INTERVAL_SECONDS = 24 * 60 * 60  # automatic check at most once a day

_SHA256 = re.compile(r"^[0-9a-fA-F]{64}$")


def user_data_dir():
    """Writable per-user folder. Never write settings into Program Files."""
    return app_data_dir()


def _settings_path():
    return os.path.join(user_data_dir(), "update_settings.json")


def load_settings():
    settings = {"auto_check": True, "last_check": 0}
    try:
        with open(_settings_path(), encoding="utf-8") as f:
            settings.update(json.load(f))
    except (OSError, ValueError):
        pass
    return settings


def save_settings(settings):
    try:
        with open(_settings_path(), "w", encoding="utf-8") as f:
            json.dump(settings, f)
    except OSError:
        pass


def set_auto_check(enabled):
    settings = load_settings()
    settings["auto_check"] = bool(enabled)
    save_settings(settings)


def should_auto_check():
    settings = load_settings()
    due = time.time() - settings["last_check"] >= CHECK_INTERVAL_SECONDS
    return bool(settings["auto_check"]) and due


def mark_checked():
    settings = load_settings()
    settings["last_check"] = time.time()
    save_settings(settings)


def parse_version(text):
    """'v1.2.3' becomes (1, 2, 3, 0) so versions compare correctly."""
    core = re.split(r"[-+ ]", text.strip().lstrip("vV"), maxsplit=1)[0]
    numbers = [int(n) for n in re.findall(r"\d+", core)]
    numbers += [0] * (4 - len(numbers))
    return tuple(numbers[:4])


def _require_https(url):
    parsed = urllib.parse.urlparse(str(url))
    if parsed.scheme.lower() != "https" or not parsed.netloc:
        raise RuntimeError("The update address must use HTTPS.")
    return str(url)


def check_for_update():
    """
    Returns a dictionary:
      available, current, latest, notes, page_url, download_url, sha256, size, can_verify
    Raises RuntimeError with a plain-language message if the check fails.
    """
    request = urllib.request.Request(
        API_URL,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": f"{APP_DISPLAY_NAME}/{APP_VERSION}",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            data = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        if error.code == 404:
            raise RuntimeError("No releases have been published yet.") from error
        if error.code == 403:
            raise RuntimeError(
                "GitHub is limiting requests right now. Please try again later."
            ) from error
        raise RuntimeError(f"GitHub returned error {error.code}.") from error
    except (urllib.error.URLError, TimeoutError, OSError) as error:
        raise RuntimeError(
            "Could not reach GitHub. Please check your internet connection."
        ) from error
    except ValueError as error:
        raise RuntimeError("GitHub sent a reply the program could not read.") from error

    tag = data.get("tag_name", "")
    preferred = None
    fallback = None
    for asset in data.get("assets", []):
        name = (asset.get("name") or "").lower()
        url = asset.get("browser_download_url", "")
        if not url or not name.endswith(".exe") or "_qa" in name:
            continue
        try:
            url = _require_https(url)
        except RuntimeError:
            continue
        digest = str(asset.get("digest") or asset.get("sha256") or "")
        digest = digest.lower().replace("sha256:", "").strip()
        size = int(asset.get("size") or 0)
        item = {
            "url": url,
            "sha256": digest if _SHA256.match(digest) else "",
            "size": size,
        }
        if "accessiblemediatranscriber" in name and preferred is None:
            preferred = item
        elif fallback is None:
            fallback = item

    chosen = preferred or fallback or {"url": "", "sha256": "", "size": 0}
    return {
        "available": parse_version(tag) > parse_version(APP_VERSION),
        "current": APP_VERSION,
        "latest": tag.lstrip("vV") or "unknown",
        "notes": (data.get("body") or "").strip(),
        "page_url": data.get("html_url") or RELEASES_PAGE,
        "download_url": chosen["url"],
        "sha256": chosen["sha256"],
        "size": chosen["size"],
        "can_verify": bool(chosen["url"] and _SHA256.match(chosen["sha256"])),
    }


def download_update(info, destination, timeout=300.0):
    """Stream an HTTPS installer to disk and verify its SHA-256 fingerprint."""
    expected = str(info.get("sha256") or "").lower().strip()
    if not info.get("download_url") or not _SHA256.match(expected):
        raise RuntimeError("This update does not publish a SHA-256 fingerprint.")
    url = _require_https(info["download_url"])
    destination = os.fspath(destination)
    temporary = destination + ".part"
    digest = hashlib.sha256()
    total = 0
    request = urllib.request.Request(
        url,
        headers={"User-Agent": f"{APP_DISPLAY_NAME}/{APP_VERSION}"},
    )
    try:
        os.makedirs(os.path.dirname(destination), exist_ok=True)
        with urllib.request.urlopen(request, timeout=timeout) as response, open(temporary, "wb") as stream:
            status = int(getattr(response, "status", 200))
            if status != 200:
                raise RuntimeError(f"Update download returned HTTP {status}.")
            while True:
                chunk = response.read(1024 * 1024)
                if not chunk:
                    break
                digest.update(chunk)
                stream.write(chunk)
                total += len(chunk)
    except Exception:
        try:
            if os.path.exists(temporary):
                os.remove(temporary)
        except OSError:
            pass
        raise
    if total == 0:
        os.remove(temporary)
        raise RuntimeError("The downloaded update was empty.")
    if digest.hexdigest() != expected:
        os.remove(temporary)
        raise RuntimeError("The downloaded update did not match its SHA-256 fingerprint.")
    os.replace(temporary, destination)
    return destination


def launch_installer(path, *, silent=False, relaunch=False, log_path=None):
    """Start the verified installer, silently and with auto-relaunch when requested."""
    if not os.path.isfile(path):
        raise RuntimeError("The downloaded installer could not be found.")
    if not silent:
        os.startfile(path)
        return
    args = [
        os.fspath(path),
        "/VERYSILENT",
        "/SUPPRESSMSGBOXES",
        "/NORESTART",
        "/CLOSEAPPLICATIONS",
    ]
    if log_path is not None:
        log_dir = os.path.dirname(os.fspath(log_path))
        if log_dir:
            os.makedirs(log_dir, exist_ok=True)
        args.append(f"/LOG={log_path}")
    if relaunch:
        args.append("/RELAUNCH=1")
    creationflags = 0
    if os.name == "nt":
        creationflags = (
            getattr(subprocess, "DETACHED_PROCESS", 0x00000008)
            | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x00000200)
        )
    subprocess.Popen(args, cwd=os.path.dirname(os.fspath(path)) or None, close_fds=True, creationflags=creationflags)
