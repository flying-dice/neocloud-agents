import './uikit.js';

const byId = id => document.getElementById(id);
const workspace = byId('workspace');
const list = byId('agent-list');
const detail = byId('detail');
const unlock = byId('unlock-form');
const code = byId('access-code');
const retry = unlock.querySelector('[data-action="retry"]');
const editor = byId('editor');
const editorTitle = byId('editor-title');
const editorBody = byId('editor-body');
const save = byId('save');
const confirmation = byId('confirmation');
const information = byId('information');
const compact = matchMedia('(width < 700px)');
const graphemes = new Intl.Segmenter();
let accessCode = '';
let registry;
let selected;
let editorOrigin;
let registration;
let initialFields;
let activeConfirmation;
let informationTrigger;
let pending = false;
let loading = false;

const escape = value => String(value).replace(/[&<>"']/g, char => ({
  '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
})[char]);
const icon = name => `<ui-image-view image="${name}" aria-hidden="true"></ui-image-view>`;
const action = name => document.querySelector(`[data-action="${name}"]`);
const agentButton = id => list.querySelector(`[data-agent="${id}"]`);
const currentAgent = () => registry?.agents.find(agent => agent.id === selected);
const announce = message => { byId('announcement').textContent = message; };

async function api(path, options = {}) {
  const headers = new Headers();
  if (accessCode) headers.set('Authorization', 'Bearer ' + accessCode);
  if (options.body !== undefined) headers.set('Content-Type', 'application/json');
  const response = await fetch(new URL('api/' + path, document.baseURI), {
    ...options, headers, cache: 'no-store', redirect: 'error',
  });
  const data = await response.json();
  if (!response.ok) throw Object.assign(new Error(data.error || 'The request failed.'), { status: response.status });
  return data;
}

function iconButton(label, glyph, attributes, id) {
  return `<button class="icon-button" type="button" aria-label="${escape(label)}" data-testid="${id}" ${attributes}>${icon(glyph)}</button>`;
}

function middle(value) {
  const parts = Array.from(value);
  const split = Math.ceil(parts.length / 2);
  return `<span class="middle" aria-hidden="true"><span>${escape(parts.slice(0, split).join(''))}</span><span><bdi>${escape(parts.slice(split).join(''))}</bdi></span></span>`;
}

function rosterRow(agent) {
  const id = agent.id;
  return `<li class="agent-row" data-selected="${selected === id}">
    <button type="button" class="agent-choice" data-agent="${id}" data-testid="agents-row-${id}"
      aria-label="${escape(agent.name + ', Remote, ' + agent.endpoint)}"${selected === id ? ' aria-current="true"' : ''}>
      <span class="badge blue">${icon('globe')}</span>
      <span class="row-copy"><strong>${escape(agent.name)}</strong>${middle(agent.endpoint)}</span>
    </button>
    ${iconButton('Info for ' + agent.name, 'info', `data-info="${id}" aria-haspopup="dialog" aria-expanded="false"`, 'agents-info-' + id)}
  </li>`;
}

function detailView() {
  const agent = currentAgent();
  if (!agent) {
    return registry ? `<div class="empty" data-testid="agents-empty">
      <span class="badge">${icon('cube')}</span><h2>No Chat Open</h2>
      <p>${registry.agents.length ? 'Choose an agent from the list.' : 'Add a remote agent to get started.'}</p>
    </div>` : '';
  }
  return `<header class="detail-header">
    ${iconButton('Agents', 'caret-left', 'data-action="back"', 'agents-back')}
    <h2 id="detail-title" tabindex="-1">${escape(agent.name)}</h2>
    ${iconButton('Info for selected agent', 'info', `data-info="${agent.id}" aria-haspopup="dialog" aria-expanded="false"`, 'agents-detail-info')}
    </header>
    <div class="detail-content">
      <div class="agent-identity"><span class="badge">${icon('cube')}</span><div><strong>${escape(agent.name)}</strong><span>Remote agent</span></div></div>
      <section class="group availability" aria-labelledby="availability-title" data-testid="agents-chat-unavailable">
        ${icon('info')}<div><h3 id="availability-title">Chat unavailable</h3><p>${escape(registry.providers.remote.reason)}</p></div>
      </section>
    </div>
    <div class="composer" data-testid="agents-composer">
      <textarea rows="1" disabled aria-label="Message unavailable" placeholder="Chat unavailable" data-testid="agents-message"></textarea>
      <button class="icon-button" type="button" disabled aria-label="Send unavailable" data-testid="agents-send">${icon('arrow-up')}</button>
    </div>`;
}

