#!/usr/bin/env python3
"""プレビュー用のサイトを、1 枚のページにまとめます。

リンクで別のページへ移れない場所（共有用のプレビューなど）で見せるためのものです。
全ページの中身を 1 つの index.html に入れ、メニューを押すと表示が切り替わるようにします。
見た目と文章は、ふつうのプレビュー（python build.py --preview）と同じです。

  python tools/make_preview_bundle.py            preview/ に作る
  python tools/make_preview_bundle.py --out DIR  DIR に作る

必要なもの: build.py と同じ（Python 3.11 以上、Jinja2）
"""
from __future__ import annotations

import argparse
import re
import shutil
import sys
import tempfile
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import build as site_build  # noqa: E402

# 表示を切り替える単位（ページ）。id は URL の # のあとに付く名前になる。
VIEWS = [(p["id"], p["file"]) for p in site_build.PAGES] + [("review", "review.html")]
START = "top"
FILE_TO_ID = {file: view_id for view_id, file in VIEWS}

SEARCH_TEXT = (
    "個人事業 Katan のWebサイトのプレビュー版です。"
    "トップ、コンサルティング、個別指導、介護施設さがしの紹介、プロフィール、お問い合わせの各ページを、"
    "上のメニューで切り替えて確かめられます。"
    "まだ決まっていない項目は黄色で示し、確認リストにまとめています。"
    "海の色の帯に日本地図の分布図を置いた、明朝体の見出しのサイトです。"
)

ROUTER_JS = r"""/* プレビューを 1 枚にまとめたとき用：# のあとの名前で、表示するページを切り替える。 */
(function () {
  'use strict';
  var START = 'top';
  var views = {};
  document.querySelectorAll('[data-route]').forEach(function (v) { views[v.dataset.route] = v; });

  function show(route, target) {
    Object.keys(views).forEach(function (k) { views[k].hidden = k !== route; });
    document.title = views[route].dataset.title;
    document.body.className = 'page-' + route;
    document.querySelectorAll('.site-header a[href^="#"]').forEach(function (a) {
      if (a.getAttribute('href').slice(1) === route) a.setAttribute('aria-current', 'page');
      else a.removeAttribute('aria-current');
    });
    if (target) target.scrollIntoView();
    else window.scrollTo(0, 0);
  }

  function go() {
    var name = '';
    try { name = decodeURIComponent(window.location.hash.slice(1)); } catch (e) { /* 読めない名前は無視 */ }
    if (views[name]) { show(name); return; }
    var el = name ? document.getElementById(name) : null;
    if (el) {
      var view = el.closest('[data-route]');
      if (view) show(view.dataset.route, el);
      else el.scrollIntoView();          /* 共通の部分（「本文へ進む」の行き先など） */
      return;
    }
    show(START);
  }

  window.addEventListener('hashchange', go);
  document.addEventListener('click', function (e) {
    var a = e.target.closest ? e.target.closest('a[href^="#"]') : null;
    if (!a) return;
    /* お問い合わせへのリンクに付けた用件を、フォームに入れておく */
    if (a.dataset.topic && window.KatanSite) window.KatanSite.setTopic(a.dataset.topic);
    /* いまと同じ行き先をもう一度押したときも、その場所へ動く */
    if (a.getAttribute('href') === window.location.hash) go();
  });
  go();
})();
"""

# 入力した内容を、ページが新しい版に入れ替わったあとも戻すための決まった書き方（プレビューの置き場の指定）
HOT_SCRIPT = (
    "<script type=\"module\">const h=self.claude?.hot,$=i=>document.getElementById(i),"
    "v=e=>/checkbox|radio/.test(e.type)?e.checked:e.value,was={},t={},"
    "L=new Promise(r=>addEventListener('DOMContentLoaded',r)).then(()=>"
    "document.querySelectorAll('input,textarea,select').forEach(e=>{if(/^[cr]|-o/.test(e.type)||"
    "!/[^a-z](file|select-m.*|pass(wd|words?|code|phrase|port)?|pwd|[a-z]*(secret|token)|"
    "(api|private)[\\W_]*keys?|cc(n.*)?|(credit|debit)?card(n.*)?|cv[vc]|security[\\W_]*(code|num.*)|"
    "ssn|iban|pin(code)?|t?otp|(account|routing)[\\W_]*n(um(ber)?|o)|one-time)[^a-z]/i.test("
    "['',e.type,e.id,e.name,e.autocomplete,e.ariaLabel,e.placeholder,e.labels?.[0]?.textContent,'']"
    ".join().replace(/[A-Z]+/g,c=>' '+c)))was[e.id]=v(e)}));let n=0;"
    "for(const x of['keydown','pointerdown'])addEventListener(x,e=>e.isTrusted&&(n=0),true);"
    "addEventListener('input',e=>{t[e.target.id]=1;h?.snapshot(()=>({_:Object.keys(t).filter("
    "i=>i in was&&$(i)).map(i=>[i,was[i],v($(i))]),n:n+1}))},true);"
    "h?.ready(async d=>{await L;if((n=d.n|0)<9)d._?.forEach(([i,a,b])=>{const e=$(i),c=e&&v(e);"
    "if(e&&was[i]===a&&c!==b)if(b===!!b)e.click();else if(e.value=b,e.value!==b)e.value=c;"
    "else for(const x of['input','change'])e.dispatchEvent(new Event(x,{bubbles:true}))})})</script>"
)


