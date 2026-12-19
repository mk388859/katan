/* プレビュー用：確認の目印を出したり隠したりするボタン。公開用のサイトには入りません。 */
(function () {
  'use strict';
  var button = document.querySelector('[data-pv-toggle]');
  if (!button) return;
  var KEY = 'katan-preview-hide-checks';
  var hidden = false;
  try { hidden = window.sessionStorage.getItem(KEY) === '1'; } catch (e) { /* 保存できない場所では覚えない */ }
  var apply = function () {
    document.documentElement.classList.toggle('pv-hide', hidden);
    button.textContent = hidden ? '確認の目印を出す' : '確認の目印を隠す';
    button.setAttribute('aria-pressed', String(hidden));
  };
  button.hidden = false;
  apply();
  button.addEventListener('click', function () {
    hidden = !hidden;
    apply();
    try { window.sessionStorage.setItem(KEY, hidden ? '1' : '0'); } catch (e) { /* 同上 */ }
  });
})();
