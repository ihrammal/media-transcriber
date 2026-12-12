"""vt_prefs.py -- user preferences: transcription / translation engine, model, API keys.

The file lives next to the rest of the per-user data (``%LOCALAPPDATA%\\Accessible Video Transcriber``)
so it survives upgrades and is deleted by the uninstaller.  Everything here is
standard library only: the settings screen must be able to open even when the
optional speech or network packages are missing.

Storage format (``prefs.json``)::

    {
      "transcribe_engine": "local",      local | openai | groq | gemini
      "translate_engine":  "local",      local | openai | groq | gemini
      "whisper_model":     "base",       tiny | base | small
      "openai_api_key":    "",
      "groq_api_key":      "",
      "gemini_api_key":    "",
      "openai_model":      "whisper-1",
      "groq_model":        "whisper-large-v3",
      "gemini_model":      "gemini-2.5-flash",
      "openai_translate_model": "gpt-4o-mini",
      "groq_translate_model":   "llama-3.1-8b-instant",
      "gemini_translate_model": "gemini-2.5-flash",
      "show_timestamps":        "true"        # "true" | "false"
    }

Anything unreadable falls back to the defaults, so a corrupt or half written
file can never stop the application from starting.
"""

from __future__ import annotations

import json
import logging
import os
import tempfile

log = logging.getLogger("vidtrans.prefs")

ENGINES = ("local", "openai", "groq", "gemini")
API_ENGINES = ("openai", "groq", "gemini")
WHISPER_MODELS = ("tiny", "base", "small", "medium", "large-v3", "turbo")

DEFAULTS = {
    "transcribe_engine": "local",
    "translate_engine": "local",
    "whisper_model": "base",
    "openai_api_key": "",
    "groq_api_key": "",
    "gemini_api_key": "",
    "openai_model": "whisper-1",
    "groq_model": "whisper-large-v3",
    "gemini_model": "gemini-2.5-flash",
    "openai_translate_model": "gpt-4o-mini",
    "groq_translate_model": "llama-3.1-8b-instant",
    "gemini_translate_model": "gemini-2.5-flash",
    "show_timestamps": "true",
    "text_size": "100",
    "recover_session": "true",
}

ENGINE_LABELS = {
    "local": "Local Whisper (free, offline)",
    "openai": "OpenAI API",
    "groq": "Groq API",
    "gemini": "Google Gemini API",
}

# Short names used inside sentences: "The {engine} key does not look valid".
SHORT_LABELS = {
    "openai": "OpenAI",
    "groq": "Groq",
    "gemini": "Google Gemini",
}


def prefs_dir() -> str:
    try:
        import vt_bootstrap

        return vt_bootstrap.app_data_dir()
    except Exception:
        return tempfile.gettempdir()


def prefs_path() -> str:
    return os.path.join(prefs_dir(), "prefs.json")


SECRET_FIELDS = tuple(engine + "_api_key" for engine in API_ENGINES)


def _secret_read(field: str) -> str:
    try:
        import vt_secrets

        return vt_secrets.retrieve(field)
    except Exception:  # noqa: BLE001 - secrets are optional
        return ""


class CredentialSaveError(Exception):
    """The preferences could not be saved without risking plaintext keys."""


def _secret_write(field: str, value: str) -> bool:
    try:
        import vt_secrets

        return bool(vt_secrets.store(field, value))
    except Exception:  # noqa: BLE001 - never fall back to plaintext
        log.warning("the key could not be written to Credential Manager")
        return False


def _write_file(data: dict) -> bool:
    """Persist only non-secret preferences, atomically."""
    path = prefs_path()
    tmp = None
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with tempfile.NamedTemporaryFile(
            dir=os.path.dirname(path), prefix="prefs-", suffix=".tmp",
            delete=False, mode="w", encoding="utf-8",
        ) as handle:
            tmp = handle.name
            json.dump({k: v for k, v in data.items() if k not in SECRET_FIELDS},
                      handle, indent=2, ensure_ascii=False)
        os.replace(tmp, path)
        return True
    except Exception as exc:  # noqa: BLE001 - reported to the caller
        log.error("preferences could not be saved: %s", exc)
        return False
    finally:
        if tmp:
            try:
                os.unlink(tmp)
            except FileNotFoundError:
                pass
            except OSError:
                log.warning("could not remove the temporary preferences file")


