import multiprocessing
import os
import tempfile

cpu_cores = multiprocessing.cpu_count()

if num_workers := os.environ.get('GUNICORN_WORKERS'):
    workers = int(num_workers)
else:
    workers = max(4, cpu_cores // 2)
threads = 2

worker_tmp_dir = '/dev/shm'

bind = '0.0.0.0:5000'
umask = 0o007
reload = False

worker_class = 'gthread'

#logging
accesslog = '-'
errorlog = '-'

if gunicorn_max_requests := os.environ.get('GUNICORN_MAX_REQUESTS'):
    max_requests = int(gunicorn_max_requests)
else:
    max_requests = 2000

max_requests_jitter = 50

keepalive = 20


# Each worker writes its request metrics to files in this directory and /metrics adds them up.
if 'PROMETHEUS_MULTIPROC_DIR' not in os.environ:
    os.environ['PROMETHEUS_MULTIPROC_DIR'] = tempfile.mkdtemp(prefix='piefed_metrics_')


def child_exit(server, worker):
    # remove the dead worker's in-progress gauge file, for metrics.
    from prometheus_client.multiprocess import mark_process_dead    # normally we put imports at the top of the file but this one must be inside this function so that PROMETHEUS_MULTIPROC_DIR is set before the import happens
    mark_process_dead(worker.pid)
