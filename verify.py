"""Independently recalculate the lab verdicts from saved observations."""
import csv,sys
from pathlib import Path
from collections import Counter
def read(path):
    with path.open(newline='') as f:return list(csv.DictReader(f))
def verify(folder):
    folder=Path(folder)
    baseline={r['path']:r for r in read(folder/'baseline.csv')}
    assert len(baseline)==48
    data=read(folder/'checks.csv')
    summary=read(folder/'summary.csv')
    assert len(data)==289 and len(summary)==7
    for s in summary:
        case=s['case']
        rr=[r for r in data if r['case']==case]
        if case=='archive_change':
            assert not rr and s['archive']=='FAIL' and s['decision']=='HOLD'
            print('archive_change: recorded pre-extraction hold, no file rows')
            continue
        assert len(rr)==len({r['path'] for r in rr}) and all(p in {r['path'] for r in rr} for p in baseline)
        mismatches=Counter()
        for r in rr:
            b=baseline.get(r['path'])
            if b is None:mismatches['extra']+=1
            elif not r['actual_hash']:mismatches['missing']+=1
            else:
                for k,field in [('hash','sha256'),('mode','mode'),('write','write_open')]:
                    if b[field]!=r['actual_'+k]:mismatches[k]+=1
        decision='HOLD' if mismatches else 'ACCEPT'
        assert decision==s['decision']
        print(case,decision,dict(mismatches))
    return data
if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable Python assertions')
    cases=sys.argv[1:] or ['r1/evidence','r2/evidence']
    all_data=[verify(d) for d in cases]
    if len(cases)>1:
        assert all(d==all_data[0] for d in all_data)
        print('All 289 file comparison rows agree across runs.')
