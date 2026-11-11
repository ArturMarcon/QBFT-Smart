import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.security.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicLong;
import org.bouncycastle.pqc.jcajce.provider.BouncyCastlePQCProvider;
import org.bouncycastle.pqc.jcajce.spec.FalconParameterSpec;

// Falcon-512 verify throughput for each thread count in args, with GC time per point.
// Usage: java -cp lib/*:. FalconScale <seconds> <threads...>
public class FalconScale {
    public static void main(String[] a) throws Exception {
        Security.addProvider(new BouncyCastlePQCProvider());
        KeyPairGenerator g = KeyPairGenerator.getInstance("Falcon", "BCPQC");
        g.initialize(FalconParameterSpec.falcon_512);
        KeyPair kp = g.genKeyPair();
        byte[] msg = new byte[250];
        Signature s = Signature.getInstance("Falcon", "BCPQC");
        s.initSign(kp.getPrivate()); s.update(msg);
        byte[] sig = s.sign();
        double sec = Double.parseDouble(a[0]);
        run(kp, msg, sig, 1, 5); // warm-up
        for (int i = 1; i < a.length; i++) {
            int t = Integer.parseInt(a[i]);
            long gc0 = gcMs();
            double ops = run(kp, msg, sig, t, sec);
            System.out.printf("threads=%d ops/s=%.0f per_thread=%.0f gc_ms=%d%n", t, ops, ops / t, gcMs() - gc0);
        }
    }

    static long gcMs() {
        long ms = 0;
        for (GarbageCollectorMXBean b : ManagementFactory.getGarbageCollectorMXBeans()) ms += b.getCollectionTime();
        return ms;
    }

    static double run(KeyPair kp, byte[] msg, byte[] sig, int t, double sec) throws Exception {
        ExecutorService ex = Executors.newFixedThreadPool(t);
        AtomicLong total = new AtomicLong();
        CountDownLatch go = new CountDownLatch(1);
        long dur = (long) (sec * 1e9);
        Future<?>[] f = new Future<?>[t];
        for (int i = 0; i < t; i++) f[i] = ex.submit(() -> {
            Signature v = Signature.getInstance("Falcon", "BCPQC");
            v.initVerify(kp.getPublic());
            go.await();
            long end = System.nanoTime() + dur, n = 0;
            while (System.nanoTime() < end) { v.update(msg); if (!v.verify(sig)) throw new IllegalStateException("bad"); n++; }
            total.addAndGet(n);
            return null;
        });
        go.countDown();
        for (Future<?> x : f) x.get();
        ex.shutdown();
        return total.get() / sec;
    }
}
