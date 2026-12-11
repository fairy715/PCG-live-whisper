"""語音辨識 API 接 Google（group/asr_google.py，0.10.0）。

Google 的伺服器在測試裡是假的：HTTP 用替身、WebSocket 在本機開一個照同樣規則回話的小伺服器。
欄位名稱照 Google 官方 SDK 的原始碼；真的 Google 會不會照這樣回，要用真的金鑰跑過才算數。
"""
import base64
import io
import json
import re
import threading
import time
import unittest
from urllib import error as uerr

import numpy as np

from group import asr_api, asr_google

G = "https://generativelanguage.googleapis.com/v1beta"
WAV = asr_api.wav_bytes(np.zeros(16000, np.float32))          # 1 秒


class Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def opener_of(replies, seen):
    """replies：依序回的東西（dict＝200 的 JSON；(狀態碼, dict)＝錯誤）"""
    def opener(req, timeout=0):
        seen.append(req)
        r = replies.pop(0)
        if isinstance(r, tuple):
            raise uerr.HTTPError(req.full_url, r[0], "x", {}, io.BytesIO(json.dumps(r[1]).encode()))
        return Resp(json.dumps(r).encode())
    return opener


class Basics(unittest.TestCase):
    def test_which_urls_are_google(self):
        self.assertTrue(asr_google.is_google(G))
        self.assertTrue(asr_google.is_google(G + "/openai/"))
        for u in ("https://api.openai.com/v1", "https://generativelanguage.googleapis.com.evil.example/v1", "", None,
                  "https://llm-gateway.example/v1"):
            self.assertFalse(asr_google.is_google(u), u)

    def test_kind_and_names(self):
        self.assertEqual(asr_google.kind("gemini-3.5-transcribe"), "rest")
        self.assertEqual(asr_google.kind("gemini-3.5-transcribe-live"), "live")
        self.assertEqual(asr_google.kind("gemini-3.5-live-translate-preview"), "translate")
        self.assertEqual(asr_google.kind("models/gemini-4-live-translate"), "translate")
        self.assertEqual(asr_google.model_name("../../x"), asr_google.DEFAULT_MODEL)      # 奇怪的名稱不會拼進網址或訊息
        self.assertEqual(asr_google.model_name(""), "gemini-3.5-transcribe-live")           # 預設（2026-12-11）
        self.assertEqual(asr_api.default_model(G), "gemini-3.5-transcribe-live")
        self.assertEqual(asr_api.scope(G), "external")                                    # 聲音會送出公司
        self.assertEqual(asr_api.scope(G, internal=True), "external")                     # 勾了「公司內部的服務」也一樣

    def test_vocabulary(self):
        self.assertEqual(asr_google.vocabulary("寶成、MES，IPQC, Sukabumi\n寶成"), ["寶成", "MES", "IPQC", "Sukabumi"])
        self.assertEqual(asr_google.vocabulary(""), [])
        self.assertEqual(len(asr_google.vocabulary("、".join(f"詞{i}" for i in range(500)))), asr_google.VOCAB_MAX)


