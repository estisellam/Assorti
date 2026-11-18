"""Real loopback HTTP journeys; AI only is mocked. No live inference."""
import json
import os
import subprocess
import socket
import sys
import tempfile
import time
from io import BytesIO
from pathlib import Path

import httpx
import pytest
from PIL import Image

pytestmark = pytest.mark.skipif(os.environ.get('ASSORTI_RUN_NETWORK_E2E') != '1',
    reason='opt-in loopback HTTP + installed Chrome user journeys')


def evidence_path(name):
    directory = Path(os.environ.get('ASSORTI_QA_EVIDENCE_DIR', 'docs/qa/evidence/beta-e2e'))
    directory.mkdir(parents=True, exist_ok=True)
    return directory / name


@pytest.fixture(scope='module')
def network_app():
    with tempfile.TemporaryDirectory(prefix='assorti-beta-e2e-') as directory:
        root = Path(directory)
        with socket.socket() as ui_socket:
            ui_socket.bind(('127.0.0.1',0))
            (root/'ui-port').write_text(str(ui_socket.getsockname()[1]))
        with (root/'server.log').open('w') as log:
            env = dict(os.environ, PYTHONPATH='backend:.')
            process = subprocess.Popen([sys.executable, 'tests/qa/beta_e2e_server.py', '--root', str(root)],
                env=env, stdout=log, stderr=log)
            try:
                for _ in range(100):
                    if process.poll() is not None:
                        pytest.fail('isolated server exited before readiness: '+(root/'server.log').read_text()[-2000:])
                    if (root/'ready.json').exists():
                        base = json.loads((root/'ready.json').read_text())['base_url']
                        try:
                            if httpx.get(base+'/__qa/runtime', timeout=0.2, trust_env=False).status_code == 200:
                                break
                        except httpx.TransportError:
                            pass
                    time.sleep(0.05)
                else:
                    pytest.fail('isolated HTTP server readiness timeout')
                with httpx.Client(base_url=base, timeout=15, trust_env=False, follow_redirects=False) as client:
                    yield client, root
            finally:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()


def register(client, name):
    payload = {'email':f'{name}@example.com','password':'synthetic-e2e-password','display_name':name}
    assert client.post('/api/v1/auth/register', json=payload).status_code == 201
    login = client.post('/api/v1/auth/login', json=payload)
    assert login.status_code == 200
    headers = {'Authorization':'Bearer '+login.json()['access_token']}
    me = client.get('/api/v1/auth/me', headers=headers)
    assert me.status_code == 200
    return headers, me.json()


