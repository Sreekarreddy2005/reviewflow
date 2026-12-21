"""MacBook remote worker: pulls queued reviews from the deployed portal and runs local AI."""
import logging
import os
import time
import httpx
from dotenv import load_dotenv
from pathlib import Path
from review import evaluate, feedback

load_dotenv(Path(__file__).resolve().parent / '.env')
logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s')
log = logging.getLogger('reviewflow-worker')


def headers(token):
    return {'X-Reviewflow': '1', 'X-Worker-Token': token, 'Content-Type': 'application/json'}


def run_once(client, base_url, token):
    res = client.post(f'{base_url}/api/worker/lease', json={}, headers=headers(token), timeout=30)
    res.raise_for_status()
    job = res.json().get('job')
    if not job:
        return False
    sid = job['id']
    log.info('Reviewing submission #%s (v%s)...', sid, job['version'])
    try:
        if job['attempts'] >= 3:
            raise RuntimeError('Repeated worker interruptions')
        report = evaluate(job['policy'], job['payload'])
        text = feedback(report)
    except Exception as exc:
        log.warning('Review %s interrupted (%s)', sid, type(exc).__name__)
        text = 'Agent could not complete verification. Check worker resources and retry.'
        report = {'status': 'Manual review', 'score': None, 'summary': text, 'issues': [], 'holds': [text]}
    done = client.post(
        f'{base_url}/api/worker/{sid}/complete',
        json={'report': report, 'text': text, 'attempts': job['attempts']},
        headers=headers(token),
        timeout=60,
    )
    done.raise_for_status()
    log.info('Completed submission #%s -> %s (score: %s)', sid, report['status'], report.get('score'))
    return True


def main():
    base_url = (os.getenv('REVIEW_URL') or '').rstrip('/')
    token = os.getenv('WORKER_TOKEN') or ''
    if not base_url or not token:
        raise SystemExit('Set REVIEW_URL and WORKER_TOKEN in .env before starting remote_worker.py')
    log.info('Polling %s using model %s', base_url, os.getenv('OPENAI_MODEL') or 'default')
    with httpx.Client() as client:
        while True:
            try:
                if run_once(client, base_url, token):
                    continue
            except KeyboardInterrupt:
                break
            except Exception as exc:
                log.warning('Worker poll error: %s', exc)
            time.sleep(5)


if __name__ == '__main__':
    main()
