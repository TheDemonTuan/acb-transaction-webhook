#!/usr/bin/env python3
"""Isolated HTTPS ingress: Access's login redirect, and the payment callbacks through the edge's stand-in."""
import http.server
import ssl
import subprocess
import sys


class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.proxy('GET')

    def do_POST(self):
        self.proxy('POST')

    def proxy(self, method):
        host = self.headers.get('Host')
        if host == 'bank.tuannguyenviet.site' or (host == 'transactions.tuannguyenviet.site'
                                                 and not self.path.startswith('/api/integrations/')):
            self.send_response(302)
            self.send_header('Location', 'https://thedemontuan.cloudflareaccess.com/cdn-cgi/access/login/fixture')
            self.send_header('Content-Length', '0')
            self.end_headers()
            return
        if host != 'transactions.tuannguyenviet.site':
            self.send_error(404)
            return
        length = int(self.headers.get('Content-Length', '0'))
        if length < 0 or length > 65536:
            self.send_error(413)
            return
        request_body = self.rfile.read(length)
        payload_args = ['-X', method]
        if method == 'POST':
            payload_args += ['-H', 'Content-Type: application/json', '--data-binary', '@-']
        try:
            response = subprocess.run([
                'docker', 'run', '--rm', '-i', '--network', 'container:edge-haproxy',
                'curlimages/curl:8.12.1', '--silent', '--show-error', '--include',
                '--max-time', '5', '-H', 'Host: transactions.tuannguyenviet.site',
                '-H', 'Accept-Encoding: identity', *payload_args,
                'http://127.0.0.1:8080' + self.path,
            ], input=request_body, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=15)
            if response.returncode:
                raise ValueError('origin request failed')
            head, body = response.stdout.split(b'\r\n\r\n', 1)
            lines = head.decode('iso-8859-1').split('\r\n')
            status = int(lines[0].split(' ', 2)[1])
            headers = [line.split(':', 1) for line in lines[1:] if ':' in line]
        except (subprocess.TimeoutExpired, ValueError, IndexError):
            self.send_error(502)
            return
        self.send_response(status)
        for name, value in headers:
            if name.lower() not in {'connection', 'transfer-encoding', 'content-length', 'server', 'date'}:
                self.send_header(name, value.strip())
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_args):
        pass


server = http.server.ThreadingHTTPServer(('127.0.0.1', int(sys.argv[3])), Handler)
context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
context.minimum_version = ssl.TLSVersion.TLSv1_2
context.load_cert_chain(sys.argv[1], sys.argv[2])
server.socket = context.wrap_socket(server.socket, server_side=True)
server.serve_forever()
