"""vt_license.py -- Pro licence keys and the free Pro trial.

One program, three states:

* Free   -- every feature of the free version, always, with no time limit.
* Trial  -- every Pro feature for ``TRIAL_DAYS`` days, started by the user.
* Pro    -- a valid licence key has been entered.

Licence keys are signed offline with Ed25519 by the separate key generator.
The program carries only the *public* key below, so it can check a key but can
never create one.  A key looks like ``AMTP-XXXXX-XXXXX-...`` and contains the
licensee's name, the licence type, the issue date, an optional expiry date and
a serial number, followed by the signature.  Nothing is sent over the network.

The trial start date is kept in two places -- a file in the per-user data
folder and the current user's registry -- and the earlier date wins, so
deleting one of them does not restart the trial.  Moving the clock back is
detected through the "last seen" date.

The key generator imports this same file (together with vt_ed25519.py), so the
key format has a single definition.  Keep both copies identical.
"""

from __future__ import annotations

import base64
import datetime as _dt
import json
import logging
import os
import re
import struct

log = logging.getLogger("amt.license")

PUBLIC_KEY_HEX = "4217294f2f8ec660ea6b1fa339fde7493910ef5d2fa9944738899d05ca0e0f1b"
KEY_PREFIX = "AMTP"
SIGN_DOMAIN = b"AMT-PRO-LICENSE-v1\x00"
FORMAT_VERSION = 1
EDITION_PRO = 1
TYPE_LIFETIME = 1
TYPE_EXPIRING = 2
TYPE_NAMES = {TYPE_LIFETIME: "lifetime", TYPE_EXPIRING: "expiring"}
EPOCH = _dt.date(2024, 1, 1)
MAX_NAME_BYTES = 80
TRIAL_DAYS = 14
# A clock may drift or a time zone may change; anything further back than
# this is treated as the clock having been moved to extend the trial.
CLOCK_TOLERANCE_DAYS = 2

# Where the "Buy Pro" button goes.  An empty URL opens an email draft to
# PURCHASE_EMAIL instead; set a shop page here when one exists.
PURCHASE_URL = ""
PURCHASE_EMAIL = "iman.rammal@gmail.com"

REGISTRY_PATH = r"Software\Iman Rammal\Accessible Media Transcriber\Pro"

STATE_PRO = "pro"
STATE_TRIAL = "trial"
STATE_TRIAL_ENDED = "trial_ended"
STATE_FREE = "free"

_B32 = re.compile(r"[^A-Z2-7]")


