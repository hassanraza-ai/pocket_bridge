//! Copy-free decisions only. No pointers, network access, credentials or device handles.
const COMBINABLE: u32 = (1 << 9) - 1;
const KNOWN: u32 = (1 << 17) - 1;
const STANDALONE: u32 = KNOWN ^ COMBINABLE;
const INVALID: u32 = u32::MAX;

#[no_mangle]
pub extern "C" fn pb_abi() -> u32 {
    1
}

fn legal(bits: u32, available: u32) -> bool {
    bits & !(KNOWN & available) == 0 && (bits & STANDALONE == 0 || bits.is_power_of_two())
}

/// Bits 0..8 camera, mic, touch, keys, motion, location, battery, lux, proximity.
/// Bits 9..16 speaker, gamepad, tablet, radios, display, file, slides, media.
/// A replace operation applies a whole preset atomically. A toggle takes one bit.
#[no_mangle]
pub extern "C" fn pb_select(current: u32, requested: u32, available: u32, replace: u32) -> u32 {
    if !legal(current, available) || !legal(requested, available) {
        return INVALID;
    }
    match replace {
        1 => requested,
        0 if requested.is_power_of_two() => {
            if requested & STANDALONE != 0 {
                if current == requested { 0 } else { requested }
            } else {
                (current & COMBINABLE) ^ requested
            }
        }
        _ => INVALID,
    }
}

/// 0 off, 1 starting, 2 receiving, 3 stale, 4 failed.
/// Age is from the receiver's monotonic clock. No sample is represented by MAX.
#[no_mangle]
pub extern "C" fn pb_stream(enabled: u32, age_ms: u32, failed: u32) -> u32 {
    match (enabled, failed, age_ms) {
        (0, _, _) => 0,
        (_, 1, _) => 4,
        (_, _, u32::MAX) => 1,
        (_, _, 0..=1999) => 2,
        _ => 3,
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn all_supported_switches_preserve_invariants() {
        for mask in 0..=KNOWN {
            if !legal(mask, KNOWN) { continue; }
            for bit in 0..17 {
                let flag = 1 << bit;
                let result = pb_select(mask, flag, KNOWN, 0);
                assert!(legal(result, KNOWN));
                assert_ne!(mask & flag, result & flag);
            }
        }
    }

    #[test]
    fn presets_and_constraints() {
        assert_eq!(pb_select(3, 14, KNOWN, 1), 14);
        assert_eq!(pb_select(14, 1 << 11, KNOWN, 0), 1 << 11);
        assert_eq!(pb_select(1 << 11, 2, KNOWN, 0), 2);
        for invalid in [0x201, 0x600, 1 << 17] {
            assert_eq!(pb_select(0, invalid, KNOWN, 1), INVALID);
        }
        assert_eq!(pb_select(0, 32, KNOWN ^ 32, 0), INVALID);
        assert_eq!(pb_select(0, 3, KNOWN, 0), INVALID);
    }

    #[test]
    fn freshness_boundaries() {
        assert_eq!(pb_stream(0, 0, 1), 0);
        assert_eq!(pb_stream(1, INVALID, 0), 1);
        assert_eq!(pb_stream(1, 1999, 0), 2);
        assert_eq!(pb_stream(1, 2000, 0), 3);
        assert_eq!(pb_stream(1, 0, 1), 4);
    }
}