def _load() -> tuple[dict, bool]:
    """Load prefs and migrate legacy keys. True means plaintext still remains."""
    data = dict(DEFAULTS)
    stored = {}
    try:
        with open(prefs_path(), "r", encoding="utf-8") as handle:
            parsed = json.load(handle)
        if isinstance(parsed, dict):
            stored = parsed
        else:
            log.warning("preferences were not a JSON object; using the defaults")
    except FileNotFoundError:
        try:
            import configparser
            import vt_install
            installed = configparser.ConfigParser()
            installed.read(os.path.join(vt_install.app_dir(), "installed-model.ini"), encoding="utf-8")
            model = installed.get("transcription", "model", fallback="base")
            if model in WHISPER_MODELS:
                data["whisper_model"] = model
        except Exception:
            log.debug("installer model preference unavailable", exc_info=True)
    except Exception:  # never put file content or secret values into logs
        log.warning("preferences could not be read; using the defaults")

    for key, value in stored.items():
        if key in DEFAULTS and key not in SECRET_FIELDS and isinstance(value, str):
            data[key] = value

    has_legacy = False
    can_clean = True
    for field in SECRET_FIELDS:
        secure = _secret_read(field)
        legacy = stored.get(field)
        if isinstance(legacy, str) and legacy:
            has_legacy = True
            if not secure:
                if _secret_write(field, legacy):
                    secure = legacy
                else:
                    can_clean = False
        data[field] = secure
    if has_legacy and not (can_clean and _write_file(data)):
        # Do not copy an old key or destroy the only remaining copy if migration failed.
        log.warning("legacy keys could not be fully migrated to Credential Manager")
        return data, True
    return data, False


def load() -> dict:
    """Read non-secret preferences and keys from Windows Credential Manager."""
    return _load()[0]


def save(data: dict) -> bool:
    """Save settings; secrets can only be written to Credential Manager."""
    merged, legacy_left = _load()
    if legacy_left:
        # Avoid removing a legacy key that has not yet been safely migrated.
        raise CredentialSaveError()
    updates = data or {}
    for field in SECRET_FIELDS:
        if field not in updates or not isinstance(updates[field], str):
            continue
        value = updates[field]
        if value != merged[field] and not _secret_write(field, value):
            raise CredentialSaveError()
    for key, value in updates.items():
        if key in DEFAULTS and key not in SECRET_FIELDS and isinstance(value, str):
            merged[key] = value
    return _write_file(merged)


def _clean(engine: str) -> str:
    engine = str(engine or "").strip().lower()
    return engine if engine in ENGINES else "local"


def normalized(data: dict) -> dict:
    """``data`` with every value forced back into its allowed range."""
    out = dict(DEFAULTS)
    for key in DEFAULTS:
        value = (data or {}).get(key, DEFAULTS[key])
        if isinstance(value, str):
            out[key] = value
    out["transcribe_engine"] = _clean(out["transcribe_engine"])
    out["translate_engine"] = _clean(out["translate_engine"])
    model = str(out["whisper_model"] or "").strip().lower()
    out["whisper_model"] = model if model in WHISPER_MODELS else "base"
    if out["text_size"] not in ("100", "125", "150", "175", "200"):
        out["text_size"] = "100"
    out["recover_session"] = "false" if out["recover_session"] == "false" else "true"
    for key in ("openai_api_key", "groq_api_key", "gemini_api_key"):
        out[key] = str(out[key] or "").strip()
    for key in DEFAULTS:
        if key.endswith("_model"):
            out[key] = str(out[key] or "").strip() or DEFAULTS[key]
    return out


def key_for(engine: str, data: dict = None) -> str:
    data = normalized(load() if data is None else data)
    engine = _clean(engine)
    if engine == "local":
        return ""
    return data.get(engine + "_api_key", "")


def needs_key(engine: str) -> bool:
    return _clean(engine) in API_ENGINES


def validate(data: dict, lang: str = "en") -> list:
    """Return a list of ``(field, message)`` problems; empty when usable.

    Missing keys and malformed values are reported instead of raising, so the
    settings screen can show an alert dialog and offer to fall back to the free
    local engine.
    """
    from vt_i18n import tr

    problems = []
    data = normalized(data)
    for engine in (data["transcribe_engine"], data["translate_engine"]):
        if not needs_key(engine):
            continue
        key = data.get(engine + "_api_key", "")
        if not key:
            problems.append(
                (
                    engine + "_api_key",
                    tr(lang, "err_key_missing", engine=ENGINE_LABELS.get(engine, engine)),
                )
            )
        elif len(key) < 8 or (" " in key and not key.startswith("sk-")):
            problems.append(
                (
                    engine + "_api_key",
                    tr(lang, "err_key_invalid", engine=SHORT_LABELS.get(engine, engine)),
                )
            )
    if data["whisper_model"] not in WHISPER_MODELS:
        problems.append(("whisper_model", tr(lang, "err_model_invalid")))
    if data["transcribe_engine"] != data["translate_engine"]:
        # not an error: engines are chosen per task, only reported for clarity
        pass
    return problems


def mask(value: str) -> str:
    """Show enough of a key to recognise it without exposing it."""
    value = str(value or "")
    if not value:
        return ""
    if len(value) <= 8:
        return "*" * len(value)
    return value[:4] + "*" * (min(12, len(value) - 8)) + value[-4:]
