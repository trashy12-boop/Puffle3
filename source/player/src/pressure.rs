//! Experimental full collection scheduling. Incremental collection in Ruffle
//! continues normally. Free C arena bytes are a hint, not a reservation.
const MIB: usize = 1024 * 1024;

pub fn next(live: usize, free: usize) -> usize {
    let growth = if live >= 108 * MIB { MIB } else { 4 * MIB };
    let normal = live.saturating_add(growth).clamp(96 * MIB, 116 * MIB);
    // Allow up to 3 MiB extra only after a successful collection with
    // ample free space. Never defer beyond the cache-trim boundary.
    if (96 * MIB..104 * MIB).contains(&live) && free >= 16 * MIB {
        (live + 7 * MIB).min(108 * MIB)
    } else {
        normal
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn headroom_and_pressure_boundaries() {
        for kib in 0..=128 * 1024 {
            let live = kib * 1024;
            let old = (live + if live >= 108*MIB { MIB } else { 4*MIB })
                .clamp(96*MIB,116*MIB);
            assert_eq!(next(live,16*MIB-1),old);
            let new = next(live,16*MIB);
            if !(96*MIB..104*MIB).contains(&live) {
                assert_eq!(new,old);
            } else {
                assert!(new >= old && new <= old+3*MIB && new <= 108*MIB);
            }
        }
        assert_eq!(next(100*MIB,20*MIB),107*MIB);
        assert_eq!(next(usize::MAX,usize::MAX),116*MIB);
    }
}
