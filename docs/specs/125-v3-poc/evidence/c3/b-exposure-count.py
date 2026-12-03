"""Count top-level tool starts, skill/start/task calls and jig literals in a native stream.

Usage: python3 b-exposure-count.py <stream.jsonl>
Expected (b-comparison.md): A 64 top-level starts, B 86; both 0 skill/task calls.
"""
import json,sys,collections,hashlib,re
p=sys.argv[1]; raw=open(p,'rb').read()
c=collections.Counter(); sub=collections.Counter(); skills=[]; tasks=[]; types=collections.Counter(); lit=collections.Counter()
for l in raw.split(b'\n'):
    if not l.strip(): continue
    o=json.loads(l); t=o.get('type'); types[t]+=1
    if t=='tool.execution_start':
        d=o.get('data',{}); n=d.get('toolName'); a=json.dumps(d.get('arguments',{}))
        if d.get('parentToolCallId'): sub[n]+=1; continue
        c[n]+=1
        if n=='skill': skills.append(d.get('arguments'))
        if n=='task': tasks.append({k:(v if k!='prompt' else v[:80]) for k,v in (d.get('arguments') or {}).items()})
        for w in ['jig:','spec-workflow','tdd-loop','bug-fix','independent-review','memory-sync','workflow.py','tdd.py','bug.py','review.py','/start','start/SKILL','SKILL.md']:
            if w in a: lit[w]+=1
print(json.dumps({"stream_sha256":hashlib.sha256(raw).hexdigest(),"top_level_starts":sum(c.values()),"by_tool":dict(c.most_common()),"subagent_nested_starts":dict(sub),"skill_calls":skills,"start_invoked":any('start' in json.dumps(s) for s in skills),"task_calls":tasks,"jig_literals_in_args":dict(lit),"skill_events":{k:v for k,v in types.items() if 'skill' in (k or '').lower()}},indent=1))
