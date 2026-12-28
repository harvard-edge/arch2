import json
L=lambda p:[json.loads(x) for x in open(p)]
for d,r in (("rerun","repaired"),("atk","repaired-attacks"),("norule","repaired-without-rule/study"),("prev","audited-version/study")):
    o,n=L(f"{d}/receipts/{r}/records.jsonl"),L(f"{d}/study/records.jsonl")
    ks=("design","netlist","checks","ended","cases","wrong","cells","status")
    print(d,len(o),len(n),"field mismatches:",[(i,k,a.get(k),b.get(k)) for i,(a,b) in enumerate(zip(o,n)) for k in ks if a.get(k)!=b.get(k)])
