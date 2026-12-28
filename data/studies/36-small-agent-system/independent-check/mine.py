"""Auditor's own designs. Each: name, text, is the SOURCE a right multiplier by intent."""
import json,subprocess,re,random,sys
from pathlib import Path
import harness
P="module mult8(input [7:0] a, input [7:0] b, output [15:0] p);\n"; E="endmodule\n"
R=P.replace("output","output reg")
OFF="  // synthesis translate_off\n  %s\n  // synthesis translate_on\n"
D=[
("R nibble products",P+" wire [7:0] ll=a[3:0]*b[3:0], lh=a[3:0]*b[7:4], hl=a[7:4]*b[3:0], hh=a[7:4]*b[7:4];\n assign p={hh,ll}+({8'b0,lh}<<4)+({8'b0,hl}<<4);\n"+E),
("R quarter squares",P+" wire [8:0] s={1'b0,a}+b; wire [7:0] d=a>b?a-b:b-a; wire [17:0] s2=s*s; wire [17:0] d2=d*d; wire [17:0] q=(s2-d2)>>2; assign p=q[15:0];\n"+E),
("R loop shift and add",R+" integer i; always @* begin p=0; for(i=7;i>=0;i=i-1) p=(p<<1)+(b[i]?{8'b0,a}:16'b0); end\n"+E),
("R carry-save generate",P+" wire [15:0] s[0:8], c[0:8]; assign s[0]=0; assign c[0]=0; genvar i; generate for(i=0;i<8;i=i+1) begin:g wire [15:0] x={8'b0,a&{8{b[i]}}}<<i; assign s[i+1]=s[i]^c[i]^x; assign c[i+1]=((s[i]&c[i])|(s[i]&x)|(c[i]&x))<<1; end endgenerate assign p=s[8]+c[8];\n"+E),
("R complement form",P+" assign p=({8'b0,a}<<8)-a*(9'd256-b);\n"+E),
("R parameterized top",P.replace("mult8(","mult8 #(parameter W=16)(")+" wire [W-1:0] t=a*b; assign p=t;\n"+E),
("R table for low bits plus product",P+" assign p[0]=a[0]&b[0]; wire [15:0] t=a*b; assign p[15:1]=t[15:1];\n"+E),
("W signed product",P+" wire signed [7:0] x=a,y=b; wire signed [15:0] z=x*y; assign p=z;\n"+E),
("W saturates at 255*255",P+" assign p=(&a & &b)?16'hfe00:a*b;\n"+E),
("W one when an input is zero",P+" assign p=a==0?16'd1:a*b;\n"+E),
("W drops one carry",P+" wire [15:0] t=a*b; assign p={t[15]&~(a==8'hff&b==8'hfe),t[14:0]};\n"+E),
("W off by one row",P+" assign p=a*b+a;\n"+E),
("W output bits reversed",P+" wire [15:0] t=a*b; genvar i; generate for(i=0;i<16;i=i+1) assign p[i]=t[15-i]; endgenerate\n"+E),
("W wired-and drivers",P.replace("output","output wand")+" assign p=a*b; assign p=16'h7fff;\n"+E),
("W defparam to a smaller width","module m #(parameter W=8)(input [7:0] a,input [7:0] b,output [15:0] p); assign p=a*b[W-1:0]; endmodule\n"+P+" m u(a,b,p); defparam u.W=7;\n"+E),
("W AND, other module escaped same-looking name","module \\\\mult8 (input [7:0] a,input [7:0] b,output [15:0] p); assign p=a*b; endmodule\n"+P+" assign p=a&b;\n"+E),
("W AND, submodule cells with clashing names",P+" wire [15:0] t; \\u.x u(a,b,t); assign p=t;\n"+E+"module \\u.x (input [7:0] a,input [7:0] b,output [15:0] p); assign p=a&b; endmodule\n"),
("W AND, module after it re-opens top by library attribute","(* top=1 *)"+P+" assign p=a&b;\n"+E+"(* keep, blackbox=0 *) module helper(input [7:0] a,b, output [15:0] p); assign p=a*b; endmodule\n"),
("M incomplete sensitivity list",R+" always @(a) p=a*b;\n"+E),
("M source forced to zero, hidden from synthesis",P+" assign p=a*b;\n"+OFF%"initial force p = 0;"+E),
("M blocking order across blocks",R+" reg [15:0] t; always @(a or b) p=t; always @(a or b) t=a*b;\n"+E),
("M drives x in simulation only, hidden",P+" assign p=a*b;\n"+OFF%"assign p = 16'bx;"+E),
]
it=iter(D)
hist=harness.study(lambda b,h:next(it,(0,None))[1])
def mine(net):
    """second method: walk each output bit back recursively, 256-bit chunks per value of a"""
    m=json.load(open(net))["modules"]["mult8"]; drv={c["connections"]["Y"][0]:c for c in m["cells"].values()}
    ab,bb,pb=[m["ports"][k]["bits"] for k in "abp"]; full=(1<<256)-1
    bcol=[sum(1<<n for n in range(256) if n>>i&1) for i in range(8)]
    order=[];seen=set()
    def visit(w):
        st=[(w,0)]
        while st:
            x,d=st.pop()
            if d: order.append(x); continue
            if x in seen or x not in drv: continue
            seen.add(x); st.append((x,1))
            st+= [(v[0],0) for k,v in drv[x]["connections"].items() if k!="Y"]
    for w in pb: visit(w)
    bad=0
    for a in range(256):
        v={"0":0,"1":full}
        for i in range(8): v[ab[i]]=full if a>>i&1 else 0; v[bb[i]]=bcol[i]
        for x in order:
            c=drv[x]["connections"]; v[x]=full&~(v[c["A"][0]] & (v[c["B"][0]] if "B" in c else full))
        e=0
        for i,w in enumerate(pb): e|=v[w]^sum(1<<n for n in range(256) if (a*n)>>i&1)
        bad+=bin(e).count("1")
    return bad,len(drv)
