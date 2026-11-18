"""Offline safety checks: no Docker, model or real garment access."""
import importlib.util
import json
from pathlib import Path
import sys
import pytest

spec = importlib.util.spec_from_file_location('docker_vision_once', Path(__file__).with_name('run_docker_vision_once.py'))
probe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)

def test_isolated_server_command():
    cmd=probe.server_command('synthetic')
    for flag in ('--pull=never','--network=none','--read-only','--cpus=2','--memory=4g','--memory-swap=4g','--log-driver=none'):
        assert flag in cmd
    assert '-p' not in cmd and '--publish' not in cmd
    assert cmd[cmd.index('--mount')+1]=='type=volume,src=assorti_ollama_data,dst=/models,readonly,volume-subpath=models,volume-nocopy'
    assert 'OLLAMA_HOST=127.0.0.1:11434' in cmd
    assert '220s /bin/ollama serve' in cmd[-1]
    assert cmd[cmd.index('--entrypoint')+1]=='/bin/sh'

@pytest.mark.parametrize('change,code', [
    ({'pressure':2},'host_memory_pressure'),
    ({'free_bytes':7*probe.GIB},'host_disk_pressure'),
    ({'free_bytes':9*probe.GIB},'host_disk_pressure'),
    ({'swap_used_mib':1280},'host_swap_growth'),
    ({'swap_total_mib':3072},'host_swap_allocation_growth'),
])
def test_resource_abort_thresholds(change,code):
    baseline={'pressure':1,'free_bytes':10*probe.GIB,'swap_used_mib':1024,'swap_total_mib':2048}
    with pytest.raises(probe.StopProbe,match=code):probe.guard(dict(baseline,**change),baseline)

def test_normal_resources_pass():
    baseline={'pressure':1,'free_bytes':10*probe.GIB,'swap_used_mib':1024,'swap_total_mib':2048}
    probe.guard(baseline,baseline)

def test_exact_utf8_http_payload():
    body={'image':'SENSITIVE_BASE64','text':'שלום'}
    wire=probe.wire_request('POST','/api/chat',body)
    headers,payload=wire.split(b'\r\n\r\n',1)
    assert f'Content-Length: {len(payload)}'.encode() in headers
    assert json.loads(payload)==body
    assert wire.count(b'POST /api/chat HTTP/1.1')==1
    assert b'Connection: close' in headers

@pytest.mark.parametrize('chunked',[False,True])
def test_http_parser(chunked):
    body=b'{"done":true}'
    headers=b'HTTP/1.1 200 OK\r\n'
    if chunked:
        wire=headers+b'Transfer-Encoding: chunked\r\n\r\n'+hex(len(body))[2:].encode()+b'\r\n'+body+b'\r\n0\r\n\r\n'
    else:wire=headers+f'Content-Length: {len(body)}\r\n\r\n'.encode()+body
    assert probe.parse_http(wire)==(200,{'done':True})

def test_request_uses_stdin_without_retry(monkeypatch):
    starts=[]
    class Process:
        returncode=0
        def communicate(self,input=None,timeout=None):
            if input is not None:starts.append(input)
            return b'HTTP/1.1 200 OK\r\nContent-Length: 2\r\n\r\n{}',b''
        def poll(self):return 0
    def launch(command,**kw):
        assert 'SENSITIVE_BASE64' not in repr(command)
        assert command[:3]==['docker','exec','-i']
        return Process()
    monkeypatch.setattr(probe.subprocess,'Popen',launch)
    assert probe.request('fake-id','POST','/api/chat',{'image':'SENSITIVE_BASE64'},3,lambda:None)==(200,{})
    assert len(starts)==1

def test_invalid_envelope_and_response_bound():
    with pytest.raises(probe.StopProbe,match='response_envelope_invalid'):probe.parse_http(b'not HTTP')
    with pytest.raises(probe.StopProbe,match='response_too_large'):probe.parse_http(b'x'*(1024*1024+1))

def test_incomplete_output_and_safe_error():
    r=probe.validate_response(200,{'model':probe.MODEL,'done':False,'done_reason':'length','message':{'content':'{}'}})
    assert r['failure_category']=='incomplete_generation'
    r=probe.validate_response(500,{'error':'SECRET person@example.test'})
    assert r['loading_confirmed'] is None
    assert r['failure_category']=='upstream_http_error'
    assert 'SECRET' not in json.dumps(r) and 'person@example.test' not in json.dumps(r)

def test_describe_never_runs_docker(monkeypatch,capsys):
    monkeypatch.setattr(sys,'argv',['probe','--describe','--image','/synthetic.jpg','--json-out','/synthetic.json'])
    monkeypatch.setattr(probe.subprocess,'run',lambda *a,**k: (_ for _ in ()).throw(AssertionError('No execution allowed')))
    assert probe.main()==0
    plan=json.loads(capsys.readouterr().out)
    assert plan['creates_nothing'] and plan['max_inference_calls']==1


def test_valid_json_is_not_enough_without_completion_identity():
    content=json.dumps({'scene':'single_garment','bucket':'top','color':'red','layer_role':'base','pattern':'solid','material':None,'texture':None})
    body={'model':probe.MODEL,'done':True,'done_reason':'stop','message':{'content':content}}
    success=probe.validate_response(200,body)
    assert success['content_json_valid'] and success['raw_contract_valid']
    assert success['failure_category'] is None
    missing=dict(body);missing.pop('done')
    assert probe.validate_response(200,missing)['failure_category']=='completion_metadata_missing'
    assert probe.validate_response(200,dict(body,model='other'))['failure_category']=='returned_model_mismatch'
    assert probe.validate_response(200,[])['failure_category']=='unexpected_response_structure'


def test_other_container_workload_aborts_without_stopping_it(monkeypatch):
    monkeypatch.setattr(probe,'docker',lambda *a,**k: json.dumps({'Names':'unexpected-model-server','ID':'foreign','Image':'model:tag'}).encode())
    with pytest.raises(probe.StopProbe,match='other_container_workload_active'):
        probe.containers_quiet()
    monkeypatch.setattr(probe,'docker',lambda *a,**k: json.dumps({'Names':'own','ID':'own-id','Image':probe.IMAGE}).encode())
    probe.containers_quiet('own','own-id')


@pytest.mark.parametrize('error,code',[('unknown model architecture: SECRET','unsupported_model_architecture'),('read-only file system SECRET','readonly_store_write_attempt')])
def test_specific_safe_runtime_failure_codes(error,code):
    result=probe.validate_response(500,{'error':error})
    assert result['upstream_error_code']==code
    assert 'SECRET' not in json.dumps(result)
