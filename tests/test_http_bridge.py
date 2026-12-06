import json
import threading
import unittest
from urllib.request import Request, urlopen
from http.server import ThreadingHTTPServer
from royal_ai.http_bridge import make_handler, Bridge

class BridgeTests(unittest.TestCase):
    def test_status_is_loopback_service_and_disarmed(self):
        bridge=Bridge()
        server=ThreadingHTTPServer(("127.0.0.1",0),make_handler(bridge))
        thread=threading.Thread(target=server.serve_forever,daemon=True)
        thread.start()
        try:
            with urlopen(f"http://127.0.0.1:{server.server_port}/status") as response:
                payload=json.loads(response.read())
            self.assertTrue(payload["ready"])
            self.assertFalse(payload["armed"])
        finally:
            server.shutdown()
            server.server_close()

if __name__ == "__main__": unittest.main()
