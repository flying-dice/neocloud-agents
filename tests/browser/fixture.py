"""Serve the extracted Agents assets at NeoCloud's app mount."""

from contextlib import contextmanager
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import re
from threading import Event, Thread
import time
from datetime import datetime, timedelta, timezone
from urllib.parse import quote, urlsplit

MOUNT = "/apps/agents"


@contextmanager
def serve(public_dir, api):
    class Handler(SimpleHTTPRequestHandler):
        def translate_path(self, path):
            return super().translate_path(path.removeprefix(MOUNT))

        def log_message(self, *_):
            pass

        def dispatch(self):
            path = urlsplit(self.path).path
            if self.command == "GET" and path in (MOUNT, f"{MOUNT}/"):
                # The installed app serves both forms directly.
                self.path = f"{MOUNT}/index.html"
                return super().do_GET()
            if path.startswith(f"{MOUNT}/api/"):
                size = int(self.headers.get("Content-Length", "0"))
                data = json.loads(self.rfile.read(size)) if size else None
                status, result = api.reply(self.command, path.removeprefix(MOUNT), data, self.headers)
                if isinstance(result, Stream):
                    # A provider's turn: newline-delimited updates, written as they happen, until the turn ends or waits.
                    self.send_response(status)
                    self.send_header("Content-Type", "application/x-ndjson")
                    self.send_header("Cache-Control", "no-store")
                    self.end_headers()
                    try:
                        for update in result:
                            self.wfile.write(json.dumps(update).encode("utf-8") + b"\n")
                            self.wfile.flush()
                    except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                        result.abandoned()
                    return
                body = json.dumps(result).encode("utf-8") if result is not None else b""
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)
                return
            if self.command == "GET" and path.startswith(f"{MOUNT}/"):
                return super().do_GET()
            self.send_error(404)

        do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = dispatch

    with ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, directory=public_dir)) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}{MOUNT}"
        finally:
            server.shutdown()
            thread.join()


SECRET_FRAGMENT = 'synthetic-private-value'
ENDPOINT = 'wss://example.invalid/' + 'long-segment' * 70 + '/acp'
UNICODE_ENDPOINT = 'wss://docs.example.test/' + '\u00e9' * 350
LEGACY_ENDPOINT = 'wss://docs.example.test/' + '%C3%A9' * 350
PROVIDERS = {
    'remote': {'supported': False, 'reason': 'No operator-approved ACP provider is configured.'},
    'container': {'supported': False, 'reason': 'This node has no isolated container runner for agents.'},
    'program': {'supported': False, 'reason': 'This node has no restricted program runner for agents.'},
}


class Registry:
    def __init__(self):
        self.agents = {}
        self.requests = []
        self.unexpected = []
        self.refuse_next_save = False
        self.unavailable = False
        self.next_id = 1

    def reply(self, method, path, data, headers):
        self.requests.append((method, path, data, headers.get('Authorization')))
        if path == '/api/agents' and method in ('GET', 'POST'):
            agent_id = None
        elif (match := re.fullmatch(r'/api/agents/(\d+)', path)) and method in ('PUT', 'DELETE'):
            agent_id = int(match[1])
        elif path == '/api/health' and method == 'GET':
            return 200, {'status': 'ok', 'readiness': 'partial', 'providers': PROVIDERS}
        else:
            self.unexpected.append((method, path))
            return 404, {'error': 'There is no such operation.'}
        if self.unavailable:
            return 503, {'error': 'The registry is unavailable.'}
        if method != 'GET' and (headers.get('X-Agents-Request') != 'registry'
                                or headers.get('Sec-Fetch-Site') not in (None, 'same-origin')):
            return 403, {'error': 'Open Agents directly to change a registration.'}
        if method == 'GET':
            return 200, {'agents': list(self.agents.values()), 'providers': PROVIDERS}
        if agent_id is not None and agent_id not in self.agents:
            return 404, {'error': 'There is no such agent.'}
        if method == 'DELETE':
            del self.agents[agent_id]
            return 200, {'removed': True}
        assert set(data) == {'name', 'kind', 'endpoint', 'folder'}, 'Unexpected registration fields'
        assert data['kind'] == 'remote', 'Unsupported registration kind'
        if self.refuse_next_save:
            self.refuse_next_save = False
            return 503, {'error': 'The registry could not save this registration.'}
        address = urlsplit(data['endpoint'])
        if address.username or address.password or address.query or address.fragment:
            return 422, {'error': 'Use a public endpoint address without credentials, a query, or a fragment.'}
        if address.scheme not in ('ws', 'wss') or not address.hostname:
            return 422, {'error': 'Use a WebSocket address with a host.'}
        canonical = address._replace(path=quote(address.path, safe='/%')).geturl()
        previous = self.agents.get(agent_id)
        if len(canonical) > 2000 and (not previous or previous['endpoint'] != data['endpoint']):
            return 422, {'error': 'Use an address of at most 2,000 characters.'}
        if not 1 <= len(data['name']) <= 80:
            return 422, {'error': 'Use a name of 1 to 80 characters.'}
        if not data['folder'].startswith('/'):
            return 422, {'error': 'Use an absolute work folder, such as /.'}
        if agent_id is None:
            agent_id = self.next_id
            self.next_id += 1
        self.agents[agent_id] = dict(data, id=agent_id, endpoint=canonical)
        return (201 if method == 'POST' else 200), self.agents[agent_id]


