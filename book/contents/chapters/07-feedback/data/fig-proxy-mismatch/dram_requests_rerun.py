"""Rerun the two retained inputs in a scratch directory and count output addresses."""
import os,sys,shutil,contextlib,io,hashlib
import numpy as np
from scalesim.scale_sim import scalesim
S,W=sys.argv[1:3]
for rid in ('model_baseline_32x32','ai_wide_16x64'):
    src=f'{S}/recorded/reference/runs/{rid}'; d=f'{W}/07-sim2/{rid}'; os.makedirs(d,exist_ok=True)
    for f in ('scale.cfg','topology.csv','layout.csv'): shutil.copy(f'{src}/inputs/{f}',d)
    with contextlib.redirect_stdout(io.StringIO()):
        s=scalesim(save_disk_space=True,verbose=False,config=d+'/scale.cfg',topology=d+'/topology.csv',layout=d+'/layout.csv',input_type_gemm=True)
        s.run_scale(top_path=d+'/out')
    for l in s.runner.single_layer_sim_object_list:
        ms=l.memory_system; b=ms.ofmap_buf
        dram=b.get_trace_matrix()[:,1:]; dv=dram[dram!=-1]
        sram=np.asarray(l.compute_system.get_demand_matrices()[2])
        sv=sram[sram!=-1]
        print(rid,'counter',b.get_num_accesses(),'dram addr',dv.size,'sram addr',sv.size,'same order',np.array_equal(dv,sv),'distinct',np.unique(dv).size,'excess',b.get_num_accesses()-dv.size)
    a=[f for r,_,fs in os.walk(d+'/out') for f in [r+'/'+x for x in fs] if f.endswith('DETAILED_ACCESS_REPORT.csv')]
    r=f'{src}/scalesim-results/{rid}/DETAILED_ACCESS_REPORT.csv'
    print('report identical to record',[hashlib.sha256(open(x,'rb').read()).digest()==hashlib.sha256(open(r,'rb').read()).digest() for x in a])
