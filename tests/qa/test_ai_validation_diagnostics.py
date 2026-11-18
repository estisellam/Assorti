"""Synthetic marker probes: no live providers, images or personal data."""
import json
import logging
import socket
import traceback

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.testclient import TestClient
from pydantic import BaseModel, field_validator
import pytest

from app.ai.schemas.intent import AdelleIntent
from app.ai.services.response_validator import ResponseValidator, ValidationContext
from app.core.exception_handlers import app_error_handler, validation_error_handler
from app.core.exceptions import AppError, InvalidAIResponseError

MARKERS = ('SYNTHETIC_PROMPT_8173', 'SYNTHETIC_GARMENT_8173',
           'SYNTHETIC_CREDENTIAL_8173', 'SYNTHETIC_IMAGE_8173', 'SYNTHETIC_KEY_8173')


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def blocked(*args, **kwargs):
        pytest.fail('External socket access forbidden in mocked diagnostics tests', pytrace=False)
    monkeypatch.setattr(socket.socket, 'connect', blocked)
    monkeypatch.setattr(socket.socket, 'connect_ex', blocked)


def assert_redacted(*outputs):
    # On regression, report only the boundary failure, never the captured content.
    encoded = repr(outputs)
    if any(marker in encoded for marker in MARKERS):
        pytest.fail('Synthetic sensitive marker escaped diagnostic boundary', pytrace=False)


def context():
    return ValidationContext(intent=AdelleIntent.STYLE_QUESTION,
        allowed_item_ids=frozenset(), allowed_outfit_ids=frozenset(), user_message=MARKERS[0])


def invalid_payload():
    return json.dumps({'assistant_message': MARKERS[0], 'confidence': MARKERS[2],
        MARKERS[4]: {'metadata': MARKERS[1], 'image': MARKERS[3]}})


def test_rejected_ai_values_and_keys_absent_from_logs_details_and_traceback(caplog):
    caplog.set_level(logging.DEBUG)
    with pytest.raises(InvalidAIResponseError) as caught:
        ResponseValidator().validate_and_repair(invalid_payload(), context())
    error = caught.value
    rendered = ''.join(traceback.format_exception(type(error), error, error.__traceback__))
    assert_redacted(caplog.text, error.details, str(error), rendered)
    assert error.details['category'] == 'schema_validation'
    assert error.details['validation_errors'][0]['type'] == 'float_parsing'
    assert error.details['validation_errors'][0]['loc'] == ['confidence']
    assert all(record.exc_info is None for record in caplog.records)


def test_unknown_ai_keys_are_not_logged_even_when_output_is_valid(caplog):
    caplog.set_level(logging.DEBUG)
    ResponseValidator().validate_and_repair(json.dumps({
        'assistant_message': 'A simple neutral outfit can work well.', 'confidence': 0.8,
        MARKERS[4]: {'image': MARKERS[3]},
    }), context())
    assert_redacted(caplog.text)


def test_api_ai_error_hides_internal_diagnostics(caplog):
    caplog.set_level(logging.DEBUG)
    app = FastAPI()
    app.add_exception_handler(AppError, app_error_handler)
    @app.get('/synthetic-validation')
    def validate():
        return ResponseValidator().validate_and_repair(invalid_payload(), context())
    with TestClient(app) as client:
        response = client.get('/synthetic-validation')
    assert response.status_code == 502
    assert response.json()['error']['code'] == 'INVALID_AI_RESPONSE'
    assert_redacted(caplog.text, response.text)
    assert response.json()['error']['details'] == {}


class SyntheticMetadataRequest(BaseModel):
    metadata: dict[str, int]
    prompt: str

    @field_validator('prompt')
    @classmethod
    def rejected_prompt(cls, value):
        raise ValueError('synthetic validator rejected ' + value)


