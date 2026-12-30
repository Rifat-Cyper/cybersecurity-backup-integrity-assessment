"""Linux, Python 3.11+, non-root. Offline and self-contained. No external ZIP input."""
import csv,hashlib,json,os,platform,stat,tempfile,time,zipfile
from pathlib import Path
from datetime import datetime,timezone
from collections import Counter

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def mode(p):
    return format(stat.S_IMODE(p.stat().st_mode),'04o')
def inv(root):
    return {p.relative_to(root).as_posix(): (sha(p),mode(p)) for p in sorted(root.rglob('*')) if p.is_file()}
def write_check(path):
    # Open existing file for writing, never truncate or write data.
    try:
        fd=os.open(path,os.O_WRONLY)
    except PermissionError:
        return 'DENIED'
    os.close(fd)
    return 'OPEN'
def csvout(out,name,cols,rows):
    with (out/name).open('w',newline='') as f:
        w=csv.writer(f);w.writerow(cols.split());w.writerows(rows)
def run(out,base):
    stamp=datetime.now(timezone.utc).isoformat(timespec='seconds')
    print('RUN',stamp,'|',platform.system(),platform.python_version(),'| non-root | umask 0022')
    src=base/'source';src.mkdir(mode=0o700)
    for i in range(1,13):
        d=src/f'month-{i:02}';d.mkdir()
        for n,m,v in [('summary.csv',0o644,f'period,count\n{i},{4*i}\n'),('notes.txt',0o644,f'Generated exercise note for month {i}.\n'),('restricted.csv',0o600,f'item,units\nDEMO-{i:02},{2*i}\n'),('approved.txt',0o444,f'Approved test record {i}\n')]:
            p=d/n;p.write_text(v);p.chmod(m)
    ref=inv(src)
    before={n:write_check(src/n) for n in ref}
    assert len(ref)==48 and sum(v=='DENIED' for v in before.values())==12
    csvout(out,'baseline.csv','path sha256 mode write_open',[[n,*ref[n],before[n]] for n in ref])
    archive=base/'local.zip'
    with zipfile.ZipFile(archive,'w') as z:
        for n in ref:
            zi=zipfile.ZipInfo(n,(2026,1,1,0,0,0))
            zi.external_attr=stat.S_IMODE((src/n).stat().st_mode)<<16
            z.writestr(zi,(src/n).read_bytes())
    sealed=sha(archive)
    print('BASELINE 48 files | 12 restricted | 12 read-only | 24 ordinary')
    rows=[];summary=[];timings=[]
    for case in ['default','corrected','modified','missing','extra','mode_drift','archive_change']:
        dest=base/case;dest.mkdir(mode=0o700)
        used=archive
        if case=='archive_change':
            used=base/'changed.zip';used.write_bytes(archive.read_bytes()+b'TEST')
        if sha(used)!=sealed:
            print(case,'HOLD | archive digest mismatch | extraction skipped')
            summary.append([case,'FAIL','-','-','-','-','-','-','HOLD'])
            assert case=='archive_change' and not list(dest.iterdir())
            continue
        start=time.perf_counter_ns()
        with zipfile.ZipFile(used) as z:
            if z.testzip() is not None: raise RuntimeError('CRC error')
            z.extractall(dest)
            if case!='default':
                # Reapply only known modes from our pre-archive inventory.
                for n,(_,m) in ref.items():
                    if m not in ('0444','0600','0644'):raise ValueError('Unexpected mode')
                    (dest/n).chmod(int(m,8))
        timings.append([case,round((time.perf_counter_ns()-start)/1e6,3)])
        if case=='modified':(dest/'month-01/notes.txt').write_text('Controlled change')
        if case=='missing':(dest/'month-02/summary.csv').unlink()
        if case=='extra':(dest/'unexpected.txt').write_text('Test only')
        if case=='mode_drift':(dest/'month-03/restricted.csv').chmod(0o644)
        obs=inv(dest);counts=Counter()
        for n in sorted(set(obs)|set(ref)):
            a,m=ref.get(n,('',''));b,k=obs.get(n,('',''))
            w=write_check(dest/n) if b else ''
            state='EXTRA' if not a else 'MISSING' if not b else 'CONTENT' if a!=b else 'MODE' if m!=k else 'ACCESS' if w!=before[n] else 'MATCH'
            counts[state]+=1
            counts['content_ok']+=int(bool(a) and a==b)
            counts['mode_ok']+=int(bool(m) and m==k)
            counts['open_ro']+=int(m=='0444' and w=='OPEN')
            counts['wide']+=int(m=='0600' and k=='0644')
            rows.append([case,n,a,b,m,k,before.get(n,''),w,state])
        verdict='ACCEPT' if obs==ref and counts['MATCH']==len(ref) else 'HOLD'
        summary.append([case,'PASS',len(obs),counts['content_ok'],counts['mode_ok'],counts['wide'],counts['open_ro'],counts['MATCH'],verdict])
        print(f"{case:<14} {verdict:<6} | files {len(obs)} | match {counts['MATCH']} | wider {counts['wide']} | writable RO {counts['open_ro']}")
        if case in ('default','corrected'):
            for n in ['month-01/restricted.csv','month-01/approved.txt']:
                print(f'  {n:<24} {ref[n][1]} -> {obs[n][1]}   write-open {before[n]} -> {write_check(dest/n)}')
        assert (verdict=='ACCEPT')==(case=='corrected')
        if case=='default':assert counts['open_ro']==counts['wide']==12 and counts['content_ok']==48
        if case in ['modified','missing','extra','mode_drift']:
            assert counts[dict(modified='CONTENT',missing='MISSING',extra='EXTRA',mode_drift='MODE')[case]]==1
    csvout(out,'checks.csv','case path expected_hash actual_hash expected_mode actual_mode expected_write actual_write outcome',rows)
    csvout(out,'summary.csv','case archive files content_matches mode_matches wider_modes writable_readonly exact_matches decision',summary)
    csvout(out,'timing.csv','case extract_crc_mode_ms',timings)
    (out/'run.json').write_text(json.dumps(dict(utc=stamp,python=platform.python_version(),system=platform.system(),archive_sha256=sealed,rows=len(rows)),indent=2))
    print(len(rows),'comparisons | 5/5 deliberate faults held')
if __name__=='__main__':
    if os.geteuid()==0 or platform.system()!='Linux' or not __debug__:raise SystemExit('Run as a normal Linux user with assertions enabled.')
    out=Path('evidence');out.mkdir(exist_ok=False)
    old=os.umask(0o022)
    try:
        with tempfile.TemporaryDirectory() as tmp:run(out,Path(tmp))
    finally:os.umask(old)
