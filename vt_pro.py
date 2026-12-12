"""vt_pro.py -- the work behind the Pro features, without any user interface.

Everything here takes and returns plain ``srt.Subtitle`` lists or strings, so
it is easy to test and is shared by the main window and the batch queue.

* More export formats: WebVTT, Word (.docx), accessible HTML, CSV and JSON.
* Find and replace across the transcript.
* Glossary: names and terms handed to the recogniser, plus automatic
  corrections applied after every transcription and translation.
* Timing tools: shift every caption, and reformat captions to a maximum line
  length and number of lines (splitting long captions in time).
* Caption check: statistics and the captions that break common caption rules.
* Caption style for rendered video.

Pro settings live in ``pro.json`` in the per-user data folder.
"""

from __future__ import annotations

import csv
import datetime as _dt
import html
import io
import json
import logging
import os
import re
import zipfile
from datetime import timedelta

import srt

log = logging.getLogger("amt.pro")

# Extension -> label key.  SRT and TXT are free; they are listed so that one
# Pro export can write every format the user wants in a single step.
EXPORT_FORMATS = ("srt", "txt", "vtt", "docx", "html", "csv", "json")
DEFAULT_FORMATS = ("vtt", "docx", "html")

STYLE_SIZES = {"small": 0.8, "medium": 1.0, "large": 1.25, "xlarge": 1.5}
STYLE_COLORS = {"white": "#FFFFFF", "yellow": "#FFFF00", "cyan": "#00FFFF", "green": "#00FF00"}
STYLE_BACKGROUNDS = {"box": 180, "solid": 255, "none": 0}
STYLE_POSITIONS = ("bottom", "top")

DEFAULTS = {
    "glossary_terms": [],
    "replacements": [],
    "export_formats": list(DEFAULT_FORMATS),
    "export_timestamps": True,
    "batch_formats": True,
    "max_chars": 42,
    "max_lines": 2,
    "style_size": "medium",
    "style_color": "white",
    "style_background": "box",
    "style_position": "bottom",
}

# Common caption guidance (for example the BBC and Netflix style guides).
READING_SPEED_CPS = 20
MIN_DURATION = 1.0
MAX_DURATION = 7.0

_ARABIC = re.compile(r"[֐-ࣿיִ-﷿ﹰ-﻿]")


# ------------------------------------------------------------------ settings
def settings_path() -> str:
    try:
        import vt_bootstrap

        folder = vt_bootstrap.app_data_dir()
    except Exception:  # noqa: BLE001
        folder = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"),
                              "Accessible Media Transcriber")
        os.makedirs(folder, exist_ok=True)
    return os.path.join(folder, "pro.json")


def load() -> dict:
    data = {key: (list(value) if isinstance(value, list) else value) for key, value in DEFAULTS.items()}
    try:
        with open(settings_path(), "r", encoding="utf-8") as handle:
            stored = json.load(handle)
    except (OSError, ValueError):
        return data
    if not isinstance(stored, dict):
        return data
    for key, default in DEFAULTS.items():
        value = stored.get(key, default)
        if isinstance(default, bool):
            data[key] = bool(value)
        elif isinstance(default, int):
            try:
                data[key] = int(value)
            except (TypeError, ValueError):
                pass
        elif isinstance(default, list) and isinstance(value, list):
            data[key] = value
        elif isinstance(default, str) and isinstance(value, str):
            data[key] = value
    data["glossary_terms"] = [str(t).strip() for t in data["glossary_terms"] if str(t).strip()]
    data["replacements"] = [
        [str(pair[0]), str(pair[1])]
        for pair in data["replacements"]
        if isinstance(pair, (list, tuple)) and len(pair) == 2 and str(pair[0]).strip()
    ]
    data["export_formats"] = [f for f in data["export_formats"] if f in EXPORT_FORMATS]
    data["max_chars"] = max(20, min(80, data["max_chars"]))
    data["max_lines"] = max(1, min(3, data["max_lines"]))
    if data["style_size"] not in STYLE_SIZES:
        data["style_size"] = "medium"
    if data["style_color"] not in STYLE_COLORS:
        data["style_color"] = "white"
    if data["style_background"] not in STYLE_BACKGROUNDS:
        data["style_background"] = "box"
    if data["style_position"] not in STYLE_POSITIONS:
        data["style_position"] = "bottom"
    return data


