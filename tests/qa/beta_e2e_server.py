"""Isolated real-HTTP QA server: production app/DI, synthetic model boundaries.

Run only as a subprocess. Requires a newly created temporary QA directory.
No production lifecycle/model warmup or production database is used.
"""
import argparse
import json
import os
import socket
import tempfile
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', required=True)
    args = parser.parse_args()
    root = Path(args.root).resolve()
    assert root.name.startswith('assorti-beta-e2e-') and root.is_relative_to(Path(tempfile.gettempdir()).resolve())
    os.environ.update(DATABASE_URL=f'sqlite:///{root / "test.sqlite"}', DEBUG='false',
                      OLLAMA_BASE_URL='http://127.0.0.1:9', RAG_VECTOR_STORE_PATH=str(root/'rag.json'),
                      CORS_ORIGINS='http://127.0.0.1:'+ (root/'ui-port').read_text(),
                      OLLAMA_LOCK_WAIT_TIMEOUT_SECONDS='30')
    import app.utils.clothing_item_image_storage as storage
    storage.get_uploads_root = lambda: root/'uploads'
    from app.main import app
    from app.core import dependencies as deps
    from app.database.database import Base, engine, SessionLocal
    from app.models.category import Category
    from app.ai.rag.schemas import RetrievalResult
    import app.services.clothing_analysis_jobs as jobs
    from sqlalchemy import event
    from uuid import uuid4

    @event.listens_for(engine, 'connect')
    def integrity(dbapi, _):
        dbapi.execute('PRAGMA foreign_keys=ON')
        dbapi.execute('PRAGMA journal_mode=WAL')
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        for name in ('Tops', 'Bottoms', 'Shoes'):
            db.add(Category(id=uuid4(), name=name, slug=name.lower(), is_system=True))
        db.commit()

    # Reject unexpected outbound HTTP, even if a DI override is missed.
    import httpx
    from app.ai.gateway.ollama_gateway import OllamaGateway
    from app.config.settings import settings
    state = {'enabled': False, 'mock_dispatches': 0, 'blocked_outbound': 0, 'gate_entries': 0, 'gate_cancel_context_present': None, 'gate_tokens': [], 'gate_finished': 0}
    def forbidden_outbound(*args, **kwargs):
        state['blocked_outbound'] += 1
        raise AssertionError('External HTTP forbidden in isolated QA server')
    httpx.HTTPTransport.handle_request = forbidden_outbound
    def mock_transport(request):
        state['mock_dispatches'] += 1
        content = 'חולצה אדומה משתלבת עם מכנסיים בצבע בז׳ ונעליים לבנות למראה יומיומי.'
        body = {'message': {'content': content}, 'done': True}
        return httpx.Response(200, text=json.dumps(body)+'\n') if json.loads(request.content)['stream'] else httpx.Response(200,json=body)
    lock_gateway = OllamaGateway(base_url='http://synthetic.invalid/qa-lock',model='synthetic',
        timeout_seconds=1,lock_wait_timeout_seconds=settings.ollama_lock_wait_timeout_seconds,
        client=httpx.Client(transport=httpx.MockTransport(mock_transport)))

    class FakeGateway:
        last_call = None
        def complete_with_image(self, request, **kwargs):
            return json.dumps({'engine_bucket':'top', 'subcategory':'t_shirt', 'primary_color':'blue',
                               'scene_type':'single_garment', 'confidence':0.9, 'material':'cotton'})
        def complete(self, request):
            if state['enabled']:
                from app.ai.cancellation import current_cancellation
                state['gate_entries'] += 1
                token = current_cancellation()
                state['gate_cancel_context_present'] = token is not None
                state['gate_tokens'].append(token)
                try:
                    return lock_gateway.complete(request)
                finally:
                    state['gate_finished'] += 1
            if request.purpose == 'style_qa':
                return 'חולצה אדומה משתלבת עם מכנסיים בצבע בז׳. אפשר להוסיף נעליים לבנות למראה יומיומי.'
            return json.dumps({'assistant_message':'A simple casual outfit from your wardrobe.',
                'recommended_item_ids':[], 'recommended_outfit_ids':[], 'missing_categories':[],
                'shopping_recommendations':[], 'explanations':[], 'confidence':0.8})
        def stream(self, request):
            yield self.complete(request)
    class FakeRetriever:
        def retrieve(self, **kwargs):
            return RetrievalResult(query=kwargs.get('query',''), documents=[])
    gateway = FakeGateway()
    app.dependency_overrides[deps.get_ollama_gateway] = lambda: gateway
    app.dependency_overrides[deps.get_knowledge_retriever] = FakeRetriever
    # The real queue/runner opens real fresh sessions, but shares the fake gateway.
    jobs.build_ollama_gateway = lambda **kwargs: gateway

    @app.get('/__qa/runtime')
    def runtime():
        # Exists only in this isolated test process; exposes no account data.
        from app.ai.cancellation import active_request
        return {'pid':os.getpid(), 'ai':'mocked', 'database':'temporary-sqlite',
                'model_calls_real':0, 'production_lifespan':'disabled',
                'lock_wait_seconds':settings.ollama_lock_wait_timeout_seconds,
                'lock_held':lock_gateway._inference_lock.locked(),
                'mock_dispatches':state['mock_dispatches'], 'blocked_outbound':state['blocked_outbound'],
                'gate_entries':state['gate_entries'], 'gate_cancel_context_present':state['gate_cancel_context_present'],
                'gate_finished':state['gate_finished'],
                'gate_cancelled':sum(token is not None and token.is_cancelled() for token in state['gate_tokens']),
                'gate_registered':sum(token is not None and active_request(token.conversation_id) is token for token in state['gate_tokens'])}

    @app.post('/__qa/lock')
    def lock_control(action: str):
        from fastapi import HTTPException
        if action == 'hold':
            if not lock_gateway._inference_lock.acquire(blocking=False):
                raise HTTPException(409, 'Synthetic lock already held')
            state['mock_dispatches'] = 0
            state['gate_entries'] = 0
            state['gate_cancel_context_present'] = None
            state['gate_tokens'] = []
            state['gate_finished'] = 0
            state['enabled'] = True
        elif action == 'release':
            state['enabled'] = False
            if lock_gateway._inference_lock.locked():
                lock_gateway._inference_lock.release()
        else:
            raise HTTPException(400, 'Unknown QA action')
        return {'held':lock_gateway._inference_lock.locked()}

    sock = socket.socket()
    sock.bind(('127.0.0.1', 0))
    port = sock.getsockname()[1]
    (root/'ready.json').write_text(json.dumps({'base_url':f'http://127.0.0.1:{port}'}))
    import uvicorn
    uvicorn.Server(uvicorn.Config(app, lifespan='off', access_log=False, log_level='warning')).run(sockets=[sock])

if __name__ == '__main__':
    main()
