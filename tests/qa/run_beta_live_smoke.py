"""One-call synthetic Vision probe. Requires fresh, explicit live-run approval."""
from __future__ import annotations

import argparse
import json
import multiprocessing
import os
from pathlib import Path
import time


def supervise(worker, config, deadline_seconds):
    """Parent owns the deadline. Worker exceptions cannot reset or consume it."""
    if not 0 < deadline_seconds <= 300:
        raise ValueError('deadline must be > 0 and <= 300 seconds')
    context = multiprocessing.get_context('spawn')
    receiver, sender = context.Pipe(duplex=False)
    process = context.Process(target=worker, args=(sender, config))
    started = time.monotonic()
    report = {'approved_max_inference_calls': 1, 'inference_http_requests': 0,
              'production_settings_changed': False, 'real_garment_ground_truth': False,
              'overall_deadline_seconds': deadline_seconds}
    cleanup_reserve = min(.4, deadline_seconds / 3)
    operation_deadline = started + deadline_seconds - cleanup_reserve
    process.start()
    sender.close()
    complete = False
    try:
        while time.monotonic() < operation_deadline:
            remaining = operation_deadline - time.monotonic()
            if receiver.poll(max(0, min(remaining, .05))):
                try:
                    event = receiver.recv()
                except EOFError:
                    break
                report.update(event)
                if event.get('worker_complete'):
                    complete = True
                    break
            elif not process.is_alive():
                break
        if not complete:
            expired = time.monotonic() >= operation_deadline
            report.update(failure_category='timeout' if expired else 'worker_failure',
                          timeout_stage='overall_deadline' if expired else None)
    finally:
        # OS process termination closes the worker's client socket, even if Python
        # is blocked or catches an exception. No further inference call can start.
        if process.is_alive():
            process.terminate()
        process.join(cleanup_reserve / 2)
        if process.is_alive():
            process.kill()
            process.join(cleanup_reserve / 2)
        report['worker_reaped'] = not process.is_alive()
        report['worker_exit_code'] = process.exitcode
        receiver.close()
        if not process.is_alive():
            process.close()
    report['elapsed_seconds'] = round(time.monotonic() - started, 3)
    return report


def vision_worker(sender, config):
    # Import/configuration and image preparation are inside the overall deadline.
    os.environ['DATABASE_URL'] = 'sqlite:///:memory:'
    os.environ['DEBUG'] = 'false'
    import logging
    logging.disable(logging.CRITICAL)  # Only allowlisted diagnostics cross the pipe.
    import base64
    from io import BytesIO
    import httpx
    from PIL import Image, ImageDraw
    from app.ai.garment_analysis.analyzer import _vision_request
    from app.ai.garment_analysis.vision_diagnostics import classify_output
    from app.ai.gateway.ollama_gateway import OllamaGateway
    from app.ai.styling.image_processor import normalize_garment_images

    diagnostics = {}
    result = {'kind': 'vision', 'model': config['model'], 'synthetic_input': True}
    try:
        image = Image.new('RGB', (384, 384), 'white')
        ImageDraw.Draw(image).polygon([(135,75),(95,90),(50,155),(100,180),(120,150),
            (120,310),(265,310),(265,150),(285,180),(335,155),(290,90),(250,75)], fill='red')
        buffer = BytesIO()
        image.save(buffer, format='JPEG')
        normalized = normalize_garment_images(buffer.getvalue())
        result['preprocessing'] = {'production_normalizer': True, 'input_width':384,
            'input_height':384, 'vision_bytes':len(normalized.vision),
            'vision_ready':normalized.vision_ready}
        count = 0
        def on_request(request):
            nonlocal count
            count += 1
            if count > 1:
                raise RuntimeError('call budget exceeded')
            sender.send({'inference_http_requests': count, 'stage': 'http_request_pending'})
        with httpx.Client(timeout=config['request_timeout_seconds'], trust_env=False,
                          follow_redirects=False, event_hooks={'request': [on_request]}) as client:
            gateway = OllamaGateway(base_url='http://127.0.0.1:11434', model=config['model'],
                                    timeout_seconds=config['request_timeout_seconds'], client=client)
            result['request_parameters'] = {'stream': False, 'format': 'json',
                'temperature': .1, 'num_ctx': 1024, 'num_predict': 256, 'keep_alive': '5m'}
            sender.send(result.copy())
            raw = gateway.complete_with_image(_vision_request(),
                image_base64=base64.b64encode(normalized.vision).decode('ascii'),
                keep_alive='5m', timing=diagnostics)
            result.update(classify_output(raw, diagnostics))
    except BaseException as exc:
        from app.ai.garment_analysis.vision_diagnostics import failure_diagnostics
        result.update(failure_diagnostics(exc, diagnostics))
    finally:
        result['diagnostics'] = diagnostics
        result['worker_complete'] = True
        sender.send(result)
        sender.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', action='store_true', help='Only after explicit approval of this one-call run')
    parser.add_argument('--model', required=True)
    parser.add_argument('--deadline-seconds', type=float, default=180)
    parser.add_argument('--request-timeout-seconds', type=float, default=180)
    parser.add_argument('--json-out', type=Path, required=True)
    args = parser.parse_args()
    if not args.run:
        parser.error('Live inference requires explicit approval and --run')
    # Restrict identifiers to model tags, never userinfo, URLs or arbitrary text.
    import re
    if not re.fullmatch(r'[a-zA-Z0-9_.:/-]{1,128}', args.model) or '@' in args.model:
        parser.error('Invalid model identifier')
    if not 0 < args.request_timeout_seconds <= args.deadline_seconds <= 300:
        parser.error('Require 0 < request timeout <= deadline <= 300')
    args.json_out.parent.mkdir(parents=True, exist_ok=True)
    # Do not follow existing symlinks or truncate a pre-existing artifact.
    fd = os.open(args.json_out, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, 'w') as output:
        report = supervise(vision_worker, vars(args), args.deadline_seconds)
        json.dump(report, output, indent=2)
    print(json.dumps({'failure_category': report.get('failure_category'),
                      'inference_http_requests': report['inference_http_requests'],
                      'worker_reaped': report['worker_reaped']}))


if __name__ == '__main__':
    main()
