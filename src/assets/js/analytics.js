/* アクセス解析（Google アナリティクス 4）。
   公開用のサイトで、site.config.toml に測定 ID（analytics.ga4_id）を書いたときだけ読み込まれます。
   送るのは、開いたページ（? と # のあとは除く）と、gtag.js が自動で集める端末・ブラウザの情報だけ。
   お問い合わせのフォームに入力した内容を送る呼び出しは、どこにも書かない。
   Google シグナル（Google アカウントとの結び付け）と、広告のための利用は止めている。
   ここを変えたら、プライバシーポリシー（src/pages/privacy.html）の説明もそろえること。 */
(function () {
  'use strict';
  var script = document.currentScript;
  var id = script ? script.getAttribute('data-ga4-id') || '' : '';
  if (!/^G-[A-Z0-9]{4,}$/.test(id)) return;

  /* URL の ? と # のあとを落とす（contact.html?topic=… の用件などを送らない） */
  var clean = function (url) {
    try { var u = new URL(url); return u.origin + u.pathname; } catch (e) { return ''; }
  };
  /* 前のページ。このサイトの中から来たときも、? と # のあとは送らない */
  var referrer = (function () {
    try {
      var r = document.referrer;
      return r && new URL(r).origin === window.location.origin ? clean(r) : r;
    } catch (e) { return ''; }
  })();

  window.dataLayer = window.dataLayer || [];
  window.gtag = function () { window.dataLayer.push(arguments); };
  window.gtag('js', new Date());
  window.gtag('config', id, {
    page_location: clean(window.location.href),
    page_referrer: referrer,
    allow_google_signals: false,
    allow_ad_personalization_signals: false
  });

  var tag = document.createElement('script');
  tag.async = true;
  tag.src = 'https://www.googletagmanager.com/gtag/js?id=' + encodeURIComponent(id);
  document.head.appendChild(tag);
})();
