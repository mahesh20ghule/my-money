"""Run the My Money UI test suite.

  python tests/run_tests.py                 all cases, 2 browsers in parallel
  python tests/run_tests.py --only GATE     only cases whose id starts with GATE
  python tests/run_tests.py --workers 4

Needs Python 3.9+ and Playwright:  pip install playwright  &&  python -m playwright install chromium
No Google account or internet needed: Google is faked in mock_google.py. Results go to tests/out/.
"""
import argparse, csv, json, multiprocessing as mp, sys, time
from collections import Counter
import harness
import cases_core, cases_forms, cases_more, cases_quality  # noqa: F401  (registers the cases)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--only', default='')
    ap.add_argument('--workers', type=int, default=2)
    a = ap.parse_args()
    cases = [c for c in harness.CASES if c['id'].startswith(tuple(a.only.split(',')))] if a.only else harness.CASES
    ids = [c['id'] for c in cases]
    dup = [k for k, v in Counter(c['id'] for c in harness.CASES).items() if v > 1]
    if dup: sys.exit(f'duplicate ids: {dup}')
    srv, base = harness.serve()
    t0 = time.time()
    chunks = [ids[i::a.workers] for i in range(a.workers)]
    with mp.get_context('fork').Pool(a.workers) as pool:
        results = [r for part in pool.map(harness.worker, [(ch, base) for ch in chunks]) for r in part]
    order = {i: k for k, i in enumerate(ids)}
    results.sort(key=lambda r: order[r['id']])
    harness.OUT.mkdir(exist_ok=True)
    json.dump(results, open(harness.OUT / 'results.json', 'w'), indent=1, ensure_ascii=False)
    with open(harness.OUT / 'results.csv', 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.writer(f); w.writerow(['ID', 'Area', 'Test', 'Expected', 'Result', 'Details', 'Seconds'])
        for r in results: w.writerow([r['id'], r['area'], r['title'], r['expected'], r['status'], r['message'], r['seconds']])
    passed = sum(r['status'] == 'PASS' for r in results)
    print(f'\n{passed} / {len(results)} passed in {time.time() - t0:.0f}s')
    for r in results:
        if r['status'] != 'PASS': print(f"  FAIL {r['id']}: {r['message'][:200]}")
    srv.shutdown()
    sys.exit(0 if passed == len(results) else 1)


if __name__ == '__main__':
    main()
