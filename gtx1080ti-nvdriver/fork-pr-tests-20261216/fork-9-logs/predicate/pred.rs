#[allow(dead_code)] pub mod old {
pub const TESLA_P4_PCI_DEVICE: u16 = 0x1bb3;
pub const GTX_1070_PCI_DEVICE: u16 = 0x1b81;
pub const GTX_1080_PCI_DEVICE: u16 = 0x1b80;
pub const GTX_1080_TI_PCI_DEVICE: u16 = 0x1b06;
#[derive(Clone,Copy,Debug)] pub enum ChipId {
        Gm107,
        Gm108,
        Gm200,
        Gm204,
        Gm206,
        Gp100,
        Gp102,
        Gp104,
        Gp106,
        Gp107,
        Gp108,
    }
impl ChipId {
pub const fn takes_pascal_devinit_cold_post(self, pci_device: u16) -> bool {
            (matches!(self, Self::Gp104)
                && matches!(
                    pci_device,
                    TESLA_P4_PCI_DEVICE | GTX_1070_PCI_DEVICE | GTX_1080_PCI_DEVICE
                ))
                || (matches!(self, Self::Gp102) && pci_device == GTX_1080_TI_PCI_DEVICE)
        }
pub const fn posts_in_signed_runtime_gate(self, pci_device: u16) -> bool {
            self.takes_pascal_devinit_cold_post(pci_device)
                && (matches!(self, Self::Gp102)
                    || (matches!(self, Self::Gp104) && pci_device == GTX_1080_PCI_DEVICE))
        }

}
}
#[allow(dead_code)] pub mod new {
pub const TESLA_P4_PCI_DEVICE: u16 = 0x1bb3;
pub const GTX_1070_PCI_DEVICE: u16 = 0x1b81;
pub const GTX_1080_PCI_DEVICE: u16 = 0x1b80;
pub const GTX_1080_TI_PCI_DEVICE: u16 = 0x1b06;
#[derive(Clone,Copy,Debug)] pub enum ChipId {
        Gm107,
        Gm108,
        Gm200,
        Gm204,
        Gm206,
        Gp100,
        Gp102,
        Gp104,
        Gp106,
        Gp107,
        Gp108,
    }
impl ChipId {
pub const fn takes_pascal_devinit_cold_post(self, pci_device: u16) -> bool {
            (matches!(self, Self::Gp104)
                && matches!(
                    pci_device,
                    TESLA_P4_PCI_DEVICE | GTX_1070_PCI_DEVICE | GTX_1080_PCI_DEVICE
                ))
                || (matches!(self, Self::Gp102) && pci_device == GTX_1080_TI_PCI_DEVICE)
        }
pub const fn posts_in_signed_runtime_gate(self, pci_device: u16) -> bool {
            self.takes_pascal_devinit_cold_post(pci_device)
                && (matches!(self, Self::Gp102)
                    || (matches!(self, Self::Gp104)
                        && matches!(pci_device, GTX_1080_PCI_DEVICE | TESLA_P4_PCI_DEVICE)))
        }

}
}
fn main(){ let chips=[(old::ChipId::Gm107, new::ChipId::Gm107), (old::ChipId::Gm108, new::ChipId::Gm108), (old::ChipId::Gm200, new::ChipId::Gm200), (old::ChipId::Gm204, new::ChipId::Gm204), (old::ChipId::Gm206, new::ChipId::Gm206), (old::ChipId::Gp100, new::ChipId::Gp100), (old::ChipId::Gp102, new::ChipId::Gp102), (old::ChipId::Gp104, new::ChipId::Gp104), (old::ChipId::Gp106, new::ChipId::Gp106), (old::ChipId::Gp107, new::ChipId::Gp107), (old::ChipId::Gp108, new::ChipId::Gp108)]; let (mut n,mut d,mut to,mut tn)=(0u64,0u32,0u32,0u32);
 for (o,w) in chips { for dev in 0..=u16::MAX { n+=1;
  let (a,b)=(o.posts_in_signed_runtime_gate(dev), w.posts_in_signed_runtime_gate(dev));
  if o.takes_pascal_devinit_cold_post(dev)!=w.takes_pascal_devinit_cold_post(dev){println!("COLD_POST DIFF {:?} {:#06x}",o,dev);d+=1}
  if a{to+=1} if b{tn+=1}
  if a!=b {println!("GATE DIFF {:?} {:#06x} old={} new={}",o,dev,a,b);d+=1} } }
 println!("pairs={} gate_true_old={} gate_true_new={} diffs={}",n,to,tn,d); }
