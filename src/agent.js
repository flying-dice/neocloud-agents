// What the Agents window shows, from registry and chat data. No state and no requests.

/** The kinds of agent: their name, tile glyph and tone (the card: a purple cube, a blue globe, a teal terminal). */
export const KINDS = {
  remote: { title: 'Remote', symbol: 'globe', tone: 'blue' },
  container: { title: 'Container', symbol: 'cube', tone: 'tint' },
  program: { title: 'Program', symbol: 'apple.terminal', tone: 'teal' },
};

export const kindOf = agent => KINDS[agent?.kind] || KINDS.remote;

/** A row's subtitle: the address of a remote agent, otherwise its kind (the card's "Container" and "Program"). */
export const subtitle = agent => (agent.kind === 'remote' ? agent.endpoint : kindOf(agent).title);

/** The agent row's accessible name: its name, kind and the address of a remote agent. */
export const rowLabel = agent => [agent.name, kindOf(agent).title, ...(agent.kind === 'remote' ? [agent.endpoint] : [])].join(', ');

/** The detail row the information sheet shows for an agent's kind. */
export function source(agent) {
  if (agent.kind === 'container') return ['Image', agent.image || 'None'];
  if (agent.kind === 'program') return ['Command', agent.command || 'None'];
  return ['Address', agent.endpoint];
}

/** The composer's placeholder: past 28 characters a name would wrap it, so it says "the agent" (story 009). */
export const placeholder = name => (Array.from(name).length <= 28 ? 'Message ' + name : 'Message the agent');

const DAY = 24 * 60 * 60 * 1000;
const midnight = date => new Date(date.getFullYear(), date.getMonth(), date.getDate()).getTime();

/** When a chat was last used, as the card says it: Now, a time today, Yesterday, a weekday, then a date. */
export function ago(iso, now = new Date()) {
  const then = new Date(iso);
  if (Number.isNaN(then.getTime())) return '';
  const minutes = Math.floor((now - then) / 60000);
  if (minutes < 1) return 'Now';
  if (minutes < 60) return minutes + ' min';
  const days = Math.round((midnight(now) - midnight(then)) / DAY);
  if (days <= 0) return then.toLocaleTimeString(undefined, { hour: '2-digit', minute: '2-digit' });
  if (days === 1) return 'Yesterday';
  if (days < 7) return then.toLocaleDateString('en-GB', { weekday: 'long' });
  return then.toLocaleDateString(undefined, { day: 'numeric', month: 'short' });
}

/**
 * The transcript's rows: consecutive tool calls collapse into one (decision 010), and the agent's name heads each of
 * its turns (the card's tile and name above the reply).
 */
export function rows(items) {
  const out = [];
  let previous;
  for (const item of items) {
    const fromAgent = item.kind !== 'user' && item.kind !== 'note';
    if (fromAgent && (!previous || previous.kind === 'user')) out.push({ kind: 'author', id: 'author-' + item.id });
    previous = item;
    const last = out[out.length - 1];
    if (item.kind === 'tool' && last?.kind === 'tools') last.tools.push(item.title);
    else if (item.kind === 'tool') out.push({ kind: 'tools', id: item.id, tools: [item.title] });
    else out.push(item);
  }
  return out;
}

/** A group of tools: "3 tools: Read a.md and 2 more"; one tool is just its title. */
export const toolSummary = tools => (tools.length === 1 ? tools[0] : `${tools.length} tools: ${tools[0]} and ${tools.length - 1} more`);

/** A request's options in the agent's order: the first that allows is filled, other allowing options gray, a refusal plain. */
export function optionStyle(options, option) {
  if (option.kind === 'reject') return 'plain';
  return options.find(entry => entry.kind !== 'reject') === option ? 'prominent' : 'gray';
}

/** What a request says once answered. */
export function answered(request) {
  if (request.chosen === 'stopped') return 'Stopped before you answered.';
  const option = request.options.find(entry => entry.id === request.chosen);
  return `You chose ${option?.label || request.chosen}.`;
}

export const pending = items => items.some(item => item.kind === 'permission' && !item.chosen);

// ---- Registration form (stories 002, 003, 020) ----

const graphemes = new Intl.Segmenter();
const count = text => [...graphemes.segment(text)].length;

/** Checks a remote registration as it is typed (decision 007). Returns errors by field. */
export function validate({ name, endpoint, folder }, initialEndpoint) {
  const errors = {};
  if (count(name.trim()) > 80) errors.name = 'Use a name of 1 to 80 characters.';
  const value = endpoint.trim();
  if (value) {
    let address;
    try { address = new URL(value); } catch { /* The field error below describes invalid URLs. */ }
    if (!address?.hostname || !/^wss?:\/\//.test(value)) {
      errors.endpoint = 'Use a WebSocket address, such as wss://agents.example.test/acp.';
    } else if (address.username || address.password || /[?#]/.test(value) || /^wss?:\/\/[^/]*@/.test(value)) {
      errors.endpoint = 'Use a public endpoint address without credentials, a query, or a fragment.';
    } else if (address.href !== initialEndpoint && (address.href.length > 2000 || count(value) > 2000)) {
      errors.endpoint = 'Use a WebSocket address of at most 2,000 characters after normalisation.';
    }
  }
  if (folder.trim() && !folder.trim().startsWith('/')) errors.folder = 'Use an absolute work folder, such as /.';
  return errors;
}

export const byName = (a, b) => a.name.localeCompare(b.name, undefined, { sensitivity: 'base' }) || a.id - b.id;
