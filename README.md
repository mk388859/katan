# Katan のWebサイト

個人事業「Katan」のサイトのもとになるファイルです。GitHub Pages に置く、動きの少ない（静的な）サイトとして作っています。

- ページ：トップ、開設・増設判断レポート、コンサルティング、個別指導、介護施設さがしの紹介、プロフィール、お問い合わせ、プライバシーポリシー、404
- 色と書体は、公開中の「介護施設さがし」にそろえています
- 明るい画面・暗い画面、パソコン・スマートフォンのどれでも読めるようにしています

## 作り方のあらまし

`site.config.toml` の設定と `src/` の文章から、`build.py` が HTML を作ります。作り方は 2 通りです。

- **公開用**（`python build.py`）：公開するサイトそのもの。設定に未定の項目（`""`）が 1 つでも残っていると、作らずに止まります（まちがって公開しないため）
- **プレビュー用**（`python build.py --preview`）：未定の項目が黄色の「未定」で出て、その一覧（`review.html`）も一緒にできます。検索エンジンに載らない印が付き、フォームは押しても送信されません。アクセス解析と広告も読み込みません

## フォルダの中身

| 場所 | 中身 |
| --- | --- |
| `site.config.toml` | サイトの設定。URL、連絡先、料金など。**ふだん直すのはここ** |
| `src/pages/` | 各ページの文章（HTML のテンプレート） |
| `src/partials/` | 図や、ページの終わりの案内など、部品 |
| `src/layout.html` | 全ページ共通の枠（ヘッダー、フッター） |
| `src/assets/` | スタイル（CSS）、動き（JavaScript）、画像 |
| `src/checks.toml` | 内容を確かめる所のメモ（プレビューに「確認」の目印と一覧を出す）。手元だけに置くファイルで、リポジトリには入れていません。無くても作れます |
| `src/data/map.json` | トップの分布図の件数とデータの時点 |
| `build.py` | サイトを作るスクリプト |
| `tools/` | 画像を作り直すスクリプト（分布図、アイコン、SNS 用の画像）と、プレビューを 1 枚にまとめるスクリプト |
| `.github/workflows/pages.yml` | GitHub に push したとき、自動で公開する設定 |

## 手元で見る

Python 3.11 以上が必要です。

```sh
pip install -r requirements.txt

# プレビュー用に作る（未定は黄色、その一覧付き）
python build.py --preview

# 手元のブラウザで見る → http://localhost:8000/
python -m http.server 8000 --directory dist
```

公開用は `python build.py` です。未定の項目が残っていると、その一覧を出して止まります。

プレビューを人に見せるときなど、全ページを 1 枚のページにまとめたいときは、次のようにします。`preview/` に、メニューを押すと表示が切り替わる 1 枚のページができます。見た目と文章は、ふつうのプレビューと同じです。

```sh
python tools/make_preview_bundle.py
```

## 設定を変える（site.config.toml）

値の書き方は 3 つです。

- `""`（空）：まだ決まっていない。プレビューでは「未定」と出ます
- `"-"`：載せない。その項目のリンクや欄ごと出しません
- それ以外：その値を全ページで使います

| 項目 | 内容 |
| --- | --- |
| `site.url` | 公開する URL（末尾は `/`）。いまは `https://mk388859.github.io/katan/`（GitHub の `katan` というリポジトリに置く前提） |
| `owner.affiliation` | 所属の表記。`"-"` にすると、全ページが「大学院で〜を研究しています」という書き方になります |
| `owner.photo` | プロフィールのイラスト（アイコン）。`src/assets/img/` に置いた画像のファイル名。正方形の画像を使います |
| `owner.photo_alt` | 画像の説明（画面を読み上げて使う方に伝わる文） |
| `owner.career` | 経歴。「見出し｜内容」を 1 行に 1 つ（見出しは「これまで」「現在」のほか、年月でも構いません） |
| `contact.email` | 問い合わせ用のメールアドレス。いまは `"-"`（サイトには載せず、フォームで受ける） |
| `contact.x_url` | X のプロフィールの URL |
| `contact.form.provider` | フォームのサービス。`"formspree"` か `"google"` |
| `contact.form.endpoint` | Formspree のとき：フォームの送信先 |
| `contact.form.embed_url` | Google フォームのとき：埋め込み用の URL |
| `links.kaigo_sagashi` | 介護施設さがしの URL |
| `links.coconala` / `links.note` | ココナラのサービスページ、note の URL |
| `kaigo_sagashi.count` | 介護施設さがしの掲載件数。設定の文の中に `{件数}` と書いた所にも、この値が入ります |
| `pricing.*` | 料金の表記。`pricing.tax_label` は、コンサルティングの金額の横に小さく出す税の表記（`"税込"` など） |
| `analytics.ga4_id` | アクセス解析（Google アナリティクス 4）の測定 ID（`G-…`）。使わないときは `"-"` |
| `ads.adsense_client` | 広告（Google アドセンス）の番号（`ca-pub-…`）。使わないときは `"-"` |
| `ads.slot` | 広告ユニットの番号（数字）。まだ無いときは `"-"`（広告を読み込まず、枠も出しません） |
| `ads.pages` | 広告の枠を出すページ。`"top"` `"consulting"` `"tutoring"` `"kaigo-sagashi"` `"profile"` から選びます |
| `privacy.effective_date` | プライバシーポリシーを定めた日 |

