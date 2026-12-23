#!/usr/bin/env python3
"""単語帳ツール: Web で読んでいて分からない単語を溜める。

  python3 vocab.py serve    # ローカルサーバー起動 (http://127.0.0.1:8765)
  python3 vocab.py list     # 溜めた単語を表示
  python3 vocab.py export   # Anki 取り込み用 anki.txt を書き出す

データは vocab.csv に保存される (word, meaning, sentence, url, title, added)。
"""
import csv
import html
import sys
import urllib.parse
from datetime import datetime
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

HOST, PORT = "127.0.0.1", 8765
BASE = Path(__file__).resolve().parent
CSV_PATH = BASE / "vocab.csv"
ANKI_PATH = BASE / "anki.txt"
FIELDS = ["word", "meaning", "sentence", "url", "title", "added"]

# 選択した単語 + それを含む1文 + URL をポップアップに渡すブックマークレット
BOOKMARKLET = (
    "javascript:(function(){"
    "var s=getSelection(),w=s.toString().trim();"
    "if(!w){alert('単語を選択してからクリックしてください');return}"
    "var t=(s.anchorNode&&s.anchorNode.textContent)||'',"
    "p=t.split(/(?<=[.!?])\\s+/),c=p.filter(function(x){return x.indexOf(w)>=0})[0]||t;"
    f"window.open('http://{HOST}:{PORT}/add?'+new URLSearchParams("
    "{word:w,sentence:c.trim().slice(0,400),url:location.href,title:document.title}),"
    "'vocab','width=480,height=560')})()"
)

STYLE = """
:root{--bg:#fff;--fg:#222;--muted:#777;--border:#ddd}
body{font:16px/1.6 -apple-system,sans-serif;max-width:720px;margin:24px auto;padding:0 16px;color:var(--fg);background:var(--bg)}
input,textarea{width:100%;box-sizing:border-box;font:inherit;padding:6px;margin:2px 0 10px}
button,.btn{font:inherit;padding:8px 16px;cursor:pointer}
table{border-collapse:collapse;width:100%}td,th{border-bottom:1px solid var(--border);padding:6px;text-align:left;vertical-align:top}
small,.muted{color:var(--muted)}
"""

# ダークモード (一覧ページのみ): OS 設定に追従し、ボタンで上書き。選択は localStorage に保存。
_DARK_VARS = "--bg:#1e1e1e;--fg:#e6e6e6;--muted:#9aa0a6;--border:#3a3a3a;--link:#8ab4f8;color-scheme:dark"
THEME_STYLE = f"""
a{{color:var(--link,#0000ee)}}
#theme-toggle{{float:right;font-size:14px;padding:4px 10px}}
@media (prefers-color-scheme:dark){{:root:not([data-theme=light]){{{_DARK_VARS}}}}}
:root[data-theme=dark]{{{_DARK_VARS}}}
"""
THEME_SCRIPT = """
(function(){try{var t=localStorage.getItem('theme');
if(t==='light'||t==='dark')document.documentElement.dataset.theme=t}catch(e){}})();
function isDark(){var t=document.documentElement.dataset.theme;
return t?t==='dark':matchMedia('(prefers-color-scheme: dark)').matches}
function syncTheme(){var b=document.getElementById('theme-toggle');
if(b)b.textContent=isDark()?'☀️ ライト':'🌙 ダーク'}
function toggleTheme(){var n=isDark()?'light':'dark';
document.documentElement.dataset.theme=n;
try{localStorage.setItem('theme',n)}catch(e){}syncTheme()}
addEventListener('DOMContentLoaded',syncTheme);
"""


def page(body, themed=False):
    extra_style = THEME_STYLE if themed else ""
    script = f"<script>{THEME_SCRIPT}</script>" if themed else ""
    return (
        "<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width'>"
        f"<style>{STYLE}{extra_style}</style>{script}{body}"
    )