class Rest(unittest.TestCase):
    def setUp(self):
        asr_google._no_hints.clear()
        self.cfg = {"url": G + "/openai", "model": "gemini-3.5-transcribe", "key": "KEY-1"}

    def test_request_and_reply(self):
        seen = []
        out = asr_api.post(self.cfg, WAV, "zh", "寶成、MES", opener=opener_of([{"status": "completed", "output_text": " 訂單星期五出貨 "}], seen))
        self.assertEqual(out, {"text": "訂單星期五出貨"})
        req = seen[0]
        self.assertEqual(req.full_url, "https://generativelanguage.googleapis.com/v1beta/interactions")
        self.assertEqual(req.get_header("X-goog-api-key"), "KEY-1")
        self.assertIsNone(req.get_header("Authorization"))
        self.assertNotIn("KEY-1", req.full_url)                                           # 金鑰不放在網址裡
        body = json.loads(req.data)
        self.assertEqual(body["model"], "gemini-3.5-transcribe")
        self.assertIs(body["store"], False)                                               # 請 Google 不要保存
        self.assertEqual(body["input"][0]["type"], "audio")
        self.assertEqual(body["input"][0]["mime_type"], "audio/wav")
        self.assertEqual(base64.b64decode(body["input"][0]["data"]), WAV)
        self.assertEqual(body["generation_config"]["transcription_config"],
                         {"language_codes": ["zh"], "custom_vocabulary": ["寶成", "MES"]})

    def test_reply_in_steps(self):
        data = {"status": "completed", "steps": [{"type": "thought", "content": [{"type": "text", "text": "x"}]},
                                                 {"type": "model_output", "content": [{"type": "text", "text": "Halo "},
                                                                                      {"type": "audio", "data": "…"},
                                                                                      {"type": "text", "text": "semua"}]}]}
        self.assertEqual(asr_google.rest_text({"steps": data["steps"][1:]}), "Halo semua")
        self.assertEqual(asr_google.rest_text({}), "")
        self.assertEqual(asr_google.rest_text({"output_text": ""}), "")                   # 沒有人說話

    def test_no_language_no_config(self):
        seen = []
        asr_api.post(self.cfg, WAV, "nan", None, opener=opener_of([{"output_text": "x"}], seen))
        self.assertNotIn("generation_config", json.loads(seen[0].data))                   # 台語沒有代碼：交給模型判斷

    def test_hints_rejected_once_then_remembered(self):
        seen = []
        bad = (400, {"error": {"code": 400, "message": "Unknown name custom_vocabulary", "status": "INVALID_ARGUMENT"}})
        op = opener_of([bad, {"output_text": "好"}, {"output_text": "好的"}], seen)
        self.assertEqual(asr_api.post(self.cfg, WAV, "zh", "寶成", opener=op)["text"], "好")
        self.assertEqual(asr_api.post(self.cfg, WAV, "zh", "寶成", opener=op)["text"], "好的")
        bodies = [json.loads(r.data) for r in seen]
        self.assertEqual(["generation_config" in b for b in bodies], [True, False, False])

    def test_errors(self):
        with self.assertRaises(asr_api.ApiError) as cm:
            asr_api.post(self.cfg, WAV, None, None, opener=opener_of(
                [(429, {"error": {"code": 429, "message": "Quota exceeded", "status": "RESOURCE_EXHAUSTED",
                                  "details": [{"@type": "x"}, {"retryDelay": "23s"}]}})], []))
        self.assertTrue(cm.exception.limited)
        self.assertEqual(cm.exception.retry_after, 23.0)
        with self.assertRaises(asr_api.ApiError) as cm:                                    # 沒帶提示的 400 不重試
            asr_api.post(self.cfg, WAV, None, None, opener=opener_of(
                [(400, {"error": {"code": 400, "message": "Unsupported audio", "status": "INVALID_ARGUMENT"}})], []))
        self.assertEqual((cm.exception.status, cm.exception.message), (400, "Unsupported audio"))
        # 金鑰不對：Google 真的回的樣子（2026-12-10 實際打到的）——狀態碼 400、外面包一層陣列。要當成「金鑰不對」（401）
        real = [{"error": {"code": 400, "message": "API key not valid. Please pass a valid API key.", "status": "INVALID_ARGUMENT",
                           "details": [{"@type": "type.googleapis.com/google.rpc.ErrorInfo", "reason": "API_KEY_INVALID"}]}}]
        seen = []
        with self.assertRaises(asr_api.ApiError) as cm:
            asr_api.post(self.cfg, WAV, "zh", "寶成", opener=opener_of([(400, real)], seen))
        self.assertEqual((cm.exception.status, cm.exception.fatal), (401, True))
        self.assertIn("API key not valid", cm.exception.message)
        self.assertEqual(len(seen), 1)                                                     # 不會當成「提示被拒絕」再送一次
        with self.assertRaises(asr_api.ApiError) as cm:
            asr_api.post(self.cfg, WAV, None, None, opener=opener_of([{"status": "failed", "errors": [{"message": "boom"}]}], []))
        self.assertIn("boom", cm.exception.message)

    def test_connection_test_button(self):
        self.assertEqual(asr_api.test(self.cfg, opener=opener_of([{"output_text": ""}], [])),
                         {"ok": True, "status": 200, "message": ""})
        r = asr_api.test(self.cfg, opener=opener_of([(403, {"error": {"message": "Permission denied"}})], []))
        self.assertEqual((r["ok"], r["status"], r["message"]), (False, 403, "Permission denied"))

    def test_list_models(self):
        seen = []
        models = {"models": [{"name": "models/gemini-4-hydrogen"}, {"name": "models/gemini-3.5-live-translate-preview"},
                             {"name": "models/gemini-3.8-flash-tts"}, {"name": "models/gemini-3.5-transcribe-live"},
                             {"name": "models/gemini-3.5-transcribe"}, {"name": "models/<script>"}, "x", {}]}
        got = asr_api.list_models({"url": G, "key": "K"}, opener=opener_of([models], seen))
        self.assertEqual(got, ["gemini-3.5-transcribe-live", "gemini-3.5-transcribe", "gemini-3.5-live-translate-preview"])
        self.assertEqual(seen[0].full_url, "https://generativelanguage.googleapis.com/v1beta/models?pageSize=1000")
        self.assertEqual(seen[0].get_header("X-goog-api-key"), "K")
        self.assertEqual(asr_api.list_models({"url": G, "key": "K"}, opener=opener_of([(401, {})], [])), [])


