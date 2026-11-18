"""Offline-only validation; these tests never connect to Docker."""
import importlib.util
import json
import subprocess
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location('qwen_integrity', Path(__file__).with_name('run_qwen_docker_integrity.py'))
probe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)

def _skip_without_private_evidence():
    evidence = probe.ROOT / 'docs/qa/evidence/ollama-store-comparison/manifest-comparison.json'
    if not evidence.is_file():
        pytest.skip('local Ollama manifest evidence is excluded from the public copy')

def test_pinned_plan_readonly_and_bounded():
    _skip_without_private_evidence()
    command, files = probe.plan('synthetic-probe')
    assert command[:2] == ['docker', 'run']
    for flag in ('--rm','--pull=never','--network=none','--read-only','--cap-drop=ALL','--memory=256m','--memory-swap=256m','--pids-limit=32'):
        assert flag in command
    assert command[command.index('--mount')+1] == 'type=volume,src=assorti_ollama_data,dst=/models,readonly,volume-subpath=models,volume-nocopy'
    assert command[command.index('--entrypoint')+1] == '/bin/sh'
    assert len(files)==5
    assert sum(size for _,_,size in files)==1889509321
    assert command[-1].count('sha256sum --strict --check -') == 5
    assert '180s' in command[-1]
    assert files[-1][2] == 1889496480

def test_metadata_failure_stops_before_run(monkeypatch):
    def check(args, timeout=5):
        return json.dumps([{'Id':probe.IMAGE,'Architecture':'amd64','Os':'linux','Config':{'Volumes':None}}])
    monkeypatch.setattr(probe,'call',check)
    monkeypatch.setattr(probe.subprocess,'run',lambda *a,**k: (_ for _ in ()).throw(AssertionError('Must not create helper')))
    import pytest
    with pytest.raises(RuntimeError,match='precondition'):
        probe.run()

def test_host_timeout_stops_only_owned_helper(monkeypatch,capsys):
    _skip_without_private_evidence()
    calls=[]
    queries=0
    def check(args, timeout=5):
        nonlocal queries
        calls.append(args)
        if args[:3]==['docker','image','inspect']:
            return json.dumps([{'Id':probe.IMAGE,'Architecture':'arm64','Os':'linux','Config':{'Volumes':None}}])
        if args[:3]==['docker','volume','inspect']:
            return json.dumps([{'Name':probe.VOLUME,'Driver':'local'}])
        if args[:3]==['docker','ps','-q']:
            return ''
        if args[:3]==['docker','ps','-aq']:
            queries+=1
            return 'a'*64 if queries==1 else ''
        if args[:2]==['docker','stop']:
            assert args==['docker','stop','--time','1','a'*64]
            return 'a'*64
        raise AssertionError(args)
    monkeypatch.setattr(probe,'call',check)
    monkeypatch.setattr(probe,'resources',lambda:{'synthetic':True})
    def timeout(args,**kwargs):
        assert args[:2]==['docker','run'] and kwargs['timeout']==185
        raise subprocess.TimeoutExpired(args,185)
    monkeypatch.setattr(probe.subprocess,'run',timeout)
    assert probe.run()==1
    result=json.loads(capsys.readouterr().out)
    assert result['failure']=='host_deadline_exceeded'
    assert result['cleanup_verified'] is True
    assert not any('rm' in c or 'prune' in c for c in calls)
