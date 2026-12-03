export const app = new window.Framework7({
  el: '#app',
  theme: 'ios',
  panel: { swipe: false },
});

const icons = {
  add: 'plus', back: 'chevron_left', sidebar: 'sidebar_left', dns: 'globe',
  record: 'globe', edit: 'square_pencil',
  close: 'xmark', key: 'lock_shield', stop: 'stop_fill', help: 'info_circle',
  folder: 'folder', log: 'doc_text', config: 'gear_alt', agent: 'cube_box',
  trash: 'trash', person: 'person_crop_circle', lock: 'lock_shield',
};

export function icon(name) {
  return '<i aria-hidden="true" class="icon f7-icons">' + (icons[name] || name) + '</i>';
}

export function escape(value = '') {
  return String(value).replace(/[&<>"']/g, (char) => (
    { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[char]);
}

export function action(label, name, attrs, primary = false) {
  return '<button type="button" class="button ' + (primary ? 'button-fill' : 'button-tinted') + '" '
    + attrs + '>' + icon(name) + '<span>' + escape(label) + '</span></button>';
}

export function paneBar(title, left = '', right = '') {
  return '<header class="navbar"><div class="navbar-bg"></div><div class="navbar-inner">'
    + (left ? '<div class="left">' + left + '</div>' : '')
    + (title ? '<div class="title">' + escape(title) + '</div>' : '')
    + (right ? '<div class="right">' + right + '</div>' : '') + '</div></header>';
}

export function barButton(label, name, attrs) {
  return '<button type="button" class="link icon-only bar-button" aria-label="' + escape(label) + '" '
    + attrs + '>' + icon(name) + '</button>';
}

export function notify(message) {
  app.toast.create({ text: escape(message), closeTimeout: 2600 }).open();
}

export function closePanel() {
  const panel = app.panel.get('.panel-left');
  if (panel?.opened) panel.close();
}

export function drawDrawer(content) {
  document.querySelector('.drawer-content').innerHTML = content;
}

let token = '';
export async function api(path, init = {}) {
  const headers = new Headers(init.headers);
  if (token) headers.set('Authorization', 'Bearer ' + token);
  if (init.body !== undefined) headers.set('Content-Type', 'application/json');
  const response = await fetch(new URL('api/' + path, new URL('./', document.baseURI)), {
    ...init,
    headers,
    cache: 'no-store',
  });
  const data = await response.json();
  if (!response.ok) throw Object.assign(new Error(data.error || 'The request failed.'), { status: response.status });
  return data;
}

export function setAccessCode(value) { token = value; }