def save(changes: dict) -> dict:
    data = load()
    for key, value in (changes or {}).items():
        if key in DEFAULTS:
            data[key] = value
    path = settings_path()
    try:
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as handle:
            json.dump(data, handle, ensure_ascii=False, indent=2)
        os.replace(tmp, path)
    except OSError as exc:
        log.error("Pro settings could not be saved: %s", exc)
    return load()


def render_style(data: dict | None = None) -> dict:
    """Caption style for vt_workers.RenderThread."""
    data = data or load()
    background = STYLE_BACKGROUNDS[data["style_background"]]
    return {
        "scale": STYLE_SIZES[data["style_size"]],
        "color": STYLE_COLORS[data["style_color"]],
        "background": background,
        # Without a box the outline carries the contrast on its own.
        "outline": 1 if background else 3,
        "position": data["style_position"],
    }


# ------------------------------------------------------------------ glossary
def parse_terms(text: str) -> list:
    """One term per line (commas also separate terms)."""
    terms = []
    for line in str(text or "").splitlines():
        for part in line.split(","):
            part = part.strip()
            if part and part not in terms:
                terms.append(part)
    return terms


def parse_replacements(text: str) -> list:
    """Lines of the form ``wrong = right`` (also ``wrong => right``)."""
    pairs = []
    for line in str(text or "").splitlines():
        if "=>" in line:
            wrong, right = line.split("=>", 1)
        elif "=" in line:
            wrong, right = line.split("=", 1)
        else:
            continue
        wrong, right = wrong.strip(), right.strip()
        if wrong:
            pairs.append([wrong, right])
    return pairs


def format_replacements(pairs) -> str:
    return "\n".join("%s = %s" % (wrong, right) for wrong, right in pairs)


def glossary_prompt(terms) -> str:
    """Text handed to the recogniser; kept short (Whisper reads ~200 tokens)."""
    out = ""
    for term in terms or []:
        candidate = (out + ", " + term) if out else term
        if len(candidate) > 600:
            break
        out = candidate
    return out


def _word_pattern(word: str, match_case: bool = False) -> re.Pattern:
    flags = 0 if match_case else re.IGNORECASE
    escaped = re.escape(word)
    # \b only works next to word characters; a term such as "C++" keeps a
    # plain match on that side.
    left = r"(?<!\w)" if re.match(r"\w", word) else ""
    right = r"(?!\w)" if re.search(r"\w$", word) else ""
    return re.compile(left + escaped + right, flags)


def apply_replacements(subtitles, pairs):
    """Return ``(new_subtitles, number_of_changes)`` (whole words, any case)."""
    patterns = [(_word_pattern(wrong), right) for wrong, right in pairs or [] if wrong]
    if not patterns:
        return list(subtitles), 0
    total = 0
    out = []
    for sub in subtitles:
        content = sub.content
        for pattern, right in patterns:
            content, count = pattern.subn(lambda _m, r=right: r, content)
            total += count
        out.append(srt.Subtitle(index=sub.index, start=sub.start, end=sub.end, content=content))
    return out, total


# ------------------------------------------------------------- find/replace
def build_pattern(find: str, match_case=False, whole_word=False, use_regex=False) -> re.Pattern:
    """Raises re.error for an invalid regular expression."""
    if use_regex:
        flags = 0 if match_case else re.IGNORECASE
        return re.compile(find, flags | re.MULTILINE)
    if whole_word:
        return _word_pattern(find, match_case)
    return re.compile(re.escape(find), 0 if match_case else re.IGNORECASE)


