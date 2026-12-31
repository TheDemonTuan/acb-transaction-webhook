"""Stands in for the edge's HAProxy in the deployment rehearsal: the slot named in the route file gets
the requests, port 8082 answers the deploy's probe, port 8080 the public host. The real routes,
limits and headers are tested where they live (vps-deploy, tests/integration/edge/edge_proxy.py)."""
import http.client
import http.server
import re
import sys
import threading

CALLBACKS = re.compile(r'/api/integrations/(payos/webhook|sepay/(telegram|webhook))$')


class Handler(http.server.BaseHTTPRequestHandler):
    def forward(self):
        path = self.path.partition('?')[0]
        if self.server.server_port == 8082:
            allowed = path == '/readyz'
        else:
            allowed = path.startswith('/api/public/v1/') or self.command == 'POST' and CALLBACKS.match(path)
        body = self.rfile.read(int(self.headers.get('Content-Length', 0)))
        if not allowed:
            return self.reply(403)
        try:
            with open(sys.argv[1], encoding='ascii') as stream:
                slot = re.fullmatch(r'acb_slot: ([a-z]+)\n', stream.read())[1]
            origin = http.client.HTTPConnection(f'acb-web-{slot}', 8090, timeout=5)
            origin.request(self.command, self.path, body, dict(self.headers))
            answer = origin.getresponse()
            return self.reply(answer.status, answer.getheaders(), answer.read())
        except (OSError, TypeError, http.client.HTTPException):
            return self.reply(503)

    do_GET = do_POST = forward

    def reply(self, status, headers=(), body=b''):
        self.send_response(status)
        for name, value in headers:
            if name.lower() not in ('connection', 'transfer-encoding', 'content-length', 'server', 'date'):
                # A folded header must stay one header.
                self.send_header(name.replace('\n', ''), value.replace('\n', ''))
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_args):
        pass


probe = http.server.ThreadingHTTPServer(('127.0.0.1', 8082), Handler)
threading.Thread(target=probe.serve_forever, daemon=True).start()
http.server.ThreadingHTTPServer(('127.0.0.1', 8080), Handler).serve_forever()
