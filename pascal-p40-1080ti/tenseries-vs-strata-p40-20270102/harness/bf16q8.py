#!/usr/bin/env python3
"""bf16q8.py SRC DST: copy a GGUF, storing the BF16 and F32 matrices of its layers (attn_k, attn_v, ssm_alpha, ssm_beta, indexer.attn_k, indexer.attn_q_b, indexer.proj) as Q8_0 (Tenseries c1ce77b can't load BF16 there).
Everything else is copied byte for byte. Q8_0 as in the GGUF format: blocks of 32, f16 scale = max|x|/127, round half away from zero."""
import sys,struct,re,mmap,numpy as np
src,dst=sys.argv[1:3]; h=open(src,'rb'); r=lambda s:struct.unpack('<'+s,h.read(struct.calcsize('<'+s))); S=lambda:h.read(r('Q')[0])
F={0:'B',1:'b',2:'H',3:'h',4:'I',5:'i',6:'f',7:'?',10:'Q',11:'q',12:'d'}; magic,ver,nt,nk=r('4sIQQ'); al=32
for _ in range(nk):
    k=S(); t,=r('I')
    if t==8: S()
    elif t==9:
        a,n=r('IQ')
        if a==8:
            for _ in range(n): S()
        else: h.seek(struct.calcsize('<'+F[a])*n,1)
    else:
        v,=r(F[t])
        if k==b'general.alignment': al=v
kvend=h.tell(); T=[]
for _ in range(nt): n=S(); nd,=r('I'); d=r(f'{nd}Q'); t,o=r('IQ'); T.append([n,d,t,o])
up=lambda x:(x+al-1)//al*al; base=up(h.tell()); size=h.seek(0,2); m=mmap.mmap(h.fileno(),0,prot=mmap.PROT_READ)
order=sorted(range(nt),key=lambda i:T[i][3]); end={i:(T[order[j+1]][3] if j+1<nt else size-base) for j,i in enumerate(order)}
conv=[i for i in range(nt) if T[i][2] in (0,30) and re.fullmatch(rb'blk\.\d+\.(attn_[kv]|ssm_alpha|ssm_beta|indexer\.attn_k|indexer\.attn_q_b|indexer\.proj)\.weight',T[i][0])]; new={}; pos=0
for i in order:
    n,d,t,o=T[i]; ln=(int(np.prod(d))//32*34) if i in conv else end[i]-o; new[i]=(pos,ln); pos=up(pos+ln)
assert all(T[i][1][0]%32==0 for i in conv)
with open(dst,'wb') as w:
    w.write(m[:kvend])
    for i,(n,d,t,o) in enumerate(T): w.write(struct.pack('<Q',len(n))+n+struct.pack(f'<I{len(d)}Q',len(d),*d)+struct.pack('<IQ',8 if i in conv else t,new[i][0]))
    w.write(b'\0'*(up(w.tell())-w.tell())); b2=w.tell(); err=[]
    for i in order:
        n,d,t,o=T[i]; p,ln=new[i]; w.write(b'\0'*(b2+p-w.tell()))
        if i in conv:
            c=int(np.prod(d)); x=(np.frombuffer(m,'<f4',c,base+o) if t==0 else (np.frombuffer(m,'<u2',c,base+o).astype('<u4')<<16).view('<f4')).reshape(-1,32); s=np.abs(x).max(1)/127; q=np.where(s[:,None]>0,x/np.where(s>0,s,1)[:,None],0); q=np.trunc(q+np.copysign(.5,q)).astype('i1')
            out=np.zeros(len(x),dtype=[('s','<f2'),('q','i1',32)]); out['s']=s; out['q']=q; w.write(out.tobytes()); err.append(float(np.sqrt(((out['s'].astype('f4')[:,None]*q-x)**2).mean()/(x**2).mean())))
        else:
            for a in range(0,ln,1<<26): w.write(m[base+o+a:base+o+min(a+(1<<26),ln)])
print(len(conv),'tensors -> Q8_0:',[T[i][0].decode() for i in conv],'relative error',[round(e,5) for e in err])