class Stream:
    """A provider's updates for one turn, produced lazily so the browser sees them arrive."""

    def __init__(self, updates, on_abandon=None):
        self.updates = updates
        self.on_abandon = on_abandon

    def __iter__(self):
        return iter(self.updates)

    def abandoned(self):
        if self.on_abandon:
            self.on_abandon()


def _iso(moment):
    return moment.astimezone(timezone.utc).isoformat().replace('+00:00', 'Z')


def _last_monday(now):
    """Noon on the latest Monday at least two days ago, so the card's third chat reads "Monday"."""
    day = now.astimezone() - timedelta(days=2)
    while day.weekday() != 0:
        day -= timedelta(days=1)
    return day.replace(hour=12, minute=0, second=0, microsecond=0)


CAPABLE_PROVIDERS = {
    'remote': {'supported': True, 'reason': ''},
    'container': {'supported': True, 'reason': ''},
    'program': {'supported': True, 'reason': ''},
}
CARD_PLAN = [
    {'text': 'Check the release headings', 'state': 'done'},
    {'text': 'Read the latest draft', 'state': 'active'},
    {'text': 'Summarize changes to make', 'state': 'todo'},
]
CARD_OPTIONS = [
    {'id': 'allow_once', 'label': 'Allow Once', 'kind': 'allow'},
    {'id': 'allow_always', 'label': 'Always Allow', 'kind': 'allow'},
    {'id': 'reject', 'label': 'Decline', 'kind': 'reject'},
]
SUMMARY = 'The draft is missing the new export option and the renamed settings page. I’d also explain the migration step.'


