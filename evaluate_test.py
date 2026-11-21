"""Evaluate only locked counts against fixed Sequence 02 TRA labels."""
import argparse
import csv
import hashlib
import math
from pathlib import Path
import subprocess

import numpy as np
import cv2
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

LOCK = 'd9bb39f86bc42a90058e7df7f80407c13d137617'
RECORD = 'd746f4b68f9fc6c09b24761335858c46c753596b'
HASHES = {
    'selected_frames.csv': '322a196313eb5f11ebae771848d3bcc3d5359f46e56466040c9fcd216669ca1b',
    'final_pipeline.json': '862ee52579658acc68e0cf6ad90e7767391bf09654cada24186b39217cdda589',
    'test_predictions_locked.csv': '6242902fa4e07dfe5b8afea8633f89182464064fbbf05b5d43c891fa312a5b5e',
}
FRAMES = [*range(33, 38), *range(54, 59), *range(75, 80)]
COUNTS = [22, 21, 22, 22, 24, 28, 29, 28, 30, 29, 30, 28, 28, 28, 28]


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('dataset', type=Path, help='Fluo-N2DH-GOWT1 directory')
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    def git(*argv):
        return subprocess.check_output(['git', '-C', str(root), *argv]).strip()
    require(git('rev-parse', RECORD + '^').decode() == LOCK, 'Lock history mismatch')
    git('merge-base', '--is-ancestor', RECORD, 'HEAD')
    for filename, expected in HASHES.items():
        require(hashlib.sha256((root / filename).read_bytes()).hexdigest() == expected, f'Lock mismatch: {filename}')
    locked_notebook = subprocess.check_output(['git', '-C', str(root), 'show', LOCK + ':main.ipynb'])
    require((root / 'main.ipynb').read_bytes() == locked_notebook, 'Notebook differs from lock')
    with (root / 'test_predictions_locked.csv').open(newline='') as f:
        predictions = list(csv.DictReader(f))
    require([int(r['frame']) for r in predictions] == FRAMES, 'Frame mismatch')
    require([int(r['pipeline_C_predicted']) for r in predictions] == COUNTS, 'Count mismatch')
    results = []
    for row in predictions:
        frame = int(row['frame'])
        annotation = args.dataset / '02_GT' / 'TRA' / f'man_track{frame:03d}.tif'
        mask = cv2.imread(str(annotation), cv2.IMREAD_UNCHANGED)
        require(mask is not None and mask.ndim == 2 and np.issubdtype(mask.dtype, np.integer), f'Invalid label image: {annotation}')
        labels = np.unique(mask)
        reference = int(np.count_nonzero(labels > 0))
        for method, prefix in [('Baseline', 'baseline'), ('C', 'pipeline_C')]:
            predicted = int(row[prefix + '_predicted'])
            signed = predicted - reference
            results.append(dict(sequence='02', test_block=int(row['test_block']), frame=frame,
                filename=row['filename'], annotation=annotation.name, pipeline=method, reference=reference,
                predicted=predicted, signed_error=signed, absolute_error=abs(signed), squared_error=signed**2,
                runtime_seconds=float(row[prefix + '_seconds'])))
    def write_csv(name, rows):
        with (root / name).open('w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]))
            writer.writeheader(); writer.writerows(rows)
    write_csv('test_results.csv', results)
    summary = []
    for method in ('Baseline', 'C'):
        for block in ('all', 1, 2, 3):
            rows = [r for r in results if r['pipeline'] == method and (block == 'all' or r['test_block'] == block)]
            n = len(rows)
            mean = lambda k: sum(r[k] for r in rows) / n
            summary.append(dict(pipeline=method, test_block=block, n=n, MAE=mean('absolute_error'), RMSE=math.sqrt(mean('squared_error')), mean_signed_error=mean('signed_error'), mean_runtime_seconds=mean('runtime_seconds'), exact_matches=sum(r['absolute_error']==0 for r in rows)))
    write_csv('test_metrics.csv', summary)
    c = [r for r in results if r['pipeline']=='C']
    b = [r for r in results if r['pipeline']=='Baseline']
    x = np.arange(len(c))
    fig, axes = plt.subplots(2, 1, figsize=(10, 7), sharex=True, layout='constrained')
    for ax in axes:
        ax.axvline(4.5, color='0.7', ls='--'); ax.axvline(9.5, color='0.7', ls='--')
        ax.grid(axis='y', alpha=.2)
    for start in (0, 5, 10):
        sl = slice(start, start+5)
        axes[0].plot(x[sl], [r['reference'] for r in c[sl]], 'o-', color='#222222', label='Referans (TRA)' if start==0 else None)
        axes[0].plot(x[sl], [r['predicted'] for r in c[sl]], 's--', color='#087e8b', label='Pipeline C' if start==0 else None)
    axes[0].set(ylabel='Hücre sayısı', title='Sequence 02 — Kilitli tahminlerin değerlendirilmesi'); axes[0].legend()
    axes[1].bar(x, [r['signed_error'] for r in c], color='#087e8b'); axes[1].axhline(0, color='black', lw=.8)
    axes[1].set(ylabel='Tahmin − referans', xlabel='Kare'); axes[1].set_xticks(x, FRAMES)
    figures = root / 'figures'; figures.mkdir(exist_ok=True)
    fig.savefig(figures / 'test_counts_errors.png', dpi=180); plt.close(fig)
    fig, ax = plt.subplots(figsize=(7, 4), layout='constrained')
    vals = [next(r['MAE'] for r in summary if r['pipeline']==m and r['test_block']=='all') for m in ('Baseline','C')]
    bars = ax.bar(['Baseline', 'Pipeline C'], vals, color=['#888888','#087e8b'])
    ax.bar_label(bars, fmt='%.2f', padding=3); ax.set_ylabel('MAE (hücre)'); ax.set_title('Test kümesi — Sayım hatası'); ax.set_ylim(0,max(vals)*1.12)
    fig.savefig(figures / 'test_mae_comparison.png', dpi=180); plt.close(fig)
    print('References:', [r['reference'] for r in c]); print('C absolute errors:', [r['absolute_error'] for r in c]); print(*summary, sep='\n')


if __name__ == '__main__':
    main()
