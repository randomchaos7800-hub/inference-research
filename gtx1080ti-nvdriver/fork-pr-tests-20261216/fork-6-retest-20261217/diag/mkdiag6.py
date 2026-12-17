# REVIEW-ONLY DIAGNOSTIC for #6 1681a46c (and the combined tree). Adds read-only PRI reads and
# bring-up notes; changes no register write. Never push.
import sys
p = sys.argv[1] + '/src/nvidia/kernel/gp107_firmware.rs'
s = open(p).read()
def rep(old, new, count=1):
    global s
    assert s.count(old) == count, (old[:80], s.count(old))
    s = s.replace(old, new)

# 1. trait: diag note hook (default no-op for the unit-test register file)
rep('''trait FalconResetRegs {
    fn read_reg(&mut self, offset: u32) -> Result<u32, i32>;
    fn write_reg(&mut self, offset: u32, value: u32) -> Result<(), i32>;
}''', '''trait FalconResetRegs {
    fn read_reg(&mut self, offset: u32) -> Result<u32, i32>;
    fn write_reg(&mut self, offset: u32, value: u32) -> Result<(), i32>;
    // REVIEW-ONLY DIAGNOSTIC (never push)
    fn diag(&mut self, _code: u32, _value: u32) {}
}

// REVIEW-ONLY DIAGNOSTIC (never push): note group per Falcon (SEC2 0x4c470f2x, PMU 0x4c470f3x, other 0x4c470f5x).
fn diag_group(base: u32) -> u32 {
    if base == SEC2 { 0x4c47_0f20 } else if base == PMU { 0x4c47_0f30 } else { 0x4c47_0f50 }
}''')
rep('''    fn write_reg(&mut self, offset: u32, value: u32) -> Result<(), i32> {
        self.0.write(offset, value)
    }
}''', '''    fn write_reg(&mut self, offset: u32, value: u32) -> Result<(), i32> {
        self.0.write(offset, value)
    }

    fn diag(&mut self, code: u32, value: u32) {
        unsafe { nv_rs_bringup_note(self.0.pci_token(), code, value) };
    }
}''', count=2)

# 2. reset_falcon_with: read-only notes
rep('''fn reset_falcon_with<R: FalconResetRegs>(regs: &mut R, base: u32, unload: bool) -> Result<(), i32> {
    // `_nv052223rm`: bit 0 set — the Falcon is already held.
    let already_held = regs.read_reg(base + 0x3c0)? & 1 != 0;
    if !already_held {
        // `_nv052192rm` hold preamble: `_nv052197rm` mask, `_nv028516rm` halt.
        regs.write_reg(base + 0x14, 0xffff)?;''', '''fn reset_falcon_with<R: FalconResetRegs>(regs: &mut R, base: u32, unload: bool) -> Result<(), i32> {
    let g = diag_group(base);
    let r = reset_falcon_with_inner(regs, base, unload, g);
    let end3c4 = regs.read_reg(base + 0x3c4).unwrap_or(0xdead_dead);
    let end10c = regs.read_reg(base + 0x10c).unwrap_or(0xdead_dead);
    let end100 = regs.read_reg(base + 0x100).unwrap_or(0xdead_dead);
    regs.diag(g + 9, end10c);
    regs.diag(g + 0xa, end3c4);
    regs.diag(g + 0xc, end100);
    regs.diag(g + 0xb, r.err().unwrap_or(0) as u32);
    r
}

fn reset_falcon_with_inner<R: FalconResetRegs>(
    regs: &mut R,
    base: u32,
    unload: bool,
    g: u32,
) -> Result<(), i32> {
    // REVIEW-ONLY DIAGNOSTIC: entry state, read-only.
    for (k, reg) in [(0u32, 0x3c0u32), (1, 0x3c4), (2, 0x100), (3, 0x10c)] {
        let v = regs.read_reg(base + reg).unwrap_or(0xdead_dead);
        regs.diag(g + k, v);
    }
    regs.diag(g + 0xd, u32::from(unload));
    // `_nv052223rm`: bit 0 set — the Falcon is already held.
    let already_held = regs.read_reg(base + 0x3c0)? & 1 != 0;
    if !already_held {
        // `_nv052192rm` hold preamble: `_nv052197rm` mask, `_nv028516rm` halt.
        regs.write_reg(base + 0x14, 0xffff)?;''')
rep('''        if regs.read_reg(base + 0x100)? & 0x10 == 0 {
            regs.write_reg(base + 0xa4, 2)?;''', '''        let halt = regs.read_reg(base + 0x100)? & 0x10 == 0;
        regs.diag(g + 4, u32::from(halt));
        if halt {
            regs.write_reg(base + 0xa4, 2)?;''')