class CapableRegistry(Registry):
    """A provider that offers chat (the NEOC-618 contract the window expects), serving the approved card's data.

    GET /api/chats/{id} is a chat with its items; POST /api/chats (a first message), /api/chats/{id}/messages and
    /api/chats/{id}/permissions/{request} answer with the turn's updates as newline-delimited JSON; POST
    /api/chats/{id}/cancel stops the turn and answers with the chat. A message starting "Keep going" streams until stopped.
    """

    def __init__(self, delay=0.05):
        super().__init__()
        self.delay = delay
        now = datetime.now(timezone.utc)
        self.agents = {
            1: {'id': 1, 'name': 'Release reviewer', 'kind': 'container', 'image': 'ghcr.io/example/reviewer:1.4', 'folder': '/workspace'},
            2: {'id': 2, 'name': 'Docs assistant', 'kind': 'remote', 'endpoint': 'wss://docs.example.test/acp', 'folder': '/'},
            3: {'id': 3, 'name': 'Local helper', 'kind': 'program', 'command': '/usr/local/bin/helper-acp', 'folder': '/Users/sam/Projects'},
        }
        self.next_id = 4
        self.chats = {
            1: {'id': 1, 'title': 'Review the release notes', 'agent': 1, 'updated': _iso(now), 'working': True, 'items': [
                {'id': 'u1', 'kind': 'user', 'text': 'Review the release notes before we share them.'},
                {'id': 'a1', 'kind': 'agent', 'text': 'I’ll check the draft for missing changes and call out anything that needs a clearer explanation.'},
                {'id': 'p1', 'kind': 'plan', 'title': 'Review plan', 'steps': [dict(step) for step in CARD_PLAN]},
                {'id': 'r1', 'kind': 'permission', 'title': 'Read the release notes draft', 'detail': 'docs/release-notes.md',
                 'options': CARD_OPTIONS, 'chosen': None},
            ]},
            2: {'id': 2, 'title': 'Summarize the handbook', 'agent': 2, 'updated': _iso(now - timedelta(days=1)), 'working': False, 'items': [
                {'id': 'u1', 'kind': 'user', 'text': 'Summarize the handbook for new starters.'},
                {'id': 'a1', 'kind': 'agent', 'text': 'It covers accounts, the release calendar and who to ask for access.'},
            ]},
            3: {'id': 3, 'title': 'Draft a project outline', 'agent': 3, 'updated': _iso(_last_monday(now)), 'working': False, 'items': [
                {'id': 'u1', 'kind': 'user', 'text': 'Draft a project outline for the migration.'},
                {'id': 'a1', 'kind': 'agent', 'text': 'Here is a first outline: scope, milestones, owners and risks.'},
            ]},
        }
        self.next_chat = 4
        self.stopped = {}

    def summary(self, chat):
        return {key: chat[key] for key in ('id', 'title', 'agent', 'updated')}

    def snapshot(self, chat):
        return json.loads(json.dumps(chat))

    def reply(self, method, path, data, headers):
        if path == '/api/agents' and method == 'GET' and not self.unavailable:
            self.requests.append((method, path, data, headers.get('Authorization')))
            chats = sorted(self.chats.values(), key=lambda chat: chat['updated'], reverse=True)
            return 200, {'agents': list(self.agents.values()), 'providers': CAPABLE_PROVIDERS,
                         'chats': [self.summary(chat) for chat in chats]}
        match = re.fullmatch(r'/api/chats(?:/(\d+)(?:/(messages|cancel|permissions/[\w-]+))?)?', path)
        if not match:
            return super().reply(method, path, data, headers)
        self.requests.append((method, path, data, headers.get('Authorization')))
        chat = self.chats.get(int(match[1])) if match[1] else None
        action = match[2]
        if match[1] and not chat:
            return 404, {'error': 'There is no such chat.'}
        if method == 'GET' and chat and not action:
            return 200, self.snapshot(chat)
        if method != 'POST' or (chat and not action) or (not chat and action):
            self.unexpected.append((method, path))
            return 405, {'error': 'There is no such operation for this method.'}
        if headers.get('X-Agents-Request') != 'chat' or headers.get('Sec-Fetch-Site') not in (None, 'same-origin'):
            return 403, {'error': 'Open Agents directly to chat.'}
        if not chat:
            return 200, Stream(self.start(data))
        if action == 'cancel':
            return 200, {'chat': self.cancel(chat)}
        if chat['working'] and action == 'messages':
            return 409, {'error': 'The agent is still working. Stop it first.'}
        if action == 'messages':
            return 200, Stream(self.turn(chat, data['text']))
        request_id = action.split('/', 1)[1]
        return 200, Stream(self.answer(chat, request_id, data['option']))

    def wait(self, chat, seconds):
        stop = self.stopped.setdefault(chat['id'], Event())
        return stop.wait(seconds)

    def start(self, data):
        text = data['text'].strip()
        chat_id = self.next_chat
        self.next_chat += 1
        line = next((part.strip() for part in text.splitlines() if part.strip()), '')
        chat = {'id': chat_id, 'title': line[:48].strip() or 'New chat', 'agent': data['agent'],
                'updated': _iso(datetime.now(timezone.utc)), 'working': True, 'items': []}
        self.chats[chat_id] = chat
        yield {'chat': self.summary(chat)}
        yield from self.turn(chat, text)

    def turn(self, chat, text):
        self.stopped[chat['id']] = Event()
        chat['working'] = True
        chat['updated'] = _iso(datetime.now(timezone.utc))
        user = {'id': f'u{len(chat["items"]) + 1}', 'kind': 'user', 'text': text}
        chat['items'].append(user)
        yield {'item': user, 'working': True}
        reply = {'id': f'a{len(chat["items"]) + 1}', 'kind': 'agent', 'text': ''}
        chat['items'].append(reply)
        yield {'item': dict(reply)}
        words = (SUMMARY.split(' ') * 20) if text.startswith('Keep going') else 'Done. I’ve read it and noted two changes.'.split(' ')
        for index, word in enumerate(words):
            if self.wait(chat, self.delay * (6 if text.startswith('Keep going') else 1)):
                return
            delta = ('' if index == 0 else ' ') + word
            reply['text'] += delta
            yield {'text': {'id': reply['id'], 'delta': delta}}
        chat['working'] = False
        yield {'working': False}

    def answer(self, chat, request_id, option):
        request = next(item for item in chat['items'] if item['id'] == request_id)
        assert option in {entry['id'] for entry in request['options']}, option
        request['chosen'] = option
        self.stopped[chat['id']] = Event()
        yield {'item': dict(request)}
        plan = next(item for item in chat['items'] if item['kind'] == 'plan')
        if option == 'reject':
            note = {'id': 'n1', 'kind': 'note', 'text': 'The agent stopped: it can’t continue without reading the draft.'}
            chat['items'].append(note)
            chat['working'] = False
            yield {'item': note, 'working': False}
            return
        tool = {'id': 't1', 'kind': 'tool', 'title': 'Read docs/release-notes.md'}
        chat['items'].append(tool)
        yield {'item': tool}
        plan['steps'][1]['state'], plan['steps'][2]['state'] = 'done', 'active'
        yield {'item': json.loads(json.dumps(plan))}
        reply = {'id': 'a2', 'kind': 'agent', 'text': ''}
        chat['items'].append(reply)
        yield {'item': dict(reply)}
        for index, word in enumerate(SUMMARY.split(' ')):
            if self.wait(chat, self.delay):
                return
            delta = ('' if index == 0 else ' ') + word
            reply['text'] += delta
            yield {'text': {'id': 'a2', 'delta': delta}}
        plan['steps'][2]['state'] = 'done'
        chat['working'] = False
        yield {'item': json.loads(json.dumps(plan)), 'working': False}

    def cancel(self, chat):
        self.stopped.setdefault(chat['id'], Event()).set()
        if chat['working']:
            for item in chat['items']:
                if item['kind'] == 'permission' and not item['chosen']:
                    item['chosen'] = 'stopped'
            chat['items'].append({'id': f'n{len(chat["items"]) + 1}', 'kind': 'note', 'text': 'You stopped the agent.'})
            chat['working'] = False
        return self.snapshot(chat)
