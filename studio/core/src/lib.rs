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

// Session reducer. Low byte = phase, next byte = pending command.
// Lifecycle observations are authoritative. A request never grants itself.
const IDLE: u32 = 0;
const PAIRING: u32 = 1;
const READY: u32 = 2;
const ACTIVE: u32 = 3;
const STALE: u32 = 4;
const BUSY: u32 = 5;
const PICK: u32 = 10;
const START: u32 = 11;
const STOP: u32 = 12;
const DISCONNECT: u32 = 13;
const REVIEW: u32 = 14;
const CONFIGURE: u32 = 15;
const DEVICE: u32 = 16;
const CANCEL: u32 = 17;

#[no_mangle]
pub extern "C" fn pb_session(state: u32, event: u32, flags: u32) -> u32 {
    let phase = state & 255;
    if phase > BUSY || state > 0xffff { return INVALID; }
    if event <= BUSY { return event; }
    if event == CANCEL { return phase; }
    if state >> 8 != 0 && event != DISCONNECT { return INVALID; }
    let allowed = match event {
        PICK => matches!(phase, IDLE | PAIRING | READY),
        START => matches!(phase, PAIRING | READY) && flags & 1 != 0,
        STOP => phase == ACTIVE,
        DISCONNECT => matches!(phase, READY | ACTIVE | STALE | BUSY) && flags & 2 != 0,
        REVIEW => matches!(phase, PAIRING | ACTIVE | READY) && flags & 4 != 0,
        CONFIGURE => matches!(phase, IDLE | PAIRING | READY | ACTIVE),
        DEVICE => phase == ACTIVE,
        _ => false,
    };
    if allowed { phase | (event << 8) } else { INVALID }
}

#[test]
fn lifecycle_and_double_dispatch() {
    let start = pb_session(PAIRING, START, 1);
    assert_ne!(start, INVALID);
    assert_eq!(pb_session(start, START, 1), INVALID);
    let active = pb_session(start, ACTIVE, 0);
    assert_eq!(pb_session(active, PICK, 0), INVALID);
    let paused = pb_session(pb_session(active, STOP, 0), READY, 0);
    assert_ne!(pb_session(paused, PICK, 0), INVALID);
    assert_eq!(pb_session(paused, START, 0), INVALID);
    assert_ne!(pb_session(paused, START, 1), INVALID);
    assert_eq!(pb_session(paused, REVIEW, 0), INVALID);
    assert_eq!(pb_session(STALE, REVIEW, 4), INVALID);
    let closing = pb_session(paused, DISCONNECT, 2);
    assert_eq!(pb_session(closing, IDLE, 0), IDLE);
    assert_eq!(pb_session(IDLE, START, 1), INVALID);
}

// Wire lifecycle, shared by the Kotlin socket and the Linux WebSocket receiver.
// Every connection starts at NEW. CLOSED cannot be reused after a disconnect.
const NEW: u32 = 0;
const STREAMING: u32 = 1;
const DRAINING: u32 = 2;
const STANDBY: u32 = 3;
const CLOSED: u32 = 4;
const AUTH: u32 = 1;
const RECONNECT: u32 = 2;
const PAUSE: u32 = 3;
const DRAINED: u32 = 4;
const RESUME: u32 = 5;
const CLOSE: u32 = 6;
const TICK: u32 = 7;

#[no_mangle]
pub extern "C" fn pb_link(state: u32, event: u32, elapsed: u32, limit: u32) -> u32 {
    if event == CLOSE || state == CLOSED || state > CLOSED { return CLOSED; }
    if matches!(state, DRAINING | STANDBY) && elapsed >= limit { return CLOSED; }
    match (state, event) {
        (NEW, AUTH) => STREAMING,
        (NEW, RECONNECT) => STANDBY,
        (STREAMING, PAUSE) => DRAINING,
        (DRAINING, DRAINED) => STANDBY,
        (STANDBY, RESUME) => STREAMING,
        (_, TICK) => state,
        _ => CLOSED,
    }
}

// Scalar JNI ABI. The VM and class handles are opaque and never dereferenced.
#[no_mangle]
pub extern "system" fn Java_ai_hassanraza_pocketbridge_Wire_step(
    _env: *mut std::ffi::c_void, _class: *mut std::ffi::c_void,
    phase: u32, event: u32, elapsed: u32, limit: u32,
) -> u32 {
    pb_link(phase, event, elapsed, limit)
}

#[test]
fn pairing_drain_ack_resume_timeout_disconnect() {
    for start in [AUTH, RECONNECT] {
        let mut s = pb_link(NEW, start, 0, 0);
        if start == RECONNECT { s = pb_link(s, RESUME, 1, 100); }
        for _ in 0..100 {
            assert_eq!(s, STREAMING);
            s = pb_link(s, PAUSE, 0, 100);
            assert_eq!(pb_link(s, RESUME, 0, 100), CLOSED);
            assert_eq!(pb_link(s, DRAINED, 100, 100), CLOSED);
            s = pb_link(s, DRAINED, 99, 100);
            assert_eq!(s, STANDBY);
            assert_eq!(pb_link(s, TICK, 1800000, 1800000), CLOSED);
            s = pb_link(s, RESUME, 1799999, 1800000);
        }
        for event in 0..10 { assert_eq!(pb_link(CLOSED, event, 0, 100), CLOSED); }
    }
}
