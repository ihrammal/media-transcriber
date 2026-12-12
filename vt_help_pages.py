"""Help as web pages in the user's own browser, laid out like TextBridge's help.

Every page has the same frame, so a screen reader user always knows where
things are:

- a "Skip to content" link, then a header with the program name and a link
  to the same page in the other language (English / Arabic);
- the list of every help topic as links, the current one marked;
- the topic itself under one level-1 heading, with level-2 sections;
- a footer with the author.

Keyboard shortcuts are tables, one per menu, the key first and then what it
does, built from the running program so they always match it.  Each topic is
its own file, because Windows drops the "#part" of a file address when it
hands it to the browser.  Both languages are written each time, so the
language link always works.
"""

from __future__ import annotations

import html
import io
import os
import re

import vt_help
from vt_i18n import TR, tr

__all__ = ["write_pages", "page_for", "CONTENTS_PAGE"]

CONTENTS_PAGE = "index.html"
LANGS = ("en", "ar")

# The same style sheet as TextBridge's help: system colours, so dark mode and
# Windows high contrast are followed, clear focus, wide readable lines.
CSS = """:root { color-scheme: light dark; font: 112.5%/1.7 "Segoe UI", Arial, sans-serif; }
* { box-sizing: border-box; }
body { margin: 0 auto; padding: 1.25rem; max-width: 68rem; background: Canvas; color: CanvasText; }
a { color: LinkText; text-decoration: underline; text-underline-offset: .15em; }
a:focus-visible { outline: .2rem solid currentColor; outline-offset: .2rem; }
.skip { display: inline-block; margin-block-end: .5rem; }
header, nav, footer { border-block-end: 1px solid currentColor; padding-block: .6rem; }
nav ul { display: flex; flex-wrap: wrap; gap: .5rem 1.5rem; padding-inline-start: 1.25rem; }
nav [aria-current="page"] { font-weight: bold; }
main { padding-block: .5rem 1.5rem; }
h1 { line-height: 1.3; } h2 { margin-block-start: 1.8rem; line-height: 1.4; }
p, li { overflow-wrap: anywhere; } li { margin-block: .35rem; }
kbd, code { direction: ltr; unicode-bidi: isolate; font: .95em Consolas, monospace; }
kbd { border: 1px solid currentColor; border-radius: .2rem; padding: .05em .3em; white-space: nowrap; }
.table-wrap { overflow-x: auto; }
table { border-collapse: collapse; width: 100%; margin-block: 1rem; }
caption { font-weight: bold; text-align: start; margin-block-end: .5rem; }
th, td { border: 1px solid currentColor; padding: .6rem; text-align: start; vertical-align: top; }
th:first-child, td:first-child { min-width: 9rem; }
@media print { nav, .skip, .language { display: none; } body { max-width: none; font-size: 11pt; } }
"""


# ------------------------------------------------------------------ markup
def _inline(text):
    """Markdown inline marks -> HTML; bare web and email addresses become links."""
    out = html.escape(text, quote=False)
    out = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)",
                 lambda m: '<a href="%s">%s</a>' % (html.escape(m.group(2)), m.group(1)), out)
    out = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", out)
    out = re.sub(r"`([^`]+)`", r"<code>\1</code>", out)
    out = re.sub(r'(?<!href=")(?<!">)(https?://[^\s<]+[^\s<.,;:)])',
                 lambda m: '<a href="%s">%s</a>' % (m.group(1), m.group(1)), out)
    out = re.sub(r'(?<![\w/:."])([\w.+-]+@[\w-]+\.[\w.]+\w)\b',
                 lambda m: '<a href="mailto:%s">%s</a>' % (m.group(1), m.group(1)), out)
    return out


def markdown_html(text):
    """The small Markdown subset the topic files use: ##, ###, lists, paragraphs."""
    parts, para, items = [], [], []

    def flush():
        if para:
            parts.append("<p>%s</p>" % _inline(" ".join(para)))
            para.clear()
        if items:
            parts.append("<ul>%s</ul>" % "".join("<li>%s</li>" % _inline(i) for i in items))
            items.clear()

    for raw in (text or "").splitlines():
        line = raw.strip()
        if not line:
            flush()
        elif line.startswith("### "):
            flush()
            parts.append("<h3>%s</h3>" % _inline(line[4:]))
        elif line.startswith(("## ", "# ")):
            flush()
            parts.append("<h2>%s</h2>" % _inline(line.split(" ", 1)[1]))
        elif line.startswith(("- ", "* ")):
            if para:
                parts.append("<p>%s</p>" % _inline(" ".join(para)))
                para.clear()
            items.append(line[2:].strip())
        else:
            if items:
                flush()
            para.append(line)
    flush()
    return "\n".join(parts)


def _file(topic_id):
    return re.sub(r"[^A-Za-z0-9_-]+", "-", topic_id) + ".html"


# ----------------------------------------------------------------- folders
def help_root():
    import vt_bootstrap

    return os.path.join(vt_bootstrap.app_data_dir(), "help")


def pages_dir(lang):
    return os.path.join(help_root(), lang if lang in LANGS else "en")


