// The Agents window's state, its requests and where focus goes. The panes render from `app`.
import { tick } from 'svelte';
import { observeWorkspaceBreakpointFocus } from 'uikit-lit/foundation';
import { byName, pending, validate } from './agent.js';

const compact = matchMedia('(width < 700px)');

/**
 * `registry` is the provider's answer: the agents, each kind's provider ({ supported, reason }) and, from a provider
 * that offers chat (NEOC-618), its chats. Without that capability the window keeps the registry and says why chat is
 * unavailable. `open` is what the detail shows: an agent ({ agent }) or a chat ({ chat }).
 */
export const app = $state({
  registry: null, loading: false, loadError: '', failed: false,
  open: null, showDetail: false, compact: compact.matches,
  chat: null, chatError: '', drafts: {}, composerError: '', sending: false,
  info: null, editor: null, confirm: null, announcement: '',
});

const element = id => document.getElementById(id);
const focus = async (id, target) => { await tick(); (target?.() || element(id))?.focus(); };
const rowButton = id => element('agent-' + id);

export const agents = () => app.registry?.agents ?? [];
export const agentById = id => agents().find(agent => agent.id === id);
export const chats = () => app.registry?.chats ?? [];
export const chatAgent = chat => agentById(chat?.agent);
/** Chat with an agent needs its kind's provider to offer it, and a provider that lists chats (NEOC-618). */
export const canChat = agent => !!agent && app.registry?.providers?.[agent.kind]?.supported === true && Array.isArray(app.registry?.chats);
export const openAgent = () => (app.open?.agent ? agentById(app.open.agent) : chatAgent(app.chat));
export const working = () => !!app.chat?.working || app.sending;
export const draftKey = () => (app.open?.chat ? 'c' + app.open.chat : app.open?.agent ? 'a' + app.open.agent : '');
export const draft = () => app.drafts[draftKey()] ?? '';
export const setDraft = text => { app.drafts[draftKey()] = text; app.composerError = ''; };

async function api(path, options = {}) {
  const headers = new Headers();
  if (options.method && options.method !== 'GET') headers.set('X-Agents-Request', options.write || 'registry');
  if (options.body !== undefined) headers.set('Content-Type', 'application/json');
  const response = await fetch(new URL('api/' + path, document.baseURI), {
    method: options.method, body: options.body, signal: options.signal, headers, cache: 'no-store', redirect: 'error',
  });
  if (options.stream && response.ok) return response;
  const data = await response.json();
  if (!response.ok) throw Object.assign(new Error(data.error || 'The request failed.'), { status: response.status });
  return data;
}

// ---- The registry (story 020) ----

export async function load() {
  if (app.loading) return;
  const retrying = document.activeElement === element('agents-retry');
  app.loading = true;
  app.loadError = '';
  try {
    app.registry = await api('agents');
    app.failed = false;
    if (app.open?.agent && !agentById(app.open.agent)) closeDetail();
    if (retrying) void focus('agents-add');
  } catch (error) {
    app.failed = true;
    app.loadError = error.status === 503 ? error.message : 'Could not load the registry. Try again.';
  } finally {
    app.loading = false;
  }
}

// ---- Navigation and focus (stories 001, 009) ----

function closeDetail() {
  stopReading();
  app.open = null;
  app.chat = null;
  app.showDetail = false;
}

/** A tap on an agent opens a blank chat with it, or says why chat is unavailable (decision 011). */
export function chooseAgent(id) {
  stopReading();
  app.open = { agent: id };
  app.chat = null;
  app.chatError = '';
  app.composerError = '';
  app.showDetail = true;
  if (compact.matches) void focus('detail-title');
}

export async function chooseChat(id) {
  stopReading();
  app.open = { chat: id };
  app.chat = null;
  app.chatError = '';
  app.composerError = '';
  app.showDetail = true;
  if (compact.matches) void focus('detail-title');
  try {
    const chat = await api('chats/' + id);
    if (app.open?.chat === id) app.chat = chat;
  } catch {
    if (app.open?.chat === id) app.chatError = 'This chat didn’t load. Choose it again to retry.';
  }
}