def read_rows():
    if not CSV_PATH.exists():
        return []
    with CSV_PATH.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def append_row(row):
    new = not CSV_PATH.exists()
    with CSV_PATH.open("a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        if new:
            w.writeheader()
        w.writerow(row)


def export_anki():
    """表: 単語 / 裏: 意味 + 例文。タブ区切りで Anki の「ファイルを取り込む」から読める。"""
    rows = read_rows()
    with ANKI_PATH.open("w", encoding="utf-8") as f:
        for r in rows:
            front = r["word"]
            back = f'{r["meaning"]}<br><br><i>{html.escape(r["sentence"])}</i>'
            f.write(f"{front}\t{back}\n")
    return len(rows)


def esc(s):
    return html.escape(s or "")


def index_page():
    rows = read_rows()
    trs = "".join(
        f"<tr><td><b>{esc(r['word'])}</b></td><td>{esc(r['meaning'])}"
        f"<br><small>{esc(r['sentence'])}</small></td>"
        f"<td><small><a href='{esc(r['url'])}' target=_blank>{esc(r['title'][:30] or 'link')}</a></small></td></tr>"
        for r in reversed(rows)
    )
    return page(
        "<button id=theme-toggle type=button onclick=toggleTheme()></button>"
        f"<h1>単語帳 <small>({len(rows)}語)</small></h1>"
        "<p>↓ このリンクをブックマークバーにドラッグして登録します。</p>"
        f"<p><a class=btn href=\"{esc(BOOKMARKLET)}\">📖 単語を保存</a></p>"
        "<p class=muted>使い方: Web ページで単語を選択 → ブックマークをクリック → 意味を入れて保存。"
        "このサーバー (<code>python3 vocab.py serve</code>) を起動しておく必要があります。</p>"
        "<p><a href='/add'>＋ 単語を追加する</a></p>"
        "<p><a href='/export'>Anki 用に書き出す</a></p>"
        f"<table>{trs}</table>",
        themed=True,
    )


def add_page(q):
    word = q.get("word", [""])[0]
    lookup = urllib.parse.quote(word)
    return page(
        "<h2>単語を保存</h2>"
        "<form method=post action=/save>"
        f"単語<input name=word value='{esc(word)}' required>"
        f"意味 <small>(<a href='https://ejje.weblio.jp/content/{lookup}' target=_blank>Weblio</a> / "
        f"<a href='https://www.google.com/search?q=define+{lookup}' target=_blank>define</a>)</small>"
        "<input name=meaning autofocus>"
        f"例文<textarea name=sentence rows=4>{esc(q.get('sentence', [''])[0])}</textarea>"
        f"<input type=hidden name=url value='{esc(q.get('url', [''])[0])}'>"
        f"<input type=hidden name=title value='{esc(q.get('title', [''])[0])}'>"
        "<button>保存</button></form>"
    )


class Handler(BaseHTTPRequestHandler):
    def _send(self, body, code=200, ctype="text/html; charset=utf-8"):
        data = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        q = urllib.parse.parse_qs(u.query)
        if u.path == "/":
            self._send(index_page())
        elif u.path == "/add":
            self._send(add_page(q))
        elif u.path == "/export":
            n = export_anki()
            self._send(page(f"<p>{n}語を {esc(str(ANKI_PATH))} に書き出しました。</p><a href=/>戻る</a>"))
        else:
            self._send("not found", 404, "text/plain")

    def do_POST(self):
        if self.path != "/save":
            return self._send("not found", 404, "text/plain")
        length = int(self.headers.get("Content-Length", 0))
        form = urllib.parse.parse_qs(self.rfile.read(length).decode("utf-8"))
        g = lambda k: form.get(k, [""])[0].strip()
        if not g("word"):
            return self._send("word required", 400, "text/plain")
        append_row({
            "word": g("word"), "meaning": g("meaning"), "sentence": g("sentence"),
            "url": g("url"), "title": g("title"),
            "added": datetime.now().strftime("%Y-%m-%d %H:%M"),
        })
        self._send(page(
            f"<h2>✓ 保存しました: {esc(g('word'))}</h2>"
            "<p><a href='/add'>続けて単語を保存する</a> / <a href='/' target=_blank>単語帳を見る</a></p>"
        ))

    def log_message(self, *a):
        pass


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "serve"
    if cmd == "serve":
        print(f"http://{HOST}:{PORT} を開いてブックマークレットを登録してください (Ctrl+C で終了)")
        HTTPServer((HOST, PORT), Handler).serve_forever()
    elif cmd == "list":
        for r in read_rows():
            print(f"{r['word']}\t{r['meaning']}\t{r['sentence']}")
    elif cmd == "export":
        print(f"{export_anki()}語を {ANKI_PATH} に書き出しました")
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