rep('''        // `_nv052194rm`: RESET_ALLOWED (Falcon+0x3c4 bit 4) clear returns
        // RESET_NOT_ALLOWED (0x1b) without writing the reset register.
        if regs.read_reg(base + 0x3c4)? >> 4 & 1 == 0 {
            return Ok(());
        }''', '''        // `_nv052194rm`: RESET_ALLOWED (Falcon+0x3c4 bit 4) clear returns
        // RESET_NOT_ALLOWED (0x1b) without writing the reset register.
        let ra = regs.read_reg(base + 0x3c4)?;
        regs.diag(g + 5, ra);
        if ra >> 4 & 1 == 0 {
            regs.diag(g + 8, 1);
            return Ok(());
        }''')
rep('''        unsafe { nv_rs_os_busy_us(10) };
    }
    // Release: `_nv052194rm` re-checks RESET_ALLOWED''', '''        unsafe { nv_rs_os_busy_us(10) };
        let held = regs.read_reg(base + 0x3c0).unwrap_or(0xdead_dead);
        regs.diag(g + 6, held);
        let held3c4 = regs.read_reg(base + 0x3c4).unwrap_or(0xdead_dead);
        regs.diag(g + 7, held3c4);
    }
    // Release: `_nv052194rm` re-checks RESET_ALLOWED''')
rep('''    if regs.read_reg(base + 0x3c4)? >> 4 & 1 == 0 {
        return Ok(());
    }
    regs.write_reg(base + 0x3c0, 0)?;''', '''    if regs.read_reg(base + 0x3c4)? >> 4 & 1 == 0 {
        regs.diag(g + 8, 2);
        return Ok(());
    }
    regs.diag(g + 8, 0);
    regs.write_reg(base + 0x3c0, 0)?;''')

# 3. load: SEC2 snapshot before reset and per-step status
rep('''    reset_falcon(aperture.guard, SEC2)?;
    bind_falcon_instance(aperture.guard, instance)?;
    stage_falcon_bootloader(aperture.guard, SEC2, acr)?;
    state.started = true;''', '''    // REVIEW-ONLY DIAGNOSTIC (never push): read-only SEC2 state, then each step's status.
    for (note, reg) in [(0x4c47_0f10u32, 0x3c0u32), (0x4c47_0f11, 0x3c4), (0x4c47_0f12, 0x100), (0x4c47_0f13, 0x10c)] {
        let v = read_pri_status(aperture.guard, SEC2 + reg).unwrap_or(0xdead_dead);
        unsafe { nv_rs_bringup_note(pci, note, v) };
    }
    let r = reset_falcon(aperture.guard, SEC2);
    unsafe { nv_rs_bringup_note(pci, 0x4c47_0f01, r.err().unwrap_or(0) as u32) };
    r?;
    let r = bind_falcon_instance(aperture.guard, instance);
    unsafe { nv_rs_bringup_note(pci, 0x4c47_0f02, r.err().unwrap_or(0) as u32) };
    r?;
    let r = stage_falcon_bootloader(aperture.guard, SEC2, acr);
    unsafe { nv_rs_bringup_note(pci, 0x4c47_0f03, r.err().unwrap_or(0) as u32) };
    r?;
    state.started = true;''')

# 4. teardown end: SEC2 and PMU snapshot after PMC_ENABLE restore
rep('''            aperture.guard.write(PMC_ENABLE, self.sec2_pmc)?;
            if aperture.guard.read(PMC_ENABLE)? != self.sec2_pmc {
                return Err(-5);
            }
        }''', '''            aperture.guard.write(PMC_ENABLE, self.sec2_pmc)?;
            if aperture.guard.read(PMC_ENABLE)? != self.sec2_pmc {
                return Err(-5);
            }
        }
        // REVIEW-ONLY DIAGNOSTIC (never push): read-only state after the teardown, PMC restored.
        for (note, reg) in [
            (0x4c47_0f40u32, SEC2 + 0x3c0),
            (0x4c47_0f41, SEC2 + 0x3c4),
            (0x4c47_0f42, SEC2 + 0x100),
            (0x4c47_0f43, SEC2 + 0x10c),
            (0x4c47_0f44, PMU + 0x3c0),
            (0x4c47_0f45, PMU + 0x3c4),
            (0x4c47_0f46, PMU + 0x100),
            (0x4c47_0f47, PMC_ENABLE),
        ] {
            let v = read_pri_status(aperture.guard, reg).unwrap_or(0xdead_dead);
            unsafe { nv_rs_bringup_note(aperture.guard.pci_token(), note, v) };
        }''')
open(p, 'w').write(s)
print('patched', p)
