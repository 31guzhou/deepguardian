"""本地 webhook sink（演练/联调用）：stdlib HTTP 服务，校验 `X-DG-Signature` 并逐行写盘。

用途：没有真实下游时，用它把 `inference.consumer` 的投递端到端跑通（含签名校验、重试、死信重放）。
不是生产组件：单文件、无 TLS、无认证，只监听 127.0.0.1。

用法：
    python scripts/webhook_sink.py --port 9099 --out var/webhook_sink.jsonl
    python scripts/webhook_sink.py --port 9099 --once 1     # 收到 1 条后退出（演练脚本用）
"""
from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

__all__ = ["signature_ok", "make_handler", "main"]


def signature_ok(secret, body, header):
    """secret 为空时视为不校验（演练可用空 secret）；否则比对 sha256=<hmac>。"""
    if not secret:
        return True
    mac = hmac.new(str(secret).encode("utf-8"), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest("sha256=" + mac, str(header or ""))


def make_handler(secret, out_path, stats):
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):  # noqa: N802 - BaseHTTPRequestHandler 约定
            length = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(length)
            ok = signature_ok(secret, body, self.headers.get("X-DG-Signature"))
            stats["received"] += 1
            stats["ok"] += 1 if ok else 0
            with open(out_path, "a", encoding="utf-8") as fh:
                fh.write(json.dumps({"ok": ok, "body": body.decode("utf-8", "replace")},
                                    ensure_ascii=False) + "\n")
            self.send_response(200 if ok else 401)
            self.end_headers()
            self.wfile.write(b"ok")

        def log_message(self, *args):  # 静音，演练输出只留 summary
            pass

    return Handler


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="DG 本地 webhook sink")
    parser.add_argument("--port", type=int, default=9099)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--out", default="var/webhook_sink.jsonl")
    parser.add_argument("--secret", default=os.environ.get("DG_WEBHOOK_SECRET", ""))
    parser.add_argument("--once", type=int, default=0, help="收到 N 条后退出（0=常驻）")
    args = parser.parse_args(argv)

    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    stats = {"received": 0, "ok": 0}
    server = ThreadingHTTPServer((args.host, args.port), make_handler(args.secret, args.out, stats))
    print("sink listening on http://%s:%d/ (out=%s, sig=%s)"
          % (args.host, args.port, args.out, "on" if args.secret else "off"))
    try:
        if args.once > 0:
            while stats["received"] < args.once:
                server.handle_request()
        else:
            server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    print("received=%d ok=%d" % (stats["received"], stats["ok"]))
    return 0 if stats["ok"] == stats["received"] else 1


if __name__ == "__main__":
    raise SystemExit(main())