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
import tomllib
from html import escape, unescape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import build as site_build  # noqa: E402

# 表示を切り替える単位（ページ）。id は URL の # のあとに付く名前になる。
START = "top"
FILE_TO_ID = {p["file"]: p["id"] for p in site_build.PAGES} | {"review.html": "review"}

SEARCH_TEXT = (
    "個人事業 Katan のWebサイトのプレビュー版です。"
    "トップ、コンサルティング、個別指導、介護施設さがしの紹介、プロフィール、お問い合わせの各ページを、"
    "上のメニューで切り替えて確かめられます。右上の「English」で英語の表示に切り替わります。"
    "まだ決まっていない項目は黄色で示し、確認リストにまとめています。"
    "海の色の帯に日本地図の分布図を置いた、明朝体の見出しのサイトです。"
)

ROUTER_JS = r"""/* プレビューを 1 枚にまとめたとき用：# のあとの名前で、表示する言葉とページを切り替える。
   英語のページの名前には、頭に en- が付く（例：#en-consulting）。 */
(function () {
  'use strict';
  var START = 'top';
  /* 日本語は最初から出ている。英語は <template> に入れてあり、はじめて開いたときに取り出す。
     同じ id が重ならないように、画面には、いつもどちらか一方だけを置く。 */
  var roots = { ja: document.querySelector('.lang-root') };
  var current = 'ja';

  function mount(lang) {
    if (lang === current) return;
    var first = !roots[lang];
    if (first) {
      roots[lang] = document.querySelector('template[data-lang="' + lang + '"]').content.firstElementChild;
    }
    roots[current].replaceWith(roots[lang]);
    current = lang;
    document.documentElement.lang = lang;
    if (first) {                         /* メニューとフォームの動きを、この言葉のページにも付ける */
      var s = document.createElement('script');
      s.src = 'assets/js/site.js';
      document.body.appendChild(s);
    }
  }
  function viewOf(id) { return roots[current].querySelector('[data-route="' + id + '"]'); }

  function show(view, target) {
    var route = view.dataset.route;
    var prefix = current === 'en' ? 'en-' : '';
    roots[current].querySelectorAll('[data-route]').forEach(function (v) { v.hidden = v !== view; });
    document.title = view.dataset.title;
    document.body.className = 'page-' + route;
    roots[current].querySelectorAll('.site-header a[href^="#"]:not(.lang__item)').forEach(function (a) {
      if (a.getAttribute('href').slice(1) === prefix + route) a.setAttribute('aria-current', 'page');
      else a.removeAttribute('aria-current');
    });
    /* 「日本語」「English」の行き先を、いま見ているページの、もう一方の言葉のページにする */
    var link = roots[current].querySelector('a.lang__item');
    if (current === 'en') link.setAttribute('href', '#' + route);
    else link.setAttribute('href', '#en-' + (view.hasAttribute('data-has-en') ? route : START));
    if (target) target.scrollIntoView();
    else window.scrollTo(0, 0);
  }

  function go() {
    var name = '';
    try { name = decodeURIComponent(window.location.hash.slice(1)); } catch (e) { /* 読めない名前は無視 */ }
    var en = name.indexOf('en-') === 0;
    if (en) name = name.slice(3);
    mount(en ? 'en' : 'ja');
    var view = /^[a-z-]+$/.test(name) ? viewOf(name) : null;
    if (view) { show(view); return; }
    var el = name ? document.getElementById(name) : null;
    if (el) {
      view = el.closest('[data-route]');
      if (view) show(view, el);
      else el.scrollIntoView();          /* 共通の部分（「本文へ進む」の行き先など） */
      return;
    }
    show(viewOf(START));
  }

  window.addEventListener('hashchange', go);
  document.addEventListener('click', function (e) {
    var a = e.target.closest ? e.target.closest('a[href^="#"]') : null;
    if (!a) return;
    /* お問い合わせへのリンクに付けた用件を、フォームに入れておく */
    if (a.dataset.topic) {
      var input = roots[current].querySelector('input[name="topic"][data-topic="' + a.dataset.topic + '"]');
      if (input) { input.checked = true; input.dispatchEvent(new Event('change', { bubbles: true })); }
    }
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


def rewrite_links(html: str, lang: str, site_url: str) -> str:
    """ページ間のリンクを、# を使った切り替えに書きかえる。外部へのリンクは新しいタブの指定を外す。"""
    if lang == "en":
        html = re.sub(r'((?:src|srcset|href)="|, )\.\./assets/', r"\1assets/", html)

    def repl(m: re.Match) -> str:
        url = m.group(2)
        if re.match(r"^(https?:|mailto:|tel:)", url):
            return m.group(0)
        path, _, frag = url.partition("#")
        path, _, query = path.partition("?")
        to = lang
        if path.startswith("../"):
            to, path = "ja", path[3:]
        elif path.startswith("en/"):
            to, path = "en", path[3:]
        if path.endswith(".pdf"):            # PDF はこの 1 枚には入れず、公開中のものを開く
            return f'{m.group(1)}"{site_url}{path}{"#" + frag if frag else ""}"'
        prefix = "en-" if to == "en" else ""
        if not path and url.startswith("#"):
            return f'{m.group(1)}"#{prefix}{frag}"'
        if path in ("./", ""):
            path = "index.html"
        if path not in FILE_TO_ID:
            return m.group(0)
        extra = ""
        topic = re.search(r"(?:^|&)topic=([a-z-]+)", query)
        if topic:
            extra = f' data-topic="{topic.group(1)}"'
        return f'{m.group(1)}"#{prefix}{frag or FILE_TO_ID[path]}"{extra}'

    html = re.sub(r'(<a\b[^>]*?\bhref=)"([^"]*)"', repl, html)
    html = html.replace(' target="_blank" rel="noopener"', "").replace(" data-lang-link", "")
    for note in (site_build.NEW_TAB, site_build.NEW_TAB_EN):
        html = html.replace(str(note), "")
    return html