def replace_all(text: str, find: str, replacement: str, **options):
    """``(new_text, count)``; timestamps are never touched."""
    if not find:
        return text, 0
    pattern = build_pattern(find, **options)
    use_regex = options.get("use_regex", False)
    total = 0
    lines = []
    stamp = re.compile(r"^(\[[0-9:,.]+ --> [0-9:,.]+\] ?)(.*)$")
    for line in text.split("\n"):
        match = stamp.match(line)
        prefix, body = (match.group(1), match.group(2)) if match else ("", line)
        if use_regex:
            body, count = pattern.subn(replacement, body)
        else:
            body, count = pattern.subn(lambda _m: replacement, body)
        total += count
        lines.append(prefix + body)
    return "\n".join(lines), total


def find_next(text: str, find: str, start: int, backwards=False, **options):
    """``(start, end)`` of the next match after ``start`` (wrapping), or None."""
    if not find:
        return None
    pattern = build_pattern(find, **options)
    matches = [m for m in pattern.finditer(text) if m.end() > m.start()]
    if not matches:
        return None
    if backwards:
        before = [m for m in matches if m.start() < start]
        chosen = before[-1] if before else matches[-1]
    else:
        after = [m for m in matches if m.start() >= start]
        chosen = after[0] if after else matches[0]
    return chosen.start(), chosen.end()


# --------------------------------------------------------------- timing tools
def shift_subtitles(subtitles, seconds: float):
    """Move every caption by ``seconds`` (negative = earlier).

    Captions pushed entirely before zero are dropped; the rest are clamped
    at zero and renumbered.  Returns ``(subtitles, dropped)``.
    """
    delta = timedelta(seconds=float(seconds))
    out = []
    dropped = 0
    for sub in subtitles:
        start = sub.start + delta
        end = sub.end + delta
        if end <= timedelta(0):
            dropped += 1
            continue
        start = max(start, timedelta(0))
        out.append(srt.Subtitle(index=len(out) + 1, start=start, end=end, content=sub.content))
    return out, dropped


def wrap_text(text: str, max_chars: int) -> list:
    """Greedy word wrap into lines of at most ``max_chars`` characters."""
    words = " ".join(str(text).split()).split(" ")
    lines = []
    current = ""
    for word in words:
        if not word:
            continue
        candidate = (current + " " + word) if current else word
        if len(candidate) <= max_chars or not current:
            current = candidate
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def reformat_subtitles(subtitles, max_chars: int = 42, max_lines: int = 2):
    """Wrap every caption and split the ones that need too many lines.

    A caption that would need more than ``max_lines`` lines becomes several
    consecutive captions; its time is shared in proportion to the number of
    characters in each part.  Returns ``(subtitles, number_split)``.
    """
    max_chars = max(10, int(max_chars))
    max_lines = max(1, int(max_lines))
    out = []
    split = 0
    for sub in subtitles:
        # Bilingual captions keep their two languages on separate lines.
        paragraphs = [p for p in sub.content.split("\n") if p.strip()] or [""]
        lines = []
        for paragraph in paragraphs:
            lines.extend(wrap_text(paragraph, max_chars) or [""])
        if len(lines) <= max_lines:
            out.append(srt.Subtitle(index=len(out) + 1, start=sub.start, end=sub.end,
                                    content="\n".join(lines)))
            continue
        chunks = [lines[i:i + max_lines] for i in range(0, len(lines), max_lines)]
        split += 1
        total_chars = sum(len(" ".join(chunk)) for chunk in chunks) or 1
        length = (sub.end - sub.start).total_seconds()
        start = sub.start
        for number, chunk in enumerate(chunks, start=1):
            share = len(" ".join(chunk)) / total_chars
            end = sub.end if number == len(chunks) else start + timedelta(seconds=length * share)
            end = timedelta(milliseconds=int(end.total_seconds() * 1000))
            if end <= start:
                end = start + timedelta(milliseconds=200)
            out.append(srt.Subtitle(index=len(out) + 1, start=start, end=end, content="\n".join(chunk)))
            start = end
    return out, split


