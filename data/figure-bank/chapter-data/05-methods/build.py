"""Reproduce the HLS clock-screen contingency table and plot from the sampled release."""
import argparse
from collections import Counter, defaultdict
import csv
from datetime import datetime, timezone
from decimal import Decimal
import gzip
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import platform
import re
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
import zipfile

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[3]
RECORD = 'https://zenodo.org/api/records/13131703/files/hlsfactory_workdir_design_space_sampled.tar.gz/content'
ARCHIVE_SHA = 'c0207cbf2ff4e4e688533da493b7499096b854ca91a6effa1c3c1426fa633f6c'
PACK = BASE / 'raw' / 'reports.zip'
EPOCH = '1722297600'
os.environ['SOURCE_DATE_EPOCH'] = EPOCH
os.environ['MPLBACKEND'] = 'Agg'
import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib import font_manager
import numpy as np
import PIL
sys.path.insert(0, str(ROOT / 'book/_python'))
from plots import apply_style, COLORS

D = Decimal
def sha(data):
    return hashlib.sha256(data).hexdigest()

def file_hash(path):
    return sha(path.read_bytes())

def json_text(value):
    return json.dumps(value, sort_keys=True, indent=2) + '\n'

def csv_bytes(rows):
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=rows[0], lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue().encode()

def verify_archive(path):
    if file_hash(path) != ARCHIVE_SHA:
        raise ValueError('Downloaded archive differs from frozen release')
    keep = {}
    checks = {}
    all_dirs = set()
    with tarfile.open(path, 'r|gz') as archive:
        for entry in archive:
            parts = PurePosixPath(entry.name).parts
            if len(parts) < 3 or not parts[1].endswith('__post_frontend'):
                continue
            key = '/'.join(parts[1:3])
            all_dirs.add(key)
            if len(parts) != 4 or not entry.isfile():
                continue
            name = parts[3]
            if name in {'data_design.json', 'data_hls.json', 'data_implementation.json', 'execution_time_data.json'} or name.startswith('timeout__'):
                keep[f'{key}/{name}'] = archive.extractfile(entry).read()
            if name in {'hls_template.tcl', 'timing.rpt'}:
                data = archive.extractfile(entry).read()
                s = data.decode()
                record = checks.setdefault(key, {})
                if name == 'hls_template.tcl':
                    record['device'] = re.findall(r'^set_part (\S+)\s*$', s, re.M)[0]
                    record['hls_target_ns'] = re.findall(r'^create_clock -period ([\d.]+) -name default\s*$', s, re.M)[0]
                    record['template_sha256'] = sha(data)
                else:
                    assert re.search(r'^\| Design State\s+: Routed$', s, re.M)
                    clock_block = s.split('| Clock Summary\n')[1].split('| Intra Clock Table')[0]
                    clocks = re.findall(r'^([\w./-]+)\s+\{[^}]+\}\s+([\d.]+)', clock_block, re.M)
                    assert len(clocks) == 1 and clocks[0][0] == 'ap_clk'
                    intra_clock = s.split('| Intra Clock Table\n')[1].split('| Inter Clock Table')[0]
                    wns = re.findall(r'^ap_clk\s+([-\d.]+)\s+', intra_clock, re.M)
                    assert len(wns) == 1
                    record['routed_target_ns'] = clocks[0][1]
                    record['routed_setup_wns_ns'] = wns[0]
                    record['routed_report_sha256'] = sha(data)
                    record['routed_tool'] = re.search(r'^\| Tool Version\s+: (.+)$', s, re.M)[1]
    assert all_dirs == set(checks)
    keep['report-index.json'] = json_text(checks).encode()
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, 'w') as dest:
        for name, data in sorted(keep.items()):
            entry = zipfile.ZipInfo(name)
            entry.compress_type = zipfile.ZIP_DEFLATED
            entry.external_attr = 0o644 << 16
            dest.writestr(entry, data)
    if PACK.exists() and PACK.read_bytes() != stream.getvalue():
        raise ValueError('Archive reconstruction differs from retained source packet')
    if not PACK.exists():
        PACK.write_bytes(stream.getvalue())

def extract():
    rows = []
    with zipfile.ZipFile(PACK) as source:
        index = json.loads(source.read('report-index.json'))
        names = set(source.namelist())
        selected_device = min(row['device'] for row in index.values() if 'routed_target_ns' in row)
        def load(candidate, name):
            key = candidate + '/' + name
            return json.loads(source.read(key), parse_float=D) if key in names else {}
        for candidate, record in sorted(index.items()):
            suite, name = candidate.split('/')
            hls = load(candidate, 'data_hls.json')
            design = load(candidate, 'data_design.json')
            impl = load(candidate, 'data_implementation.json')
            markers = [n.rsplit('/',1)[1] for n in sorted(names) if n.startswith(candidate+'/timeout__')]
            target = D(record['hls_target_ns'])
            est = D(hls['clock_period']) * D(10)**9 if hls else None
            wns = D(record['routed_setup_wns_ns']) if 'routed_setup_wns_ns' in record else None
            if design:
                assert design['part'] == record['device'] and D(design['target_clock_period']) == target
            assert bool(impl) == (wns is not None)
            if impl:
                assert D(impl['timing__wns']) == wns
                assert D(impl['timing__clock_period']) == D(record['routed_target_ns'])
            if record['device'] != selected_device:
                reason = 'other device'
            elif est is None or wns is None:
                reason = ','.join(markers) or 'missing report'
            elif not (est.is_finite() and wns.is_finite() and est > 0 and target > 0):
                reason = 'invalid timing field'
            elif D(record['routed_target_ns']) != target:
                reason = 'clock constraints differ'
            else:
                reason = ''
            rows.append(dict(suite=suite.removesuffix('_xilinx__post_frontend'), variant=name,
                device=record['device'], hls_target_ns=target, hls_estimate_ns=format(est.normalize(),'f') if est is not None else '',
                routed_target_ns=record.get('routed_target_ns',''), routed_setup_wns_ns=wns if wns is not None else '',
                hls_verdict=('met' if est <= target else 'missed') if est is not None else '',
                routed_verdict=('met' if wns >= 0 else 'missed') if wns is not None else '',
                exclusion=reason))
    return rows