def lang_root(dist: Path, lang: str, views: list[tuple[str, str, bool]], site_url: str) -> str:
    """1 つの言葉の全ページを、枠（ヘッダーとフッター）ごと 1 つにまとめる。"""
    parts = []
    for view_id, file, has_en in views:
        html = (dist / file).read_text(encoding="utf-8")
        title = re.search(r"<title>(.*?)</title>", html, re.S).group(1)
        main = re.search(r'<main id="main">\n(.*)</main>', html, re.S).group(1)
        if view_id == START:
            body = html[html.index('<a class="skip"'): html.index("</footer>") + len("</footer>")]
        parts.append(
            f'<div class="view" data-route="{view_id}"{" data-has-en" if has_en else ""} '
            f'data-title="{escape(unescape(title), quote=True)}"{"" if view_id == START else " hidden"}>\n{main}</div>\n')
    html = body[: body.index('<main id="main">')] + '<main id="main">\n' + "".join(parts) + body[body.index("</main>"):]
    return rewrite_links(f'<div class="lang-root" lang="{lang}">\n{html}\n</div>', lang, site_url)


def make_bundle(out: Path, config: Path) -> int:
    with tempfile.TemporaryDirectory() as tmp:
        dist = Path(tmp) / "dist"
        code = site_build.build(True, dist, config)
        if code != 0:
            return code
        site_url = tomllib.loads(config.read_text(encoding="utf-8"))["site"]["url"]

        first = (dist / "index.html").read_text(encoding="utf-8")
        head = first[: first.index('<a class="skip"')]
        tail = first[first.index("</footer>") + len("</footer>"):]

        # head：題名を変え、検索用の説明を足し、?v=… を外す（置き場によっては読めないため）
        head = re.sub(
            r"<title>.*?</title>",
            "<title>Katan のサイト（プレビュー版）</title>\n"
            f'<meta name="claude:search" content="{escape(SEARCH_TEXT, quote=True)}">',
            head, count=1, flags=re.S)
        # アイコン、SNS 用の情報、正式な URL の指定は、枠の中で見るプレビューでは使われないので外す
        head = re.sub(
            r'<link rel="(?:icon|apple-touch-icon|canonical|alternate)"[^>]*>\n|<meta (?:property="og:|name="twitter:)[^>]*>\n',
            "", head)
        head = re.sub(r'<script type="application/ld\+json">.*?</script>\n', "", head, flags=re.S)
        strip_version = lambda s: re.sub(r"(\.(?:css|js))\?v=[0-9a-f]+", r"\1", s)  # noqa: E731
        tail = strip_version(tail).replace(
            "</body>",
            '<script src="assets/js/router.js" defer></script>\n' + HOT_SCRIPT + "\n</body>")

        roots = {
            "ja": lang_root(dist, "ja", [(p["id"], p["path"], p["has_en"]) for p in site_build.PAGES]
                            + [("review", "review.html", False)], site_url),
            "en": lang_root(dist, "en", [(p["id"], p["path"], True) for p in site_build.PAGES_EN], site_url),
        }
        for lang, html in roots.items():
            # 同じ id が 2 つあると、行き先がずれる。念のため確かめる（画面に出るのは、いつも一方の言葉だけ）。
            ids = re.findall(r'\bid="([^"]+)"', html)
            dup = sorted({i for i in ids if ids.count(i) > 1})
            if dup:
                print(f"同じ id が重なっています（{lang}）: " + ", ".join(dup), file=sys.stderr)
                return 1
            left = sorted(set(re.findall(r'(?:href|src)="((?:\.\./|en/|[a-z0-9-]+\.html)[^"]*)"', html)))
            if left:
                print(f"書きかえられなかったリンクがあります（{lang}）: " + ", ".join(left), file=sys.stderr)
                return 1
        html = (strip_version(head) + roots["ja"]
                + f'\n<template data-lang="en">{roots["en"]}</template>\n' + tail)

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