def rewrite_links(html: str) -> str:
    """ページ間のリンクを、# を使った切り替えに書きかえる。外部へのリンクは新しいタブの指定を外す。"""

    def repl(m: re.Match) -> str:
        url = m.group(2)
        if re.match(r"^(https?:|mailto:|tel:|#)", url):
            return m.group(0)
        path, _, frag = url.partition("#")
        path, _, query = path.partition("?")
        if path in ("./", ""):
            path = "index.html"
        if path not in FILE_TO_ID:
            return m.group(0)
        extra = ""
        topic = re.search(r"(?:^|&)topic=([a-z-]+)", query)
        if topic:
            extra = f' data-topic="{topic.group(1)}"'
        return f'{m.group(1)}"#{frag or FILE_TO_ID[path]}"{extra}'

    html = re.sub(r'(<a\b[^>]*?\bhref=)"([^"]*)"', repl, html)
    html = html.replace(' target="_blank" rel="noopener"', "")
    html = html.replace('<span class="sr-only">（別のタブで開きます）</span>', "")
    return html


def make_bundle(out: Path, config: Path) -> int:
    with tempfile.TemporaryDirectory() as tmp:
        dist = Path(tmp) / "dist"
        code = site_build.build(True, dist, config)
        if code != 0:
            return code

        pages = {}
        for view_id, file in VIEWS:
            html = (dist / file).read_text(encoding="utf-8")
            title = re.search(r"<title>(.*?)</title>", html, re.S).group(1)
            main = re.search(r'<main id="main">\n(.*)</main>', html, re.S).group(1)
            pages[view_id] = {"title": title, "main": main, "html": html}

        first = pages[START]["html"]
        head_and_header = first[: first.index('<main id="main">')]
        footer = first[first.index("</main>") + len("</main>"):]

        # head：題名を変え、検索用の説明を足し、?v=… を外す（置き場によっては読めないため）
        head_and_header = re.sub(
            r"<title>.*?</title>",
            "<title>Katan のサイト（プレビュー版）</title>\n"
            f'<meta name="claude:search" content="{escape(SEARCH_TEXT, quote=True)}">',
            head_and_header, count=1, flags=re.S)
        # アイコン、SNS 用の情報、正式な URL の指定は、枠の中で見るプレビューでは使われないので外す
        head_and_header = re.sub(
            r'<link rel="(?:icon|apple-touch-icon|canonical)"[^>]*>\n|<meta (?:property="og:|name="twitter:)[^>]*>\n',
            "", head_and_header)
        head_and_header = re.sub(r'<script type="application/ld\+json">.*?</script>\n', "", head_and_header, flags=re.S)
        strip_version = lambda s: re.sub(r"(\.(?:css|js))\?v=[0-9a-f]+", r"\1", s)  # noqa: E731
        head_and_header = strip_version(head_and_header)
        footer = strip_version(footer)

        views = []
        for view_id, _ in VIEWS:
            hidden = "" if view_id == START else " hidden"
            views.append(
                f'<div class="view" data-route="{view_id}" '
                f'data-title="{escape(pages[view_id]["title"], quote=True)}"{hidden}>\n'
                f'{pages[view_id]["main"]}</div>\n')

        footer = footer.replace(
            "</body>",
            '<script src="assets/js/router.js" defer></script>\n' + HOT_SCRIPT + "\n</body>")
        html = head_and_header + '<main id="main">\n' + "".join(views) + "</main>" + footer
        html = rewrite_links(html)

        # 同じ id が 2 つあると、行き先がずれる。念のため確かめる。
        ids = re.findall(r'\bid="([^"]+)"', html)
        dup = sorted({i for i in ids if ids.count(i) > 1})
        if dup:
            print("同じ id が重なっています: " + ", ".join(dup), file=sys.stderr)
            return 1
        left = sorted(set(re.findall(r'href="([a-z0-9-]+\.html[^"]*)"', html)))
        if left:
            print("書きかえられなかったリンクがあります: " + ", ".join(left), file=sys.stderr)
            return 1

        if out.exists():
            shutil.rmtree(out)
        out.mkdir(parents=True)
        (out / "index.html").write_text(html, encoding="utf-8")
        shutil.copytree(dist / "assets", out / "assets")
        for unused in ("ogp.png", "favicon.svg", "apple-touch-icon.png"):   # プレビューでは使わない
            (out / "assets" / "img" / unused).unlink(missing_ok=True)
        (out / "assets" / "js" / "router.js").write_text(ROUTER_JS, encoding="utf-8")

    files = sorted(p for p in out.rglob("*") if p.is_file())
    total = sum(p.stat().st_size for p in files)
    print(f"\n1 枚にまとめたプレビューを {out} に作りました（{len(files)} ファイル、{total / 1024:.0f} KB）。")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=str(ROOT / "preview"), help="出力先のフォルダ（既定は preview）")
    ap.add_argument("--config", default=str(ROOT / "site.config.toml"), help="設定ファイル")
    args = ap.parse_args()
    return make_bundle(Path(args.out), Path(args.config))


if __name__ == "__main__":
    sys.exit(main())
