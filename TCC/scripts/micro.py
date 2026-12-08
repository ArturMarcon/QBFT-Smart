"""Microbenchmark results (M1-M4) parsed from the raw outputs saved on 2026-11-11.

All files are in cloudlab/results/micro/ (c220g5, Xeon Silver 4114, OpenJDK 17.0.21, BC 1.77):
  M1: M1_msgvar_20261111_{1,2}.txt -- CryptoCpuBenchmark, a different message per signature;
      the two runs are averaged.
  M2: M2_20261111.txt -- PaddingDecouplingExperiment.
  M3: M3_20261111.txt -- MultiThreadAndBatchCryptoBenchmark (median of 3 runs per point).
  M4: M4_msgvar_20261111.txt -- ViewChangeCryptoBenchmark, a different message per cycle.
"""
import os

DIR = "cloudlab/results/micro"

# Names in the raw outputs -> names used in the thesis scripts
NAME = {"RSA-2048": "RSA", "ECDSA-BC": "ECDSA", "ECDSA-P256": "SunEC"}

# Typical signature sizes used in the text and in the byte model. ECDSA is DER-encoded
# (70-72 bytes) and Falcon signatures have variable length, so single samples differ by a
# few bytes from these values.
SIG = {"RSA": 256, "ECDSA": 70, "Falcon-512": 655, "Falcon-1024": 1268,
       "ML-DSA-44": 2420, "ML-DSA-65": 3309, "ML-DSA-87": 4627,
       "SLH-DSA-128s": 7856, "SLH-DSA-128f": 17088}


def _path(repo, name):
    return os.path.join(repo, DIR, name)


def _name(raw):
    return NAME.get(raw, raw)


def m1(repo):
    """{scheme: (sign_us, verify_us)}, mean of the two M1 runs."""
    acc = {}
    for i in (1, 2):
        with open(_path(repo, f"M1_msgvar_20261111_{i}.txt")) as f:
            for line in f:
                p = [x.strip() for x in line.split("|")]
                if len(p) != 7:
                    continue
                try:
                    s, v = float(p[3]), float(p[4])
                except ValueError:
                    continue
                acc.setdefault(_name(p[0]), []).append((s, v))
    for k, v in acc.items():
        assert len(v) == 2, (k, v)
    return {k: (sum(x[0] for x in v) / 2, sum(x[1] for x in v) / 2) for k, v in acc.items()}


def m2(repo):
    """{(scheme, 'NATURAL'|'PADDED'): (bytes, msg_per_s, us_per_msg)}."""
    out = {}
    with open(_path(repo, "M2_20261111.txt")) as f:
        for line in f:
            p = [x.strip() for x in line.split("|")]
            if len(p) != 6 or not p[3].endswith("o/s"):
                continue
            mode = "PADDED" if p[1].startswith("PADDED") else "NATURAL"
            size = int(p[2].split()[0])
            thr = float(p[3].split()[0])
            lat = float(p[4].split()[0])
            out[(_name(p[0]), mode)] = (size, thr, lat)
    return out


def m3(repo):
    """({scheme: {threads: median_ops}}, {scheme: {batch: ms}})."""
    thr, batch = {}, {}
    with open(_path(repo, "M3_20261111.txt")) as f:
        for line in f:
            p = line.strip().split(",")
            if p[0] == "M3" and p[1] != "algorithm":
                assert p[7] == "0", line  # no failed verification
                thr.setdefault(_name(p[1]), {})[int(p[2])] = float(p[3])
            elif p[0] == "M3BATCH" and p[1] != "algorithm":
                batch.setdefault(_name(p[1]), {})[int(p[2])] = float(p[3])
    return thr, batch


def m4(repo):
    """{scheme: {N: (sign_ms, verify_ms, total_ms)}}."""
    out = {}
    with open(_path(repo, "M4_msgvar_20261111.txt")) as f:
        for line in f:
            p = [x.strip() for x in line.split("|")]
            if len(p) != 5 or not p[1].startswith("N="):
                continue
            n = int(p[1].split()[0][2:])
            vals = tuple(float(x.split()[0]) for x in p[2:5])
            out.setdefault(_name(p[0]), {})[n] = vals
    return out


def verify_us(repo):
    """Single-thread verification cost (M1) of the seven schemes used in the distributed runs."""
    m = m1(repo)
    return {a: m[a][1] for a in ("RSA", "ECDSA", "Falcon-512", "Falcon-1024",
                                  "ML-DSA-44", "ML-DSA-65", "ML-DSA-87")}
