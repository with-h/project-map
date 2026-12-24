import json
import threading
import unittest
from http.server import ThreadingHTTPServer
from urllib.request import urlopen
from urllib.error import HTTPError
import standalone as app


class Standalone(unittest.TestCase):
    def test_select_does_not_change_active(self):
        active = app.active_name()
        name, data = app.choose_map('creative-example')
        self.assertEqual(name, 'creative-example')
        self.assertEqual(data, app.MAPS / name)
        self.assertEqual(app.active_name(), active)
        with self.assertRaises(ValueError):
            app.choose_map('../data')

    def test_http_without_sdk(self):
        name, data = app.choose_map('creative-example')
        with ThreadingHTTPServer(('127.0.0.1', 0), app.handler_for(name, data)) as server:
            worker = threading.Thread(target=server.serve_forever, daemon=True)
            worker.start()
            base = f'http://127.0.0.1:{server.server_port}'
            try:
                with urlopen(base + '/map.html') as res:
                    self.assertNotIn(app.BRIDGE, res.read().decode())
                with urlopen(base + '/plugin-location.json') as res:
                    info = json.load(res)
                    self.assertEqual(info['active_name'], name)
                    self.assertEqual(info['active_data'], str(data))
                with urlopen(base + '/data/layers.json') as res:
                    self.assertEqual(res.read(), (data / 'layers.json').read_bytes())
                for path in ('/maps/', '/data/%2e%2e/map.html', '/standalone.py'):
                    with self.assertRaises(HTTPError) as err:
                        urlopen(base + path)
                    self.assertEqual(err.exception.code, 404)
            finally:
                server.shutdown()
                worker.join()
