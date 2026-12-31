import fcntl
import os
import tempfile
from contextlib import contextmanager

_METRIC_TYPES = ('counter', 'histogram')
_LOCK_FILENAME = '.metrics_multiprocess.lock'


@contextmanager
def multiprocess_lock(path, exclusive=False):
    """Coordinate metric compaction with scrapes in other processes."""
    lock_path = os.path.join(path, _LOCK_FILENAME)
    with open(lock_path, 'a+b') as lock_file:
        operation = fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH
        fcntl.flock(lock_file.fileno(), operation)
        try:
            yield
        finally:
            fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)


def _read_values(filename):
    from prometheus_client.mmap_dict import MmapedDict

    if not os.path.exists(filename):
        return {}
    return {
        key: (value, timestamp)
        for key, value, timestamp, _ in MmapedDict.read_all_values_from_file(filename)
    }


def _write_values(filename, values):
    from prometheus_client.mmap_dict import MmapedDict

    output = MmapedDict(filename)
    try:
        for key, (value, timestamp) in values.items():
            output.write_value(key, value, timestamp)
    finally:
        output.close()


def _compact_file(source, destination):
    values = _read_values(destination)
    for key, (value, timestamp) in _read_values(source).items():
        if key in values:
            previous_value, previous_timestamp = values[key]
            values[key] = (previous_value + value, max(previous_timestamp, timestamp))
        else:
            values[key] = (value, timestamp)

    fd, temporary = tempfile.mkstemp(
        prefix='.metrics_compact_', dir=os.path.dirname(destination)
    )
    os.close(fd)
    try:
        _write_values(temporary, values)
        os.replace(temporary, destination)
    finally:
        if os.path.exists(temporary):
            os.remove(temporary)


def compact_worker_metrics(pid, path=None):
    """Preserve a dead worker's counters and histograms in bounded files."""
    from prometheus_client.multiprocess import mark_process_dead

    if path is None:
        path = os.environ['PROMETHEUS_MULTIPROC_DIR']

    with multiprocess_lock(path, exclusive=True):
        try:
            for metric_type in _METRIC_TYPES:
                source = os.path.join(path, f'{metric_type}_{pid}.db')
                if not os.path.exists(source):
                    continue
                destination = os.path.join(path, f'{metric_type}_compacted.db')
                _compact_file(source, destination)
                os.remove(source)
        finally:
            mark_process_dead(pid, path)