export function showList() {
  const agent = app.open?.agent;
  const chat = app.open?.chat;
  app.showDetail = false;
  void focus(agent ? 'agent-' + agent : chat ? 'chat-' + chat : 'agents-add');
}

// ---- Chat (stories 009-012), live with a capable provider ----

let reading;

function stopReading() {
  reading?.abort();
  reading = undefined;
  app.sending = false;
}

/** Applies a provider update: chat metadata, an item (new or replacing one with its id), text for an item, or the state. */
function apply(update, chatId) {
  if (update.chat) {
    const known = chats().filter(chat => chat.id !== update.chat.id);
    app.registry.chats = [{ ...update.chat }, ...known];
    if (!app.chat || app.chat.id !== update.chat.id) {
      app.chat = { ...update.chat, items: app.chat?.items ?? [], working: true };
      app.open = { chat: update.chat.id };
    }
    return;
  }
  const chat = app.chat;
  if (!chat || chat.id !== chatId) return;
  if (update.item) {
    const index = chat.items.findIndex(item => item.id === update.item.id);
    if (index < 0) chat.items.push(update.item);
    else chat.items[index] = update.item;
    if (update.item.kind === 'permission' && !update.item.chosen) app.announcement = 'Permission request: ' + update.item.title;
  }
  if (update.text) {
    const item = chat.items.find(entry => entry.id === update.text.id);
    if (item) item.text += update.text.delta;
  }
  if ('working' in update) chat.working = update.working;
}

/** Reads a provider's stream of updates (newline-delimited JSON) until the turn ends or waits for an answer. */
async function follow(path, body, chatId) {
  stopReading();
  const controller = new AbortController();
  reading = controller;
  app.sending = true;
  let id = chatId;
  try {
    const response = await api(path, { method: 'POST', write: 'chat', body: JSON.stringify(body), signal: controller.signal, stream: true });
    const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
    let buffer = '';
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += value;
      const lines = buffer.split('\n');
      buffer = lines.pop();
      for (const line of lines.filter(Boolean)) {
        const update = JSON.parse(line);
        if (update.chat) id = update.chat.id;
        apply(update, id);
        app.sending = false;
      }
    }
  } catch (error) {
    if (controller.signal.aborted) return;
    app.composerError = error.status ? error.message : 'The agent didn’t answer. Send your message again to retry.';
    if (app.chat?.id === id) app.chat.working = false;
  } finally {
    if (reading === controller) {
      reading = undefined;
      app.sending = false;
    }
  }
}

/** Sends the composer's text: a blank chat is created by its first message (decision 003). */
export async function send() {
  const agent = openAgent();
  if (!canChat(agent) || working()) return;
  const text = draft().trim();
  if (!text) {
    setDraft('');
    app.composerError = 'Write something first.';
    return;
  }
  const key = draftKey();
  app.drafts[key] = '';
  app.composerError = '';
  if (app.open?.chat && app.chat) {
    app.chat.working = true;
    await follow(`chats/${app.chat.id}/messages`, { text }, app.chat.id);
  } else {
    await follow('chats', { agent: agent.id, text });
  }
}

/** Answers a permission request with one of the agent's options (story 011). */
export async function answer(request, option) {
  if (!app.chat || request.chosen) return;
  const id = app.chat.id;
  await follow(`chats/${id}/permissions/${encodeURIComponent(request.id)}`, { option: option.id }, id);
}

/** Stop asks the agent to stop: what it said stays, a waiting request is marked stopped (story 012). */
export async function stop() {
  const chat = app.chat;
  if (!chat || !working()) return;
  stopReading();
  try {
    const answer = await api(`chats/${chat.id}/cancel`, { method: 'POST', write: 'chat' });
    if (app.chat?.id === chat.id) app.chat = answer.chat;
    void focus('agents-send');
  } catch {
    app.composerError = 'The agent didn’t stop. Try again.';
  }
}

export const waiting = () => !!app.chat && pending(app.chat.items);

