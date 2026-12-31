import os
import subprocess
import sys

import pytest
from prometheus_client import CollectorRegistry, generate_latest
from prometheus_client.multiprocess import MultiProcessCollector
from prometheus_client.parser import text_string_to_metric_families

from app.metrics.util import compact_worker_metrics, multiprocess_lock

_CHILD = """
import os
import time
from prometheus_client import Counter, Gauge, Histogram

requests = Counter('compact_test_requests_total', 'Test requests', ['path', 'status'])
duration = Histogram('compact_test_duration_seconds', 'Test duration', ['path'])
in_progress = Gauge(
    'compact_test_in_progress', 'Test requests in progress', multiprocess_mode='livesum'
)
requests.labels(path='/example', status='200').inc(2)
requests.labels(path='/other', status='404').inc(1)
duration.labels(path='/example').observe(0.25)
duration.labels(path='/other').observe(0.5)
in_progress.set(1)

wait = float(os.environ.get('WORKER_WAIT', '0'))
if wait:
    print('ready', flush=True)
    time.sleep(wait)
"""


def _start_worker(path, wait=0):
    env = os.environ.copy()
    env['PROMETHEUS_MULTIPROC_DIR'] = str(path)
    env['WORKER_WAIT'] = str(wait)
    process = subprocess.Popen(
        [sys.executable, '-c', _CHILD],
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    if wait:
        assert process.stdout.readline().strip() == 'ready'
    return process


def _samples(path):
    registry = CollectorRegistry()
    MultiProcessCollector(registry, path=str(path))
    with multiprocess_lock(str(path)):
        output = generate_latest(registry).decode()
    return {
        (sample.name, tuple(sorted(sample.labels.items()))): sample.value
        for family in text_string_to_metric_families(output)
        for sample in family.samples
    }


def _value(samples, name, **labels):
    return samples[(name, tuple(sorted(labels.items())))]


def test_worker_compaction_preserves_metrics_with_bounded_files(tmp_path):
    live = _start_worker(tmp_path, wait=30)
    try:
        for _ in range(4):
            worker = _start_worker(tmp_path)
            assert worker.wait(timeout=10) == 0, worker.stderr.read()
            compact_worker_metrics(worker.pid, path=str(tmp_path))

            assert (tmp_path / f'counter_{worker.pid}.db').exists() is False
            assert (tmp_path / f'histogram_{worker.pid}.db').exists() is False
            assert (tmp_path / f'gauge_livesum_{worker.pid}.db').exists() is False
            assert (tmp_path / f'counter_{live.pid}.db').exists()
            assert (tmp_path / f'histogram_{live.pid}.db').exists()
            assert (tmp_path / f'gauge_livesum_{live.pid}.db').exists()
            assert len(list(tmp_path.glob('*.db'))) == 5

        before = _samples(tmp_path)
        assert _value(
            before, 'compact_test_requests_total', path='/example', status='200'
        ) == 10
        assert _value(
            before, 'compact_test_requests_total', path='/other', status='404'
        ) == 5
        assert _value(before, 'compact_test_duration_seconds_count', path='/example') == 5
        assert _value(before, 'compact_test_duration_seconds_sum', path='/example') == 1.25
        assert _value(before, 'compact_test_duration_seconds_count', path='/other') == 5
        assert _value(before, 'compact_test_duration_seconds_sum', path='/other') == 2.5

        live.terminate()
        live.wait(timeout=10)
        compact_worker_metrics(live.pid, path=str(tmp_path))

        assert sorted(path.name for path in tmp_path.glob('*.db')) == [
            'counter_compacted.db',
            'histogram_compacted.db',
        ]
        after = _samples(tmp_path)
        for key, value in before.items():
            if not key[0].startswith('compact_test_in_progress'):
                assert after[key] == pytest.approx(value)
        assert not list(tmp_path.glob('.metrics_compact_*'))
    finally:
        if live.poll() is None:
            live.kill()
            live.wait(timeout=10)
