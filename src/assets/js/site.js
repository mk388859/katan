/* Katan サイトの動き：スマホのメニュー、お問い合わせフォーム、広告の枠。
   JavaScript が動かないときも、メニューは並んで表示され、フォームはそのまま送れます。 */
(function () {
  'use strict';
  var doc = document;

  /* ---- スマホのメニュー ---- */
  var toggle = doc.querySelector('.nav-toggle');
  var nav = doc.getElementById('site-nav');
  if (toggle && nav) {
    var label = toggle.querySelector('.nav-toggle__label');
    var setOpen = function (open) {
      toggle.setAttribute('aria-expanded', String(open));
      nav.classList.toggle('is-open', open);
      if (label) label.textContent = open ? '閉じる' : 'メニュー';
    };
    toggle.hidden = false;
    toggle.addEventListener('click', function () {
      setOpen(toggle.getAttribute('aria-expanded') !== 'true');
    });
    nav.addEventListener('click', function (e) {
      if (e.target.closest('a')) setOpen(false);
    });
    doc.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && toggle.getAttribute('aria-expanded') === 'true') {
        setOpen(false);
        toggle.focus();
      }
    });
    window.matchMedia('(min-width: 940px)').addEventListener('change', function () { setOpen(false); });
  }

  /* ---- お問い合わせフォーム ---- */
  var form = doc.getElementById('contact-form');
  var api = { setTopic: function () {} };
  if (form) {
    var status = doc.getElementById('contact-status');
    var done = doc.getElementById('contact-done');
    var hint = doc.getElementById('contact-message-hint');
    var defaultHint = hint.textContent;
    var HINTS = {
      opening: '候補地の所在地（町の名前まででも構いません）、お考えの施設の種類と定員、決める時期を、分かる範囲でお書きください。支援会社の方は、お客さまのお名前を伏せたままで構いません。',
      report: '施設の所在地（市区町村まで）をお書きください。気になっていること（入居のご案内、採用、人の配置など）があれば、あわせてどうぞ。',
      consulting: 'いまお困りのことや、分析してみたいデータを、分かる範囲でお書きください。',
      tutoring: '相談したい内容（学びたいこと、お使いのソフト、締め切りなど）をお書きください。お申し込みは、ココナラで受け付けています。',
      other: 'ご用件をお書きください。'
    };
    var MESSAGES = {
      topic: 'ご用件を選んでください。',
      name: 'お名前を入力してください。',
      email: 'メールアドレスを入力してください。',
      emailForm: 'メールアドレスの形を確かめてください（例：name@example.com）。',
      message: 'お問い合わせの内容を入力してください。',
      consent: 'プライバシーポリシーをお読みのうえ、チェックを入れてください。'
    };

    var checkedTopic = function () { return form.querySelector('input[name="topic"]:checked'); };
    var updateHint = function () {
      var c = checkedTopic();
      hint.textContent = c && HINTS[c.dataset.topic] ? HINTS[c.dataset.topic] : defaultHint;
    };
    api.setTopic = function (key) {
      var input = form.querySelector('input[name="topic"][data-topic="' + String(key).replace(/[^a-z-]/g, '') + '"]');
      if (input) { input.checked = true; updateHint(); }
    };
    form.addEventListener('change', function (e) {
      if (e.target.name === 'topic') updateHint();
    });
    try {
      var params = new URLSearchParams(window.location.search);
      var asked = params.get('topic');
      if (asked) api.setTopic(asked);
      /* 「介護施設さがし」の施設の欄から来たとき：施設の名前と所在地を、書き直せる形で先に入れておく。
         アドレスの値は誰でも書き換えられるので、改行などを除き、長さを切って、決まった文の中にだけ入れる。 */
      var given = function (key, max) {
        return (params.get(key) || '').replace(/[\u0000-\u001f\u007f\s]+/g, ' ').trim().slice(0, max);
      };
      var facility = given('facility', 60);
      if (asked === 'report' && facility) {
        var kind = given('kind', 30);
        var address = given('address', 100);
        var org = form.elements.organization;
        var message = form.elements.message;
        if (!org.value) org.value = facility;
        if (!message.value) {
          message.value = '「介護施設さがし」のページから、無料の簡易レポートを依頼します。\n\n' +
            '施設名：' + facility + (kind ? '（' + kind + '）' : '') + '\n' +
            (address ? '所在地：' + address + '\n' : '') +
            '気になっていること（あれば）：';
        }
      }
    } catch (e) { /* 古いブラウザでは何もしない */ }

    /* 入力の確かめ。足りない所に、その場で理由を出す。 */
    var showError = function (key, control, text) {
      var box = doc.getElementById('contact-' + key + '-error');
      if (!box) return;
      var described = (control.getAttribute('aria-describedby') || '').split(' ').filter(function (id) {
        return id && id !== box.id;
      });
      if (text) {
        box.textContent = text;
        box.hidden = false;
        control.setAttribute('aria-invalid', 'true');
        described.push(box.id);
      } else {
        box.textContent = '';
        box.hidden = true;
        control.removeAttribute('aria-invalid');
      }
      if (described.length) control.setAttribute('aria-describedby', described.join(' '));
      else control.removeAttribute('aria-describedby');
    };
    var validate = function () {
      var f = form.elements;
      var firstTopic = form.querySelector('input[name="topic"]');
      var email = f.email.value.trim();
      var checks = [
        ['topic', firstTopic, checkedTopic() ? '' : MESSAGES.topic],
        ['name', f.name, f.name.value.trim() ? '' : MESSAGES.name],
        ['email', f.email, !email ? MESSAGES.email : (/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email) ? '' : MESSAGES.emailForm)],
        ['message', f.message, f.message.value.trim() ? '' : MESSAGES.message],
        ['consent', f.consent, f.consent.checked ? '' : MESSAGES.consent]
      ];
      var bad = [];
      checks.forEach(function (c) {
        showError(c[0], c[1], c[2]);
        if (c[2]) bad.push(c[1]);
      });
      return bad;
    };

    form.noValidate = true;
    form.addEventListener('input', function (e) {
      if (e.target.getAttribute && e.target.getAttribute('aria-invalid') === 'true') validate();
    });
    form.addEventListener('change', function () {
      if (form.querySelector('[aria-invalid="true"]')) validate();
    });

    form.addEventListener('submit', function (e) {
      e.preventDefault();
      var bad = validate();
      if (bad.length) {
        status.textContent = '入力を確かめてほしい所が' + bad.length + 'つあります。';
        bad[0].focus();
        return;
      }
      if (form.dataset.mode !== 'send') {
        status.textContent = 'プレビューのため、送信はしていません。公開したサイトでは、ここから送信できます。';
        return;
      }
      var button = form.querySelector('button[type="submit"]');
      var topic = checkedTopic();
      form.elements._subject.value = '【Katan】' + (topic ? topic.value : 'お問い合わせ');
      button.disabled = true;
      status.textContent = '送信しています…';
      fetch(form.action, { method: 'POST', body: new FormData(form), headers: { Accept: 'application/json' } })
        .then(function (res) {
          if (res.ok) {
            form.hidden = true;
            done.hidden = false;
            done.focus();
            return;
          }
          /* サービス側が追加の確認（画像認証など）を求めたときは、ふつうの送信に切り替える。
             ブラウザがサービスのページへ移り、そこで確認と送信が行われる。 */
          form.submit();
        })
        .catch(function () {
          button.disabled = false;
          /* フォームのほかの方法（X の DM など）は、ページ側が data-other-ways で渡す。無ければ案内しない。 */
          var other = form.dataset.otherWays || '';
          status.textContent = '送信できませんでした。時間をおいてもう一度お試し' +
            (other ? 'いただくか、' + other + 'でお知らせください。' : 'ください。');
        });
    });
  }

  /* ---- 広告 ----
     広告が入った枠にだけ、「広告」の見出しと余白を出す。入らなかった枠は、場所を取らない。
     （枠は、広告ユニットの番号を設定した公開用のサイトにだけあります） */
  doc.querySelectorAll('.adbox').forEach(function (box) {
    var ad = box.querySelector('ins');
    if (!ad) return;
    var sync = function () {
      var state = ad.getAttribute('data-ad-status');   /* アドセンスが、読み込みのあとに付ける */
      box.classList.toggle('is-filled', state === 'filled' || state === 'unfill-optimized');
    };
    if (window.MutationObserver) {
      new MutationObserver(sync).observe(ad, { attributes: true, attributeFilter: ['data-ad-status'] });
    }
    sync();
  });

  window.KatanSite = api;
})();
