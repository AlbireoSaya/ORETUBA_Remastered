"""Exercise the worker in two real headless Godot processes, using only loopback HTTPS."""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
import shutil
import ssl
import subprocess
import tempfile
import threading
import time

TOOLS = Path(__file__).resolve().parent
DATA = bytes(range(251)) * 10001
CDN = 'https://release-assets.githubusercontent.com'
SIGNED = '/github-production-release-asset/123/blob?x=%2B%2F&sig=A%3D+B'
SEGMENT = 'Wingless-Android-offline.apk.002'


class Handler(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def log_message(self, *args):
        pass

    def handle(self):
        try:
            super().handle()
        except ConnectionResetError:
            # A cancelled request or a rejected response may reset a
            # keep-alive connection while the fixture awaits another GET.
            self.close_connection = True

    def respond(self, code, headers, body=b''):
        self.send_response(code)
        for key, value in headers:
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        name = self.path.split('/')[-1]
        resume = self.headers.get('Range')
        self.server.requests.append((self.path, resume))
        if self.headers.get('Accept-Encoding') != 'identity':
            return self.send_error(400)
        if name in (SEGMENT, 'redirect-http', 'redirect-host', 'redirect-loop', 'tls'):
            location = {
                SEGMENT: CDN + SIGNED,
                'redirect-http': 'http://release-assets.githubusercontent.com/insecure',
                'redirect-host': CDN + '.example.com/unsafe',
                'redirect-loop': 'https://github.com' + self.path,
                'tls': 'https://objects.githubusercontent.com/mismatch',
            }[name]
            return self.respond(302, [('Location', location), ('Content-Length', '0')])
        if name == 'slow-headers':
            time.sleep(1.5)
            self.close_connection = True
            return
        if name == 'missing' or name == 'offline':
            return self.send_error(404)
        if (name == 'resume' and not resume) or (name == 'fresh' and resume):
            return self.send_error(416)
        start = int(resume[6:-1]) if resume and not name.startswith('ignore') else 0
        size = len(DATA)
        headers = [('Content-Length', str(size - start + (name == 'wrong-length')))]
        if start:
            headers.append(('content-range', f'bytes {start + (name == "wrong-start")}-{size - 1}/'
                                             f'{size + (name == "wrong-total")}'))
        if name == 'duplicate':
            headers.append(headers[0])
        if name == 'encoding':
            headers.append(('Content-Encoding', 'gzip'))
        if name == 'chunked':
            return self.respond(206, [headers[1], ('Transfer-Encoding', 'chunked')], b'0\r\n\r\n')
        if name in ('interrupted', 'slow-body', 'ignore-then-stall'):
            self.respond(206 if start else 200, headers, DATA[start:start + 65521])
            if name != 'interrupted':
                time.sleep(1.5)
            self.close_connection = True
            return
        try:
            self.respond(206 if start else 200, headers, DATA[start:])
        except (ConnectionError, ssl.SSLError):
            pass  # Cancellation or rejected headers.


def stage(out, port):
    (out / 'ports').mkdir()
    shutil.copyfile(TOOLS / 'test_android_fetch.gd', out / 'test.gd')
    (out / 'fixture.bin').write_bytes(DATA)
    (out / 'linked').symlink_to(out / 'fixture.bin')
    (out / 'linked-dir').symlink_to(out, target_is_directory=True)
    (out / 'project.godot').write_text('config_version=5\n[application]\nconfig/name="FetchTest"\n'
                                     '[network]\ntls/certificate_bundle_override="res://local.crt"\n')
    # Redirect only the TCP endpoint in the disposable copy. Validate the original
    # TLS host names against our temporary certificate, including a negative case.
    text = (TOOLS / 'ports/android_fetch.gd').read_text(encoding='utf-8')
    for old, new in [
        ('client.connect_to_host(host, 443, TLSOptions.client())',
         f'client.connect_to_host("127.0.0.1", {port}, TLSOptions.client(null, host))'),
        ('CONNECT_MS := 20000', 'CONNECT_MS := 500'),
        ('IDLE_MS := 30000', 'IDLE_MS := 500'),
    ]:
        if text.count(old) != 1:
            raise ValueError('Unexpected download source: ' + old)
        text = text.replace(old, new)
    (out / 'ports/android_fetch.gd').write_text(text, encoding='utf-8')


def run(out, godot, server):
    stage(out, server.server_port)
    env = {**os.environ, 'HOME': str(out), 'XDG_DATA_HOME': str(out / 'data'),
           'XDG_CONFIG_HOME': str(out / 'config'), 'XDG_CACHE_HOME': str(out / 'cache')}
    for mode in ['pause', 'resume']:
        result = subprocess.run([godot, '--headless', '--path', out, '--script', 'test.gd', '--', mode],
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=30, env=env)
        output = result.stdout.decode('utf-8', 'replace')
        # The host-name mismatch intentionally produces a Godot TLS error.
        errors = [line for line in output.splitlines() if 'ERROR:' in line
                  and not (mode == 'resume' and line.startswith('ERROR: TLS handshake error:'))]
        marker = 'PASS android_fetch ' + mode
        if result.returncode or errors or marker not in output:
            raise RuntimeError('Android download test failed\n' + output)
        print(marker)
    requests = server.requests
    paths = [path.split('/')[-1] for path, _ in requests]
    if (paths.count(SEGMENT) != 2 or requests[1] != (SIGNED, None)
            or not requests[2][1] or requests[3] != (SIGNED, requests[2][1])
            or paths.count('redirect-loop') != 5 or paths.count('slow-headers') != 2
            or 'ignore-then-stall' not in paths or 'offline' in paths
            or any(name in paths for name in ('unsafe', 'insecure', 'mismatch'))):
        raise AssertionError(requests)
    print('PASS loopback HTTPS, certificate mismatch rejection, signed redirects and Range')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--godot', default='godot')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='android-fetch-') as temp:
        out = Path(temp)
        subprocess.run(['openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-days', '1',
                        '-subj', '/CN=github.com', '-addext',
                        'subjectAltName=DNS:github.com,DNS:release-assets.githubusercontent.com',
                        '-keyout', out / 'local.key', '-out', out / 'local.crt'],
                       check=True, stderr=subprocess.PIPE)
        tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        tls.load_cert_chain(out / 'local.crt', out / 'local.key')
        with ThreadingHTTPServer(('127.0.0.1', 0), Handler) as server:
            server.socket = tls.wrap_socket(server.socket, server_side=True)
            server.requests = []
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                run(out, args.godot, server)
            finally:
                server.shutdown()
                thread.join()


if __name__ == '__main__':
    main()