def test_complete_http_user_journey_and_two_account_erasure(network_app):
    client, root = network_app
    assert client.get('/__qa/runtime').json()['model_calls_real'] == 0
    assert client.get('/api/v1/auth/me').status_code == 401
    a, user_a = register(client, 'http-e2e-a')
    b, user_b = register(client, 'http-e2e-b')
    bad = client.post('/api/v1/auth/login', json={'email':user_a['email'], 'password':'incorrect'})
    assert bad.status_code == 401
    categories = client.get('/api/v1/categories', headers=a).json()['items']
    cats = {row['name']:row['id'] for row in categories}
    private = client.post('/api/v1/categories', headers=a, json={'name':'Synthetic A private category'})
    assert private.status_code == 201
    assert private.json()['id'] not in {row['id'] for row in client.get('/api/v1/categories', headers=b).json()['items']}
    top = client.post('/api/v1/clothing-items', headers=a,
        json={'name':'Synthetic review top','category_id':cats['Tops'], 'season':'Summer', 'occasion':'Casual'})
    assert top.status_code == 201
    top = top.json()
    image = BytesIO()
    Image.new('RGB', (64,64), 'red').save(image, format='JPEG')
    uploaded = client.post(f'/api/v1/clothing-items/{top["id"]}/image', headers=a,
        files={'image':('synthetic.jpg', image.getvalue(), 'image/jpeg')})
    assert uploaded.status_code == 200
    for _ in range(100):
        review = client.get(f'/api/v1/clothing-items/{top["id"]}', headers=a).json()
        if review['analysis_status'] not in ('queued','analyzing'):
            break
        time.sleep(0.03)
    assert review['analysis_status'] == 'pending_review'
    assert review['fashion_metadata']['primary_color'] == 'blue'
    media_path = review['image_path']
    media = client.get(media_path, headers=a)
    assert media.status_code == 200 and 'location' not in media.headers
    assert media.headers['content-type'].startswith('image/')
    assert client.get(media_path, headers=b).status_code == 401
    assert client.get(media_path).status_code == 401
    assert client.delete(f'/api/v1/clothing-items/{top["id"]}', headers=b).status_code == 404
    confirmed = client.put(f'/api/v1/clothing-items/{top["id"]}/fashion-metadata', headers=a,
        json={'fashion_metadata':{'engine_bucket':'top','subcategory':'t_shirt','primary_color':'red'}})
    assert confirmed.status_code == 200
    assert confirmed.json()['analysis_status'] == 'confirmed'
    assert confirmed.json()['fashion_metadata']['primary_color'] == 'red'
    ids = {top['id']}
    for category, bucket, color in [('Bottoms','bottom','beige'),('Shoes','shoe','white')]:
        result = client.post('/api/v1/clothing-items', headers=a,
            json={'name':'Synthetic '+category, 'category_id':cats[category], 'color':color,
                  'season':'Summer','occasion':'Casual'})
        assert result.status_code == 201
        item_id = result.json()['id']
        result = client.put(f'/api/v1/clothing-items/{item_id}/fashion-metadata', headers=a,
            json={'fashion_metadata':{'engine_bucket':bucket,'primary_color':color}})
        assert result.status_code == 200
        ids.add(item_id)
    wardrobe = client.get('/api/v1/clothing-items', headers=a).json()['items']
    assert {row['id'] for row in wardrobe} == ids
    assert all(row['analysis_status'] == 'confirmed' for row in wardrobe)
    assert client.get('/api/v1/clothing-items', headers=b).json()['total'] == 0
    chat = client.post('/api/v1/conversations', headers=a, json={'title':'Synthetic E2E'})
    assert chat.status_code == 201
    chat_id = chat.json()['id']
    outfit = client.post(f'/api/v1/conversations/{chat_id}/messages', headers=a,
        json={'content':'What should I wear for a casual summer day?', 'locale':'en','request_id':'synthetic-outfit'})
    assert outfit.status_code == 200
    outfit_ids = set(outfit.json()['structured_response']['generated_outfit']['item_ids'])
    assert outfit_ids == ids
    follow = client.post(f'/api/v1/conversations/{chat_id}/messages', headers=a,
        json={'content':'Show me another option.', 'locale':'en','request_id':'synthetic-follow'})
    assert follow.status_code == 200 and follow.json()['assistant_message']['content']
    assert set(follow.json()['structured_response']['recommended_item_ids']).issubset(ids)
    hebrew = client.post(f'/api/v1/conversations/{chat_id}/messages', headers=a,
        json={'content':'איך משלבים חולצה אדומה עם בז׳?', 'locale':'he', 'request_id':'synthetic-hebrew'})
    assert hebrew.status_code == 200
    assert any('\u0590' <= char <= '\u05ff' for char in hebrew.json()['assistant_message']['content'])
    stream = client.post(f'/api/v1/conversations/{chat_id}/chat/stream', headers=a,
        json={'content':'Show me another option.', 'locale':'en','request_id':'synthetic-sse'})
    assert stream.status_code == 200 and 'event: done' in stream.text
    for path in (f'/api/v1/conversations/{chat_id}', f'/api/v1/clothing-items/{top["id"]}'):
        assert client.get(path, headers=b).status_code == 404
    # Stateless logout is credential removal, not server-side token revocation.
    assert client.get('/api/v1/clothing-items').status_code == 401
    assert client.get('/api/v1/auth/me', headers=b).json()['id'] == user_b['id']
    assert client.delete('/api/v1/auth/me', headers=a).status_code == 204
    for path in ('/api/v1/auth/me','/api/v1/clothing-items','/api/v1/conversations'):
        assert client.get(path, headers=a).status_code == 401
    assert client.get(media_path, headers=a).status_code == 404
    assert client.get('/api/v1/auth/me', headers=b).status_code == 200
    assert not (root/'uploads'/'clothing-items'/user_a['id']).exists()
    assert client.delete('/api/v1/auth/me', headers=b).status_code == 204


