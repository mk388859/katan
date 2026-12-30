#!/usr/bin/env python3
"""Katan サイトのビルド。

src/ のテンプレートと site.config.toml から、dist/ に静的サイトを作ります。

  python build.py             公開用。未定の項目が 1 つでも残っていると止まります。
  python build.py --preview   プレビュー用。未定は黄色で出し、内容の確認が必要な所に目印を付け、
                              確認リスト（review.html）も作ります。検索エンジンには載りません。

必要なもの: Python 3.11 以上、Jinja2（pip install -r requirements.txt）
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import re
import shutil
import sys
import tomllib
from pathlib import Path
from urllib.parse import urlparse

from jinja2 import Environment, FileSystemLoader, StrictUndefined, select_autoescape
from markupsafe import Markup, escape

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"

# ページの一覧。id はナビの現在地や確認リストに使う。
PAGES = [
    {"id": "top", "file": "index.html", "label": "トップ"},
    {"id": "consulting", "file": "consulting.html", "label": "コンサルティング"},
    {"id": "opening", "file": "opening.html", "label": "開設・増設"},
    {"id": "samples", "file": "samples.html", "label": "レポートの見本"},
    {"id": "tutoring", "file": "tutoring.html", "label": "個別指導"},
    {"id": "kaigo-sagashi", "file": "kaigo-sagashi.html", "label": "介護施設さがし"},
    {"id": "profile", "file": "profile.html", "label": "プロフィール"},
    {"id": "contact", "file": "contact.html", "label": "お問い合わせ"},
    {"id": "privacy", "file": "privacy.html", "label": "プライバシーポリシー"},
    {"id": "notfound", "file": "404.html", "label": "ページが見つかりません"},
]
NAV = ["opening", "consulting", "tutoring", "kaigo-sagashi", "profile"]

# 英語のページ（src/pages/en/ → 公開先の en/）。id とファイル名は日本語のページと同じにして、
# 日本語と英語の切り替えで、同じ内容のページへ移れるようにする。
# ここに無いページ（レポートの見本、404）は日本語だけ。そこで「English」を押すと、英語のトップへ移る。
EN_LABELS = {
    "top": "Home",
    "consulting": "Consulting",
    "opening": "New facilities",
    "tutoring": "Tutoring",
    "kaigo-sagashi": "Facility search",
    "profile": "Profile",
    "contact": "Contact",
    "privacy": "Privacy policy",
}
for _p in PAGES:
    _p.update(lang="ja", path=_p["file"], has_en=_p["id"] in EN_LABELS)
PAGES_EN = [{"id": p["id"], "file": p["file"], "label": EN_LABELS[p["id"]],
             "lang": "en", "path": "en/" + p["file"], "has_en": True}
            for p in PAGES if p["id"] in EN_LABELS]

# 設定のうち、決まっていないと公開できないもの。値は確認リストに出す説明。
CONFIG_LABELS = {
    "site.url": "公開する URL（GitHub のリポジトリ名か独自ドメインで決まります）",
    "contact.email": "問い合わせ用のメールアドレス",
    "contact.x_url": "X の URL",
    "contact.form.provider": "フォームのサービス（Formspree か Google フォーム）",
    "contact.form.endpoint": "Formspree の送信先（Formspree でフォームを作ると決まります）",
    "contact.form.embed_url": "Google フォームの埋め込み用の URL",
    "links.coconala": "ココナラのサービスページの URL",
    "links.note": "note の URL",
    "owner.photo": "プロフィールのイラストアイコン（画像ファイルを待っています）",
    "owner.career": "経歴（載せる内容）",
    "privacy.effective_date": "プライバシーポリシーを定めた日（公開する日）",
    "pricing.tax_label": "料金の税の表記（税込か税別か）",
    "analytics.ga4_id": "アクセス解析（Google アナリティクス）の測定 ID",
    "ads.adsense_client": "広告（Google アドセンス）の番号",
    "ads.slot": "広告ユニットの番号（アドセンスで広告ユニットを作ると決まります）",
}

# あとから足した設定の、書かれていないときの値（"-" は「載せない・使わない」）。
# 古い site.config.toml のままでも作れるようにするためのもの。
CONFIG_DEFAULTS = {
    "pricing": {"tax_label": "-", "opening": "9,800円", "life": "20,000円", "life_addon": "5,000円"},
    "privacy": {"revised_date": "-"},
    "analytics": {"ga4_id": "-"},
    "ads": {"adsense_client": "-", "slot": "-", "pages": ["top", "tutoring", "kaigo-sagashi", "profile"]},
}

# 外部のサービスの番号の形。書きまちがいを、公開の前に見つけるためのもの。
ID_FORMATS = {
    "analytics.ga4_id": (r"G-[A-Z0-9]{4,}", '"G-" で始まる測定 ID（例: "G-AB12CD34EF"）'),
    "ads.adsense_client": (r"ca-pub-\d{10,}", '"ca-pub-" で始まる番号（パブリッシャー ID が pub-123… なら "ca-pub-123…"）'),
    "ads.slot": (r"\d{6,}", "数字だけの、広告ユニットの番号"),
}
# 広告の枠を置けるページ。フォームのあるお問い合わせ、プライバシーポリシー、404 には置かない。
AD_PAGES = ("top", "consulting", "tutoring", "kaigo-sagashi", "profile")

EXT_ICON = Markup(
    '<svg class="ico-ext" viewBox="0 0 16 16" width="16" height="16" aria-hidden="true" focusable="false">'
    '<path d="M6 3.5h6.5V10M12.2 3.8 4 12" fill="none" stroke="currentColor" stroke-width="1.6" '
    'stroke-linecap="round" stroke-linejoin="round"/></svg>'
)
NEW_TAB = Markup('<span class="sr-only">（別のタブで開きます）</span>')
NEW_TAB_EN = Markup('<span class="sr-only"> (opens in a new tab)</span>')


# ---- 英語のページでの、金額と日付の書き方（設定は日本語の書き方のまま、1 か所で直せるように）
MONTHS = ("January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December")
TAX_EN = {"税込": "tax included", "税別": "plus tax", "税抜": "plus tax"}


def yen(text: str) -> str:
    """「9,800円」→「¥9,800」、「50,000円から」→「from ¥50,000」。"""
    m = re.fullmatch(r"([\d,]+)円(から|〜|～)?", str(text).strip())
    if not m:
        raise ValueError(f'英語のページで使えない金額の書き方です: "{text}"（「9,800円」か「50,000円から」の形にしてください）')
    return ("from " if m.group(2) else "") + "¥" + m.group(1)


def en_date(text: str) -> str:
    """「2026年12月20日」→「December 20, 2026」、「2026年6月末」→「the end of June 2026」。"""
    m = re.fullmatch(r"(\d{4})年(\d{1,2})月(?:(\d{1,2})日|(末))?", str(text).strip())
    if not m:
        raise ValueError(f'英語のページで使えない日付の書き方です: "{text}"（「2026年12月20日」の形にしてください）')
    month = MONTHS[int(m.group(2)) - 1]
    if m.group(3):
        return f"{month} {int(m.group(3))}, {m.group(1)}"
    return ("the end of " if m.group(4) else "") + f"{month} {m.group(1)}"


class Site:
    """テンプレートから呼ぶ関数と、未定・要確認の記録をまとめたもの。"""

    def __init__(self, cfg: dict, preview: bool, checks: dict | None):
        self.cfg = cfg
        self.preview = preview
        self.checks_on = checks is not None   # 確認メモ（src/checks.toml）があるか
        self.checks_def = checks or {}
        self.page = None          # いま作っているページ
        self.recording = True     # False の間は、未定・要確認を数えない（確認リストのページ用）
        self.todos = []           # [(page_id, label)]
        self.checks = []          # [(page_id, check_id)]

    # ---- 日本語と英語
    @property
    def en(self) -> bool:
        """いま作っているのが、英語のページか。"""
        return bool(self.page) and self.page.get("lang") == "en"

    def tr(self, ja: str, en: str) -> str:
        """日本語と英語で共通の部品（枠や図）の文字を、いまのページの言葉で返す。"""
        return en if self.en else ja

    def new_tab(self) -> Markup:
        return NEW_TAB_EN if self.en else NEW_TAB

    def tax(self) -> str:
        """文の中の金額に添える税の表記（「（税込）」「 (tax included)」）。出さない設定なら空。"""
        if not self.shown("pricing.tax_label"):
            return ""
        label = self.get("pricing.tax_label")
        return f" ({TAX_EN.get(label, label)})" if self.en else f"（{label}）"

    # ---- 設定の読み取り
    def get(self, key: str):
        node = self.cfg
        for part in key.split("."):
            node = node[part]
        return node

    def state(self, key: str) -> str:
        """'set'（決まっている）, 'todo'（未定）, 'off'（載せない）のどれか。"""
        value = str(self.get(key)).strip()
        if value == "-":
            return "off"
        if value == "":
            return "todo"
        return "set"

    def shown(self, key: str) -> bool:
        return self.state(key) != "off"

    def is_set(self, key: str) -> bool:
        return self.state(key) == "set"

    # ---- 未定の表示
    def todo(self, label: str) -> Markup:
        item = (self.page["id"], label)
        if self.recording and item not in self.todos:
            self.todos.append(item)
        return Markup('<span class="todo">未定：{}</span>').format(label)

    def val(self, key: str) -> Markup:
        """設定の値を文字として出す。未定なら黄色の表示。"""
        if self.state(key) == "set":
            return escape(self.get(key))
        return self.todo(CONFIG_LABELS.get(key, key))

    # ---- リンク
    def ext_link(self, key: str, text: str, cls: str = "", icon: bool = True) -> Markup:
        """外部サイトへのリンク。未定のときは、押せない見た目と黄色の表示にする。"""
        state = self.state(key)
        if state == "off":
            return Markup("")
        cls_attr = Markup(' class="{}"').format(cls) if cls else Markup("")
        if state == "todo":
            return Markup('<span{}>{}</span> {}').format(
                Markup(' class="{} is-todo"').format(cls) if cls else Markup(' class="is-todo"'),
                text, self.todo(CONFIG_LABELS.get(key, key)))
        return Markup('<a{} href="{}" target="_blank" rel="noopener">{}{}{}</a>').format(
            cls_attr, self.get(key), text, EXT_ICON if icon else "", self.new_tab())

    def href(self, url: str, text: str, cls: str = "", icon: bool = True) -> Markup:
        """URL を直接書く外部リンク（介護施設さがしの下のページなど）。"""
        cls_attr = Markup(' class="{}"').format(cls) if cls else Markup("")
        return Markup('<a{} href="{}" target="_blank" rel="noopener">{}{}{}</a>').format(
            cls_attr, url, text, EXT_ICON if icon else "", self.new_tab())

    def email_link(self, cls: str = "") -> Markup:
        state = self.state("contact.email")
        if state == "off":
            return Markup("")
        if state == "todo":
            return self.todo(CONFIG_LABELS["contact.email"])
        addr = self.get("contact.email")
        cls_attr = Markup(' class="{}"').format(cls) if cls else Markup("")
        return Markup('<a{} href="mailto:{}">{}</a>').format(cls_attr, addr, addr)

    def contact_ways(self) -> list[str]:
        """問い合わせの方法のうち、載せるもの。"""
        ways = []
        if self.shown("contact.form.provider"):
            ways.append(self.tr("フォーム", "the form"))
        if self.shown("contact.email"):
            ways.append(self.tr("メール", "email"))
        if self.shown("contact.x_url"):
            ways.append(self.tr("X の DM ", "a direct message on X"))      # うしろの空白は、続く日本語との間をあけるため
        return ways

    def ways_text(self) -> str:
        """問い合わせの方法を、文の中に入れる形で返す（「フォームと X の DM 」「フォーム、メール、X の DM 」）。"""
        ways = self.contact_ways()
        if self.en:
            return self.join_en(ways)
        if len(ways) == 2:
            return ways[0] + ("と " if ways[1].startswith("X") else "と") + ways[1]
        return "、".join(ways)

    @staticmethod
    def join_en(ways: list[str]) -> str:
        """「the form, email or a direct message on X」の形にする。"""
        return ", ".join(ways[:-1]) + " or " + ways[-1] if len(ways) > 1 else "".join(ways)

    def report_price(self) -> Markup:
        """内部データ分析レポートの料金。"""
        return self.price("pricing.report_from")

    def price(self, key: str, prefix: str = "", suffix: str = "") -> Markup:
        """コンサルティングの料金。税の表記（「税込」など）を、横に小さく添える。"""
        price = escape(prefix) + escape(yen(self.get(key)) if self.en else self.get(key)) + escape(suffix)
        state = self.state("pricing.tax_label")
        if state == "off":
            return price
        if state == "todo":
            return price + Markup(" ") + self.todo(CONFIG_LABELS["pricing.tax_label"])
        return price + Markup('<span class="step__tax">{}</span>').format(self.tax())

    def other_ways_text(self) -> str:
        """フォームのほかの問い合わせの方法（「X の DM 」「メールか X の DM 」）。無ければ空。

        フォームから送れなかったときの案内に使う。
        """
        ways = [w for w in self.contact_ways() if w not in ("フォーム", "the form")]
        if self.en:
            return self.join_en(ways)
        if len(ways) == 2:
            return ways[0] + ("か " if ways[1].startswith("X") else "か") + ways[1]
        return "".join(ways)

    # ---- アクセス解析と広告
    def ads_on(self) -> bool:
        """広告（Google アドセンス）を使う設定か。"""
        return self.is_set("ads.adsense_client")

    def ads_live(self) -> bool:
        """広告ユニットの番号まで決まっていて、広告を出せるか。"""
        return self.ads_on() and self.is_set("ads.slot")

    def ad_here(self) -> bool:
        """いま作っているページに、広告の枠を置くか（広告を出せるかどうかは ads_live で見る）。英語のページには置かない。"""
        return not self.en and self.state("ads.adsense_client") != "off" and self.page["id"] in self.get("ads.pages")

    def career(self) -> list[dict]:
        """経歴（「見出し｜内容」を 1 行に 1 つ）を、表にしやすい形にして返す。"""
        rows = []
        for line in str(self.get("en.career" if self.en else "owner.career")).splitlines():
            line = line.strip()
            if not line or line == "-":
                continue
            when, _, what = line.replace("|", "｜").partition("｜")
            rows.append({"when": when.strip(), "what": what.strip()})
        return rows

    # ---- 要確認の目印（プレビューだけ）
    def check(self, check_id: str) -> Markup:
        if not self.checks_on:
            return Markup("")
        if check_id not in self.checks_def:
            raise KeyError(f"checks.toml に {check_id} がありません")
        if self.checks_def[check_id].get("done"):
            return Markup("")     # 確認が済んだもの。一覧には「確認済み」として残す
        item = (self.page["id"], check_id)
        first = item not in self.checks
        if first and self.recording:
            self.checks.append(item)
        if not self.preview:
            return Markup("")
        number = list(self.checks_def).index(check_id) + 1
        anchor = Markup(' id="chk-{}-{}"').format(self.page["id"], check_id) if first else Markup("")
        return Markup(
            '<a class="pv-check"{} href="review.html#review-{}" title="{}">確認{}</a>'
        ).format(anchor, check_id, self.checks_def[check_id]["title"], number)


def json_ld(cfg: dict, site_url: str) -> Markup:
    """トップページに入れる構造化データ。HTML の中に安全に書ける形にして返す。"""
    owner = {"@type": "Person", "@id": site_url + "#owner", "name": cfg["owner"]["name"],
             "url": site_url + "profile.html"}
    photo = str(cfg["owner"].get("photo", "")).strip()
    if photo and photo != "-":
        owner["image"] = site_url + "assets/img/" + photo
    same_as = [u for u in (cfg["links"]["kaigo_sagashi"], cfg["links"]["note"], cfg["contact"]["x_url"])
               if u and u != "-"]
    data = {
        "@context": "https://schema.org",
        "@graph": [
            {"@type": "WebSite", "@id": site_url + "#website", "url": site_url,
             "name": cfg["site"]["name"], "inLanguage": ["ja", "en"],
             "publisher": {"@id": site_url + "#katan"}},
            {"@type": "Organization", "@id": site_url + "#katan", "name": cfg["site"]["name"],
             "url": site_url, "logo": site_url + "assets/img/apple-touch-icon.png",
             "description": cfg["site"]["description"], "founder": {"@id": site_url + "#owner"},
             "sameAs": same_as},
            owner,
        ],
    }
    text = json.dumps(data, ensure_ascii=False, indent=2)
    return Markup(text.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026"))


def file_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:10]


def build(preview: bool, out: Path, config: Path) -> int:
    cfg = tomllib.loads(config.read_text(encoding="utf-8"))
    for section, defaults in CONFIG_DEFAULTS.items():
        for key, value in defaults.items():
            cfg.setdefault(section, {}).setdefault(key, value)
    provider = cfg["contact"]["form"]["provider"]
    if provider not in ("", "-", "formspree", "google"):
        print(f'contact.form.provider は "formspree" か "google" にしてください（いまは "{provider}"）。', file=sys.stderr)
        return 1
    for key, (pattern, hint) in ID_FORMATS.items():
        section, name = key.split(".")
        value = str(cfg[section][name]).strip()
        if value not in ("", "-") and not re.fullmatch(pattern, value):
            print(f'{key} は、{hint}を書いてください（いまは "{value}"）。使わないときは "-" です。', file=sys.stderr)
            return 1
    ad_pages = cfg["ads"]["pages"]
    if not isinstance(ad_pages, list) or any(p not in AD_PAGES for p in ad_pages):
        print("ads.pages に書けるのは " + "、".join(f'"{p}"' for p in AD_PAGES) + " だけです"
              f"（いまは {ad_pages!r}）。", file=sys.stderr)
        return 1
    if str(cfg["ads"]["adsense_client"]).strip() == "-" and str(cfg["ads"]["slot"]).strip() not in ("", "-"):
        print('ads.slot（広告ユニットの番号）があるのに、ads.adsense_client が "-" です。'
              'アドセンスの番号も書いてください。', file=sys.stderr)
        return 1
    # 文の中の {件数} は、介護施設さがしの掲載件数に置きかえる（件数を 1 か所で直せるように）
    count = cfg["kaigo_sagashi"]["count"]
    cfg["site"]["description"] = cfg["site"]["description"].replace("{件数}", count)
    cfg["owner"]["career"] = cfg["owner"]["career"].replace("{件数}", count)
    for key in ("description", "career"):
        cfg["en"][key] = cfg["en"][key].replace("{件数}", count)

    # 確認メモは、手元だけに置くファイル（リポジトリには入れない）。無ければ、目印を付けずに作る
    checks_file = SRC / "checks.toml"
    checks = tomllib.loads(checks_file.read_text(encoding="utf-8")) if checks_file.exists() else None
    map_meta = json.loads((SRC / "data" / "map.json").read_text(encoding="utf-8"))
    site = Site(cfg, preview, checks)
    if not site.contact_ways():
        print("問い合わせの方法が 1 つもありません。フォーム、メール、X のどれかは載せてください。", file=sys.stderr)
        return 1
    photo = str(cfg["owner"]["photo"]).strip()
    if site.is_set("owner.photo") and not (SRC / "assets" / "img" / photo).is_file():
        print(f"owner.photo の画像が見つかりません: src/assets/img/{photo}", file=sys.stderr)
        return 1

    site_url = cfg["site"]["url"]
    if site_url and not site_url.endswith("/"):
        site_url += "/"
    base_path = urlparse(site_url).path if site_url else ""

    env = Environment(
        loader=FileSystemLoader(SRC),
        autoescape=select_autoescape(["html", "xml", "svg"]),
        undefined=StrictUndefined,
        trim_blocks=True,
        lstrip_blocks=True,
    )
    assets = SRC / "assets"
    versions = {
        "css": file_hash(assets / "css" / "site.css"),
        "js": file_hash(assets / "js" / "site.js"),
        "analytics_js": file_hash(assets / "js" / "analytics.js"),
        "preview_css": file_hash(assets / "css" / "preview.css"),
        "preview_js": file_hash(assets / "js" / "preview.js"),
    }
    pages_by_id = {p["id"]: p for p in PAGES}
    env.globals.update(
        cfg=cfg,
        site=site,
        preview=preview,
        site_url=site_url,
        map=map_meta,
        nav=[pages_by_id[i] for i in NAV],
        nav_en=[p for i in NAV for p in PAGES_EN if p["id"] == i],
        tr=site.tr,
        yen=yen,
        en_date=en_date,
        pages=pages_by_id,
        versions=versions,
        year=datetime.date.today().year,
        today=datetime.date.today(),
        ext_icon=EXT_ICON,
        ad_pages=[p for p in PAGES if p["id"] in ad_pages],
        ad_pages_en=[p for p in PAGES_EN if p["id"] in ad_pages],
        json_ld=json_ld(cfg, site_url) if site_url else "",
    )
    env.filters["comma"] = lambda n: f"{int(n):,}"

    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)

    # 設定の未定は、ページで使われていなくても数える（公開 URL など）
    if not site_url:
        site.page = pages_by_id["top"]
        site.todo(CONFIG_LABELS["site.url"])
    for key in ("analytics.ga4_id", "ads.adsense_client", "ads.slot"):
        if key == "ads.slot" and site.state("ads.adsense_client") == "off":
            continue        # 広告を使わないなら、広告ユニットの番号はいらない
        if site.state(key) == "todo":
            site.page = pages_by_id["top"]
            site.todo(CONFIG_LABELS[key])

    for page in PAGES:
        site.page = page
        # 404 は深い階層の URL でも出るので、公開用では絶対パスで部品を読む
        # （プレビューは置き場所が決まっていないので、ほかのページと同じ相対パスのまま）
        root = base_path if (page["id"] == "notfound" and base_path and not preview) else ""
        html = env.get_template(f"pages/{page['file']}").render(page=page, root=root)
        (out / page["file"]).write_text(html, encoding="utf-8")

    # 英語のページ。部品（CSS、画像など）は、1 つ上のフォルダのものを使う
    (out / "en").mkdir()
    for page in PAGES_EN:
        site.page = page
        html = env.get_template(f"pages/en/{page['file']}").render(page=page, root="../")
        # 本文の書体では ’ が全角の幅になり、「Katan’ s」のように間があくので、幅のせまい ' にする
        html = html.replace("’", "'")
        (out / page["path"]).write_text(html, encoding="utf-8")

    # 未定の項目を、決めることごとにまとめる（出てきた順）
    todo_groups = {}
    for page_id, label in site.todos:
        todo_groups.setdefault(label, []).append(pages_by_id[page_id])
    todo_rows = [{"label": label, "pages": used, "everywhere": len(used) == len(PAGES)}
                 for label, used in todo_groups.items()]

    if preview:
        site.page = {"id": "review", "file": "review.html", "label": "確認リスト",
                     "lang": "ja", "path": "review.html", "has_en": False}
        site.recording = False
        check_rows = []
        for check_id, body in site.checks_def.items():
            used = [pages_by_id[p] for p, c in site.checks if c == check_id]
            check_rows.append({"id": check_id, "number": list(site.checks_def).index(check_id) + 1,
                               "title": body["title"], "detail": body["detail"], "pages": used,
                               "new": bool(body.get("new")), "updated": bool(body.get("updated")),
                               "done": str(body.get("done") or "")})
        html = env.get_template("pages/review.html").render(
            page=site.page, root="", todo_rows=todo_rows, check_rows=check_rows)
        (out / "review.html").write_text(html, encoding="utf-8")

    # 画像・CSS・JS
    shutil.copytree(assets, out / "assets")
    if not preview:
        (out / "assets" / "css" / "preview.css").unlink()
        (out / "assets" / "js" / "preview.js").unlink()
    if preview or not site.is_set("analytics.ga4_id"):
        (out / "assets" / "js" / "analytics.js").unlink()     # 解析は、公開用で測定 ID があるときだけ
    # サイトの一番上に置くもの（favicon.ico など）
    for f in (SRC / "static").iterdir():
        shutil.copy2(f, out / f.name)
    (out / ".nojekyll").write_text("", encoding="utf-8")

    if not preview and site_url:
        urls = [site_url + p["path"].removesuffix("index.html")
                for p in PAGES + PAGES_EN if p["id"] != "notfound"]
        xml = ['<?xml version="1.0" encoding="UTF-8"?>',
               '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
        xml += [f"  <url><loc>{u}</loc></url>" for u in urls]
        xml.append("</urlset>")
        (out / "sitemap.xml").write_text("\n".join(xml) + "\n", encoding="utf-8")
        if base_path == "/":
            # robots.txt は、ドメインの一番上に置いたときだけ効く
            (out / "robots.txt").write_text(
                f"User-agent: *\nAllow: /\n\nSitemap: {site_url}sitemap.xml\n", encoding="utf-8")

    # 結果の表示
    failed = bool(todo_rows) and not preview
    if not failed:
        mode = "プレビュー用" if preview else "公開用"
        print(f"{mode}のサイトを {out} に作りました（{len(PAGES) + len(PAGES_EN) + (1 if preview else 0)} ページ）。")
        if not preview:
            ga = cfg["analytics"]["ga4_id"] if site.is_set("analytics.ga4_id") else "なし"
            if site.ads_live():
                ads = "あり（" + "、".join(p["label"] for p in PAGES if p["id"] in ad_pages) + "）"
            elif site.ads_on():
                ads = "準備中（広告ユニットの番号が無いので、広告は読み込みません）"
            else:
                ads = "なし"
            print(f"アクセス解析: {ga}　／　広告: {ads}")
    if todo_rows:
        print(f"{'' if failed else chr(10)}未定の項目が {len(todo_rows)} 件あります:")
        for row in todo_rows:
            where = "全部のページ" if row["everywhere"] else "、".join(p["label"] for p in row["pages"])
            print(f"  - {row['label']}（{where}）")
    if preview and site.checks_def:
        left = sum(1 for body in site.checks_def.values() if not body.get("done"))
        print(f"\n内容の確認が必要な所が、残り {left} 件あります（全 {len(site.checks_def)} 件。{out.name} の review.html に一覧）。")
    if failed:
        print("\n未定の項目が残っているので、公開用のサイトは作りませんでした。"
              "site.config.toml の未定を埋めるか、プレビュー用（--preview）で作ってください。",
              file=sys.stderr)
        shutil.rmtree(out)
        return 1
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--preview", action="store_true", help="プレビュー用に作る（未定の項目を黄色で出す）")
    ap.add_argument("--out", default=str(ROOT / "dist"), help="出力先のフォルダ（既定は dist）")
    ap.add_argument("--config", default=str(ROOT / "site.config.toml"), help="設定ファイル（既定は site.config.toml）")
    args = ap.parse_args()
    return build(args.preview, Path(args.out), Path(args.config))


if __name__ == "__main__":
    sys.exit(main())