function render() {
  workspace.dataset.unlocked = String(Boolean(registry));
  if (!currentAgent()) workspace.dataset.screen = 'list';
  unlock.hidden = Boolean(registry);
  byId('lock').hidden = !registry || !accessCode;
  byId('roster').hidden = !registry;
  list.innerHTML = registry?.agents.map(rosterRow).join('') || '';
  detail.innerHTML = detailView();
}

async function load() {
  if (loading) return;
  loading = true;
  const submit = unlock.querySelector('button[type="submit"]');
  submit.disabled = true;
  retry.hidden = true;
  byId('access-error').textContent = '';
  try {
    registry = await api('agents');
    if (!currentAgent()) selected = undefined;
    render();
    byId('agents-title').focus();
  } catch (error) {
    if (error.status === 401) {
      byId('access-title').textContent = 'Unlock Agents';
      byId('access-fields').hidden = false;
      if (accessCode) byId('access-error').textContent = error.message;
      accessCode = '';
    } else {
      byId('access-title').textContent = 'Agents unavailable';
      byId('access-fields').hidden = true;
      byId('access-error').textContent = error.status === 503 ? error.message : 'Could not load the registry. Try again.';
      retry.hidden = false;
    }
  } finally {
    loading = false;
    submit.disabled = false;
    code.disabled = false;
  }
}

function showInformation(trigger) {
  const agent = registry.agents.find(entry => entry.id === Number(trigger.dataset.info));
  information.innerHTML = `<h2 id="information-title" title="${escape(agent.name)}">${escape(agent.name)}</h2>
    <dl><div><dt>Type</dt><dd>Remote</dd></div>
    <div><dt>Address</dt><dd title="${escape(agent.endpoint)}"><span class="visually-hidden">${escape(agent.endpoint)}</span>${middle(agent.endpoint)}</dd></div>
    <div><dt>Work folder</dt><dd title="${escape(agent.folder)}"><span class="visually-hidden">${escape(agent.folder)}</span>${middle(agent.folder)}</dd></div>
    <div><dt>Chats</dt><dd>0</dd></div></dl>
    <button class="link-button" type="button" data-edit="${agent.id}" data-testid="agents-edit">Edit Agent</button>`;
  information.setAttribute('role', 'dialog');
  information.showPopover({ source: trigger });
  const bounds = trigger.getBoundingClientRect();
  information.style.setProperty('--popover-left', Math.max(12, Math.min(bounds.left, innerWidth - information.offsetWidth - 12)) + 'px');
  information.style.setProperty('--popover-top', Math.max(12, Math.min(bounds.bottom + 4, innerHeight - information.offsetHeight - 12)) + 'px');
  informationTrigger = trigger;
  trigger.setAttribute('aria-expanded', 'true');
  information.querySelector('[data-edit]').focus();
}

function openEditor(title, content, origin) {
  editorTitle.textContent = title;
  editorBody.innerHTML = content;
  if (origin) editorOrigin = origin;
  if (!editor.open) editor.showModal();
  editorTitle.focus();
}

function chooseType(origin) {
  registration = undefined;
  save.hidden = true;
  const kinds = [
    ['Remote', 'globe', 'Register a running agent’s WebSocket address.'],
    ['Container', 'cube', registry.providers.container.reason],
    ['Program', 'terminal-window', registry.providers.program.reason],
  ];
  openEditor('Add Agent', `<p class="section-note">The agent type stays the same after you add it.</p>
    <div class="group type-list">${kinds.map(([label, glyph, description], index) =>
      `<button type="button" data-action="remote" data-testid="agents-kind-${label.toLowerCase()}"
        aria-label="${label}"${index ? ' disabled' : ''}>
        <span class="badge">${icon(glyph)}</span><span><strong>${label}</strong><small>${escape(description)}</small></span>
        ${index ? '' : icon('caret-right')}
      </button>`).join('')}</div>`, origin);
}