def test_actual_mobile_api_modules_over_real_http(network_app):
    client, root = network_app
    image = root/'synthetic-node.jpg'
    Image.new('RGB', (64,64), 'red').save(image, format='JPEG')
    result = subprocess.run(['node','tests/qa/beta-mobile-http.cjs',str(client.base_url).rstrip('/'),str(image)],
        capture_output=True, text=True, timeout=45)
    assert result.returncode == 0, result.stderr[-1500:]
    report = json.loads(result.stdout.strip().splitlines()[-1])
    assert report['status'] == 'passed' and not report['native_device']
    evidence_path('mobile-http.json').write_text(json.dumps(report,indent=2))


def test_real_browser_login_upload_and_adelle_backend_routing(network_app):
    from tests.qa.beta_browser import run_browser
    client, root = network_app
    payload = {'email':'browser-e2e@example.com','password':'synthetic-e2e-password','display_name':'Synthetic browser'}
    assert client.post('/api/v1/auth/register',json=payload).status_code == 201
    Image.new('RGB',(64,64),'red').save(root/'synthetic-browser.jpg',format='JPEG')
    result = run_browser(str(client.base_url).rstrip('/'),root,payload)
    evidence_path('browser.json').write_text(json.dumps(result,indent=2))
    defects = []
    if not result['owned_image'] or result['owned_image']['naturalWidth']==0:
        defects.append('uploaded owned image does not render in browser wardrobe')
    if not result['review_confirmation_control_found']:
        defects.append('web wardrobe has no garment review/confirmation control')
    if not result['stylist_backend_conversation_requests']:
        defects.append('web stylist reply did not call backend Adèle')
    assert not defects, '; '.join(defects)


def test_macos_foundation_redirect_credential_boundary():
    from tests.qa.beta_browser import RedirectServers
    with RedirectServers() as servers:
        result = subprocess.run(['swift','-swift-version','5','tests/qa/beta_media_transport.swift',
            servers.trusted+'/received',servers.trusted+'/uploads/same',servers.trusted+'/uploads/cross'],
            capture_output=True,text=True,timeout=60)
        assert result.returncode == 0, 'Foundation probe compile/runtime failure'
        rows = json.loads(result.stdout)
        report = {'runtime':'macOS Foundation URLSession ephemeral, actual HTTP',
                  'expo_image_tested':False,'iphone_tested':False,
                  'direct':rows[0],'same_origin_redirect':rows[1],'cross_origin_different_port':rows[2]}
        evidence_path('macos-media.json').write_text(json.dumps(report,indent=2))
        assert rows[0].get('authorization_present') is True
        assert rows[2].get('authorization_present') is False, 'macOS Foundation forwards Authorization to another origin'


def test_mobile_sse_with_actual_30_second_lock_timeout(network_app):
    client, _ = network_app
    result = subprocess.run(['node', 'tests/qa/beta-mobile-lock-http.cjs',
                             str(client.base_url).rstrip('/')],
                            capture_output=True, text=True, timeout=90)
    assert result.stdout.strip(), 'Bounded mobile SSE harness returned no safe diagnostic report'
    report = json.loads(result.stdout.strip().splitlines()[-1])
    evidence_path('mobile-lock-http.json').write_text(json.dumps(report, indent=2))
    assert result.returncode == 0, 'Mobile SSE boundary failure: '+str(report.get('phase'))
    assert report['status'] == 'passed' and report['native_device'] is False
    assert report['gateway_lock_timeout_seconds'] == 30
    assert report['results']['cancelled']['gate_cancel_context_present'] is True
    assert client.get('/__qa/runtime').json()['blocked_outbound'] == 0