def summarize(rows):
    paired = [r for r in rows if not r['exclusion']]
    counts = Counter((r['hls_verdict'], r['routed_verdict']) for r in paired)
    cells = []
    for hls in ('met','missed'):
        total = sum(counts[hls,r] for r in ('met','missed'))
        for routed in ('met','missed'):
            count = counts[hls,routed]
            cells.append(dict(hls_verdict=hls, routed_verdict=routed, variants=count,
                paired_row_total=total, percent_of_paired_row=format(D(100)*count/total,'.1f') if total else ''))
    return cells

def plot(cells, target):
    apply_style()
    mpl.rcParams['svg.hashsalt'] = 'ch05-hls-routed-clock'
    fig, ax = plt.subplots(figsize=(5.35, 2.55))
    fig.subplots_adjust(left=.32,right=.98,bottom=.13,top=.73)
    ax.set(xlim=(0,2),ylim=(2,0))
    ax.set_axis_off()
    ax.text(1,-.72,'Routed setup timing',ha='center',weight='bold',fontsize=10)
    for j, label in enumerate(('Met target','Missed target')):
        ax.text(j+.5,-.17,label,ha='center',fontsize=9)
    for i in range(2):
        group = cells[i*2:i*2+2]
        ax.text(-.08,i+.42,('HLS met target','HLS missed target')[i],ha='right',va='center',weight='bold',fontsize=9)
        ax.text(-.08,i+.71,f"{group[0]['paired_row_total']} paired variants",ha='right',va='center',fontsize=8,color=COLORS['muted'])
        for j,cell in enumerate(group):
            tint = 'row' if not cell['paired_row_total'] else ('evidence_tint','constraints_tint')[j]
            ax.add_patch(plt.Rectangle((j+.02,i+.035),.96,.92,color=COLORS[tint],lw=0))
            ax.text(j+.5,i+.40,str(cell['variants']),ha='center',va='center',weight='bold',fontsize=14)
            share = cell['percent_of_paired_row']
            ax.text(j+.5,i+.70,f'{share}%' if share else 'No denominator',ha='center',va='center',fontsize=8)
    for ext in ('svg','pdf','png'):
        fig.savefig(target/f'clock-screen.{ext}',dpi=300,bbox_inches='tight',pad_inches=.10)
    plt.close(fig)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    select = parser.add_mutually_exclusive_group()
    select.add_argument('--archive', type=Path, help='Check original Zenodo archive and rebuild source packet')
    select.add_argument('--fetch',action='store_true',help='Fetch and check the original archive against the packet')
    args = parser.parse_args()
    if args.archive:
        verify_archive(args.archive)
    elif args.fetch:
        with tempfile.TemporaryDirectory(dir=BASE) as tmp:
            path = Path(tmp)/'source.tar.gz'
            subprocess.run(['curl','--fail','--location','--retry','3','--max-time','120',RECORD,'-o',str(path)],check=True)
            verify_archive(path)
    rows = extract()
    cells = summarize(rows)
    paths = {sub:BASE/sub for sub in ('figures','derived')}
    for path in paths.values():
        path.mkdir(exist_ok=True)
    (paths['derived']/'variants.csv').write_bytes(csv_bytes(rows))
    (paths['derived']/'clock-screen.csv').write_bytes(csv_bytes(cells))
    plot(cells,paths['figures'])
    files = [*paths['derived'].glob('*.csv'),*paths['figures'].glob('clock-screen.*')]
    inputs = [PACK,BASE/'raw/zenodo-record.json', BASE/'spec.md',BASE/'source-log.md',Path(__file__), ROOT/'book/_python/plots.py',ROOT/'book/_styles/arch2.mplstyle']
    dirty = subprocess.check_output(['git','status','--porcelain=v1','--untracked-files=normal'],cwd=ROOT,text=True).strip()
    manifest = dict(utc=datetime.now(timezone.utc).isoformat(),
        base_commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
        worktree_dirty=bool(dirty), source_script_sha256=file_hash(Path(__file__)),
        command='python3 build.py', source_replay='python3 build.py --fetch',
        source_url=RECORD, source_archive_sha256=ARCHIVE_SHA, source_archive_name='hlsfactory_workdir_design_space_sampled.tar.gz',
        methods='Deterministic extraction and plot. Upstream OptDSL seed 64. SOURCE_DATE_EPOCH='+EPOCH,
        inputs={str(p.relative_to(ROOT)):file_hash(p) for p in inputs},
        outputs={str(p.relative_to(BASE)):file_hash(p) for p in sorted(files)},
        runtime=dict(python=sys.version,matplotlib=mpl.__version__,numpy=np.__version__,pillow=PIL.__version__,platform=platform.platform(),machine=platform.machine(),
            font=font_manager.findfont('Arial'),font_sha256=file_hash(Path(font_manager.findfont('Arial')))),
        status='Unaudited producer run')
    (BASE/'manifest.json').write_text(json_text(manifest))
    print(csv_bytes(cells).decode(),Counter(r['exclusion'] or 'paired' for r in rows),sep='\n')

if __name__ == '__main__':
    main()