# --------------------------------------------------------------- shortcuts
def _translator(from_lang, to_lang):
    """Turn a label shown in *from_lang* into the same label in *to_lang*."""
    if from_lang == to_lang:
        return lambda text: text
    reverse = {}
    for key, value in TR.get(from_lang, {}).items():
        if isinstance(value, str):
            reverse.setdefault(value.replace("&", ""), key)

    installed = tr(from_lang, "model_installed")

    def convert(text):
        # A downloaded model's menu item ends with " (installed)".
        if installed and text.endswith(installed) and text[: -len(installed)] in reverse:
            return convert(text[: -len(installed)]) + tr(to_lang, "model_installed")
        key = reverse.get(text)
        return tr(to_lang, key).replace("&", "") if key else text

    return convert


def _shortcut_tables(window, lang):
    convert = _translator(window.current_lang, lang)
    out = []
    for index, (heading, rows) in enumerate(vt_help.shortcut_groups(window, words=False), 1):
        heading = convert(heading)
        cells = "\n".join(
            '<tr><th scope="row"><kbd>%s</kbd></th><td>%s</td></tr>'
            % (html.escape(keys), html.escape(convert(label)))
            for label, keys in rows
        )
        out.append(
            '<h2 id="group-%d">%s</h2><div class="table-wrap"><table><caption>%s</caption>'
            '<thead><tr><th scope="col">%s</th><th scope="col">%s</th></tr></thead>'
            "<tbody>%s</tbody></table></div>"
            % (index, html.escape(heading), html.escape(heading),
               html.escape(tr(lang, "help_col_keys")), html.escape(tr(lang, "help_col_action")), cells)
        )
    return "\n".join(out)


# ------------------------------------------------------------------- pages
def _frame(lang, file_name, title, nav_items, main):
    other = "ar" if lang == "en" else "en"
    direction = "rtl" if lang == "ar" else "ltr"

    def t(key):
        return html.escape(tr(lang, key))

    links = "\n".join(
        '<li><a href="%s"%s>%s</a></li>'
        % (name, ' aria-current="page"' if name == file_name else "", html.escape(label))
        for name, label in nav_items
    )
    return (
        '<!doctype html>\n<html lang="%s" dir="%s">\n<head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        '<title>%s — %s</title><link rel="stylesheet" href="../help.css"></head>\n'
        '<body><a class="skip" href="#main">%s</a>\n'
        '<header><p><strong>%s</strong> — %s</p><p class="language">'
        '<a href="../%s/%s" lang="%s" hreflang="%s">%s</a></p></header>\n'
        '<nav aria-label="%s"><ul>%s</ul></nav>\n'
        '<main id="main" tabindex="-1"><h1>%s</h1>\n%s\n</main>'
        "<footer><p>%s</p></footer></body></html>\n"
        % (lang, direction, html.escape(title), t("app_title"), t("help_skip"),
           t("app_title"), t("help_offline"),
           other, file_name, other, other, html.escape(tr(other, "help_this_page_other")),
           t("help_topics_nav"), links, html.escape(title), main, t("help_footer"))
    )


def _write_language(window, lang):
    folder = pages_dir(lang)
    os.makedirs(folder, exist_ok=True)
    topics = []
    for topic_id in vt_help.TOPIC_ORDER:
        title, body = vt_help._split_title(vt_help.read_topic(lang, topic_id))
        topics.append((topic_id, title or topic_id, body))
    nav = [(CONTENTS_PAGE, tr(lang, "help_contents_page"))]
    nav += [(_file(tid), title) for tid, title, _body in topics]

    paths = {}
    intro = "<p>%s</p>\n<ul>%s</ul>" % (
        html.escape(tr(lang, "help_contents_intro")),
        "".join('<li><a href="%s">%s</a></li>' % (_file(tid), html.escape(title))
                for tid, title, _body in topics),
    )
    path = os.path.join(folder, CONTENTS_PAGE)
    with io.open(path, "w", encoding="utf-8") as handle:
        handle.write(_frame(lang, CONTENTS_PAGE, tr(lang, "help_title_guide"), nav, intro))
    paths["contents"] = path

    for tid, title, body in topics:
        main = markdown_html(body)
        if tid == "shortcuts":
            main += "\n" + _shortcut_tables(window, lang)
        path = os.path.join(folder, _file(tid))
        with io.open(path, "w", encoding="utf-8") as handle:
            handle.write(_frame(lang, _file(tid), title, nav, main))
        paths[tid] = path
    return paths


def write_pages(lang, window):
    """Write the pages of both languages; return {topic id: path} for *lang*."""
    os.makedirs(help_root(), exist_ok=True)
    with io.open(os.path.join(help_root(), "help.css"), "w", encoding="utf-8") as handle:
        handle.write(CSS)
    result = {}
    for each in LANGS:
        paths = _write_language(window, each)
        if each == (lang if lang in LANGS else "en"):
            result = paths
    return result


def page_for(lang, window, topic_id=None):
    """Write the pages and return the path of *topic_id* (the contents if None)."""
    paths = write_pages(lang, window)
    return paths.get(topic_id or "contents", paths["contents"])