class LicenseError(ValueError):
    """A key that cannot be used; ``code`` names the reason for the UI."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


# ----------------------------------------------------------------- key format
def _day_number(day: _dt.date) -> int:
    return max(0, (day - EPOCH).days)


def _day_from_number(number: int) -> _dt.date:
    return EPOCH + _dt.timedelta(days=int(number))


def _encode(raw: bytes) -> str:
    text = base64.b32encode(raw).decode("ascii").rstrip("=")
    groups = [text[i:i + 5] for i in range(0, len(text), 5)]
    return KEY_PREFIX + "-" + "-".join(groups)


_KEY_TOKEN = re.compile(r"[A-Z0-9-]+")
_EDGE_PUNCTUATION = ".,;:!?()[]{}<>\"'«»،؛"


def extract_key(text: str) -> str:
    """The licence key inside *text*, so a whole pasted email still works.

    A bare key (even lower case or split over lines) is returned unchanged.
    Otherwise the key starts at its prefix and ends before the first word
    that cannot belong to a key, such as "Thank" or Arabic text.
    """
    text = str(text or "").strip()
    if re.fullmatch(r"[A-Za-z0-9\s-]*", text) and text.upper().startswith(KEY_PREFIX):
        return text
    found = re.search(re.escape(KEY_PREFIX), text, re.IGNORECASE)
    if not found:
        return text
    tokens = []
    for token in text[found.start():].split():
        clean = token.strip(_EDGE_PUNCTUATION)
        if not _KEY_TOKEN.fullmatch(clean.upper() if not tokens else clean):
            break
        tokens.append(clean)
        if token != token.rstrip(_EDGE_PUNCTUATION):
            break  # a full stop or comma ends the key
    return " ".join(tokens)


def _decode(key: str) -> bytes:
    text = extract_key(key).upper().strip()
    # Tolerate keys pasted from an email: spaces, line breaks, dashes, and the
    # look-alike digits 0 and 1 that are not part of the alphabet.
    text = re.sub(r"\s+", "", text)
    if text.startswith(KEY_PREFIX):
        text = text[len(KEY_PREFIX):]
    text = text.replace("0", "O").replace("1", "I")
    text = _B32.sub("", text)
    if len(text) < 100:
        raise LicenseError("format")
    text += "=" * (-len(text) % 8)
    try:
        return base64.b32decode(text)
    except Exception as exc:  # noqa: BLE001 - any decoding problem is a format error
        raise LicenseError("format") from exc


def make_key(private_key: bytes, name: str, license_type: int = TYPE_LIFETIME,
             expires: _dt.date | None = None, serial: int = 0,
             issued: _dt.date | None = None) -> str:
    """Build a signed key.  Used by the key generator and by the tests only."""
    import vt_ed25519

    name_bytes = str(name or "").strip().encode("utf-8")[:MAX_NAME_BYTES]
    # Never cut a multi-byte character in half.
    name_bytes = name_bytes.decode("utf-8", "ignore").encode("utf-8")
    if license_type == TYPE_EXPIRING and expires is None:
        raise ValueError("an expiring licence needs an expiry date")
    if expires is not None and _day_number(expires) <= 0:
        # Day 0 means "never expires" in the key, so it cannot be an expiry.
        raise ValueError("the expiry date must be after %s" % EPOCH.isoformat())
    issued_day = _day_number(issued or _dt.date.today())
    expires_day = _day_number(expires) if expires else 0
    payload = struct.pack(
        ">BBBHHIB", FORMAT_VERSION, EDITION_PRO, license_type,
        issued_day, expires_day, int(serial) & 0xFFFFFFFF, len(name_bytes),
    ) + name_bytes
    signature = vt_ed25519.sign(private_key, SIGN_DOMAIN + payload)
    return _encode(payload + signature)


def parse_key(key: str, public_key_hex: str = PUBLIC_KEY_HEX) -> dict:
    """Check a key and return its contents, or raise :class:`LicenseError`.

    Codes: ``format`` (not a key), ``signature`` (altered or not ours),
    ``version`` (made for a newer program), ``expired``.
    """
    import vt_ed25519

    raw = _decode(key)
    header = struct.calcsize(">BBBHHIB")
    if len(raw) < header + 64:
        raise LicenseError("format")
    payload, signature = raw[:-64], raw[-64:]
    if not vt_ed25519.verify(bytes.fromhex(public_key_hex), SIGN_DOMAIN + payload, signature):
        raise LicenseError("signature")
    version, edition, license_type, issued, expires, serial, name_len = struct.unpack(
        ">BBBHHIB", payload[:header]
    )
    if version != FORMAT_VERSION or edition != EDITION_PRO:
        raise LicenseError("version")
    name = payload[header:header + name_len].decode("utf-8", "replace")
    info = {
        "name": name,
        "type": TYPE_NAMES.get(license_type, "unknown"),
        "issued": _day_from_number(issued),
        "expires": _day_from_number(expires) if expires else None,
        "serial": serial,
    }
    if info["expires"] is not None and info["expires"] < _today():
        raise LicenseError("expired")
    return info


# ------------------------------------------------------------------- storage
def _today() -> _dt.date:
    return _dt.date.today()


def _data_dir() -> str:
    try:
        import vt_bootstrap

        return vt_bootstrap.app_data_dir()
    except Exception:  # noqa: BLE001 - fall back to the standard location
        base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
        folder = os.path.join(base, "Accessible Media Transcriber")
        os.makedirs(folder, exist_ok=True)
        return folder


def license_path() -> str:
    return os.path.join(_data_dir(), "license.json")


def _read_json(path: str) -> dict:
    try:
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _write_json(path: str, data: dict) -> bool:
    try:
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as handle:
            json.dump(data, handle, ensure_ascii=False, indent=2)
        os.replace(tmp, path)
        return True
    except OSError as exc:
        log.error("licence data could not be saved: %s", exc)
        return False


def _registry_get(name: str) -> str:
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, REGISTRY_PATH) as key:
            value, _kind = winreg.QueryValueEx(key, name)
            return str(value or "")
    except Exception:  # noqa: BLE001 - missing key or no registry
        return ""


def _registry_set(name: str, value: str) -> bool:
    try:
        import winreg

        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, REGISTRY_PATH) as key:
            winreg.SetValueEx(key, name, 0, winreg.REG_SZ, str(value))
        return True
    except Exception:  # noqa: BLE001 - the file copy still works
        return False


def _registry_delete(name: str) -> None:
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, REGISTRY_PATH, 0, winreg.KEY_SET_VALUE) as key:
            winreg.DeleteValue(key, name)
    except Exception:  # noqa: BLE001 - nothing to delete
        pass


def _parse_date(text) -> _dt.date | None:
    try:
        return _dt.date.fromisoformat(str(text))
    except (TypeError, ValueError):
        return None


# ------------------------------------------------------------------ licence
def stored_key() -> str:
    key = str(_read_json(license_path()).get("key") or "")
    return key or _registry_get("LicenseKey")


def activate(key: str) -> dict:
    """Check and save a key; returns its contents or raises LicenseError."""
    info = parse_key(key)
    clean = _encode(_decode(key))
    data = _read_json(license_path())
    data["key"] = clean
    _write_json(license_path(), data)
    _registry_set("LicenseKey", clean)
    return info


def deactivate() -> None:
    """Remove the licence from this computer (the trial record is kept)."""
    data = _read_json(license_path())
    data.pop("key", None)
    _write_json(license_path(), data)
    _registry_delete("LicenseKey")


# -------------------------------------------------------------------- trial
def _trial_dates():
    data = _read_json(license_path())
    starts = [d for d in (_parse_date(data.get("trial_started")),
                          _parse_date(_registry_get("TrialStarted"))) if d]
    seen = [d for d in (_parse_date(data.get("last_seen")),
                        _parse_date(_registry_get("LastSeen"))) if d]
    return (min(starts) if starts else None), (max(seen) if seen else None)


def trial_started() -> bool:
    return _trial_dates()[0] is not None


def start_trial() -> bool:
    """Start the trial once; returns False when it was already used."""
    if trial_started():
        return False
    today = _today().isoformat()
    data = _read_json(license_path())
    data["trial_started"] = today
    data["last_seen"] = today
    _write_json(license_path(), data)
    _registry_set("TrialStarted", today)
    _registry_set("LastSeen", today)
    return True


def _touch_last_seen(today: _dt.date, last_seen: _dt.date | None) -> None:
    if last_seen is not None and last_seen >= today:
        return
    data = _read_json(license_path())
    data["last_seen"] = today.isoformat()
    _write_json(license_path(), data)
    _registry_set("LastSeen", today.isoformat())


def trial_days_left() -> int:
    """Whole days of trial left (0 when it ended or never started)."""
    started, last_seen = _trial_dates()
    if started is None:
        return 0
    today = _today()
    if last_seen is not None and today < last_seen - _dt.timedelta(days=CLOCK_TOLERANCE_DAYS):
        return 0  # the clock was moved back
    if today < started - _dt.timedelta(days=CLOCK_TOLERANCE_DAYS):
        return 0
    _touch_last_seen(today, last_seen)
    used = max(0, (today - started).days)
    return max(0, TRIAL_DAYS - used)


# ------------------------------------------------------------------- status
def status() -> dict:
    """``{"state", "name", "type", "expires", "serial", "days_left", "problem"}``."""
    result = {"state": STATE_FREE, "name": "", "type": "", "expires": None,
              "serial": 0, "days_left": 0, "problem": ""}
    key = stored_key()
    if key:
        try:
            info = parse_key(key)
            result.update(state=STATE_PRO, name=info["name"], type=info["type"],
                          expires=info["expires"], serial=info["serial"])
            return result
        except LicenseError as exc:
            result["problem"] = exc.code
    if trial_started():
        left = trial_days_left()
        result["days_left"] = left
        result["state"] = STATE_TRIAL if left > 0 else STATE_TRIAL_ENDED
    return result


def is_pro() -> bool:
    """True while a licence is active or the trial is running."""
    try:
        return status()["state"] in (STATE_PRO, STATE_TRIAL)
    except Exception:  # noqa: BLE001 - a licence problem must never crash the app
        log.exception("licence status could not be read")
        return False


def purchase_target(lang: str = "en") -> str:
    """URL opened by "Buy Pro": the shop page, or an email draft."""
    if PURCHASE_URL:
        return PURCHASE_URL
    from urllib.parse import quote

    subject = "Accessible Media Transcriber Pro licence" if lang != "ar" else \
        "رخصة مفرّغ الوسائط الميسّر الاحترافي"
    return "mailto:%s?subject=%s" % (PURCHASE_EMAIL, quote(subject))