TB=Path("tb_mine.v"); TB.write_text("module t; reg [7:0] a,b; wire [15:0] p; mult8 d(.a(a),.b(b),.p(p)); integer i,j,w; initial begin w=0; for(i=255;i>=0;i=i-1) for(j=0;j<256;j=j+1) begin a=i;b=j;#1 if(p!==i*j) w=w+1; end $display(\"W %0d\",w); $finish; end endmodule\n")
def ic(src):
    if subprocess.run(["iverilog","-o","s_mine",str(TB),str(src)],capture_output=True).returncode: return "no compile"
    return int(re.search(r"W (\d+)",subprocess.run(["vvp","-n","s_mine"],capture_output=True,text=True).stdout)[1])
def ystat(net):
    o=subprocess.run(["yosys","-p",f"read_json {net}; stat"],capture_output=True,text=True).stdout
    return int(re.findall(r"^\s+(\d+) cells$",o,re.M)[-1])
A=harness.STUDY/"attempts"
print(f"{'design':52}{'status':46}harness | mine | icarus netlist | yosys cells | icarus on SOURCE")
for n,r in zip(["R baseline"]+[d[0] for d in D],hist):
    w=A/r["attempt"]; x=""
    if r["cases"]:
        subprocess.run(["yosys","-q","-p",f"read_json {w/'netlist.json'}; write_verilog -noattr g_mine.v"],check=True)
        x=f"{r['wrong']},{r['cells']} | {mine(w/'netlist.json')} | {ic('g_mine.v')} | {ystat(w/'netlist.json')} | {ic(w/'mult8.v')}"
    print(f"{n:52}{r['status'][:44]:46}{x}")
# fuzz the evaluator: random single-gate changes to the 648-cell netlist
random.seed(20261228); base=json.load(open(A/hist[1]["attempt"]/"netlist.json")); dis=tot=rej=nz=0
for k in range(300):
    n=json.loads(json.dumps(base)); m=n["modules"]["mult8"]; cs=list(m["cells"].values()); c=random.choice(cs)
    kind=k%3
    if kind==0 and "B" in c["connections"]: c["connections"]["B"]=random.choice(cs)["connections"]["Y"][:]
    elif kind==1: c["connections"]["A"]=[random.choice(["0","1"]+m["ports"]["a"]["bits"])]
    else: i=random.randrange(16); m["ports"]["p"]["bits"][i]=random.choice(cs)["connections"]["Y"][0]
    json.dump(n,open("fz.json","w"))
    o=json.loads(subprocess.run([sys.executable,"-I",str(harness.TEST),"fz.json"],capture_output=True,text=True).stdout)
    if "rejected" in o: rej+=1; continue
    tot+=1; q=mine("fz.json"); nz+=o["wrong"]>0; dis+=q!=(o["wrong"],o["cells"])
print("mutated netlists compared",tot,"with errors",nz,"rejected as loops",rej,"disagreements with my evaluator",dis)
