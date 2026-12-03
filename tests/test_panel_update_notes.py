from test_panel_pending_polling_reliability import PANEL_PATH, _run_harness, _script_block


SETUP = r"""
const source = {
  version:'1.4.0', update_available:true, download_url:'https://github.com/lxzydev/QuickRes/releases/latest',
  update_token:'verified', release_notes_url:'https://github.com/lxzydev/QuickRes/releases/tag/v1.4.0',
  release_notes:'# QuickRes 1.4.0\n\n### Fixed\n\n- **Presets** persist.\n- <img src=x onerror=alert(1)>'
};
const button = id => el(id);
const action = el('qr-actionbar').__handlers.click[0];
const overlay = el('qr-overlays').__handlers.click[0];
const progress = el('qr-update-progress');
progress.removeAttribute = () => {};
el('qr-update-progress-value').parentElement = progress;
const create = document.createElement;
document.createElement = tag => {
  const node = create();
  node.tagName = tag;
  return node;
};
const descendants = node => [node].concat(...node.children.map(descendants));
const ok = data => ({ok:true,data});
"""


def run(scenario):
    script = _script_block(PANEL_PATH.read_text(encoding="utf-8"))
    return _run_harness(script, SETUP + scenario)


def test_update_click_shows_version_notes_and_cancel_never_downloads():
    result = run(r"""
(async () => {
  const calls = [];
  window.pywebview = {api: {
    check_updates: async () => { calls.push('check'); return ok(source); },
    start_update: async () => { calls.push('download'); return ok({stage:'downloading'}); }
  }};
  await action({target:button('qr-check-updates')});
  const nodes = descendants(el('qr-overlays'));
  const texts = nodes.map(node=>node.textContent);
  const github = nodes.find(node=>node.dataset.external===source.release_notes_url);
  const download = nodes.find(node=>node.id==='qr-update-now');
  const cancel = nodes.find(node=>node.id==='qr-update-later');
  await overlay({target:cancel});
  console.log(JSON.stringify({calls, texts, url:github?.dataset.external, download:download.textContent,
    cancel:cancel.textContent, modal:S.modal, executableMarkup:nodes.some(node=>node.tagName==='img')}));
  process.exit(0);
})().catch(err=>fail(err.stack));
""")
    assert result["calls"] == ["check"]
    assert result["download"] == "Download"
    assert result["cancel"] == "Cancel"
    assert result["url"].endswith("/tag/v1.4.0")
    assert result["modal"] is None
    assert result["executableMarkup"] is False
    assert "Fixed" in result["texts"]
    assert "Presets persist." in result["texts"]
    assert "<img src=x onerror=alert(1)>" in result["texts"]
    assert "What's new in QuickRes 1.4.0" in result["texts"]


def test_update_without_notes_still_offers_download_and_exact_release_link():
    result = run(r"""
(async () => {
  source.release_notes = '';
  window.pywebview = {api:{check_updates:async () => ok(source)}};
  await action({target:button('qr-check-updates')});
  const nodes = descendants(el('qr-overlays'));
  console.log(JSON.stringify({texts:nodes.map(node=>node.textContent),
    url:nodes.find(node=>node.dataset.external)?.dataset.external}));
  process.exit(0);
})().catch(err=>fail(err.stack));
""")
    assert "Release notes are unavailable." in result["texts"]
    assert "Download" in result["texts"]
    assert result["url"].endswith("/tag/v1.4.0")


def test_fast_double_click_checks_once_and_downloads_once_before_automatic_install():
    result = run(r"""
(async () => {
  const calls = [];
  let finishCheck, finishDownload;
  window.pywebview = {api: {
    check_updates: () => { calls.push('check'); return new Promise(resolve=>{finishCheck=resolve;}); },
    start_update: (_,info) => { calls.push(info.update_token); return new Promise(resolve=>{finishDownload=resolve;}); },
    get_update_status: async () => ok({stage:'ready',downloaded_bytes:100,total_bytes:100}),
    install_downloaded_update: async () => { calls.push('install'); return ok(undefined); }
  }};
  const check=action({target:button('qr-check-updates')});
  const duplicateCheck=action({target:button('qr-check-updates')});
  finishCheck(ok(source));
  await check;
  const download=overlay({target:button('qr-update-now')});
  const duplicateDownload=overlay({target:button('qr-update-now')});
  await Promise.resolve(); await Promise.resolve(); await Promise.resolve();
  await overlay({target:button('qr-update-later')});
  const modal=S.modal;
  finishDownload(ok({stage:'downloading'}));
  await download;
  await Promise.resolve(); await Promise.resolve();
  console.log(JSON.stringify({calls,modal,stage:S.updateStatus.stage}));
  process.exit(0);
})().catch(err=>fail(err.stack));
""")
    assert result == {"calls": ["check", "verified", "install"], "modal": "update", "stage": "installing"}
