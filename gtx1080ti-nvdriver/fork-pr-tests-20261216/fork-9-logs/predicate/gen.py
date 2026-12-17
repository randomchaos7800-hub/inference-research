# Exhaustive old-vs-new check. Each commit's two predicate fns are pasted VERBATIM
# into their own module with that commit's ChipId variants and *_PCI_DEVICE consts.
import re, subprocess, sys
REPO="/home/dino/work/nvdriver-neon"; F="src/nvidia/src/gpu/legacy_hal.rs"
def mod(rev, tag):
    s=subprocess.check_output(["git","-C",REPO,"show",f"{rev}:{F}"],text=True)
    e=s.index("pub enum ChipId {"); enum=s[e:s.index("}",e)+1]
    body=[]
    for name in ("takes_pascal_devinit_cold_post","posts_in_signed_runtime_gate"):
        i=s.index(f"pub const fn {name}("); j=s.index("\n        }\n",i)+len("\n        }\n"); body.append(s[i:j])
    consts="\n".join(f"pub const {k}: u16 = {v};" for k,v in re.findall(r"pub const (\w+_PCI_DEVICE): u16 = (0x[0-9a-f]+);",s))
    return f"#[allow(dead_code)] pub mod {tag} {{\n{consts}\n#[derive(Clone,Copy,Debug)] {enum}\nimpl ChipId {{\n{''.join(body)}\n}}\n}}\n"
chips="Gm107 Gm108 Gm200 Gm204 Gm206 Gp100 Gp102 Gp104 Gp106 Gp107 Gp108".split()
src=mod("fd1cabd454fbdf32edd330425b00465a695d7f99","old")+mod("0d637a0a7fe354451bb7f943be256f87178d313e","new")
pairs=", ".join(f"(old::ChipId::{c}, new::ChipId::{c})" for c in chips)
src+="""fn main(){ let chips=[%s]; let (mut n,mut d,mut to,mut tn)=(0u64,0u32,0u32,0u32);
 for (o,w) in chips { for dev in 0..=u16::MAX { n+=1;
  let (a,b)=(o.posts_in_signed_runtime_gate(dev), w.posts_in_signed_runtime_gate(dev));
  if o.takes_pascal_devinit_cold_post(dev)!=w.takes_pascal_devinit_cold_post(dev){println!("COLD_POST DIFF {:?} {:#06x}",o,dev);d+=1}
  if a{to+=1} if b{tn+=1}
  if a!=b {println!("GATE DIFF {:?} {:#06x} old={} new={}",o,dev,a,b);d+=1} } }
 println!("pairs={} gate_true_old={} gate_true_new={} diffs={}",n,to,tn,d); }
""" % pairs
open(sys.argv[1],"w").write(src)