class FakeLive:
    """本機的假 Live API：照 Google 的規則收設定、收聲音、回逐字稿"""

    def __init__(self, heard=("訂單", "星期五出貨"), said=("The order ships ", "on Friday"), reject=None, close_reason=None,
                 silent=False, chatter=False, done_only=False, late=None):
        from websockets.sync.server import serve
        self.heard, self.said, self.reject, self.close_reason, self.silent = heard, said, reject, close_reason, silent
        self.chatter, self.done_only, self.late = chatter, done_only, late
        self.setups, self.keys, self.audio, self.paths = [], [], [], []
        self.srv = serve(self._handle, "127.0.0.1", 0)
        self.port = self.srv.socket.getsockname()[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def close(self):
        self.srv.shutdown()

    def _handle(self, ws):
        self.keys.append(ws.request.headers.get("x-goog-api-key"))
        self.paths.append(ws.request.path)
        setup = json.loads(ws.recv())
        self.setups.append(setup)
        if self.close_reason:
            ws.close(1008, self.close_reason)
            return
        if self.reject and self.reject in json.dumps(setup):
            ws.close(1007, "Request contains an invalid argument.")
            return
        ws.send(json.dumps({"setupComplete": {}}).encode())                # Google 用二進位的框送 JSON
        got = b""
        while True:
            msg = json.loads(ws.recv())
            ri = msg.get("realtimeInput") or {}
            if "audio" in ri:
                assert ri["audio"]["mimeType"] == "audio/pcm;rate=16000"
                got += base64.b64decode(ri["audio"]["data"])
            if ri.get("audioStreamEnd"):
                break
        self.audio.append(got)
        if self.silent:
            try:
                ws.recv(timeout=5)
            except Exception:  # noqa: BLE001
                pass
            return
        if self.late is not None:              # 真的 Transcribe Live：先一直給暫時的字，定稿很晚才來（或不來）
            try:
                for i in range(8):
                    ws.send(json.dumps({"serverContent": {"interimInputTranscription": {"text": "我最愛 是那個 ISM"}}}))
                    time.sleep(0.2)
                if self.late:
                    ws.send(json.dumps({"serverContent": {"inputTranscription": {"text": self.late}}}))
                    ws.send(json.dumps({"serverContent": {"generationComplete": True}}))
                ws.recv(timeout=8)
            except Exception:  # noqa: BLE001
                pass
            return
        translate = "translationConfig" in setup["setup"].get("generationConfig", {})
        for t in self.heard:
            ws.send(json.dumps({"serverContent": {"interimInputTranscription": {"text": "…"}}}))
            ws.send(json.dumps({"serverContent": {"inputTranscription": {"text": t}}}))
        if translate:
            ws.send(json.dumps({"serverContent": {"modelTurn": {"parts": [{"inlineData": {"mimeType": "audio/pcm", "data": "AAAA"}}]}}}))
            for t in self.said:
                ws.send(json.dumps({"serverContent": {"outputTranscription": {"text": t}}}))
        if self.done_only:                     # 真的 Transcribe Live：說「這一段辨識完了」，但不說「這一輪結束」
            ws.send(json.dumps({"serverContent": {"generationComplete": True}}))
            try:
                ws.recv(timeout=8)
            except Exception:  # noqa: BLE001
                pass
            return
        if self.chatter:                       # 真的口譯模型：不說「這一輪結束」，翻好的聲音一直送
            try:
                for _ in range(80):
                    ws.send(json.dumps({"serverContent": {"modelTurn": {"parts": [
                        {"inlineData": {"mimeType": "audio/pcm", "data": "AAAA"}}]}}}))
                    time.sleep(0.1)
            except Exception:  # noqa: BLE001
                pass
            return
        ws.send(json.dumps({"serverContent": {"turnComplete": True}, "usageMetadata": {"totalTokenCount": 77}}))
        try:
            ws.recv(timeout=2)
        except Exception:  # noqa: BLE001
            pass


class Live(unittest.TestCase):
    def setUp(self):
        asr_google._no_hints.clear()
        self.old = (asr_google.LIVE_QUIET, asr_google.LIVE_GAP)
        asr_google.LIVE_QUIET, asr_google.LIVE_GAP = 0.6, 0.6
        self.srv = None

    def tearDown(self):
        asr_google.LIVE_QUIET, asr_google.LIVE_GAP = self.old
        if self.srv:
            self.srv.close()

    def cfg(self, model):
        return {"url": f"http://127.0.0.1:{self.srv.port}/v1beta", "model": model, "key": "KEY-2"}

    def test_live_translate_gives_what_was_heard(self):
        self.srv = FakeLive()
        wav = asr_api.wav_bytes(np.ones(16000 * 2, np.float32) * 0.1)                    # 2 秒
        out = asr_google.post(self.cfg("gemini-3.5-live-translate-preview"), wav, "zh", "寶成", timeout=10)
        self.assertEqual(out["text"], "訂單星期五出貨")                                   # 聽到的（辨識結果）
        self.assertEqual(out["translation"], "The order ships on Friday")                # 口譯模型順便翻的，主程式不用
        self.assertEqual(out["usage"], {"totalTokenCount": 77})
        self.assertEqual(self.srv.keys, ["KEY-2"])
        self.assertEqual(self.srv.paths, [asr_google.WS_PATH])                           # 金鑰在標頭，不在網址
        s = self.srv.setups[0]["setup"]
        self.assertEqual(s["model"], "models/gemini-3.5-live-translate-preview")
        self.assertEqual(s["generationConfig"], {"responseModalities": ["AUDIO"],
                                                 "translationConfig": {"targetLanguageCode": "en", "echoTargetLanguage": False}})
        self.assertEqual((s["inputAudioTranscription"], s["outputAudioTranscription"]), ({}, {}))
        tail = int(asr_google.LIVE_TAIL * 16000) * 2
        self.assertEqual(len(self.srv.audio[0]), 16000 * 2 * 2 + tail)                   # 整段聲音都送到了，後面補一小段安靜
        self.assertEqual(self.srv.audio[0][-tail:], b"\x00" * tail)

    def test_english_speech_targets_chinese(self):
        self.assertEqual(asr_google.live_setup("gemini-4-live-translate", "en")["setup"]["generationConfig"]
                         ["translationConfig"]["targetLanguageCode"], "zh")

    def test_transcribe_live(self):
        self.srv = FakeLive(heard=("Selamat pagi",))
        out = asr_google.post(self.cfg("gemini-3.5-transcribe-live"), WAV, "id", None, timeout=10)
        self.assertEqual(out, {"text": "Selamat pagi", "usage": {"totalTokenCount": 77}})
        s = self.srv.setups[0]["setup"]
        self.assertEqual(s["generationConfig"], {"responseModalities": ["TEXT"]})
        self.assertEqual(s["inputAudioTranscription"], {"languageCodes": ["id"]})
        self.assertNotIn("outputAudioTranscription", s)

    def test_language_hint_rejected_then_retried_without(self):
        self.srv = FakeLive(heard=("好",), reject="languageCodes")
        out = asr_google.post(self.cfg("gemini-3.5-transcribe-live"), WAV, "zh", None, timeout=10)
        self.assertEqual(out["text"], "好")
        self.assertEqual([s["setup"]["inputAudioTranscription"] for s in self.srv.setups], [{"languageCodes": ["zh"]}, {}])
        asr_google.post(self.cfg("gemini-3.5-transcribe-live"), WAV, "zh", None, timeout=10)
        self.assertEqual(self.srv.setups[-1]["setup"]["inputAudioTranscription"], {})    # 記住了，不再帶

    def test_silence_returns_empty_quickly(self):
        self.srv = FakeLive(silent=True)
        import time
        t0 = time.time()
        self.assertEqual(asr_google.post(self.cfg("gemini-3.5-live-translate-preview"), WAV, "zh", None, timeout=10), {"text": ""})
        self.assertLess(time.time() - t0, 5)

    def test_sound_without_words_does_not_keep_it_waiting(self):
        """口譯模型不說「這一輪結束」、翻好的聲音一直送：看的是多久沒有新的文字，不是多久沒有訊息
        （實測 2026-12-10：原本每一句都等到逾時，60 秒）"""
        self.srv = FakeLive(chatter=True)
        trace = []
        t0 = time.time()
        out = asr_google.post(dict(self.cfg("gemini-4-live-translate"), trace=trace), WAV, "zh", None, timeout=30)
        self.assertLess(time.time() - t0, 4)
        self.assertEqual((out["text"], out["translation"]), ("訂單星期五出貨", "The order ships on Friday"))
        kinds = " ".join(text for _t, text in trace)
        self.assertIn("inputTranscription='訂單'", kinds)
        self.assertIn("modelTurn(聲音 4 字元）", kinds)
        self.assertNotIn("AAAA", kinds)                                                  # 聲音的內容不記

    def test_transcribe_live_stops_soon_after_generation_complete(self):
        """實測 2026-12-10：Transcribe Live 給完整句之後只說 generationComplete，原本還多等 2.5 秒"""
        self.srv = FakeLive(heard=("Selamat pagi",), done_only=True)
        asr_google.LIVE_GAP, old_done = 5.0, asr_google.LIVE_DONE
        asr_google.LIVE_DONE = 0.3
        try:
            t0 = time.time()
            out = asr_google.post(self.cfg("gemini-3.5-transcribe-live"), WAV, "id", None, timeout=30)
        finally:
            asr_google.LIVE_DONE = old_done
        self.assertEqual(out["text"], "Selamat pagi")
        self.assertLess(time.time() - t0, 3)

    def test_waits_for_the_final_text_while_interim_keeps_coming(self):
        """實測 2026-12-10：長句的定稿超過 4 秒才來，原本等不到就回空白（中英夾雜 40 句全空）"""
        asr_google.LIVE_QUIET = 0.5                                    # 暫時的字一直來：不可以當成沒有人說話
        self.srv = FakeLive(late="我專業是那個 ISM")
        out = asr_google.post(self.cfg("gemini-3.5-transcribe-live"), WAV, "zh", None, timeout=30)
        self.assertEqual(out["text"], "我專業是那個 ISM")                 # 定稿，不是暫時的字

    def test_falls_back_to_interim_text_when_final_never_comes(self):
        old, asr_google.LIVE_FINAL = asr_google.LIVE_FINAL, 0.5
        try:
            self.srv = FakeLive(late="")
            t0 = time.time()
            out = asr_google.post(self.cfg("gemini-3.5-transcribe-live"), WAV, "zh", None, timeout=30)
        finally:
            asr_google.LIVE_FINAL = old
        self.assertEqual(out["text"], "我最愛 是那個 ISM")
        self.assertLess(time.time() - t0, 5)

    def test_bad_key_and_quota(self):
        self.srv = FakeLive(close_reason="API key not valid. Please pass a valid API key.")
        with self.assertRaises(asr_api.ApiError) as cm:
            asr_google.post(self.cfg("gemini-3.5-live-translate-preview"), WAV, "zh", None, timeout=10)
        self.assertEqual(cm.exception.status, 401)
        self.srv.close()
        self.srv = FakeLive(close_reason="You exceeded your current quota")
        with self.assertRaises(asr_api.ApiError) as cm:
            asr_google.post(self.cfg("gemini-3.5-live-translate-preview"), WAV, "zh", None, timeout=10)
        self.assertTrue(cm.exception.limited)

    def test_cannot_connect(self):
        with self.assertRaises(asr_api.ApiError) as cm:
            asr_google.post({"url": "http://127.0.0.1:9/v1beta", "model": "gemini-4-live-translate", "key": "k"}, WAV, timeout=3)
        self.assertEqual(cm.exception.status, 0)

    def test_bad_wav(self):
        with self.assertRaises(asr_api.ApiError):
            asr_google.pcm_of(b"not a wav")


class Page(unittest.TestCase):
    def test_admin_page_mentions_google(self):
        from pathlib import Path
        admin = (Path(__file__).resolve().parents[1] / "admin.html").read_text(encoding="utf-8")
        self.assertIn("generativelanguage.googleapis.com", admin)
        for L in ("zh", "en", "id"):
            self.assertRegex(admin, r"(?s)\n%s:\{.*?asr_google_note:" % L)
        # 按「Google」時填的是清單的第一個：要和程式的預設一樣
        m = re.search(r'data-asr="https://generativelanguage\.googleapis\.com/v1beta" data-models="([^"]+)"', admin)
        self.assertEqual(m.group(1).split(",")[0], asr_google.DEFAULT_MODEL)
        self.assertEqual(admin.count("gemini-3.5-transcribe-live（") + admin.count("is gemini-3.5-transcribe-live")
                         + admin.count("adalah gemini-3.5-transcribe-live"), 3)                # 三種語言的說明都寫建議的是它


if __name__ == "__main__":
    unittest.main()
