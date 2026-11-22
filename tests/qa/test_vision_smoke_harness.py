"""Offline process deadline and synthetic worker regressions; no Ollama sockets."""
import importlib.util
import json
from pathlib import Path
import signal
import time

spec = importlib.util.spec_from_file_location('vision_smoke', Path(__file__).with_name('run_beta_live_smoke.py'))
harness = importlib.util.module_from_spec(spec)
spec.loader.exec_module(harness)


def blocked_worker(sender, config):
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
    sender.send({'inference_http_requests':1, 'stage':'http_request_pending'})
    # Simulate a request that catches the old alarm and never finishes.
    while True:
        time.sleep(.01)


def completed_worker(sender, config):
    sender.send({'worker_complete':True,'inference_http_requests':1,'failure_category':None})
    sender.close()


def crashed_worker(sender, config):
    sender.close()


def test_deadline_kills_and_reaps_blocked_worker():
    started = time.monotonic()
    report = harness.supervise(blocked_worker, {}, .5)
    assert time.monotonic() - started < .8
    assert report['elapsed_seconds'] < .8
    assert report['failure_category'] == 'timeout'
    assert report['timeout_stage'] == 'overall_deadline'
    assert report['inference_http_requests'] == 1
    assert report['worker_reaped']


def test_success_and_crash_are_not_timeout():
    for worker, category in ((completed_worker,None),(crashed_worker,'worker_failure')):
        report = harness.supervise(worker, {}, 3)
        assert report.get('failure_category') == category
        assert report['worker_reaped']


def test_real_worker_with_mock_transport(monkeypatch):
    import httpx
    from app.ai.gateway.ollama_gateway import OllamaGateway
    original = httpx.Client
    requests = []
    def respond(request):
        requests.append(json.loads(request.content))
        return httpx.Response(503, json={'error':'model not found secret@example.test SECRET', 'done':False})
    monkeypatch.setattr(httpx, 'Client', lambda **kw: original(**kw, transport=httpx.MockTransport(respond)))
    class Sender:
        events = []
        def send(self, value): self.events.append(value)
        def close(self): pass
    sender = Sender()
    import logging
    previous = logging.root.manager.disable
    try:
        harness.vision_worker(sender, {'model':'synthetic', 'request_timeout_seconds':1})
    finally:
        logging.disable(previous)
    assert len(requests) == 1
    request = requests[0]
    from app.config.settings import settings

    assert request['format'] == 'json'
    assert request['options'] == {
        'num_ctx': settings.vision_num_ctx,
        'num_predict': settings.vision_max_output_tokens,
        'temperature': .1,
    }
    assert request['keep_alive'] == '5m'
    assert request['stream'] is False
    final = sender.events[-1]
    assert final['worker_complete']
    assert final['failure_category'] == 'upstream_http_error'
    assert final['diagnostics']['upstream_http_status'] == 503
    assert final['diagnostics']['upstream_error_code'] == 'model_unavailable'
    assert final['diagnostics']['ollama_done'] is False
    assert 'SECRET' not in json.dumps(sender.events)
    assert 'secret@example.test' not in json.dumps(sender.events)
