"""Pinned zero-copy QA probe. --describe is inert; --run requires explicit approval."""
from __future__ import annotations
import argparse
import hashlib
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
MANIFEST = 'ea422f1e73652a95479954d8572d3c8c6022f628ce2d38a1a04aae1b7f2d5300'
ROOT = Path(__file__).resolve().parents[2]

def plan(name):
    inventory = json.loads((ROOT / 'docs/qa/evidence/ollama-store-comparison/manifest-comparison.json').read_text())
    record = inventory['docker']['qwen3-vl/2b-instruct']
    raw = json.dumps(record['manifest'], separators=(',', ':')).encode()
    if hashlib.sha256(raw).hexdigest() != MANIFEST or record['manifest_sha256'] != MANIFEST:
        raise ValueError('Expected manifest cannot be identified reliably')
    entries = [record['manifest']['config'], *record['manifest']['layers']]
    refs = {}
    for e in entries:
        digest = e['digest']
        if not re.fullmatch(r'sha256:[0-9a-f]{64}', digest) or type(e['size']) is not int:
            raise ValueError('Invalid pinned reference')
        if digest in refs and refs[digest] != e['size']:
            raise ValueError('Conflicting reference sizes')
        refs[digest] = e['size']
    files = [(MANIFEST, '/models/' + record['manifest_relative_path'], len(raw))]
    # Fail on small metadata first; read the large model only after those pass.
    files += [(d[7:], '/models/blobs/' + d.replace(':', '-'), size)
              for d, size in sorted(refs.items(), key=lambda item: item[1])]
    body = ['set -eu', 'test ! -L /models/blobs']
    for digest, path, size in files:
        quoted = shlex.quote(path)
        body += [f'test -f {quoted}', f'test ! -L {quoted}',
                 f'test "$(stat -c %s -- {quoted})" -eq {size}',
                 'printf \'%s\\n\' ' + shlex.quote(digest + '  ' + path) + ' | sha256sum --strict --check -']
    shell = ('set -eu; command -v timeout >/dev/null; command -v stat >/dev/null; '
             'command -v sha256sum >/dev/null; exec timeout --signal=TERM --kill-after=2s 180s '
             '/bin/sh -ec ' + shlex.quote('\n'.join(body)))
    command = ['docker', 'run', '--rm', '--pull=never', '--name', name,
               '--label', 'assorti.qa.integrity=' + name,
               '--network=none', '--read-only', '--cap-drop=ALL',
               '--security-opt=no-new-privileges', '--cpus=1', '--memory=256m',
               '--memory-swap=256m', '--pids-limit=32', '--log-driver=none',
               '--mount', 'type=volume,src=' + VOLUME + ',dst=/models,readonly,volume-subpath=models,volume-nocopy',
               '--entrypoint', '/bin/sh', IMAGE, '-ec', shell]
    return command, files

def call(args, timeout=5):
    r = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
    if r.returncode or r.stderr.strip():
        raise RuntimeError(r.stderr.strip()[:600] or 'Docker check failed')
    return r.stdout

def resources():
    fs = os.statvfs('/System/Volumes/Data')
    result = {'free_disk_bytes': fs.f_bavail * fs.f_frsize}
    r = subprocess.run(['sysctl', 'vm.swapusage', 'kern.memorystatus_vm_pressure_level'],
                       capture_output=True, text=True, timeout=5)
    result['memory_observation'] = r.stdout.strip()
    return result

def run():
    # These checks are read-only; no helper is created until all succeed.
    image = json.loads(call(['docker', 'image', 'inspect', IMAGE]))[0]
    if image['Id'] != IMAGE or image.get('Architecture') != 'arm64' or image.get('Os') != 'linux' or image['Config'].get('Volumes'):
        raise RuntimeError('Image/platform/declared-volume precondition failed')
    volume = json.loads(call(['docker', 'volume', 'inspect', VOLUME]))[0]
    if volume['Name'] != VOLUME or volume['Driver'] != 'local':
        raise RuntimeError('Volume identity precondition failed')
    if call(['docker', 'ps', '-q', '--filter', 'volume=' + VOLUME]).strip():
        raise RuntimeError('Source volume has an active container; stop without changes')
    name = 'assorti-qwen-integrity-' + uuid.uuid4().hex
    command, files = plan(name)
    before = resources()
    started = time.monotonic()
    result = {'before': before, 'image': IMAGE, 'volume': VOLUME, 'probe_name': name,
              'files_checked_expected': len(files), 'inference_calls': 0, 'model_copies': 0}
    try:
        r = subprocess.run(command, capture_output=True, text=True, timeout=185)
        result.update(exit_code=r.returncode, stdout=r.stdout[:4000], stderr=r.stderr[:2000],
                      integrity_passed=r.returncode == 0 and r.stdout.count(': OK') == len(files))
    except subprocess.TimeoutExpired:
        result.update(integrity_passed=False, failure='host_deadline_exceeded')
    finally:
        # No image/volume/old-container removal. Only this uniquely labelled helper
        # may be stopped. --rm removes it after it exits.
        try:
            owned = call(['docker', 'ps', '-aq', '--filter', 'label=assorti.qa.integrity=' + name], 3).split()
            if len(owned) > 1:
                raise RuntimeError('Unexpected ownership result')
            for cid in owned:
                if not re.fullmatch(r'[0-9a-f]{12,64}', cid):
                    raise RuntimeError('Unexpected helper identity')
                try:
                    call(['docker', 'stop', '--time', '1', cid], 4)
                except RuntimeError:
                    # It may have exited and auto-removed after the ownership query.
                    # The following independent inventory decides cleanup status.
                    pass
            result['cleanup_verified'] = not call(['docker', 'ps', '-aq', '--filter', 'label=assorti.qa.integrity=' + name], 3).strip()
        except (RuntimeError, subprocess.TimeoutExpired) as exc:
            result.update(cleanup_verified=False, cleanup_error=type(exc).__name__)
        result['supervised_elapsed_seconds'] = round(time.monotonic() - started, 3)
    result['after'] = resources()
    print(json.dumps(result, indent=2))
    return 0 if result.get('integrity_passed') and result.get('cleanup_verified') else 1

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--run', action='store_true')
    mode.add_argument('--describe', action='store_true')
    args = parser.parse_args()
    if not args.run:
        command, files = plan('assorti-qwen-integrity-UNIQUE')
        print(json.dumps({'creates_nothing': True, 'command': command,
                          'files': [{'sha256': d, 'path': p, 'bytes': s} for d,p,s in files],
                          'inner_timeout_seconds': 180, 'host_command_timeout_seconds': 185,
                          'cleanup_checks_total_timeout_seconds': 10}, indent=2))
        return 0
    return run()

if __name__ == '__main__':
    raise SystemExit(main())
