const state = { data: null, language: localStorage.getItem('cortex-console-language') || 'zh' };
const copy = {
  zh: { navWorkbench:'链接工作台', navRuntime:'运行状态', navSettings:'本机设置', navUpdates:'更新与还原', localOnly:'仅本机访问', title:'本机控制台', workbenchTitle:'解析与卡片工作台', ready:'就绪', linkLabel:'公开链接', output:'输出', preset:'PNG 预设', githubStyle:'GitHub 卡片', inspect:'开始解析', cardPreview:'卡片预览', previewEmpty:'解析后将在此显示分享卡片', result:'解析结果', runtimeTitle:'运行状态', refresh:'刷新', renderMetrics:'渲染指标', protocol:'协议与入口', githubTitle:'GitHub 配额', license:'许可证', settingsTitle:'本机设置', restartHint:'保存后需重启', renderer:'渲染后端', gpu:'GPU 栅格化', concurrency:'最大并发', font:'卡片字体', browser:'Chromium 路径', saveSettings:'保存设置', restart:'重启服务', updatesTitle:'更新与还原', downloadUpdate:'下载并重启', versionStatus:'版本状态', restorePoints:'本地还原点' },
  en: { navWorkbench:'Workbench', navRuntime:'Runtime', navSettings:'Local settings', navUpdates:'Updates & restore', localOnly:'Loopback only', title:'Local console', workbenchTitle:'Link workbench', ready:'Ready', linkLabel:'Public link', output:'Output', preset:'PNG preset', githubStyle:'GitHub card', inspect:'Inspect link', cardPreview:'Card preview', previewEmpty:'The share card will appear here', result:'Parsed result', runtimeTitle:'Runtime', refresh:'Refresh', renderMetrics:'Render metrics', protocol:'Protocol & endpoints', githubTitle:'GitHub quota', license:'License', settingsTitle:'Local settings', restartHint:'Restart after saving', renderer:'Renderer', gpu:'GPU rasterization', concurrency:'Max concurrency', font:'Card font', browser:'Chromium path', saveSettings:'Save settings', restart:'Restart service', updatesTitle:'Updates & restore', downloadUpdate:'Download & restart', versionStatus:'Version status', restorePoints:'Restore points' }
};