文章を直すときは、`src/pages/` の各ファイルを開いて書きかえます。

## お問い合わせフォーム

どちらのサービスにするかで、設定が変わります。

**Formspree（おすすめ）**
このサイトのデザインのまま、フォームを置けます。無料プランは月 50 件までです（2026年12月に確認）。

1. Formspree に登録してフォームを作り、通知を受け取るメールアドレスを設定する。フォームの送信先（`https://formspree.io/f/…`）を控える
2. `site.config.toml` の `contact.form.endpoint` を、その送信先にする（設定済みです）

通知を受け取るメールアドレスは Formspree の中だけで設定するので、サイトにもこのフォルダにも出ません。

送信はページを移らずに行います。Formspree 側が画像認証などを求めたときは、自動で Formspree のページに移って送信を続けます。JavaScript が動かないブラウザでも、ふつうのフォームとして送れます。

送信先を入れたときや変えたときは、公開中のサイトのフォームから 1 通送って、届くことを確かめてください（プレビュー用のサイトからは送信されません）。

**Google フォーム**
Google フォームを枠（iframe）で埋め込みます。見た目は Google フォームのものになります。

1. Google フォームを作り、「送信」→「埋め込む」の URL（`…/viewform?embedded=true`）を控える
2. `provider` を `"google"`、`embed_url` をその URL にする

どちらにしたかで、プライバシーポリシーの「外部に送られる情報」の表が自動で変わります。

## アクセス解析と広告

どちらも、公開用のサイトにだけ入ります。プレビュー用のサイトでは読み込みません（広告の枠を置く場所だけ、点線の目印で出ます）。`"-"` にすると、コードが入らなくなり、プライバシーポリシーの説明も自動で消えます。

**アクセス解析（Google アナリティクス 4）**
`analytics.ga4_id` に測定 ID（`G-…`）を書くと、全ページで読み込みます（`src/assets/js/analytics.js`）。

- 送るのは、開いたページ（`?` と `#` のあとは除く）と、端末・ブラウザの情報です。フォームに入力した内容は送りません
- Google シグナル（Google アカウントとの結び付け）と、広告のための利用は、コードで止めています
- Google アナリティクスの側（プロパティ「Katan」）では、自動で測る項目を、ページの表示、スクロール、外部リンクのクリックだけにしてあります（サイト内検索、フォームの操作、動画、ファイルのダウンロードは切ってあります）。測る項目を増やしたときは、プライバシーポリシーの表（`src/pages/privacy.html`）も直してください

**広告（Google アドセンス）**
自動広告は使わず、決めた枠（ページの終わりに 1 つ）にだけ出す作りです。

1. `ads.adsense_client` に、アドセンスの番号を書く（設定済みです）。アドセンスの「パブリッシャー ID」が `pub-123…` なら、`ca-pub-123…` と書きます
2. アドセンスでサイト（`mk388859.github.io`）の審査に通ったら、アドセンスで広告ユニット（ディスプレイ広告）を 1 つ作り、出てきたコードの `data-ad-slot="…"` の数字を `ads.slot` に書く
3. `main` に push すると、`ads.pages` に書いたページの終わりに、「広告」と書いた枠で出ます