def test_concurrent_two_account_http_requests_remain_isolated(network_app):
    from concurrent.futures import ThreadPoolExecutor
    client, _ = network_app
    a, _ = register(client, 'concurrent-http-a')
    b, _ = register(client, 'concurrent-http-b')
    category = client.get('/api/v1/categories', headers=a).json()['items'][0]['id']
    items = []
    for headers, name in ((a, 'Synthetic concurrent A'), (b, 'Synthetic concurrent B')):
        response = client.post('/api/v1/clothing-items', headers=headers,
            json={'name':name, 'category_id':category})
        assert response.status_code == 201
        items.append(response.json()['id'])
    def request(headers, method, path, payload=None):
        with httpx.Client(base_url=str(client.base_url), timeout=10, trust_env=False) as worker:
            return worker.request(method, path, headers=headers, json=payload)
    with ThreadPoolExecutor(max_workers=4) as pool:
        operations = [
            pool.submit(request, a, 'PUT', f'/api/v1/clothing-items/{items[0]}', {'name':'Updated synthetic A'}),
            pool.submit(request, b, 'PUT', f'/api/v1/clothing-items/{items[1]}', {'name':'Updated synthetic B'}),
            pool.submit(request, a, 'GET', f'/api/v1/clothing-items/{items[1]}'),
            pool.submit(request, b, 'GET', f'/api/v1/clothing-items/{items[0]}'),
        ]
        assert [future.result(timeout=15).status_code for future in operations] == [200,200,404,404]
    for headers, item in ((a, items[0]), (b, items[1])):
        assert {row['id'] for row in client.get('/api/v1/clothing-items', headers=headers).json()['items']} == {item}
        assert client.delete('/api/v1/auth/me', headers=headers).status_code == 204


def test_cancelled_http_sse_waiter_cannot_dispatch_after_lock_release(network_app):
    client, _ = network_app
    result = subprocess.run(['node', 'tests/qa/beta-mobile-lock-http.cjs',
                             str(client.base_url).rstrip('/'), 'cancel-release'],
                            capture_output=True, text=True, timeout=20)
    assert result.stdout.strip(), 'No safe cancellation diagnostic report'
    report = json.loads(result.stdout.strip().splitlines()[-1])
    evidence_path('mobile-cancel-release.json').write_text(json.dumps(report, indent=2))
    assert result.returncode == 0, 'Cancelled HTTP waiter dispatched to mocked provider after release'
    assert report['results']['cancel_release']['mock_dispatches'] == 0
    assert report['results']['cancel_release']['gate_cancel_context_present'] is True


def _wait_runtime(client, predicate, seconds=2):
    deadline = time.perf_counter()+seconds
    while time.perf_counter()<deadline:
        state = client.get('/__qa/runtime').json()
        if predicate(state):
            return state
        time.sleep(0.01)
    pytest.fail('Bounded synthetic stream-state deadline exceeded')


def test_http_disconnect_cancels_queued_gateway_without_cancel_endpoint(network_app):
    from threading import Event, Thread
    client, _ = network_app
    headers, _ = register(client, 'task5-disconnect')
    conversation = client.post('/api/v1/conversations', headers=headers,
                              json={'title':'Synthetic disconnect'}).json()['id']
    assert client.post('/__qa/lock',params={'action':'hold'}).status_code == 200
    status, close_client = Event(), Event()
    errors = []
    def stream():
        try:
            with httpx.Client(base_url=str(client.base_url), timeout=5,trust_env=False) as worker:
                with worker.stream('POST',f'/api/v1/conversations/{conversation}/chat/stream',headers=headers,
                    json={'content':'איך משלבים חולצה אדומה עם בז׳?', 'locale':'he','request_id':'synthetic-disconnect'}) as response:
                    assert response.status_code==200
                    for line in response.iter_lines():
                        if line=='event: status':
                            status.set();assert close_client.wait(3);break
        except Exception as error:
            errors.append(type(error).__name__)
    worker=Thread(target=stream)
    try:
        worker.start();assert status.wait(2)
        _wait_runtime(client,lambda state:state['gate_entries']==1)
        started=time.perf_counter();close_client.set();worker.join(2)
        assert not worker.is_alive() and not errors
        state=_wait_runtime(client,lambda state:state['gate_finished']==1 and state['gate_registered']==0)
        assert state['gate_cancelled']==1 and state['mock_dispatches']==0 and state['lock_held']
        evidence_path('disconnect-http.json').write_text(json.dumps({
            'status':'passed','transport':'real loopback HTTP','ai':'mocked',
            'elapsed_ms':round((time.perf_counter()-started)*1000),
            'cancel_endpoint_called':False,'mock_dispatches':0,'registry_entries':0},indent=2))
        client.post('/__qa/lock',params={'action':'release'})
        assert client.get('/__qa/runtime').json()['mock_dispatches']==0
    finally:
        close_client.set();client.post('/__qa/lock',params={'action':'release'});worker.join(3)
    assert client.delete('/api/v1/auth/me',headers=headers).status_code==204