const $ = (selector) => document.querySelector(selector);
const text = (key) => copy[state.language][key] || key;
const escapeHtml = (value) => String(value ?? '').replace(/[&<>"']/g, (char) => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[char]));
const format = (value) => value == null || value === '' ? '--' : String(value);
let toastTimer;
function toast(message, isError = false) { const node = $('#toast'); node.textContent = message; node.classList.toggle('error', isError); node.classList.add('visible'); clearTimeout(toastTimer); toastTimer = setTimeout(() => node.classList.remove('visible'), 3200); }
async function copyText(value) { try { if (navigator.clipboard?.writeText) await navigator.clipboard.writeText(value); else { const area = document.createElement('textarea'); area.value = value; document.body.append(area); area.select(); document.execCommand('copy'); area.remove(); } toast('Copied to clipboard'); } catch { toast('Unable to copy to clipboard', true); } }

function setList(selector, entries) {
  $(selector).innerHTML = Object.entries(entries).map(([key, value]) => `<div><dt>${escapeHtml(key)}</dt><dd>${escapeHtml(format(value))}</dd></div>`).join('');
}

async function request(url, options = {}) {
  const controller = new AbortController(); const timeout = setTimeout(() => controller.abort(), options.timeout || 15000);
  let response;
  try { response = await fetch(url, { headers: { 'Content-Type': 'application/json', ...(options.headers || {}) }, ...options, signal: controller.signal }); } catch (error) { throw new Error(error.name === 'AbortError' ? 'Request timed out. Check that Cortex is still running.' : 'Unable to reach Cortex'); } finally { clearTimeout(timeout); }
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(payload.detail || `Request failed (${response.status})`);
  return payload;
}

async function refreshState() {
  const data = await request('/api/v1/console/state', { timeout: 30000 });
  state.data = data;
  const runtime = data.runtime || {};
  const version = data.version_check || {};
  const renderer = data.renderer || {};
  $('#runtime-cards').innerHTML = [
    ['Version', data.project?.version], ['Service', runtime.base], ['Renderer', renderer.renderer_mode], ['Active renders', renderer.active_renders]
  ].map(([label, value]) => `<div class="metric-card"><span>${escapeHtml(label)}</span><strong>${escapeHtml(format(value))}</strong></div>`).join('');
  setList('#render-metrics', { 'Renderer': renderer.renderer_mode, 'GPU requested': renderer.gpu_requested ? 'on' : 'off', 'Concurrency limit': renderer.concurrency_limit, 'Peak concurrent': renderer.peak_concurrent_renders, 'Render average': `${renderer.render_time_ms?.average ?? '--'} ms`, 'Render max': `${renderer.render_time_ms?.max ?? '--'} ms` });
  setList('#service-details', { 'Base URL': runtime.base, 'Docs': runtime.docs, 'OpenAPI': runtime.openapi, 'Health': runtime.health });
  setList('#license-details', { 'License': data.license?.name, 'English': data.license?.url, '中文': data.license?.zh_url });
  setList('#version-details', { 'Local': version.current_version, 'Remote': version.latest_version, 'Status': version.status, 'Source': version.source_url });
  $('#changelog-output').textContent = data.changelog || '';
  const quota = data.github_rate_limit || {};
  const quotaError = quota.error;
  $('#quota-value').textContent = quotaError ? 'Unavailable' : `${format(quota.remaining)} / ${format(quota.limit)}`;
  $('#quota-label').textContent = quotaError || (quota.authenticated ? 'Authenticated REST API budget' : 'Unauthenticated REST API budget');
  $('#quota-reset').textContent = quota.reset_at ? `Reset: ${new Date(quota.reset_at).toLocaleString()}` : 'Reset: --';
  $('#quota-bar').style.width = quota.limit ? `${Math.max(0, Math.min(100, quota.remaining / quota.limit * 100))}%` : '0%';
  const settings = data.settings || {};
  $('#renderer-setting').value = settings.renderer || 'auto'; $('#gpu-setting').checked = settings.gpu === '1' || settings.gpu === 'true'; $('#concurrency-setting').value = settings.max_concurrency || ''; $('#font-setting').value = settings.font_family || ''; $('#browser-setting').value = settings.browser_path || ''; $('#no-proxy').value = settings.no_proxy || '';
  $('#token-state').textContent = settings.github_token_configured ? 'Configured; value is hidden' : 'Not configured'; $('#http-proxy-state').textContent = settings.http_proxy_configured ? 'Configured; value is hidden' : 'Not configured'; $('#https-proxy-state').textContent = settings.https_proxy_configured ? 'Configured; value is hidden' : 'Not configured';
  renderRestorePoints(data.restore_points || []); renderUpdateState(data.update || {}); document.querySelectorAll('.refresh-state').forEach((button) => button.classList.remove('loading'));
}

function renderRestorePoints(points) { $('#restore-points').innerHTML = points.length ? points.map(point => `<div class="restore-item"><span>${escapeHtml(point.id)}</span><button data-restore="${escapeHtml(point.id)}">Restore</button></div>`).join('') : '<p class="empty-state">No local restore points yet.</p>'; }
function renderUpdateState(update) { $('#update-message').textContent = update.message || ''; }
let updatePollTimer;
function watchUpdate() { clearInterval(updatePollTimer); updatePollTimer = setInterval(async () => { try { const data = await request('/api/v1/console/state', { timeout: 10000 }); renderUpdateState(data.update || {}); if (['failed','idle'].includes(data.update?.stage)) { clearInterval(updatePollTimer); $('#update-button').classList.remove('loading'); } } catch (error) { renderUpdateState({ message: error.message }); } }, 1000); }

async function inspect(event) {
  event.preventDefault(); const button = $('#inspect-button'); const status = $('#workbench-status'); const error = $('#inspect-error'); error.textContent = ''; button.classList.add('loading'); status.textContent = 'Loading';
  try { const payload = await request('/api/v1/console/inspect', { method:'POST', body: JSON.stringify({ url: $('#link-input').value.trim(), mode: $('#mode-select').value, preset: $('#preset-select').value, style: $('#style-select').value }) }); $('#result-output').textContent = JSON.stringify(payload.result, null, 2); $('#card-preview').innerHTML = `<img class="preview-image" src="${payload.card_url}" alt="Generated share card">`; const preview = $('.preview-image'); preview.addEventListener('error', () => { $('#card-preview').innerHTML = '<div class="preview-empty">Unable to load the card image. Try again or open the API URL directly.</div>'; toast('Card image failed to load', true); }); $('#card-download').href = payload.card_url; $('#card-download').download = 'cortex-share-card'; $('#card-download').classList.remove('disabled'); $('#copy-card-url').disabled = false; $('#copy-result').disabled = false; $('#card-download').dataset.url = payload.card_url; $('#copy-card-url').dataset.url = new URL(payload.card_url, location.origin).href; status.textContent = payload.platform; toast('Link parsed successfully'); } catch (err) { error.textContent = err.message; status.textContent = 'Error'; toast(err.message, true); } finally { button.classList.remove('loading'); }
}

async function saveSettings(event) { event.preventDefault(); const payload = { renderer: $('#renderer-setting').value, gpu: $('#gpu-setting').checked, max_concurrency: $('#concurrency-setting').value, font_family: $('#font-setting').value, browser_path: $('#browser-setting').value, no_proxy: $('#no-proxy').value, clear_github_token: $('#clear-github-token').checked, clear_http_proxy: $('#clear-http-proxy').checked, clear_https_proxy: $('#clear-https-proxy').checked }; for (const [field, selector] of Object.entries({github_token:'#github-token',http_proxy:'#http-proxy',https_proxy:'#https-proxy'})) { if ($(selector).value) payload[field] = $(selector).value; } try { await request('/api/v1/console/settings', { method:'PUT', body: JSON.stringify(payload) }); $('#settings-message').textContent = 'Saved. Restart the service to apply settings.'; $('#restart-button').focus(); $('#github-token').value=''; $('#http-proxy').value=''; $('#https-proxy').value=''; toast('Settings saved; restart required'); } catch (err) { $('#settings-message').textContent = err.message; toast(err.message, true); } }
async function startUpdate() { if (!confirm('Cortex will create a restore point, download the official update, install dependencies, and restart. Continue?')) return; $('#update-message').textContent = 'Preparing update...'; $('#update-button').classList.add('loading'); try { await request('/api/v1/console/update', {method:'POST'}); watchUpdate(); } catch (err) { $('#update-message').textContent = err.message; $('#update-button').classList.remove('loading'); } }
async function restartService() { if (!confirm('Restart Cortex now?')) return; $('#settings-message').textContent = 'Restarting Cortex...'; $('#restart-button').classList.add('loading'); try { await request('/api/v1/console/restart', {method:'POST'}); watchUpdate(); setTimeout(() => location.reload(), 2500); } catch (err) { $('#settings-message').textContent = err.message; $('#restart-button').classList.remove('loading'); } }
async function restore(point) { if (!confirm(`Restore ${point}? Cortex will restart.`)) return; try { await request(`/api/v1/console/restore/${encodeURIComponent(point)}?confirm=true`, {method:'POST'}); } catch (err) { $('#update-message').textContent = err.message; } }
function applyLanguage() { document.documentElement.lang = state.language === 'zh' ? 'zh-CN' : 'en'; document.querySelectorAll('[data-i18n]').forEach((node) => { node.textContent = text(node.dataset.i18n); }); $('#language-toggle').textContent = state.language === 'zh' ? 'EN' : '中'; }

document.addEventListener('DOMContentLoaded', async () => { if (window.lucide) window.lucide.createIcons(); applyLanguage(); $('#inspect-form').addEventListener('submit', inspect); $('#settings-form').addEventListener('submit', saveSettings); $('#restart-button').addEventListener('click', restartService); $('#update-button').addEventListener('click', startUpdate); document.querySelectorAll('.refresh-state').forEach((button) => button.addEventListener('click', () => { button.classList.add('loading'); refreshState().catch((err) => { $('#update-message').textContent = err.message; toast(err.message, true); }); })); $('#language-toggle').addEventListener('click', () => { state.language = state.language === 'zh' ? 'en' : 'zh'; localStorage.setItem('cortex-console-language', state.language); applyLanguage(); }); $('#copy-result').addEventListener('click', () => copyText($('#result-output').textContent)); $('#copy-card-url').addEventListener('click', (event) => copyText(event.currentTarget.dataset.url)); $('#restore-points').addEventListener('click', (event) => { const point = event.target.dataset.restore; if (point) restore(point); }); const observer = new IntersectionObserver((entries) => entries.forEach((entry) => { if (entry.isIntersecting) document.querySelector(`.nav-item[href="#${entry.target.id}"]`)?.classList.add('active'); else document.querySelector(`.nav-item[href="#${entry.target.id}"]`)?.classList.remove('active'); }), {rootMargin:'-35% 0px -55% 0px'}); document.querySelectorAll('.section').forEach((section) => observer.observe(section)); try { await refreshState(); } catch (err) { $('#update-message').textContent = err.message; toast(err.message, true); } });