# ------------------------------------------------------------- caption check
def statistics(subtitles, max_chars: int = 42, max_lines: int = 2) -> dict:
    words = 0
    characters = 0
    speaking = 0.0
    issues = []
    for number, sub in enumerate(subtitles, start=1):
        text = sub.content.strip()
        duration = max(0.0, (sub.end - sub.start).total_seconds())
        words += len(text.split())
        characters += len(text.replace("\n", ""))
        speaking += duration
        lines = [line for line in text.split("\n")]
        cps = len(text.replace("\n", "")) / duration if duration > 0 else 0.0
        if duration and cps > READING_SPEED_CPS:
            issues.append((number, "fast", round(cps, 1)))
        if duration < MIN_DURATION:
            issues.append((number, "short", round(duration, 2)))
        if duration > MAX_DURATION:
            issues.append((number, "long", round(duration, 1)))
        longest = max((len(line) for line in lines), default=0)
        if longest > max_chars:
            issues.append((number, "wide", longest))
        if len(lines) > max_lines:
            issues.append((number, "lines", len(lines)))
        if number > 1 and sub.start < subtitles[number - 2].end:
            issues.append((number, "overlap", 0))
    total = 0.0
    if subtitles:
        total = max(0.0, (subtitles[-1].end - subtitles[0].start).total_seconds())
    minutes = speaking / 60.0
    return {
        "captions": len(subtitles),
        "words": words,
        "characters": characters,
        "span_seconds": total,
        "speaking_seconds": speaking,
        "words_per_minute": round(words / minutes) if minutes > 0 else 0,
        "average_seconds": round(speaking / len(subtitles), 1) if subtitles else 0.0,
        "issues": issues,
    }


