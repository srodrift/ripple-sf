"""Local smoke test with isolated build files, real RPC and local OTLP receivers."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.request import Request, urlopen
from uuid import uuid4

import grpc
from opentelemetry.proto.collector.trace.v1 import trace_service_pb2 as pb
from opentelemetry.proto.collector.trace.v1 import trace_service_pb2_grpc as rpc

root = Path(__file__).resolve().parents[1]
received = []
secret = uuid4().hex


class Collector(BaseHTTPRequestHandler):
    def do_POST(self):
        if self.path == "/v1/chat/completions":
            assert self.headers["Authorization"] == "Bearer " + secret
            assert self.headers["traceparent"].split("-")[1] == "1"*32
            data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            assert data["model"] == "local-test"
            assert "fogline:operations-response" in data["messages"][1]["content"]
            content = json.dumps({"alternative_id":"daily-cap","rationale":"Local test only"})
            self.send_response(200)
            self.send_header("Content-Type","application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"choices":[{"message":{"content":content}}],
                "usage":{"prompt_tokens":101,"completion_tokens":14}}).encode())
            return
        assert self.path == "/api/otlp/v1/traces"
        assert self.headers["Authorization"] == "Bearer " + secret
        assert self.headers["Content-Type"].startswith("application/x-protobuf")
        received.append(pb.ExportTraceServiceRequest.FromString(
            self.rfile.read(int(self.headers["Content-Length"]))))
        self.send_response(200)
        self.send_header("Content-Type", "application/x-protobuf")
        self.end_headers()

    def log_message(self, *args):
        pass


class Receiver(rpc.TraceServiceServicer):
    def Export(self, request, context):
        received.append(request)
        return pb.ExportTraceServiceResponse()


def call(method, query):
    data = json.dumps({"jsonrpc":"2.0","id":1,"method":method,"params":{"message":{
        "messageId":"abc","contextId":"test","role":"user","parts":[{"text":query}]}}}).encode()
    req = Request("http://127.0.0.1:8000/", data=data, headers={"Content-Type":"application/json",
                  "traceparent":"00-"+"1"*32+"-"+"2"*16+"-01"})
    return json.load(urlopen(req, timeout=4))


def exercise(folder, env):
    received.clear()
    cmd = json.loads((root/"Dockerfile").read_text().split("CMD ")[1])
    proc = subprocess.Popen([sys.executable,*cmd[1:]], cwd=folder, env=env)
    try:
        for _ in range(80):
            assert proc.poll() is None
            try:
                card = json.load(urlopen("http://127.0.0.1:8000/.well-known/agent-card.json", timeout=1))
                assert card == json.loads((root/"AgentCard.json").read_text())
                break
            except OSError:
                time.sleep(.1)
        else:
            raise RuntimeError("startup failed")
        assert json.load(urlopen("http://127.0.0.1:8000/health"))["mode"] == "recorded"
        for method, q, expected in [
            ("message/send","Compare Maya",["-5.00","+85.00","+2,116.00","-200 USD"]),
            ("SendMessage","ripple-stress-1400 Priya",["6/6","2 starts, 1 reconciled","$8,000"]),
            ("message/send","demo",["5/6","$8,200","0 duplicate effects"])]:
            task = call(method,q)["result"]["task"]
            assert task["contextId"] == "test" and task["status"]["state"] == "TASK_STATE_COMPLETED"
            output = task["artifacts"][0]["parts"][0]["text"]
            assert ("Local test only" in output) == ("OPENAI_MODEL" in env)
            assert all(x in task["artifacts"][0]["parts"][0]["text"] for x in expected)
        assert call("unknown","x")["error"]["code"] == -32601
        assert call("message/send","")["error"]["code"] == -32602
        time.sleep(1)
        spans = [s for r in received for res in r.resource_spans for group in res.scope_spans for s in group.spans]
        model = "OPENAI_MODEL" in env
        if model:
            assert sum(a.value.int_value for s in spans for a in s.attributes
                       if a.key=="gen_ai.usage.input_tokens")==303
        assert len(spans) == (10 if model else 7) and all(s.trace_id.hex()=="1"*32 for s in spans)
        assert sum(s.parent_span_id.hex()=="2"*16 for s in spans)==3
        print("PASS",env["OTEL_EXPORTER_OTLP_PROTOCOL"],len(spans),"spans")
    finally:
        proc.terminate()
        proc.wait(timeout=10)


if __name__ == "__main__":
    server = HTTPServer(("127.0.0.1",0),Collector)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    env = {"PATH":os.environ["PATH"],"OTEL_EXPORTER_OTLP_PROTOCOL":"http/protobuf",
           "OTEL_EXPORTER_OTLP_ENDPOINT":f"http://127.0.0.1:{server.server_port}/api/otlp",
           "OTEL_EXPORTER_OTLP_HEADERS":"Authorization=Bearer%20"+secret}
    subprocess.run([sys.executable,"-c",
                    "from tracing import span\nwith span('ripple.local_test','test-only'): pass"],
                   cwd=root,env=env,check=True)
    assert received[0].resource_spans[0].scope_spans[0].spans[0].name=="ripple.local_test"
    print("PASS worker HTTP exporter, path, header and protobuf")
    with tempfile.TemporaryDirectory() as tmp:
        for line in (root/"Dockerfile").read_text().splitlines():
            if line.startswith("COPY "):
                *files, dest = line.split()[1:]
                if dest.startswith("/tmp/"):
                    continue
                for f in files:
                    out = Path(tmp)/(f if dest=="./" else dest)
                    out.parent.mkdir(exist_ok=True,parents=True)
                    shutil.copy(root/f,out)
        exercise(tmp,env)
        exercise(tmp,dict(env,OPENAI_API_KEY=secret,OPENAI_MODEL="local-test",
                          OPENAI_BASE_URL=f"http://127.0.0.1:{server.server_port}/v1"))
        server.shutdown()
        gs = grpc.server(ThreadPoolExecutor(2))
        rpc.add_TraceServiceServicer_to_server(Receiver(),gs)
        port = gs.add_insecure_port("127.0.0.1:0")
        gs.start()
        env.update(OTEL_EXPORTER_OTLP_ENDPOINT=f"http://127.0.0.1:{port}",OTEL_EXPORTER_OTLP_PROTOCOL="grpc")
        exercise(tmp,env)
        gs.stop(0)
