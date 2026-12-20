import json
import tempfile
import threading
import unittest
from pathlib import Path
from http.server import ThreadingHTTPServer
from urllib.request import urlopen, Request
from urllib.error import HTTPError
from circulation import Circulation
from app import handler_for


class WebTests(unittest.TestCase):
    def test_local_api_workflow(self):
        with tempfile.TemporaryDirectory() as temp:
            library=Circulation(Path(temp)/"demo.sqlite3")
            library.seed_demo()
            server=ThreadingHTTPServer(("127.0.0.1",0),handler_for(library))
            thread=threading.Thread(target=server.serve_forever,daemon=True)
            thread.start()
            base=f"http://127.0.0.1:{server.server_port}"
            def post(path,payload):
                req=Request(base+"/api/"+path,data=json.dumps(payload).encode(),
                            headers={"Content-Type":"application/json"})
                with urlopen(req,timeout=5) as response:
                    return json.load(response)["result"]
            try:
                for route in ["/","/app.js","/style.css"]:
                    with urlopen(base+route,timeout=5) as response:
                        self.assertEqual(response.status,200)
                with urlopen(base+"/api/state",timeout=5) as response:
                    state=json.load(response)
                late=next(l for l in state["loans"] if l["late_days"])
                self.assertEqual(post("return",{"loan_id":late["id"]})["fine_cents"],250)
                with urlopen(base+"/api/state",timeout=5) as response:
                    hold=json.load(response)["holds"][0]
                self.assertTrue(hold["ready"])
                post("checkout",{"title_id":hold["title_id"],"member_id":hold["member_id"]})
                with self.assertRaises(HTTPError) as err:
                    post("checkout",{"title_id":999,"member_id":hold["member_id"]})
                self.assertEqual(err.exception.code,400)
                post("settle",{"loan_id":late["id"]})
            finally:
                server.shutdown()
                server.server_close()
                thread.join(timeout=5)
