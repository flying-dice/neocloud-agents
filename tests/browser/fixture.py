"""Serve the extracted Agents assets at NeoCloud's app mount."""

from contextlib import contextmanager
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import re
from threading import Thread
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
                status, result = api.reply(self.command, path.removeprefix(MOUNT), data, self.headers.get("Authorization"))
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


CODE = 'aB1c' * 16
WRONG_CODE = 'b2' * 32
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
        self.session_state = None
        self.next_id = 1

    def reply(self, method, path, data, authorization):
        authorized = authorization == f'Bearer {CODE}'
        self.requests.append((method, path, data, authorized, authorization is not None))
        if path == '/api/agents' and method in ('GET', 'POST'):
            agent_id = None
        elif (match := re.fullmatch(r'/api/agents/(\d+)', path)) and method in ('PUT', 'DELETE'):
            agent_id = int(match[1])
        elif path == '/api/health' and method == 'GET':
            return 200, {'status': 'ok', 'readiness': 'partial', 'providers': PROVIDERS}
        else:
            self.unexpected.append((method, path))
            return 404, {'error': 'There is no such operation.'}
        if self.session_state == 'unconfigured':
            return 503, {'error': 'Session service unavailable.'}
        if not authorized and self.session_state != 'tailnet':
            return 401, {'error': 'Enter the application access code.'}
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
