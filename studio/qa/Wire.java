package ai.hassanraza.pocketbridge;

/** Load the real JNI symbol and replay a session without an Android device. */
public final class Wire {
    private native int step(int state, int event, int elapsed, int limit);
    public static void main(String[] args) {
        System.load(args[0]);
        Wire wire = new Wire();
        int state = wire.step(0, 2, 0, 1800000);
        for (int i=0; i<50; i++) {
            if (state != 3) throw new AssertionError("standby");
            state = wire.step(state, 5, 1, 1800000);
            if (state != 1) throw new AssertionError("resume");
            state = wire.step(state, 3, 0, 10000);
            if (state != 2) throw new AssertionError("drain");
            state = wire.step(state, 4, 500, 10000);
        }
        if (wire.step(state, 5, 1800000, 1800000) != 4) throw new AssertionError("expiry");
        System.out.println("JNI verified 50 resume cycles and idle expiry");
    }
}