def clock(seconds: float) -> str:
    seconds = int(round(seconds))
    return "%d:%02d:%02d" % (seconds // 3600, (seconds // 60) % 60, seconds % 60)


# ------------------------------------------------------------------- exports
def _vtt_time(td: timedelta) -> str:
    total_ms = int(td.total_seconds() * 1000)
    hours, rest = divmod(total_ms, 3_600_000)
    minutes, rest = divmod(rest, 60_000)
    seconds, ms = divmod(rest, 1000)
    return "%02d:%02d:%02d.%03d" % (hours, minutes, seconds, ms)


def _short_time(td: timedelta) -> str:
    return _vtt_time(td)[:8]


def to_srt(subtitles) -> str:
    clean = [srt.Subtitle(index=i, start=s.start, end=s.end, content=s.content)
             for i, s in enumerate(subtitles, start=1)]
    return srt.compose(clean)


def to_txt(subtitles, timestamps=True) -> str:
    if timestamps:
        return "\n".join("[%s --> %s] %s" % (_vtt_time(s.start).replace(".", ","),
                                              _vtt_time(s.end).replace(".", ","), s.content)
                         for s in subtitles) + "\n"
    return "\n".join(s.content for s in subtitles) + "\n"


def to_vtt(subtitles) -> str:
    parts = ["WEBVTT", ""]
    for number, sub in enumerate(subtitles, start=1):
        # "-->" may not appear inside a cue; blank lines would end the cue.
        content = "\n".join(line for line in sub.content.replace("-->", "->").split("\n") if line.strip())
        parts.append(str(number))
        parts.append("%s --> %s" % (_vtt_time(sub.start), _vtt_time(sub.end)))
        parts.append(content or " ")
        parts.append("")
    return "\n".join(parts)


def to_csv(subtitles) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\r\n")
    writer.writerow(["number", "start", "end", "duration_seconds", "text"])
    for number, sub in enumerate(subtitles, start=1):
        writer.writerow([number, _vtt_time(sub.start), _vtt_time(sub.end),
                         "%.3f" % (sub.end - sub.start).total_seconds(),
                         sub.content.replace("\n", " / ")])
    return buffer.getvalue()


def to_json(subtitles, title="", language="") -> str:
    data = {
        "title": title,
        "language": language,
        "created": _dt.datetime.now().isoformat(timespec="seconds"),
        "captions": [
            {"number": n, "start": round(s.start.total_seconds(), 3),
             "end": round(s.end.total_seconds(), 3), "text": s.content}
            for n, s in enumerate(subtitles, start=1)
        ],
    }
    return json.dumps(data, ensure_ascii=False, indent=2)


def _is_rtl(subtitles, language: str) -> bool:
    if language == "ar":
        return True
    sample = "".join(s.content for s in subtitles[:50])
    letters = [ch for ch in sample if ch.isalpha()]
    if not letters:
        return False
    return sum(1 for ch in letters if _ARABIC.match(ch)) > len(letters) / 2


def to_html(subtitles, title="Transcript", language="", timestamps=True) -> str:
    """A transcript a screen reader can navigate: headings, a list, lang and dir."""
    rtl = _is_rtl(subtitles, language)
    lang = language if language not in ("", "auto", None) else ("ar" if rtl else "en")
    rows = []
    for sub in subtitles:
        text = "<br>".join(html.escape(line) for line in sub.content.split("\n"))
        if timestamps:
            rows.append('<li><time datetime="PT%.3fS">%s</time> %s</li>'
                        % (sub.start.total_seconds(), _short_time(sub.start), text))
        else:
            rows.append("<li>%s</li>" % text)
    return (
        "<!DOCTYPE html>\n<html lang=\"%s\" dir=\"%s\">\n<head>\n<meta charset=\"utf-8\">\n"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n"
        "<title>%s</title>\n<style>body{font-family:Segoe UI,Tahoma,Arial,sans-serif;"
        "max-width:50em;margin:2em auto;padding:0 1em;line-height:1.6}"
        "time{font-weight:bold;margin-inline-end:.5em}ol{padding-inline-start:1.5em}"
        "li{margin-bottom:.4em}</style>\n</head>\n<body>\n<main>\n<h1>%s</h1>\n"
        "<ol>\n%s\n</ol>\n</main>\n</body>\n</html>\n"
    ) % (html.escape(lang), "rtl" if rtl else "ltr", html.escape(title),
         html.escape(title), "\n".join(rows))


def _xml(text: str) -> str:
    return html.escape(text, quote=True)


def to_docx(subtitles, title="Transcript", language="", timestamps=True) -> bytes:
    """A minimal Word document with a real Title and Heading 1 style.

    Word, LibreOffice and screen readers recognise the heading, and Arabic
    paragraphs are marked right-to-left.
    """
    rtl = _is_rtl(subtitles, language)
    lang_tag = "ar-SA" if rtl else "en-US"
    bidi = "<w:bidi/>" if rtl else ""
    rtl_run = "<w:rtl/>" if rtl else ""

    def paragraph(text, style=None):
        props = ""
        if style or bidi:
            props = "<w:pPr>%s%s</w:pPr>" % ('<w:pStyle w:val="%s"/>' % style if style else "", bidi)
        runs = []
        for number, line in enumerate(text.split("\n")):
            if number:
                runs.append("<w:r><w:br/></w:r>")
            runs.append('<w:r><w:rPr>%s<w:lang w:val="%s" w:bidi="%s"/></w:rPr>'
                        '<w:t xml:space="preserve">%s</w:t></w:r>' % (rtl_run, lang_tag, lang_tag, _xml(line)))
        return "<w:p>%s%s</w:p>" % (props, "".join(runs))

    body = [paragraph(title, "Title")]
    for sub in subtitles:
        line = sub.content
        if timestamps:
            line = "[%s] %s" % (_short_time(sub.start), line)
        body.append(paragraph(line))
    ns = ('xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
          'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"')
    document = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
                '<w:document %s><w:body>%s<w:sectPr><w:pgSz w:w="11906" w:h="16838"/>'
                '<w:pgMar w:top="1440" w:right="1440" w:bottom="1440" w:left="1440" '
                'w:header="708" w:footer="708" w:gutter="0"/></w:sectPr></w:body></w:document>'
                % (ns, "".join(body)))
    styles = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
              '<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
              '<w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" '
              'w:cs="Arial"/><w:sz w:val="24"/><w:szCs w:val="24"/></w:rPr></w:rPrDefault>'
              '<w:pPrDefault><w:pPr><w:spacing w:after="120"/></w:pPr></w:pPrDefault></w:docDefaults>'
              '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/>'
              '<w:qFormat/></w:style>'
              '<w:style w:type="paragraph" w:styleId="Title"><w:name w:val="Title"/>'
              '<w:basedOn w:val="Normal"/><w:next w:val="Normal"/><w:qFormat/>'
              '<w:pPr><w:outlineLvl w:val="0"/><w:spacing w:after="240"/></w:pPr>'
              '<w:rPr><w:b/><w:bCs/><w:sz w:val="40"/><w:szCs w:val="40"/></w:rPr></w:style>'
              '</w:styles>')
    content_types = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
                     '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                     '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                     '<Default Extension="xml" ContentType="application/xml"/>'
                     '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
                     '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>'
                     '<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>'
                     '</Types>')
    rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
            '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/>'
            '</Relationships>')
    doc_rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
                '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
                '</Relationships>')
    now = _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    core = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
            'xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/" '
            'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
            '<dc:title>%s</dc:title><dc:language>%s</dc:language><dc:creator>Accessible Media Transcriber Pro</dc:creator>'
            '<dcterms:created xsi:type="dcterms:W3CDTF">%s</dcterms:created></cp:coreProperties>'
            % (_xml(title), lang_tag, now))
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as package:
        package.writestr("[Content_Types].xml", content_types)
        package.writestr("_rels/.rels", rels)
        package.writestr("word/document.xml", document)
        package.writestr("word/_rels/document.xml.rels", doc_rels)
        package.writestr("word/styles.xml", styles)
        package.writestr("docProps/core.xml", core)
    return buffer.getvalue()


