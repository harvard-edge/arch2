import hashlib,os
S=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
m={}
for l in open(S+"/receipts/manifest.txt"):
    p=l.rstrip("\n").split("  ",1)
    if len(p)==2 and len(p[0])==64: m[p[1].removeprefix("./")]=p[0]
bad=[f for f,h in m.items() if not os.path.exists(f"{S}/{f}") or hashlib.sha256(open(f"{S}/{f}","rb").read()).hexdigest()!=h]
fs={os.path.relpath(os.path.join(a,f),S) for a,_,b in os.walk(S) for f in b}
print("listed",len(m),"on disk",len(fs),"mismatched or missing",bad,"unlisted",sorted(fs-set(m)))