def test_request_validation_messages_and_dynamic_dictionary_paths_are_safe(caplog):
    caplog.set_level(logging.DEBUG)
    app = FastAPI()
    app.add_exception_handler(RequestValidationError, validation_error_handler)
    @app.post('/synthetic-metadata')
    def metadata(payload: SyntheticMetadataRequest):
        return payload
    with TestClient(app) as client:
        response = client.post('/synthetic-metadata', json={
            'metadata': {MARKERS[4]: MARKERS[1]}, 'prompt': MARKERS[0],
        })
    assert response.status_code == 422
    assert_redacted(caplog.text, response.text)
    errors = response.json()['error']['details']['errors']
    assert any(error['loc'] == ['body', 'metadata', '<field>'] for error in errors)
    assert all(set(error) == {'type', 'loc'} for error in errors)


def test_custom_error_types_context_and_dictionary_keys_are_not_diagnostics():
    from pydantic import ValidationError
    from pydantic_core import PydanticCustomError
    from app.core.validation_diagnostics import model_validation_diagnostics
    class Model(BaseModel):
        values: dict[str, int]
        prompt: str
        @field_validator('prompt')
        @classmethod
        def custom(cls, value):
            raise PydanticCustomError(MARKERS[2], MARKERS[0], {'private': MARKERS[3]})
    with pytest.raises(ValidationError) as caught:
        Model(values={MARKERS[4]: MARKERS[1]}, prompt=MARKERS[0])
    diagnostics = model_validation_diagnostics(caught.value, Model)
    assert_redacted(diagnostics)
    assert diagnostics['validation_errors'] == [
        {'type': 'int_parsing', 'loc': ['values', '<field>']},
        {'type': 'validation_error', 'loc': ['prompt']},
    ]


def test_error_list_and_paths_are_bounded():
    from app.core.validation_diagnostics import MAX_ERRORS, MAX_PATH_PARTS, safe_validation_errors
    errors = [{'type': 'value_error', 'loc': ('values', MARKERS[4], *range(100)),
               'msg': MARKERS[0], 'input': MARKERS[1], 'ctx': {'error': ValueError(MARKERS[2])}}]*100
    safe = safe_validation_errors(errors, frozenset({'values'}))
    assert len(safe) == MAX_ERRORS
    assert all(len(error['loc']) == MAX_PATH_PARTS for error in safe)
    assert_redacted(safe)


@pytest.mark.parametrize('raw', ['', '{"private":"'+MARKERS[0]+'"', '["'+MARKERS[1]+'"]'],
                         ids=['empty', 'truncated', 'non_object'])
def test_json_failures_do_not_retain_raw_parser_causes(raw, caplog):
    caplog.set_level(logging.DEBUG)
    ctx = ValidationContext(intent=AdelleIntent.OUTFIT_RECOMMENDATION,
        allowed_item_ids=frozenset(), allowed_outfit_ids=frozenset())
    with pytest.raises(InvalidAIResponseError) as caught:
        ResponseValidator().validate_and_repair(raw, ctx)
    error = caught.value
    assert error.__cause__ is None
    assert error.__context__ is None
    assert_redacted(caplog.text, error.details,
        ''.join(traceback.format_exception(type(error), error, error.__traceback__)))


@pytest.mark.parametrize('error_class_name', ['InvalidAIResponseError','AIResponseValidationError'])
def test_api_boundary_drops_untrusted_internal_ai_details(error_class_name):
    import app.core.exceptions as exceptions
    error_class = getattr(exceptions, error_class_name)
    app = FastAPI()
    app.add_exception_handler(AppError, app_error_handler)
    @app.get('/synthetic-error')
    def invalid():
        raise error_class(details={MARKERS[4]: MARKERS[0]})
    with TestClient(app) as client:
        response = client.get('/synthetic-error')
    assert response.status_code == 502
    assert response.json()['error']['details'] == {}
    assert_redacted(response.text)


from tests.ai.test_adelle_service import adelle_service as adelle_service, seeded_user_and_item as seeded_user_and_item
from tests.qa.test_audit_regressions import audit_services as audit_services


