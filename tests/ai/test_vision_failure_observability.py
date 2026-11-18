"""Offline regressions: no model or private fixtures."""
import json
import httpx
import pytest
from app.ai.garment_analysis.analyzer import _vision_request
from app.ai.gateway.ollama_gateway import OllamaGateway

@pytest.mark.parametrize('status', [400, 404, 500, 503])
def test_upstream_status_survives_failure(status):
    with httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(status, json={'error': 'secret@example.test bearer SECRET imageBASE64'}))) as client:
        gateway = OllamaGateway(base_url='http://localhost', model='synthetic', timeout_seconds=1, client=client)
        with pytest.raises(Exception) as caught:
            gateway.complete_with_image(_vision_request(), image_base64='imageBASE64')
        diag = getattr(caught.value, 'vision_diagnostics', {})
        assert diag.get('upstream_http_status') == status
        assert diag['exception_type'] == 'HTTPStatusError'
        assert diag['failure_category'] == 'upstream_http_error'
        assert diag['request_duration_ms'] >= 0
        assert 'SECRET' not in json.dumps(diag)

@pytest.mark.parametrize('error,stage', [(httpx.ConnectTimeout,'connect'), (httpx.ReadTimeout,'read'), (httpx.WriteTimeout,'write'), (httpx.PoolTimeout,'pool')])
def test_timeout_stage_survives_mapping(error, stage):
    def respond(request):
        raise error('bearer SECRET secret@example.test', request=request)
    with httpx.Client(transport=httpx.MockTransport(respond)) as client:
        gateway = OllamaGateway(base_url='http://localhost', model='synthetic', timeout_seconds=1, client=client)
        with pytest.raises(Exception) as caught:
            gateway.complete_with_image(_vision_request(), image_base64='imageBASE64')
        diag = getattr(caught.value, 'vision_diagnostics', {})
        assert diag.get('timeout_stage') == stage
        assert diag['failure_category'] == 'timeout'
        assert 'SECRET' not in json.dumps(diag)

@pytest.mark.parametrize('body,category', [
    ({'error':'model not found SECRET'}, 'model_error'),
    ({}, 'unexpected_response_structure'),
    ({'message':{'content':''}}, 'empty_content'),
    ([], 'unexpected_response_structure'),
])
def test_envelope_failures(body, category):
    with httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200, json=body))) as client:
        gateway = OllamaGateway(base_url='http://localhost', model='synthetic', timeout_seconds=1, client=client)
        with pytest.raises(Exception) as caught:
            gateway.complete_with_image(_vision_request(), image_base64='SECRET')
        assert caught.value.vision_diagnostics['failure_category'] == category
        assert caught.value.vision_diagnostics['upstream_http_status'] == 200
        assert 'SECRET' not in json.dumps(caught.value.vision_diagnostics)


def test_invalid_envelope_and_transport():
    for response, expected in [(httpx.Response(200, content=b'not JSON SECRET'), 'envelope_json_failure'), (httpx.ConnectError('SECRET'), 'transport_failure')]:
        def respond(request):
            if isinstance(response, Exception):
                raise response
            return response
        with httpx.Client(transport=httpx.MockTransport(respond)) as client:
            gateway = OllamaGateway(base_url='http://localhost', model='synthetic', timeout_seconds=1, client=client)
            with pytest.raises(Exception) as caught:
                gateway.complete_with_image(_vision_request(), image_base64='SECRET')
            assert caught.value.vision_diagnostics['failure_category'] == expected
            assert 'SECRET' not in json.dumps(caught.value.vision_diagnostics)


def test_cancellation():
    from unittest.mock import patch
    from app.ai.gateway.exceptions import LLMCancelledError
    gateway = OllamaGateway(base_url='http://localhost', model='synthetic', timeout_seconds=1)
    with patch.object(gateway, '_wait_for_inference_lock', side_effect=LLMCancelledError()):
        with pytest.raises(LLMCancelledError) as caught:
            gateway.complete_with_image(_vision_request(), image_base64='SECRET')
    assert caught.value.vision_diagnostics['failure_category'] == 'cancellation'
    gateway._client.close()

@pytest.mark.parametrize('raw,timing,expected', [
    ('', {}, 'json_parsing_failure'), ('{"x":', {}, 'json_parsing_failure'),
    ('{no:json}', {}, 'json_parsing_failure'), ('```json\n{}\n```', {}, 'json_parsing_failure'),
    ('{} prose', {}, 'json_parsing_failure'), ('{}', {'ollama_done':False}, 'incomplete_generation'),
    ('{}', {'ollama_done_reason':'length'}, 'incomplete_generation'),
    ('{}', {}, 'schema_failure'),
    (json.dumps(dict(scene='single_garment',bucket='top',color='red',layer_role='base',pattern='solid',material=None,texture=None,pattern_scale='large')), {}, 'semantic_validation_failure'),
])
def test_output_stages(raw, timing, expected):
    from app.ai.garment_analysis.vision_diagnostics import classify_output
    assert classify_output(raw, timing)['failure_category'] == expected


def test_metadata_and_redaction(monkeypatch, caplog):
    monkeypatch.setenv('ASSORTI_VISION_DEBUG', '1')
    body = {'message':{'content':'{"email":"person@example.test", "token":"SECRET", "image":"imageBASE64"}'},
            'model':'SECRET', 'done':False, 'done_reason':'length', 'eval_count':256, 'total_duration':1234567}
    with httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200, json=body))) as client:
        gateway = OllamaGateway(base_url='http://localhost', model='synthetic', timeout_seconds=1, client=client)
        timing = {}
        with caplog.at_level('INFO'):
            raw = gateway.complete_with_image(_vision_request(), image_base64='imageBASE64', timing=timing)
        assert raw == body['message']['content']  # Preserve production return behavior.
        assert timing['ollama_eval_count'] == 256
        assert timing['ollama_done'] is False
        assert timing['ollama_total_duration'] == 1234567
        assert len(timing['redacted_raw_preview']) <= 512
        for secret in ('SECRET','person@example.test','imageBASE64'):
            assert secret not in json.dumps(timing) + caplog.text


def test_vision_schema_transport_supported_but_not_enabled_by_default():
    from dataclasses import replace
    captured = []
    def respond(request):
        captured.append(json.loads(request.content))
        return httpx.Response(200, json={"message":{"content":"{}"}, "done":True, "done_reason":"stop"})
    schema = {"type":"object", "properties":{"bucket":{"type":"string"}}, "required":["bucket"]}
    with httpx.Client(transport=httpx.MockTransport(respond)) as client:
        gateway = OllamaGateway(base_url='http://localhost', model='synthetic', timeout_seconds=1, client=client)
        gateway.complete_with_image(replace(_vision_request(), json_schema=schema), image_base64='synthetic')
        gateway.complete_with_image(_vision_request(), image_base64='synthetic')
    assert captured[0]['format'] == schema
    assert captured[1]['format'] == 'json'
    assert captured[0]['options'] == captured[1]['options']


def test_realistic_nested_httpx_timeout_chain():
    import httpcore
    from app.ai.garment_analysis.vision_diagnostics import failure_diagnostics
    from app.ai.gateway.exceptions import LLMTimeoutError
    low = httpcore.ReadTimeout('SECRET')
    middle = httpx.ReadTimeout('SECRET')
    middle.__cause__ = low
    public = LLMTimeoutError()
    public.__cause__ = middle
    result = failure_diagnostics(public, {})
    assert result == {'exception_type':'ReadTimeout','failure_category':'timeout','timeout_stage':'read'}
