"""Help topics as web pages, opened in the user's own web browser.

In the Help window the topic text sits in a plain text area, where a screen
reader reads only the line the cursor is on: pressing Enter on a topic read
one sentence and seemed to show nothing else, and the shortcut list never
seemed to appear.  A web page is read the way screen reader users expect:
headings to jump between, lists, a real table of shortcuts, and links.

Each topic is one file (the browser loses "#anchor" parts of file addresses
on Windows), with links to the contents and to the previous and next topic.
The shortcut page is built from the running program, so it always matches.
"""

from __future__ import annotations

import html
import io
import os
import re

import vt_help

__all__ = ["write_pages", "page_for", "CONTENTS_PAGE"]

CONTENTS_PAGE = "index.html"

_STYLE = """
body { font-family: Segoe UI, Tahoma, Arial, sans-serif; font-size: 1.15em; line-height: 1.6;
       max-width: 46em; margin: 1.5em auto; padding: 0 1em; color: #111; background: #fff; }
a { color: #0645ad; } a:focus { outline: 3px solid #000; }
nav ul { list-style: none; padding: 0; } nav li { margin: .4em 0; }
table { border-collapse: collapse; margin-bottom: 1em; }
th, td { border: 1px solid #666; padding: .3em .6em; text-align: start; vertical-align: top; }
@media (prefers-color-scheme: dark) { body { color: #eee; background: #111; } a { color: #8ab4f8; } }
"""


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
            flush(); parts.append("<h3>%s</h3>" % _inline(line[4:]))
        elif line.startswith("## "):
            flush(); parts.append("<h2>%s</h2>" % _inline(line[3:]))
        elif line.startswith("# "):
            flush(); parts.append("<h2>%s</h2>" % _inline(line[2:]))
        elif line.startswith(("- ", "* ")):
            if para:
                parts.append("<p>%s</p>" % _inline(" ".join(para))); para.clear()
            items.append(line[2:].strip())
        else:
            if items:
                flush()
            para.append(line)
    flush()
    return "\n".join(parts)


def _page(lang, title, body):
    direction = "rtl" if lang == "ar" else "ltr"
    return ('<!DOCTYPE html>\n<html lang="%s" dir="%s">\n<head>\n<meta charset="utf-8">\n'
            "<title>%s</title>\n<style>%s</style>\n</head>\n<body>\n%s\n</body>\n</html>\n"
            % (lang, direction, html.escape(title), _STYLE, body))


def _file(topic_id):
    return re.sub(r"[^A-Za-z0-9_-]+", "-", topic_id) + ".html"


def pages_dir(lang):
    import vt_bootstrap

    return os.path.join(vt_bootstrap.app_data_dir(), "help", lang if lang in ("en", "ar") else "en")


def write_pages(lang, window):
    """Write every topic page and the contents; return {topic id: path}."""
    t = window.t
    folder = pages_dir(lang)
    os.makedirs(folder, exist_ok=True)
    app_title = t("help_title_guide")
    entries = []
    for topic_id in vt_help.TOPIC_ORDER:
        title, body = vt_help._split_title(vt_help.read_topic(lang, topic_id))
        entries.append((topic_id, title or topic_id, body))

    back = '<p><a href="%s">%s</a></p>' % (CONTENTS_PAGE, html.escape(t("help_back_contents")))
    paths = {}
    links = "".join('<li><a href="%s">%s</a></li>' % (_file(tid), html.escape(title))
                    for tid, title, _b in entries)
    contents = ('<h1>%s</h1>\n<nav aria-label="%s"><h2>%s</h2><ul>%s</ul></nav>'
                % (html.escape(app_title), html.escape(t("help_contents_n")),
                   html.escape(t("help_contents_n")), links))
    path = os.path.join(folder, CONTENTS_PAGE)
    with io.open(path, "w", encoding="utf-8") as handle:
        handle.write(_page(lang, app_title, contents))
    paths["contents"] = path

    for index, (tid, title, body) in enumerate(entries):
        main = markdown_html(body)
        if tid == "shortcuts":
            main += _shortcut_tables(window)
        nav = []
        if index > 0:
            nav.append('<a href="%s">%s</a>' % (_file(entries[index - 1][0]),
                       html.escape(t("help_prev_topic", topic=entries[index - 1][1]))))
        if index + 1 < len(entries):
            nav.append('<a href="%s">%s</a>' % (_file(entries[index + 1][0]),
                       html.escape(t("help_next_topic", topic=entries[index + 1][1]))))
        page = "%s\n<main><h1>%s</h1>\n%s</main>\n<nav><p>%s</p></nav>\n%s" % (
            back, html.escape(title), main, " | ".join(nav), back)
        path = os.path.join(folder, _file(tid))
        with io.open(path, "w", encoding="utf-8") as handle:
            handle.write(_page(lang, "%s - %s" % (title, app_title), page))
        paths[tid] = path
    return paths


def _shortcut_tables(window):
    t = window.t
    out = []
    for heading, rows in vt_help.shortcut_groups(window):
        cells = "".join("<tr><td>%s</td><td>%s</td></tr>" % (html.escape(label), html.escape(words))
                        for label, words in rows)
        out.append('<h2>%s</h2><table><thead><tr><th scope="col">%s</th><th scope="col">%s</th>'
                   "</tr></thead><tbody>%s</tbody></table>"
                   % (html.escape(heading), html.escape(t("help_col_action")),
                      html.escape(t("help_col_keys")), cells))
    return "\n".join(out)


def page_for(lang, window, topic_id=None):
    """Write the pages and return the path of *topic_id* (the contents if None)."""
    paths = write_pages(lang, window)
    return paths.get(topic_id or "contents", paths["contents"])
