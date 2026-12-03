import { app, api, action, barButton, escape, icon, notify, paneBar, setAccessCode }
  from './common.js';

const workspace = document.querySelector('#workspace');
const primary = document.querySelector('#primary');
const detail = document.querySelector('#detail');
const popupPage = document.querySelector('#edit-form');
const popup = app.popup.create({ el: '#edit-popup' });
const feedback = document.querySelector('#feedback');
const unavailable = 'No operator-approved ACP provider is configured.';
let data;
let selected;
let busy = false;
let accessError = '';
let formPending = false;

function announce(message) { feedback.textContent = message; }
function selectedAgent() { return data?.agents.find(agent => agent.id === selected); }

function accessView() {
  return `<div class="workspace-inner"><h1 class="view-title">Agents</h1><form class="access-block" id="unlock-form">
    <p>Unlock the agent registrations on this deployment.</p>
    <label for="access-code">Application access code</label>
    <input id="access-code" type="password" required pattern="[0-9a-fA-F]{64}" autocomplete="off" spellcheck="false">
    <button type="submit" class="button button-fill"${busy ? ' disabled' : ''}>Unlock</button>
    <p class="access-error" role="alert">${escape(accessError)}</p>
  </form></div>`;
}

function rosterView() {
  if (!data) return paneBar('') + '<div class="admin-content">' + accessView() + '</div>';
  const roster = data.agents.map(agent => `<li class="agent-row">
    <button class="list-button-reset record-choice" type="button" data-agent="${agent.id}"
      ${selected === agent.id ? 'aria-current="true"' : ''}>
      <span class="item-content"><span class="item-media"><span class="admin-icon">${icon('dns')}</span></span>
      <span class="item-inner"><span><span class="item-title">${escape(agent.name)}</span>
      <span class="item-subtitle">${escape(agent.endpoint)}</span></span></span></span>
    </button>
    <button class="agent-info" type="button" aria-label="Edit ${escape(agent.name)}" data-edit="${agent.id}">${icon('help')}</button></li>`).join('');
  return paneBar('', '', barButton('Add Agent', 'add', 'data-action="add"'))
    + `<div class="admin-content"><div class="workspace-inner"><h1 class="view-title">Agents</h1>
      <div class="list media-list admin-list agents-list"><ul>${roster}</ul></div>
      <button class="button button-tinted register-control" data-action="add" type="button">${icon('add')} Add Agent</button>
      <h2 class="side-section">Chats</h2><div class="block inline-query">No Chats</div>
    </div></div>`;
}

function conversationView() {
  const agent = selectedAgent();
  const back = '<span class="detail-back">' + barButton('Agents', 'back', 'data-action="back"') + '</span>';
  if (!agent) {
    return paneBar('', back) + `<div class="admin-content conversation"><section class="notice-state">
      <span class="admin-icon hero-icon">${icon('agent')}</span><h2>No Chat Open</h2>
      <p>${data?.agents.length ? 'Choose an agent to see its registration.' : 'Register a remote agent to get started.'}</p></section></div>`;
  }
  const reason = data.providers.remote.reason || unavailable;
  return paneBar(agent.name, back, barButton('Edit Agent', 'edit', 'data-edit="' + agent.id + '"'))
    + `<div class="admin-content conversation"><div class="detail-inner">
      <div class="admin-icon hero-icon">${icon('agent')}</div>
      <h2 class="detail-title">${escape(agent.name)}</h2><p class="subtext">Remote agent</p>
      <div class="preview-banner">${icon('help')}<div><strong>Chat unavailable</strong>${escape(reason)}</div></div>
      <div class="card fields-card"><div class="card-content card-content-padding">
        <div class="field-row"><div><div class="field-label">Address</div><p class="field-value mono">${escape(agent.endpoint)}</p></div></div>
        <div class="field-row"><div><div class="field-label">Work folder</div><p class="field-value mono">${escape(agent.folder)}</p></div></div>
      </div></div></div></div>
      <div class="toolbar messagebar"><div class="toolbar-inner messagebar-inner">
      <div class="messagebar-area"><textarea aria-label="Message unavailable" disabled placeholder="Chat unavailable"></textarea></div>
      <button disabled class="link messagebar-send-link" aria-label="Send unavailable" type="button">${icon('arrow_up')}</button>
      </div></div>`;
}

function render() {
  workspace.classList.toggle('detail-open', selectedAgent() != null);
  primary.innerHTML = rosterView();
  detail.innerHTML = conversationView();
}

async function load() {
  try {
    data = await api('agents');
    accessError = '';
    if (!selectedAgent()) selected = undefined;
  } catch (error) {
    data = undefined;
    selected = undefined;
    accessError = error.message;
  }
  render();
}

