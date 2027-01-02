# -*- coding: utf-8 -*-
"""
「官号文案网感预审器」Python 实时演算服务
========================================
用途：让 HTML 界面真正调用 Python 的 预审器.py 实时演算，而不是前端复刻。

启动：
    python 预审器服务.py
然后浏览器打开：
    http://127.0.0.1:8765/

接口：
    GET  /api/health   返回 Python 版本、模型文件 MD5、入口函数等身份标识
    POST /api/review   接收 JSON {account,title,desc,line,month,hist}，
                       实时调用 预审器.review() 并附 Python 演算标识与耗时

仅监听 127.0.0.1，不联网、不修改主表、不读取当前点赞/转发/评论等发布后数据。
依赖：Python 3 标准库（与 预审器.py 一致）。
"""
import hashlib
import json
import os
import platform
import sys
import time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
import 预审器 as ENGINE

MODEL_FILE = os.path.join(HERE, "model_b2.json")
with open(MODEL_FILE, "rb") as _f:
    MODEL_MD5 = hashlib.md5(_f.read()).hexdigest()
PAGE_FILE = os.path.join(HERE, "预审器网页.html")
ALLOWED_STATIC = {"预审器网页.html"}
ALLOWED_PREFIX = os.path.join(HERE, "docs") + os.sep

ENGINE_TAG = "Python 实时演算 · 预审器.py::review() · model_b2.json"


def health():
    return {
        "engine": ENGINE_TAG,
        "python_version": platform.python_version(),
        "model_file": "model_b2.json",
        "model_md5": MODEL_MD5,
        "entry": "预审器.py::review(account, title, desc, line, month, hist_med)",
        "threshold_over": ENGINE.TH_OVER,
        "server_time": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
    }


def do_review(payload):
    t0 = time.perf_counter()
    account = str(payload.get("account") or "")
    title = str(payload.get("title") or "")
    desc = str(payload.get("desc") or "")
    line = str(payload.get("line") or "其他")
    month = payload.get("month")
    month = 1 if month in (None, "") else int(month)
    hist = payload.get("hist")
    hist = None if hist in (None, "") else float(hist)
    # 实时调用 Python 分类器与规则层
    result = ENGINE.review(account, title, desc, line, month, hist)
    elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
    return {
        "engine": ENGINE_TAG,
        "python_version": platform.python_version(),
        "model_md5": MODEL_MD5,
        "server_time": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
        "elapsed_ms": elapsed_ms,
        "call": "预审器.review(%r, %r, %r, %r, %r, %r)" % (account, title, desc, line, month, hist),
        "result": result,
    }


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        sys.stderr.write("[预审器服务] " + (fmt % args) + "\n")

    def _send(self, code, body, ctype):
        if isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, code, obj):
        self._send(code, json.dumps(obj, ensure_ascii=False, indent=2), "application/json; charset=utf-8")

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path == "/api/health":
            self._json(200, health())
            return
        if path in ("/", "/index.html", "/预审器网页.html"):
            if not os.path.exists(PAGE_FILE):
                self._json(404, {"error": "缺少 预审器网页.html"})
                return
            with open(PAGE_FILE, "rb") as f:
                self._send(200, f.read(), "text/html; charset=utf-8")
            return
        # 仅放行 docs/ 下的前端对照脚本
        rel = path.lstrip("/")
        full = os.path.abspath(os.path.join(HERE, rel))
        if full.startswith(ALLOWED_PREFIX) and os.path.isfile(full) and full.endswith((".js", ".css", ".html")):
            with open(full, "rb") as f:
                self._send(200, f.read(), "application/javascript; charset=utf-8")
            return
        self._json(404, {"error": "not found"})

    def do_POST(self):
        if self.path.split("?", 1)[0] != "/api/review":
            self._json(404, {"error": "not found"})
            return
        try:
            n = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(n)
            payload = json.loads(raw.decode("utf-8") if raw else "{}")
            if not isinstance(payload, dict):
                raise ValueError("payload must be object")
            if len(str(payload.get("title") or "")) > 2000:
                raise ValueError("title too long")
            self._json(200, do_review(payload))
        except Exception as e:
            self._json(400, {"error": "演算失败: %s" % e})


def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
    srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print("=" * 66)
    print("官号文案网感预审器 · Python 实时演算服务已启动")
    print("  HTML 页面 : http://127.0.0.1:%d/" % port)
    print("  健康检查  : http://127.0.0.1:%d/api/health" % port)
    print("  演算接口  : POST http://127.0.0.1:%d/api/review" % port)
    print("  引擎标识  : %s" % ENGINE_TAG)
    print("  Python    : %s | model_b2.json MD5 %s" % (platform.python_version(), MODEL_MD5[:12]))
    print("=" * 66)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止服务")
    finally:
        srv.server_close()


if __name__ == "__main__":
    main()