function fields() {
  return Object.fromEntries(new FormData(registration));
}

function validate() {
  const { name, endpoint, folder } = fields();
  const errors = {};
  if ([...graphemes.segment(name.trim())].length > 80) errors.name = 'Use a name of 1 to 80 characters.';
  if (endpoint.trim()) {
    const value = endpoint.trim();
    let address;
    try { address = new URL(value); } catch { /* The field error below describes invalid URLs. */ }
    if (!address?.hostname || !/^wss?:\/\//.test(value)) {
      errors.endpoint = 'Use a WebSocket address, such as wss://agents.example.test/acp.';
    } else if (address.username || address.password || /[?#]/.test(value) || /^wss?:\/\/[^/]*@/.test(value)) {
      errors.endpoint = 'Use a public endpoint address without credentials, a query, or a fragment.';
    } else if (address.href !== initialFields.endpoint
        && (address.href.length > 2000 || [...graphemes.segment(value)].length > 2000)) {
      errors.endpoint = 'Use a WebSocket address of at most 2,000 characters after normalisation.';
    }
  }
  if (folder.trim() && !folder.trim().startsWith('/')) errors.folder = 'Use an absolute work folder, such as /.';
  for (const field of ['name', 'endpoint', 'folder']) {
    byId('error-' + field).textContent = errors[field] || '';
    if (errors[field]) registration.elements[field].setAttribute('aria-invalid', 'true');
    else registration.elements[field].removeAttribute('aria-invalid');
  }
  save.disabled = pending || !name.trim() || !endpoint.trim() || Boolean(Object.keys(errors).length);
  return !save.disabled;
}

function editAgent(agent, origin) {
  const defaults = agent || { name: '', endpoint: '', folder: '/' };
  const field = (key, label, attrs = '') => `<div class="field">
    <label for="agent-${key}">${label}</label>
    <input id="agent-${key}" name="${key}" data-testid="agents-field-${key}" value="${escape(defaults[key])}"
      aria-describedby="error-${key}" ${attrs}>
    <p class="field-error" id="error-${key}" role="alert"></p></div>`;
  save.hidden = false;
  openEditor(agent ? 'Edit Agent' : 'New Remote Agent', `<form id="registration-form" data-id="${agent?.id || ''}" data-testid="agents-registration">
    <div class="group fields">
      ${field('name', 'Name', 'required')}
      ${field('endpoint', 'Address', 'required inputmode="url" autocapitalize="none" spellcheck="false" placeholder="wss://agents.example.test/acp"')}
      ${field('folder', 'Work folder', 'autocapitalize="none" spellcheck="false"')}
    </div>
    <p class="section-note">Agent tokens and pictures are unavailable on this node.</p>
    <p class="field-error" id="form-error" data-testid="agents-form-error" role="alert"></p>
    ${agent ? '<button class="group remove danger" type="button" data-action="remove" data-testid="agents-remove">Remove Agent</button>' : ''}
  </form>`, origin);
  registration = byId('registration-form');
  initialFields = fields();
  validate();
}

function closeEditor(focus) {
  editor.close();
  editorBody.replaceChildren();
  registration = undefined;
  initialFields = undefined;
  (focus || (editorOrigin?.isConnected && editorOrigin) || action('add'))?.focus();
  editorOrigin = undefined;
}

function showConfirmation(kind, title, copy, keep, confirm, trigger) {
  activeConfirmation = { kind, trigger };
  byId('confirmation-title').textContent = title;
  byId('confirmation-copy').textContent = copy;
  byId('keep').textContent = keep;
  byId('confirm').textContent = confirm;
  confirmation.showModal();
  byId('keep').focus();
}

function closeConfirmation() {
  confirmation.close();
  activeConfirmation.trigger?.focus();
  activeConfirmation = undefined;
}

function cancelEditor(trigger = editor.querySelector('[data-action="cancel"]')) {
  if (pending) return;
  const values = registration && fields();
  if (values && Object.keys(values).some(key => values[key] !== initialFields[key])) {
    showConfirmation('discard', 'Discard changes?', 'Your unsaved changes will be lost.', 'Keep Editing', 'Discard Changes', trigger);
    return;
  }
  closeEditor();
}

async function writeRegistration(remove = false) {
  if (pending || (!remove && !validate())) return;
  const id = Number(registration.dataset.id);
  const error = byId('form-error');
  const body = remove ? undefined : JSON.stringify({ kind: 'remote', ...fields() });
  const inputs = registration.querySelectorAll('input');
  const removeButton = editor.querySelector('[data-action="remove"]');
  pending = true;
  save.disabled = true;
  for (const input of inputs) input.readOnly = true;
  if (removeButton) removeButton.disabled = true;
  error.textContent = '';
  try {
    const saved = await api(id ? 'agents/' + id : 'agents', remove ? { method: 'DELETE' } : {
      method: id ? 'PUT' : 'POST',
      body,
    });
    const entries = registry.agents.filter(agent => agent.id !== id);
    if (!remove) entries.push(saved);
    registry.agents = entries.sort((a, b) => a.name.localeCompare(b.name, undefined, { sensitivity: 'base' }) || a.id - b.id);
    if (remove && selected === id) selected = undefined;
    render();
    closeEditor((!remove && agentButton(saved.id)?.checkVisibility() && agentButton(saved.id))
      || (workspace.dataset.screen === 'detail' && currentAgent() && detail.querySelector('[data-info]')) || action('add'));
    announce(remove ? 'Agent registration removed.' : 'Agent registration saved.');
  } catch (failure) {
    error.textContent = failure.status ? failure.message : (remove
      ? 'The registry could not remove this registration. Try again.'
      : 'The registry could not save this registration. Try again.');
  } finally {
    pending = false;
    for (const input of inputs) input.readOnly = false;
    if (registration) {
      validate();
      if (removeButton) removeButton.disabled = false;
    }
  }
}

document.addEventListener('click', event => {
  const button = event.target.closest('button');
  if (!button) return;
  if (button.dataset.agent) {
    selected = Number(button.dataset.agent);
    workspace.dataset.screen = 'detail';
    render();
    (compact.matches ? byId('detail-title') : agentButton(selected)).focus();
    return;
  }
  if (button.dataset.info) {
    showInformation(button);
    return;
  }
  if (button.dataset.edit) {
    const trigger = informationTrigger;
    information.hidePopover();
    editAgent(registry.agents.find(agent => agent.id === Number(button.dataset.edit)), trigger);
    return;
  }
  switch (button.dataset.action) {
    case 'add': chooseType(button); break;
    case 'remote': editAgent(); break;
    case 'cancel': cancelEditor(button); break;
    case 'keep': closeConfirmation(); break;
    case 'confirm': {
      const kind = activeConfirmation.kind;
      closeConfirmation();
      if (kind === 'discard') closeEditor();
      else writeRegistration(true);
      break;
    }
    case 'remove': {
      const agent = registry.agents.find(entry => entry.id === Number(registration.dataset.id));
      showConfirmation('remove', 'Remove “' + agent.name + '”?', 'This removes the remote registration from Agents.', 'Cancel', 'Remove Agent', button);
      break;
    }
    case 'retry': load(); break;
    case 'lock':
      accessCode = '';
      registry = undefined;
      selected = undefined;
      announce('');
      information.replaceChildren();
      render();
      code.focus();
      break;
    case 'back':
      workspace.dataset.screen = 'list';
      agentButton(selected).focus();
      break;
  }
});

information.addEventListener('toggle', event => {
  if (event.newState === 'closed') {
    informationTrigger?.setAttribute('aria-expanded', 'false');
    informationTrigger = undefined;
    information.replaceChildren();
  }
});
editor.addEventListener('cancel', event => { event.preventDefault(); cancelEditor(); });
confirmation.addEventListener('cancel', event => { event.preventDefault(); closeConfirmation(); });
editor.addEventListener('input', () => {
  if (!registration) return;
  byId('form-error').textContent = '';
  validate();
});
editor.addEventListener('submit', event => {
  event.preventDefault();
  writeRegistration();
});
unlock.addEventListener('submit', event => {
  event.preventDefault();
  if (loading) return;
  accessCode = code.value;
  unlock.reset();
  load();
});

render();
load();