function typePopup() {
  popupPage.innerHTML = paneBar('Add Agent', barButton('Cancel', 'close', 'data-action="cancel"')) + `
    <section class="page-content"><div class="workspace-inner"><h2 class="view-title">Choose type</h2>
      <p class="subtext">The agent type stays the same after you add it.</p>
      <div class="list list-strong list-inset kind-options"><ul>
        <li><button class="list-button-reset" type="button" data-action="remote-form"><span class="item-content">
          <span class="item-media">${icon('dns')}</span><span class="item-inner"><span class="item-title">Remote</span>
          <span class="item-subtitle">Register a running agent’s WebSocket address.</span></span></span></button></li>
        <li><span class="item-content" aria-disabled="true"><span class="item-media">${icon('agent')}</span>
          <span class="item-inner"><span class="item-title">Container</span><span class="item-subtitle">${escape(data.providers.container.reason)}</span></span></span></li>
        <li><span class="item-content" aria-disabled="true"><span class="item-media">${icon('folder')}</span>
          <span class="item-inner"><span class="item-title">Program</span><span class="item-subtitle">${escape(data.providers.program.reason)}</span></span></span></li>
      </ul></div>
    </div></section>`;
  popup.open();
}

function editor(agent) {
  const current = agent || { name: '', endpoint: '', folder: '/', id: '' };
  popupPage.innerHTML = paneBar(agent ? 'Edit Agent' : 'New Remote Agent', barButton('Cancel', 'close', 'data-action="cancel"'))
    + `<div class="page-content"><div class="workspace-inner">
      <form id="registration-form" data-id="${current.id}" class="access-block">
        <label for="agent-name">Name</label><input id="agent-name" name="name" maxlength="320" required value="${escape(current.name)}">
        <label for="agent-endpoint">Address</label><input id="agent-endpoint" name="endpoint" type="text" inputmode="url"
          maxlength="2000" placeholder="wss://agents.example.test/acp" autocapitalize="none" required value="${escape(current.endpoint)}">
        <label for="agent-folder">Work folder</label><input id="agent-folder" name="folder" type="text"
          maxlength="2000" autocapitalize="none" value="${escape(current.folder)}">
        <p class="subtext">Register an address without a token. Host credentials, pictures and chat are unavailable on this node.</p>
        <p class="form-error" role="alert"></p>
        <div class="button-pair"><button class="button button-fill" type="submit">Save</button>
        ${agent ? '<button class="button button-tinted danger-action" type="button" data-remove="' + current.id + '">Remove Agent</button>' : ''}
        </div>
      </form></div></div>`;
  if (!popup.opened) popup.open();
}

async function deleteAgent(id) {
  if (formPending) return;
  formPending = true;
  try {
    await api('agents/' + id, { method: 'DELETE' });
    if (id === selected) selected = undefined;
    popup.close();
    announce('Agent registration removed.');
    await load();
  } catch (error) { notify(error.message); }
  finally { formPending = false; }
}

document.querySelector('#app').addEventListener('click', event => {
  const button = event.target.closest('button');
  if (!button) return;
  if (button.dataset.agent) {
    selected = Number(button.dataset.agent);
    render();
    return;
  }
  if (button.dataset.edit) {
    const agent = data?.agents.find(entry => entry.id === Number(button.dataset.edit));
    if (agent) editor(agent);
    return;
  }
  if (button.dataset.remove) {
    const id = Number(button.dataset.remove);
    const agent = data?.agents.find(entry => entry.id === id);
    if (agent) app.dialog.confirm('Remove the registration for “' + escape(agent.name) + '”?', 'Remove Agent', () => deleteAgent(id));
    return;
  }
  switch (button.dataset.action) {
    case 'add': typePopup(); break;
    case 'remote-form': editor(); break;
    case 'cancel': popup.close(); break;
    case 'back': selected = undefined; render(); break;
  }
});

document.addEventListener('submit', async event => {
  event.preventDefault();
  const form = event.target;
  if (form.id === 'unlock-form') {
    if (busy) return;
    busy = true;
    setAccessCode(form.querySelector('input').value.toLowerCase());
    form.reset();
    await load();
    busy = false;
    if (!data) render();
    return;
  }
  if (form.id !== 'registration-form' || formPending) return;
  formPending = true;
  const fields = new FormData(form);
  const id = form.dataset.id;
  try {
    const saved = await api(id ? 'agents/' + id : 'agents', { method: id ? 'PUT' : 'POST', body: JSON.stringify({
      kind: 'remote', name: fields.get('name'), endpoint: fields.get('endpoint'), folder: fields.get('folder'),
    }) });
    selected = saved.id;
    popup.close();
    announce('Agent registration saved.');
    await load();
  } catch (error) { form.querySelector('.form-error').textContent = error.message; }
  finally { formPending = false; }
});

render();
load();