def test_concurrent_http_sse_cancellation_is_scoped_to_owned_request(network_app):
    from threading import Thread
    client, _ = network_app
    a,_=register(client,'task5-sse-a');b,_=register(client,'task5-sse-b')
    chats=[client.post('/api/v1/conversations',headers=headers,json={'title':'Synthetic scoped SSE'}).json()['id']
           for headers in (a,b)]
    client.post('/__qa/lock',params={'action':'hold'})
    kinds=[[],[]];errors=[]
    def consume(index,headers):
        try:
            with httpx.Client(base_url=str(client.base_url),timeout=5,trust_env=False) as worker:
                with worker.stream('POST',f'/api/v1/conversations/{chats[index]}/chat/stream',headers=headers,
                    json={'content':'איך משלבים חולצה אדומה עם בז׳?','locale':'he','request_id':f'synthetic-scoped-{index}'}) as response:
                    assert response.status_code==200
                    for line in response.iter_lines():
                        if line.startswith('event: '):kinds[index].append(line[7:])
        except Exception as error:errors.append(type(error).__name__)
    workers=[Thread(target=consume,args=(0,a)),Thread(target=consume,args=(1,b))]
    try:
        for worker in workers:worker.start()
        _wait_runtime(client,lambda state:state['gate_entries']==2)
        # Neither a foreign account nor an unmatched request ID cancels A.
        assert client.post(f'/api/v1/conversations/{chats[0]}/chat/cancel',headers=b,
                           params={'request_id':'synthetic-scoped-0'}).status_code==404
        client.post(f'/api/v1/conversations/{chats[0]}/chat/cancel',headers=a,params={'request_id':'wrong'})
        assert client.get('/__qa/runtime').json()['gate_cancelled']==0
        client.post(f'/api/v1/conversations/{chats[0]}/chat/cancel',headers=a,params={'request_id':'synthetic-scoped-0'})
        workers[0].join(2)
        assert not workers[0].is_alive() and 'cancelled' in kinds[0] and 'done' not in kinds[0]
        state=client.get('/__qa/runtime').json()
        assert state['gate_cancelled']==1 and state['mock_dispatches']==0 and state['gate_registered']==1
        client.post('/__qa/lock',params={'action':'release'})
        workers[1].join(3)
        assert not workers[1].is_alive() and 'done' in kinds[1] and 'cancelled' not in kinds[1]
        state=_wait_runtime(client,lambda state:state['gate_registered']==0)
        assert state['mock_dispatches']==1 and not state['lock_held'] and not errors
        evidence_path('concurrent-sse-http.json').write_text(json.dumps({
            'status':'passed','ai':'mocked','foreign_cancel_status':404,
            'cancelled_request_dispatches':0,'other_request_dispatches':1,'registry_entries':0},indent=2))
    finally:
        client.post('/__qa/lock',params={'action':'release'})
        for worker in workers:worker.join(3)
    for headers in (a,b):assert client.delete('/api/v1/auth/me',headers=headers).status_code==204