def export_file(path: str, fmt: str, subtitles, title="", language="", timestamps=True) -> str:
    """Write one export; returns the path written."""
    fmt = fmt.lower()
    if fmt == "docx":
        with open(path, "wb") as handle:
            handle.write(to_docx(subtitles, title or "Transcript", language, timestamps))
        return path
    if fmt == "srt":
        text, encoding = to_srt(subtitles), "utf-8-sig"
    elif fmt == "txt":
        text, encoding = to_txt(subtitles, timestamps), "utf-8"
    elif fmt == "vtt":
        text, encoding = to_vtt(subtitles), "utf-8"
    elif fmt == "csv":
        # The byte order mark lets Excel open Arabic text correctly.
        text, encoding = to_csv(subtitles), "utf-8-sig"
    elif fmt == "json":
        text, encoding = to_json(subtitles, title, language), "utf-8"
    elif fmt == "html":
        text, encoding = to_html(subtitles, title or "Transcript", language, timestamps), "utf-8"
    else:
        raise ValueError("unknown export format: %s" % fmt)
    with open(path, "w", encoding=encoding, newline="") as handle:
        handle.write(text)
    return path


def export_many(folder: str, stem: str, formats, subtitles, title="", language="",
                timestamps=True) -> list:
    """Write every chosen format into ``folder``; returns the written paths."""
    written = []
    for fmt in formats:
        if fmt not in EXPORT_FORMATS:
            continue
        path = os.path.join(folder, "%s.%s" % (stem, fmt))
        export_file(path, fmt, subtitles, title or stem, language, timestamps)
        written.append(path)
    return written
