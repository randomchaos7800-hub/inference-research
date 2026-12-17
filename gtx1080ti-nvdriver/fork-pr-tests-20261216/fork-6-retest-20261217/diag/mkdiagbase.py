# REVIEW-ONLY DIAGNOSTIC for the base fd1cabd45. Same read-only notes as mkdiag6.py; no write changes. Never push.
import sys
p = sys.argv[1] + '/src/nvidia/kernel/gp107_firmware.rs'
s = open(p).read()
def rep(old, new, count=1):
    global s
    assert s.count(old) == count, (old[:80], s.count(old))
    s = s.replace(old, new)
rep('''fn reset_falcon(guard: &mut LockedGpuRegisters, base: u32) -> Result<(), i32> {
    masked_write(guard, base + 0x3c0, 1, 1)?;
    unsafe { nv_rs_os_busy_us(10) };
    masked_write(guard, base + 0x3c0, 1, 0)?;
    for _ in 0..1000 {
        if read_pri_status(guard, base + 0x10c)? & 6 == 0 {
            return Ok(());
        }
        unsafe { nv_rs_os_busy_us(10) };
    }
    Err(-110)
}''', '''// REVIEW-ONLY DIAGNOSTIC (never push): note group per Falcon (SEC2 0x4c470f2x, PMU 0x4c470f3x, other 0x4c470f5x).
fn diag_note(guard: &mut LockedGpuRegisters, code: u32, value: u32) {
    unsafe { nv_rs_bringup_note(guard.pci_token(), code, value) };
}

fn reset_falcon(guard: &mut LockedGpuRegisters, base: u32) -> Result<(), i32> {
    let g = if base == SEC2 { 0x4c47_0f20 } else if base == PMU { 0x4c47_0f30 } else { 0x4c47_0f50 };
    for (k, reg) in [(0u32, 0x3c0u32), (1, 0x3c4), (2, 0x100), (3, 0x10c)] {
        let v = read_pri_status(guard, base + reg).unwrap_or(0xdead_dead);
        diag_note(guard, g + k, v);
    }
    let r = reset_falcon_inner(guard, base, g);
    for (k, reg) in [(9u32, 0x10cu32), (0xa, 0x3c4), (0xc, 0x100)] {
        let v = read_pri_status(guard, base + reg).unwrap_or(0xdead_dead);
        diag_note(guard, g + k, v);
    }
    diag_note(guard, g + 0xb, r.err().unwrap_or(0) as u32);
    r
}

fn reset_falcon_inner(guard: &mut LockedGpuRegisters, base: u32, g: u32) -> Result<(), i32> {
    masked_write(guard, base + 0x3c0, 1, 1)?;
    unsafe { nv_rs_os_busy_us(10) };
    let held = read_pri_status(guard, base + 0x3c0).unwrap_or(0xdead_dead);
    diag_note(guard, g + 6, held);
    let held3c4 = read_pri_status(guard, base + 0x3c4).unwrap_or(0xdead_dead);
    diag_note(guard, g + 7, held3c4);
    masked_write(guard, base + 0x3c0, 1, 0)?;
    for _ in 0..1000 {
        if read_pri_status(guard, base + 0x10c)? & 6 == 0 {
            return Ok(());
        }
        unsafe { nv_rs_os_busy_us(10) };
    }
    Err(-110)
}''')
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
