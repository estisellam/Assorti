"""One real-image Docker Vision call. Default --describe never contacts Docker."""
from __future__ import annotations
import argparse
import hashlib
import http.client
import io
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import time
import uuid

IMAGE = 'sha256:a6149234667efc71d37766d61c1a16f24c33e4cd7a0bf4125c44a7e47e2419c4'
VOLUME = 'assorti_ollama_data'
MODEL = 'qwen3-vl:2b-instruct'
MANIFEST = 'ea422f1e73652a95479954d8572d3c8c6022f628ce2d38a1a04aae1b7f2d5300'
MANIFEST_PATH = '/models/manifests/registry.ollama.ai/library/qwen3-vl/2b-instruct'
GIB = 1024**3
ROOT = Path(__file__).resolve().parents[2]

class StopProbe(Exception):
    """Fixed diagnostic code; never includes private response/payload text."""


def docker(args, timeout=5):
    try:
        r = subprocess.run(['docker', *args], capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        raise StopProbe('docker_metadata_timeout') from exc
    if r.returncode or r.stderr.strip():
        raise StopProbe('docker_metadata_failure')
    return r.stdout


def snapshot():
    fs = os.statvfs('/System/Volumes/Data')
    try:
        r = subprocess.run(['sysctl', 'vm.swapusage', 'kern.memorystatus_vm_pressure_level'],
                           capture_output=True, text=True, timeout=2, check=True)
    except (subprocess.TimeoutExpired, subprocess.CalledProcessError) as exc:
        raise StopProbe('resource_monitor_unavailable') from exc
    pressure = re.search(r'pressure_level:\s*(\d+)', r.stdout)
    swap = re.search(r'total\s*=\s*([\d.]+)M\s+used\s*=\s*([\d.]+)M', r.stdout)
    if not pressure or not swap:
        raise StopProbe('resource_monitor_unparseable')
    return {'free_bytes': fs.f_bavail * fs.f_frsize, 'pressure': int(pressure[1]),
            'swap_total_mib': float(swap[1]), 'swap_used_mib': float(swap[2])}


def guard(now, baseline):
    if now['pressure'] != 1:
        raise StopProbe('host_memory_pressure')
    if now['free_bytes'] < 8 * GIB or baseline['free_bytes'] - now['free_bytes'] >= GIB // 2:
        raise StopProbe('host_disk_pressure')
    if now['swap_used_mib'] - baseline['swap_used_mib'] >= 256:
        raise StopProbe('host_swap_growth')
    if now['swap_total_mib'] - baseline['swap_total_mib'] >= 1024:
        raise StopProbe('host_swap_allocation_growth')


def process_quiet():
    r = subprocess.run(['ps', '-axo', 'comm=,args='], capture_output=True, text=True, timeout=2, check=True)
    for line in r.stdout.splitlines():
        # Native inference runners only; do not stop native services or user apps.
        if 'llama-server' in line or re.search(r'ollama\s+runner\b', line):
            raise StopProbe('other_model_runner_active')


def containers_quiet(own_name=None, own_id=None):
    raw = docker(['ps', '--no-trunc', '--format', '{{json .}}'], 2).decode()
    for line in raw.splitlines():
        d = json.loads(line)
        if own_name and d.get('Names') == own_name and d.get('ID') == own_id:
            continue
        if (d.get('Names') == 'bridge-postgres' and d.get('Image') == 'postgres:15'
                and d.get('ID') == '980e37241b240603132df062674f54b9fe16ec3cceeff19d2b49575a4cba28fd'):
            continue
        raise StopProbe('other_container_workload_active')


def server_command(name):
    shell = ('set -eu; test -x /bin/bash || exit 120; command -v timeout >/dev/null || exit 121; '
             'command -v cat >/dev/null || exit 122; command -v sha256sum >/dev/null || exit 123; '
             'exec timeout --signal=TERM --kill-after=3s 220s /bin/ollama serve')
    return ['run', '-d', '--pull=never', '--name', name, '--label', 'assorti.qa.vision=' + name,
            '--network=none', '--read-only', '--cap-drop=ALL', '--security-opt=no-new-privileges',
            '--cpus=2', '--memory=4g', '--memory-swap=4g', '--pids-limit=256', '--log-driver=none',
            '--tmpfs', '/tmp:rw,nosuid,nodev,size=512m',
            '--tmpfs', '/root/.ollama:rw,nosuid,nodev,noexec,size=16m,mode=0700',
            '--mount', 'type=volume,src=' + VOLUME + ',dst=/models,readonly,volume-subpath=models,volume-nocopy',
            '-e', 'OLLAMA_HOST=127.0.0.1:11434', '-e', 'OLLAMA_MODELS=/models',
            '-e', 'OLLAMA_NUM_PARALLEL=1', '-e', 'OLLAMA_MAX_LOADED_MODELS=1', '-e', 'OLLAMA_NOPRUNE=true',
            '--entrypoint', '/bin/sh', IMAGE, '-ec', shell]


def wire_request(method, path, body=None):
    encoded = b'' if body is None else json.dumps(body, separators=(',', ':')).encode()
    return (f'{method} {path} HTTP/1.1\r\nHost: 127.0.0.1\r\n'
            f'Content-Type: application/json\r\nContent-Length: {len(encoded)}\r\n'
            'Connection: close\r\n\r\n').encode() + encoded


class SocketBuffer:
    def __init__(self, data): self.data = data
    def makefile(self, *args, **kwargs): return io.BytesIO(self.data)


def parse_http(data):
    if len(data) > 1024 * 1024:
        raise StopProbe('response_too_large')
    try:
        response = http.client.HTTPResponse(SocketBuffer(data))
        response.begin()
        return response.status, json.loads(response.read())
    except (ValueError, http.client.HTTPException, OSError) as exc:
        raise StopProbe('response_envelope_invalid') from exc


def request(cid, method, path, body, timeout, monitor):
    # No curl install or published port: bash's loopback socket is inside the
    # network-none container. JSON/image bytes are stdin, never command arguments.
    command = ['docker', 'exec', '-i', cid, 'timeout', '--signal=TERM', '--kill-after=2s', str(timeout) + 's',
               '/bin/bash', '-ec', 'exec 3<>/dev/tcp/127.0.0.1/11434; cat >&3; cat <&3']
    proc = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    end = time.monotonic() + timeout
    data = wire_request(method, path, body)
    first = True
    try:
        while True:
            remaining = end - time.monotonic()
            if remaining <= 0:
                raise StopProbe('http_deadline')
            monitor()
            try:
                out, _ = proc.communicate(input=data if first else None, timeout=min(.5, remaining))
                if proc.returncode:
                    raise StopProbe('container_http_transport')
                return parse_http(out)
            except subprocess.TimeoutExpired:
                first = False
    finally:
        if proc.poll() is None:
            proc.kill()
        proc.communicate(timeout=2)


def payload(image):
    os.environ['DEBUG'] = 'false'
    os.environ['DATABASE_URL'] = 'sqlite:///:memory:'
    import logging
    logging.disable(logging.CRITICAL)
    import base64
    from app.ai.styling.image_processor import normalize_garment_images
    from app.ai.garment_analysis.analyzer import _vision_request
    normalized = normalize_garment_images(image.read_bytes())
    if not normalized.vision_ready:
        raise StopProbe('image_preprocessing_failure')
    r = _vision_request()
    return {'model': MODEL, 'stream': False, 'keep_alive': '5m', 'format': r.response_format,
            'messages': [{'role': m.role, 'content': m.content,
                          **({'images': [base64.b64encode(normalized.vision).decode()]} if i == len(r.messages)-1 else {})}
                         for i, m in enumerate(r.messages)],
            'options': {'temperature': r.temperature, 'num_ctx': r.num_ctx, 'num_predict': r.max_output_tokens}}


def validate_response(status, body):
    from app.ai.garment_analysis.vision_diagnostics import classify_output, safe_envelope_diagnostics
    result = {'upstream_http_status': status}
    result.update(safe_envelope_diagnostics(body))
    if isinstance(body, dict) and isinstance(body.get('error'), str):
        error = body['error'][:1024].lower()
        if 'unknown model architecture' in error:
            result['upstream_error_code'] = 'unsupported_model_architecture'
        elif 'read-only file system' in error:
            result['upstream_error_code'] = 'readonly_store_write_attempt'
    if status != 200 or not isinstance(body, dict) or body.get('error'):
        result['failure_category'] = ('upstream_http_error' if status != 200 else
                                      'unexpected_response_structure' if not isinstance(body, dict) else 'model_error')
        result['loading_confirmed'] = None
        return result
    content = body.get('message', {}).get('content') if isinstance(body.get('message'), dict) else None
    result['loading_confirmed'] = bool(content) or None
    result['returned_model_matches'] = body.get('model') == MODEL
    result.update(classify_output(content, result))
    if not result.get('failure_category') and body.get('done') is not True:
        result['failure_category'] = 'completion_metadata_missing'
    if not result.get('failure_category') and not result['returned_model_matches']:
        result['failure_category'] = 'returned_model_mismatch'
    try:
        result['content_json_valid'] = isinstance(json.loads(content), dict)
    except (ValueError, TypeError): result['content_json_valid'] = False
    result['raw_contract_valid'] = (result['content_json_valid'] and result.get('missing_required_count') == 0
                                    and result.get('invalid_value_count') == 0)
    return result


def execute(image, output):
    baseline = snapshot()
    guard(baseline, baseline)
    if baseline['swap_used_mib'] > 2048:
        raise StopProbe('baseline_swap_too_high')
    process_quiet()
    containers_quiet()
    info = json.loads(docker(['info', '--format', '{{json .}}']))
    if not info.get('ServerVersion') or not 7 * GIB <= info.get('MemTotal', 0) <= 9 * GIB:
        raise StopProbe('docker_resource_precondition')
    im = json.loads(docker(['image', 'inspect', IMAGE]))[0]
    if im['Id'] != IMAGE or im.get('Architecture') != 'arm64' or im.get('Os') != 'linux' or im['Config'].get('Volumes'):
        raise StopProbe('image_precondition')
    vol = json.loads(docker(['volume', 'inspect', VOLUME]))[0]
    if vol['Name'] != VOLUME or vol['Driver'] != 'local': raise StopProbe('volume_precondition')
    if docker(['ps', '-q', '--filter', 'volume=' + VOLUME]).strip(): raise StopProbe('source_volume_active')
    data = payload(image)
    fd = os.open(output, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    name = 'assorti-vision-once-' + uuid.uuid4().hex
    result = {'before': baseline, 'inference_attempts': 0, 'model': MODEL, 'manifest_sha256': MANIFEST,
              'model_copies': 0, 'name': name, 'resource_samples': [], 'ground_truth_available': False}
    start = time.monotonic()
    deadline = start + 240
    cid = None
    call_start = None
    last_sample = 0.0
    def monitor():
        nonlocal last_sample
        if time.monotonic() >= deadline - 30: raise StopProbe('overall_deadline')
        if time.monotonic() - last_sample >= 2:
            current = snapshot()
            result['resource_samples'].append(current)
            guard(current, baseline)
            process_quiet()
            containers_quiet(name, cid)
            last_sample = time.monotonic()
    try:
        cid = docker(server_command(name), 10).decode().strip()
        if not re.fullmatch(r'[0-9a-f]{64}', cid): raise StopProbe('container_id_invalid')
        detail = json.loads(docker(['inspect', cid]))[0]
        mounts = detail['Mounts']
        if not any(m.get('Name') == VOLUME and m['Destination'] == '/models' and not m['RW'] for m in mounts):
            raise StopProbe('readonly_mount_not_confirmed')
        if any(m['Type'] == 'volume' and m.get('Name') != VOLUME for m in mounts):
            raise StopProbe('unexpected_volume')
        if detail['HostConfig']['NetworkMode'] != 'none' or not detail['HostConfig']['ReadonlyRootfs']:
            raise StopProbe('isolation_precondition')
        ready = time.monotonic() + 30
        while True:
            monitor()
            try:
                status, version = request(cid, 'GET', '/api/version', None, 2, monitor)
                if status == 200: break
            except StopProbe as exc:
                if str(exc) not in ('container_http_transport', 'http_deadline'): raise
            if time.monotonic() >= ready: raise StopProbe('server_readiness_timeout')
            time.sleep(.5)
        result['server_version'] = version.get('version')
        if result['server_version'] != '0.24.0': raise StopProbe('server_version_differs')
        observed = docker(['exec', cid, 'sha256sum', MANIFEST_PATH]).decode().split()[0]
        if observed != MANIFEST: raise StopProbe('manifest_changed')
        status, meta = request(cid, 'POST', '/api/show', {'model': MODEL}, 5, monitor)
        details = meta.get('details', {}) if isinstance(meta, dict) else {}
        architecture = meta.get('model_info', {}).get('general.architecture') if isinstance(meta, dict) else None
        result['metadata'] = {'family': details.get('family'), 'quantization': details.get('quantization_level'),
                              'architecture': architecture}
        if status != 200 or details.get('family') != 'qwen3vl' or details.get('quantization_level') != 'Q4_K_M':
            raise StopProbe('model_metadata_differs')
        result['startup_seconds'] = round(time.monotonic() - start, 3)
        monitor()
        result['inference_attempts'] = 1
        call_start = time.monotonic()
        status, body = request(cid, 'POST', '/api/chat', data, 180, monitor)
        result['vision_http_seconds'] = round(time.monotonic() - call_start, 3)
        result.update(validate_response(status, body))
        state = json.loads(docker(['inspect', cid]))[0]['State']
        result['container_oom_killed'] = state.get('OOMKilled')
    except StopProbe as exc:
        result['failure_category'] = str(exc)
        if call_start is not None:
            result['vision_http_seconds'] = round(time.monotonic() - call_start, 3)
    except Exception as exc:
        result['failure_category'] = 'harness_error'
        result['exception_type'] = type(exc).__name__
    finally:
        if cid and re.fullmatch(r'[0-9a-f]{64}', cid):
            try:
                state = json.loads(docker(['inspect', cid, '--format', '{{json .State}}'], 2))
                result['container_final_state'] = {k: state.get(k) for k in ('Running', 'ExitCode', 'OOMKilled')}
            except StopProbe:
                result['container_state_unavailable'] = True
        try:
            owned = docker(['ps', '-aq', '--filter', 'label=assorti.qa.vision=' + name], 3).decode().split()
            if len(owned) > 1: raise StopProbe('ownership_ambiguous')
            for owned_id in owned:
                docker(['stop', '--time', '2', owned_id], 5)
                docker(['rm', owned_id], 3)
            result['cleanup_verified'] = not docker(['ps', '-aq', '--filter', 'label=assorti.qa.vision=' + name], 3).strip()
        except StopProbe as exc:
            result['cleanup_verified'] = False
            result['cleanup_failure'] = str(exc)
        try: result['after'] = snapshot()
        except StopProbe: result['after_monitor_unavailable'] = True
        result['overall_seconds'] = round(time.monotonic() - start, 3)
        with os.fdopen(fd, 'w') as f: json.dump(result, f, indent=2)
    print(json.dumps({'inference_attempts': result['inference_attempts'],
                      'failure_category': result.get('failure_category'), 'cleanup_verified': result['cleanup_verified']}))
    return 0 if not result.get('failure_category') and result.get('cleanup_verified') else 1


def main():
    p = argparse.ArgumentParser(description=__doc__)
    mode = p.add_mutually_exclusive_group()
    mode.add_argument('--run', action='store_true')
    mode.add_argument('--describe', action='store_true')
    p.add_argument('--image', type=Path, required=True)
    p.add_argument('--json-out', type=Path, required=True)
    a = p.parse_args()
    if not a.run:
        print(json.dumps({'creates_nothing': True, 'server_command': ['docker', *server_command('assorti-vision-once-UNIQUE')],
                          'max_inference_calls': 1, 'startup_seconds': 30, 'inference_seconds': 180,
                          'overall_seconds': 240, 'image': str(a.image), 'json_out': str(a.json_out)}, indent=2))
        return 0
    if not a.image.is_file(): p.error('Approved image missing')
    if not a.json_out.parent.is_dir(): p.error('Output directory must already exist')
    try:
        return execute(a.image, a.json_out)
    except StopProbe as exc:
        print(json.dumps({'failure_category': str(exc), 'inference_attempts': 0, 'stage': 'preflight'}))
        return 1

if __name__ == '__main__': raise SystemExit(main())
