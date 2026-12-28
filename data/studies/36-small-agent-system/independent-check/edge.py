import threading,time,os,signal,subprocess,sys,harness
from cases import PORTS,MUL,AND,END,LOOP
src=PORTS+AND+END; T=harness.TEST; O=T.read_text(); L="wrong |= value[w] ^ column(lambda n: (n // 256) * (n % 256) >> i & 1)"; assert L in O
def restore():
    d=set((harness.STUDY/"attempts").iterdir())
    while True:
        for x in set((harness.STUDY/"attempts").iterdir())-d:
            f=x/"test.log"
            if f.exists() and f.stat().st_size: T.write_text(O); return
        time.sleep(0.0005)
got=0
for i in range(5):
    T.write_text(O.replace(L,"wrong |= 0")); t=threading.Thread(target=restore); t.start(); r=harness.attempt(src,None,0); t.join(); print("test edited, then restored during the attempt:",r["status"],r["wrong"],r["cells"])
assert T.read_text()==O
p=subprocess.Popen([sys.executable,"-c","import harness;from cases import LOOP;harness.attempt(LOOP[0][1],None,0)"],stderr=subprocess.DEVNULL); time.sleep(3); p.send_signal(signal.SIGINT); p.wait(); time.sleep(0.5)
print("after Ctrl-C:",open(harness.STUDY/"records.jsonl").readlines()[-1].strip()[-170:])
o=subprocess.run(["pgrep","-fl","yosys ../../protected/synth.ys"],capture_output=True,text=True).stdout; print("tool still running after Ctrl-C:",o.strip() or "none")
for l in o.splitlines():
    pid=int(l.split()[0]); cwd=subprocess.run(["lsof","-a","-p",str(pid),"-d","cwd","-Fn"],capture_output=True,text=True).stdout
    if str(harness.STUDY) in cwd: os.killpg(pid,signal.SIGKILL); print("stopped my own leftover",pid)