// ---- Information and the registration editor (stories 002, 003, 006-008, 020) ----

export function showInfo(id, trigger) {
  app.info = { id, trigger };
}

export function closeInfo() {
  const trigger = app.info?.trigger;
  app.info = null;
  if (trigger?.isConnected) trigger.focus();
}

export function chooseType(origin) {
  app.editor = { step: 'type', origin };
}

export function editAgent(agent, origin) {
  const fields = agent ? { name: agent.name, endpoint: agent.endpoint, folder: agent.folder } : { name: '', endpoint: '', folder: '/' };
  app.editor = {
    step: 'form', id: agent?.id, origin: origin ?? app.editor?.origin, fields: { ...fields }, initial: fields,
    error: '', pending: false,
  };
}

export const editorErrors = () => (app.editor?.step === 'form' ? validate(app.editor.fields, app.editor.initial.endpoint) : {});
export const canSave = () => {
  const editor = app.editor;
  return editor?.step === 'form' && !editor.pending && !!editor.fields.name.trim() && !!editor.fields.endpoint.trim()
    && !Object.keys(editorErrors()).length;
};
const dirty = () => {
  const editor = app.editor;
  return editor?.step === 'form' && Object.keys(editor.fields).some(key => editor.fields[key] !== editor.initial[key]);
};

export function closeEditor(target) {
  const origin = app.editor?.origin;
  app.editor = null;
  void focus('agents-add', () => target || (origin?.isConnected && origin.checkVisibility() ? origin : null));
}

/** Cancel closes a clean editor and asks before discarding changes (story 008). */
export function cancelEditor(trigger) {
  if (app.editor?.pending) return;
  if (dirty()) app.confirm = { kind: 'discard', trigger };
  else closeEditor();
}

export function askRemove(trigger) {
  app.confirm = { kind: 'remove', trigger, agent: agentById(app.editor.id) };
}

export function closeConfirm() {
  const trigger = app.confirm?.trigger;
  app.confirm = null;
  if (trigger?.isConnected) trigger.focus();
}

export async function confirm() {
  const kind = app.confirm?.kind;
  app.confirm = null;
  if (kind === 'discard') closeEditor();
  else if (kind === 'remove') await write(true);
}

export async function write(remove = false) {
  const editor = app.editor;
  if (!editor || editor.pending || (!remove && !canSave())) return;
  editor.pending = true;
  editor.error = '';
  try {
    const saved = await api(editor.id ? 'agents/' + editor.id : 'agents', remove ? { method: 'DELETE' } : {
      method: editor.id ? 'PUT' : 'POST', body: JSON.stringify({ kind: 'remote', ...editor.fields }),
    });
    const entries = agents().filter(agent => agent.id !== editor.id);
    if (!remove) entries.push(saved);
    app.registry.agents = entries.sort(byName);
    if (remove && app.open?.agent === editor.id) closeDetail();
    app.announcement = remove ? 'Agent registration removed.' : 'Agent registration saved.';
    app.editor = null;
    await tick();
    const row = !remove && rowButton(saved.id);
    const target = (row?.checkVisibility() && row) || (app.showDetail && openAgent() && element('agents-detail-info')) || element('agents-add');
    target?.focus();
  } catch (failure) {
    editor.error = failure.status ? failure.message : remove
      ? 'The registry could not remove this registration. Try again.'
      : 'The registry could not save this registration. Try again.';
  } finally {
    editor.pending = false;
  }
}

// ---- Start ----

export function start() {
  const stopObserving = observeWorkspaceBreakpointFocus(element('workspace'), {
    breakpoints: [compact],
    onChange() { app.compact = compact.matches; },
    fallback(previous) {
      if (compact.matches && app.showDetail) return element('detail-title');
      if (previous === element('agents-back') || element('detail-pane').contains(previous)) {
        return (app.open?.agent && rowButton(app.open.agent)) || (app.open?.chat && element('chat-' + app.open.chat)) || element('agents-add');
      }
      return element('agents-add');
    },
  });
  void load();
  return () => {
    stopObserving();
    stopReading();
  };
}
