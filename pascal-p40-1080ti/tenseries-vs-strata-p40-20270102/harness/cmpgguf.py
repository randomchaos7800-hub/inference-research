#!/usr/bin/env python3
"""cmpgguf.py SOURCE TRUNK [--names]: are the tensor bytes of two GGUF files the same? Read-only, CPU, low memory.
A source tensor X_down_inject may be stored in the trunk as X_down + X_inject (rows split); both forms are compared."""
import struct,sys,mmap,math
Q={0:(1,4),1:(1,2),30:(1,2),8:(32,34),12:(256,144),13:(256,176),14:(256,210),16:(256,66),17:(256,74),18:(256,104),20:(32,18),21:(256,110),22:(256,82),23:(256,136),29:(256,56)}
def load(f):
    h=open(f,'rb'); r=lambda s:struct.unpack('<'+s,h.read(struct.calcsize('<'+s))); S=lambda:h.read(r('Q')[0]).decode('utf8','replace')
    F={0:'B',1:'b',2:'H',3:'h',4:'I',5:'i',6:'f',7:'?',10:'Q',11:'q',12:'d'}; _,_,nt,nk=r('4sIQQ'); al=32
    for _ in range(nk):
        k=S(); t,=r('I')
        if t==8: S(); continue
        if t==9:
            a,n=r('IQ')
            if a==8:
                for _ in range(n): S()
            else: h.seek(struct.calcsize('<'+F[a])*n,1)
            continue
        v,=r(F[t]); al=v if k=='general.alignment' else al
    T={}
    for _ in range(nt): n=S(); nd,=r('I'); d=r(f'{nd}Q'); t,o=r('IQ'); T[n]=(t,d,o)
    base=(h.tell()+al-1)//al*al; m=mmap.mmap(h.fileno(),0,prot=mmap.PROT_READ)
    def parts(n):
        t,d,o=T[n]; b,s=Q[t]; return base+o,math.prod(d)//b*s
    return T,m,parts
A,ma,pa=load(sys.argv[1]); B,mb,pb=load(sys.argv[2])
if '--names' in sys.argv: print('only source',sorted(set(A)-set(B))[:12]); print('only trunk',sorted(set(B)-set(A))[:12]); sys.exit()
def same(oa,ob,n,c=1<<24): return all(ma[oa+i:oa+min(i+c,n)]==mb[ob+i:ob+min(i+c,n)] for i in range(0,n,c))
SPLIT={'down_inject':('down','inject'),'attn_qkv_gate':('attn_qkv','attn_gate'),'ssm_beta_alpha':('ssm_beta','ssm_alpha')}
LIM=int(sys.argv[3]) if len(sys.argv)>3 else None   # only the first LIM tensors, to test this script
if LIM: A=dict(list(A.items())[:LIM])
ok=0; bad=[]; missing=[]; used=set()
for n in A:
    o,s=pa(n)
    names=[n] if n in B else next(([n.replace(a,x) for x in y] for a,y in SPLIT.items() if a in n),[])
    if not names or any(x not in B for x in names): missing.append(n); continue
    if any(B[x][0]!=A[n][0] for x in names) or sum(pb(x)[1] for x in names)!=s: bad.append((n,'type or size',A[n][:2],[B[x][:2] for x in names])); continue
    good=True
    for x in names: q,k=pb(x); good&=same(o,q,k); o+=k; used.add(x)
    ok+=good; good or bad.append((n,'bytes'))
print(f'{len(A)} source tensors: {ok} same, {len(bad)} different, {len(missing)} not in trunk; {len(set(B)-used)} only in trunk'); print('different',bad[:10]); print('not in trunk',missing[:10]); print('only in trunk',sorted(set(B)-used)[:10])