知っておくこと：

- `ads.slot` が `"-"` のあいだは、広告を読み込まず、枠も出しません。Google アドセンスには何も送られません。プライバシーポリシーには「準備中」と出ます
- 広告が返ってこなかったときや、広告を止める機能を使っている方には、枠ごと出ません（場所も取りません）
- 広告を「広告」と書いた枠だけにするには、アドセンスの側で、このサイトの「自動広告」をオフにしておきます。オンのままだと、広告を読み込むページでは、枠のほかの場所にも広告が出ます
- `ads.txt` は、ドメインの一番上（`mk388859.github.io/ads.txt`）に置くものです。このリポジトリではなく、`mk388859.github.io` のリポジトリに置きます
- 測定 ID もアドセンスの番号も、公開したページを開けば誰でも見られる番号で、秘密にするものではありません

## 公開のしくみ（GitHub Pages）

`main` ブランチに push すると、`.github/workflows/pages.yml` がサイトを作って、GitHub Pages に公開します。公開先は、`site.config.toml` の `site.url`（いまは `https://mk388859.github.io/katan/`）です。

文章や設定を直すときは、ファイルを直して `main` に push します（GitHub の画面で直接書きかえても同じです）。数分で、公開中のサイトに反映されます。未定の項目（`""`）が残っていると、作る段階で止まり、公開中のサイトは前のままになります。

はじめに 1 回だけ行う設定：

1. リポジトリを公開（Public）にする（無料のプランで GitHub Pages を使うための条件です）
2. リポジトリの Settings → Pages → Build and deployment の Source を「GitHub Actions」にする
3. `site.config.toml` の未定をすべて埋めて、`main` に push する

独自ドメインにするときは、Settings → Pages の Custom domain に入れて、`site.url` もそのドメインに直します。

知っておくこと：

- `robots.txt` は、ドメインの一番上に置いたときだけ効きます。`/katan/` のような場所に置くときは作りません。サイトマップ（`sitemap.xml`）は作るので、Google Search Console から登録できます
- 同じ `dist` フォルダを、そのまま別の置き場（Cloudflare Pages など）に置くこともできます。そのときは、`site.url` を新しい URL に直します

## 画像を作り直す

```sh
pip install pillow numpy

# トップの分布図（データが新しくなったとき）
python tools/make_map.py --csv-dir <CSV を置いたフォルダ> --countries <countries-10m.json> --as-of 2026年12月末

# アイコン（マークを変えたとき）
python tools/make_icons.py
```
「レポートの見本」のページ（`src/pages/samples.html`）の図は、`tools/make_report_samples.py` で作ります。見本の数値はすべて架空で、スクリプトの上のほうに並んでいます。数値を変えたら、ページの本文に書いた数字も合わせて直してください。

```
python tools/make_report_samples.py
```


SNS でリンクを貼ったときに出る画像（`src/assets/img/ogp.png`）は、`tools/ogp.html` をブラウザで開き、1200×630 の大きさでスクリーンショットを撮ったものです。手順は、そのファイルの中に書いてあります。

## データの出典

**使っているもの**

- トップの分布図：厚生労働省「介護サービス情報公表システム」のオープンデータ（2026年6月末時点、[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.ja)）を加工して作成。施設・居住系サービス（特別養護老人ホーム、介護老人保健施設、介護医療院、グループホーム、特定施設など 15 種類）の 36,348 件。
  https://www.mhlw.go.jp/stf/kaigo-kouhyou_opendata.html
  - 「介護サービス情報公表システムから抽出したデータであること」の表示が条件です。フッターと図の説明に書いています
  - 厚生労働省は、このデータを使ったときはフォームで一報するよう求めています：https://www.mhlw.go.jp/form/pub/mhlw01/kaigo-opendata
- 分布図の陸地の形：[Natural Earth](https://www.naturalearthdata.com/)（パブリックドメイン）
- 書体：BIZ UDPゴシック、BIZ UDP明朝（SIL Open Font License。Google Fonts から読み込み）

このサイトで使っている実際のデータは、上のオープンデータだけです。コンサルティングのページの図（半径 5km の施設、時間帯ごとの人数、回帰直線）は、すべて架空の数値で作った見本です。図の中にも、その旨を書いています。