@pytest.mark.parametrize('failure', ['pydantic', 'provider'])
def test_adele_validation_propagation_and_graceful_response_are_safe(
        adelle_service, seeded_user_and_item, caplog, monkeypatch, failure):
    import time
    from app.ai.gateway.base import LLMCompletionRequest, LLMMessage
    from app.ai.schemas.message import MessageCreateRequest
    from uuid import uuid4
    caplog.set_level(logging.DEBUG)
    if failure == 'pydantic':
        monkeypatch.setattr(adelle_service, '_iter_llm_tokens', lambda _: iter([invalid_payload()]))
    else:
        def provider(_):
            raise ValueError(MARKERS[2]+' '+MARKERS[3])
        monkeypatch.setattr(adelle_service, '_iter_llm_tokens', provider)
    user, _, conversation = seeded_user_and_item
    operation = adelle_service._complete_with_grounding_retries(
        completion_request=LLMCompletionRequest(messages=(LLMMessage('user', MARKERS[0]),)),
        validation_context=context(), conversation_id=uuid4(), intent=AdelleIntent.STYLE_QUESTION,
    )
    with pytest.raises(Exception) as caught:
        list(operation)
    response = adelle_service._handle_graceful_failure(
        user=user, conversation_id=conversation.id,
        payload=MessageCreateRequest(content='How should I style neutral colors?'),
        started_at=time.perf_counter(), exc=caught.value, persist=False,
    )
    assert_redacted(caplog.text, response.model_dump(mode='json'))
    assert all(record.exc_info is None for record in caplog.records)


def test_garment_validation_failure_does_not_log_rejected_metadata(audit_services, caplog):
    from pydantic import ValidationError
    from unittest.mock import Mock
    from app.ai.schemas.garment_metadata import GarmentFashionMetadata
    from tests.qa.test_audit_regressions import new_item
    caplog.set_level(logging.DEBUG)
    with pytest.raises(ValidationError) as caught:
        GarmentFashionMetadata.model_validate({'formality_score': MARKERS[1]})
    c = audit_services
    response = new_item(c)
    item = c.service._get_owned_item(c.user.id, response.id)
    c.service._garment_analyzer = Mock()
    c.service._garment_analyzer.analyze_item.side_effect = caught.value
    result, _ = c.service._analyze_and_store(c.user, item, image_bytes=b'synthetic', expect_vision=True)
    assert result.analysis_status == 'failed'
    assert_redacted(caplog.text)


def test_background_analysis_and_failed_state_update_do_not_log_exception_strings(monkeypatch, caplog):
    from unittest.mock import Mock
    from uuid import uuid4
    from app.services import clothing_analysis_jobs as jobs
    caplog.set_level(logging.DEBUG)
    db = Mock()
    monkeypatch.setattr(jobs, 'SessionLocal', lambda: db)
    def failed(*args, **kwargs):
        raise ValueError(MARKERS[1]+' '+MARKERS[2])
    monkeypatch.setattr(jobs, '_build_clothing_service', failed)
    monkeypatch.setattr(jobs, '_mark_job_failed', failed)
    jobs.run_clothing_analysis_job(user_id=uuid4(), item_id=uuid4(),
        image_bytes=MARKERS[3].encode(), variants={}, perceptual_hash=None,
        detected_format='jpeg', queue_wait_ms=0)
    db.close.assert_called_once()
    assert_redacted(caplog.text)
    assert all(record.exc_info is None for record in caplog.records)


def test_queue_failure_does_not_log_exception_strings(caplog):
    import time
    from types import SimpleNamespace
    from unittest.mock import Mock
    from app.services.garment_analysis_queue import GarmentAnalysisQueue
    caplog.set_level(logging.DEBUG)
    queue = GarmentAnalysisQueue()
    job = SimpleNamespace(key='synthetic-job', enqueued_at=time.perf_counter(),
                         run=Mock(side_effect=ValueError(MARKERS[2])))
    queue._known.add(job.key)
    queue._queue = Mock()
    queue._queue.get.side_effect = [job, StopIteration()]
    with pytest.raises(StopIteration):
        queue._worker()
    assert job.key not in queue._known
    queue._queue.task_done.assert_called_once()
    assert_redacted(caplog.text)
    assert all(record.exc_info is None for record in caplog.records)


def test_numeric_dictionary_keys_are_not_exposed_as_array_indices():
    from app.core.validation_diagnostics import safe_validation_errors
    safe = safe_validation_errors([{'type':'int_parsing','loc':('metadata',81738173),
                                   'input': MARKERS[1]}], frozenset({'metadata'}))
    assert safe == [{'type':'int_parsing','loc':['metadata','<index>']}]
