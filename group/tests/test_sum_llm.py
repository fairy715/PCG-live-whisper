"""集團版 0.11.0：會議紀錄另外用一台大模型（translate_meeting.py 的掛鉤）。

兩台假的伺服器（都在這台電腦上、不連外）：一台當主要的大模型（翻譯）、一台當會議紀錄用的。
  - 兩把金鑰各送各的，不會送錯台；會議紀錄那一台沒填金鑰就不帶
  - 路徑各照各的類型（主要那台是 Open WebUI、會議紀錄那台是外部 AI 服務）
  - 沒設、本機模式、跟主要那台同一個位址：當作沒有另外設
  - 即時紀要問會議紀錄那一台；那一台連不上就照舊問主要那一台
執行（在專案根目錄）：
    python3 -m unittest group/tests/test_sum_llm.py -v
"""
import json
import os
import socket
import sys
import threading
import types
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, ROOT)
for _name in ("ctranslate2", "sentencepiece"):
    sys.modules.setdefault(_name, types.ModuleType(_name))
sys.argv = [sys.argv[0]]

import translate_meeting as t  # noqa: E402


def make_server(name, seen):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self, obj, ctype="application/json"):
            data = obj if isinstance(obj, bytes) else json.dumps(obj, ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            seen.append({"path": self.path, "auth": self.headers.get("Authorization")})
            self._send({"data": [{"id": f"{name}-model"}]})

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            seen.append({"path": self.path, "auth": self.headers.get("Authorization"), "model": body.get("model")})
            text = f"{name} 回答"
            if body.get("stream"):
                chunks = [{"choices": [{"delta": {"content": text}, "finish_reason": None}]},
                          {"choices": [{"delta": {}, "finish_reason": "stop"}]}]
                data = "".join("data: " + json.dumps(c, ensure_ascii=False) + "\n\n" for c in chunks) + "data: [DONE]\n\n"
                self._send(data.encode("utf-8"), "text/event-stream")
            else:
                self._send({"choices": [{"message": {"content": text}, "finish_reason": "stop"}]})

    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


class SumLlm(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.main_seen, cls.sum_seen = [], []
        cls.main, cls.sum = make_server("main", cls.main_seen), make_server("sum", cls.sum_seen)
        cls.mp, cls.sp = cls.main.server_address[1], cls.sum.server_address[1]

    @classmethod
    def tearDownClass(cls):
        cls.main.shutdown()
        cls.sum.shutdown()

    def setUp(self):
        self.cfg = {"llm_host": "127.0.0.1", "llm_port": self.mp, "llm_url": f"http://127.0.0.1:{self.mp}",
                    "llm_api_style": "openwebui", "llm_api_key": "MAIN-KEY",
                    "sum_llm_url": f"http://127.0.0.1:{self.sp}/openai/v1", "sum_llm_api_style": "openai",
                    "sum_llm_api_key": "SUM-KEY", "pcg_simple": {"backend": "server"}}
        self.old = (t.load_config, dict(t._LLM_EP), dict(t._LLM_EP_RAW), t._pcg_llm_base)
        t.load_config = lambda: self.cfg
        for k in ("JTLW_LLM_API_KEY", "JTLW_LLM_API_STYLE", "JTLW_SUM_LLM_URL", "JTLW_SUM_LLM_API_STYLE", "JTLW_SUM_LLM_API_KEY"):
            os.environ.pop(k, None)
        t._PCG_SUM_EP.clear()
        t._parse_llm_host(self.cfg["llm_url"])                  # 主程式啟動時會先解析主要那一台
        del self.main_seen[:], self.sum_seen[:]

    def tearDown(self):
        t.load_config, ep, raw, t._pcg_llm_base = self.old
        t._LLM_EP.clear(), t._LLM_EP.update(ep), t._LLM_EP_RAW.clear(), t._LLM_EP_RAW.update(raw)
        t._PCG_SUM_EP.clear()

    def test_each_server_gets_its_own_key_and_paths(self):
        self.assertEqual(t._pcg_sum_llm(), ("127.0.0.1", self.sp))
        self.assertEqual(t._pcg_sum_target("127.0.0.1", self.mp, "openai"), ("127.0.0.1", self.sp, "openai", True))
        self.assertEqual(t.call_ollama_raw("整理", "qwen", "127.0.0.1", self.sp, timeout=10, server_type="openai"), "sum 回答")
        self.assertEqual(t.call_ollama_raw("翻譯", "lite", "127.0.0.1", self.mp, timeout=10, server_type="openai"), "main 回答")
        self.assertEqual(t._llm_list_models("127.0.0.1", self.sp, "openai"), ["sum-model"])
        self.assertTrue(self.sum_seen and self.main_seen)
        self.assertEqual({r["auth"] for r in self.sum_seen}, {"Bearer SUM-KEY"})         # 主要那台的金鑰沒有送到這裡
        self.assertEqual({r["auth"] for r in self.main_seen}, {"Bearer MAIN-KEY"})
        self.assertEqual({r["path"] for r in self.sum_seen}, {"/openai/v1/models", "/openai/v1/chat/completions"})
        self.assertEqual({r["path"] for r in self.main_seen}, {"/api/chat/completions"})   # Open WebUI 的路徑
        self.assertEqual([r["model"] for r in self.sum_seen if r.get("model")], ["qwen"])

    def test_no_key_for_the_minutes_server_means_no_key_at_all(self):
        self.cfg["sum_llm_api_key"] = ""
        t._pcg_sum_llm()
        t.call_ollama_raw("整理", "qwen", "127.0.0.1", self.sp, timeout=10, server_type="openai")
        self.assertEqual({r["auth"] for r in self.sum_seen}, {None})                     # 不會拿主要那台的金鑰來補

    def test_not_configured(self):
        for change in ({"sum_llm_url": ""}, {"pcg_simple": {"backend": "local"}}, {"sum_llm_url": "ftp://x"},
                       {"sum_llm_url": f"http://127.0.0.1:{self.mp}/v1"}):                 # 跟主要那台同一個位址
            cfg = dict(self.cfg, **change)
            t.load_config = lambda cfg=cfg: cfg
            t._PCG_SUM_EP.clear()
            self.assertIsNone(t._pcg_sum_llm(), change)
            self.assertEqual(t._pcg_sum_target("127.0.0.1", self.mp, "openai"), ("127.0.0.1", self.mp, "openai", False))
            self.assertEqual(t._pcg_ep_style("127.0.0.1", self.mp), "openwebui")
            self.assertEqual(t._llm_url("127.0.0.1", self.mp, "/v1/models"), f"http://127.0.0.1:{self.mp}/api/models")
            self.assertEqual(t._pcg_ep_key(f"http://127.0.0.1:{self.mp}/api/models"), "MAIN-KEY")

    def test_unreachable_minutes_server_is_not_replaced_by_the_main_one(self):
        self.cfg["sum_llm_url"] = f"http://127.0.0.1:{free_port()}/v1"
        host, port, kind, alt = t._pcg_sum_target("127.0.0.1", self.mp, "openai")
        self.assertEqual((host, kind, alt), ("127.0.0.1", None, True))
        self.assertNotEqual(port, self.mp)
        self.assertEqual(self.main_seen, [])

    def test_live_notes_ask_the_minutes_server(self):
        desk = t._PcgReply.__new__(t._PcgReply)
        t._pcg_llm_base = lambda: types.SimpleNamespace(model="lite", host="127.0.0.1", port=self.mp, server_type="openai")
        ev = desk.llm(1, "整理一下", "qwen", True)
        self.assertEqual((ev["ok"], ev["text"]), (True, "sum 回答"))
        self.assertEqual([r["model"] for r in self.sum_seen if r.get("model")], ["qwen"])
        self.assertEqual(self.main_seen, [])
        ev = desk.llm(2, "整理一下", "lite", False)             # 沒有另外設的寫法：照舊問主要那一台
        self.assertEqual(ev["text"], "main 回答")

    def test_live_notes_fall_back_to_the_main_server(self):
        self.cfg["sum_llm_url"] = f"http://127.0.0.1:{free_port()}/v1"
        desk = t._PcgReply.__new__(t._PcgReply)
        t._pcg_llm_base = lambda: types.SimpleNamespace(model="lite", host="127.0.0.1", port=self.mp, server_type="openai")
        ev = desk.llm(1, "整理一下", "qwen", True)
        self.assertEqual((ev["ok"], ev["text"]), (True, "main 回答"))
        self.assertEqual([r["model"] for r in self.main_seen if r.get("model")], ["lite"])     # 用翻譯的模型，不是那台沒有的 qwen
        self.assertEqual({r["auth"] for r in self.main_seen}, {"Bearer MAIN-KEY"})


if __name__ == "__main__":
    unittest.main()
