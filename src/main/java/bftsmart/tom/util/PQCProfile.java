/**
Copyright (c) 2026 Artur Zanette Marcon

Part of QBFT-Smart, a fork of BFT-SMaRt with post-quantum signatures.

Licensed under the Apache License, Version 2.0 (the "License");
you may not use this file except in compliance with the License.
You may obtain a copy of the License at

http://www.apache.org/licenses/LICENSE-2.0

Unless required by applicable law or agreed to in writing, software
distributed under the License is distributed on an "AS IS" BASIS,
WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
See the License for the specific language governing permissions and
limitations under the License.
*/
package bftsmart.tom.util;

import java.security.Key;
import java.security.spec.AlgorithmParameterSpec;

import org.bouncycastle.pqc.jcajce.interfaces.DilithiumKey;
import org.bouncycastle.pqc.jcajce.interfaces.FalconKey;
import org.bouncycastle.pqc.jcajce.interfaces.SPHINCSPlusKey;
import org.bouncycastle.pqc.jcajce.spec.DilithiumParameterSpec;
import org.bouncycastle.pqc.jcajce.spec.FalconParameterSpec;
import org.bouncycastle.pqc.jcajce.spec.SPHINCSPlusParameterSpec;

/**
 * The post-quantum signature profiles accepted by system.communication.cryptoProfile,
 * PQCKeyLoader and PQCKeyGenerator. The profile name is also the name of the key
 * directory under config/keysPQC.
 */
public enum PQCProfile {

    FALCON_512("Falcon-512", FalconParameterSpec.falcon_512),
    FALCON_1024("Falcon-1024", FalconParameterSpec.falcon_1024),
    ML_DSA_44("ML-DSA-44", DilithiumParameterSpec.dilithium2),
    ML_DSA_65("ML-DSA-65", DilithiumParameterSpec.dilithium3),
    ML_DSA_87("ML-DSA-87", DilithiumParameterSpec.dilithium5),
    SLH_DSA_SHA2_128S("SLH-DSA", SPHINCSPlusParameterSpec.sha2_128s),
    SLH_DSA_SHA2_128F("SPHINCS+-SHA-128f", SPHINCSPlusParameterSpec.sha2_128f);

    /** Bouncy Castle provider that implements all the profiles. */
    public static final String PROVIDER = "BCPQC";

    private final String profileName;
    private final String algorithm;
    private final AlgorithmParameterSpec parameterSpec;
    private final String parameterSet;

    PQCProfile(String profileName, FalconParameterSpec spec) {
        this(profileName, "Falcon", spec, spec.getName());
    }

    PQCProfile(String profileName, DilithiumParameterSpec spec) {
        this(profileName, "Dilithium", spec, spec.getName());
    }

    PQCProfile(String profileName, SPHINCSPlusParameterSpec spec) {
        this(profileName, "SPHINCSPlus", spec, spec.getName());
    }

    PQCProfile(String profileName, String algorithm, AlgorithmParameterSpec parameterSpec, String parameterSet) {
        this.profileName = profileName;
        this.algorithm = algorithm;
        this.parameterSpec = parameterSpec;
        this.parameterSet = parameterSet;
    }

    /** Profile name, e.g. ML-DSA-65. */
    public String getName() {
        return profileName;
    }

    /** JCA name for Signature, KeyFactory and KeyPairGenerator, e.g. Dilithium. */
    public String getAlgorithm() {
        return algorithm;
    }

    /** Parameters for KeyPairGenerator.initialize. */
    public AlgorithmParameterSpec getParameterSpec() {
        return parameterSpec;
    }

    /** Bouncy Castle parameter set name, e.g. dilithium3. */
    public String getParameterSet() {
        return parameterSet;
    }

    /**
     * Returns the profile with this name (case-insensitive).
     *
     * @throws IllegalArgumentException if there is no such profile
     */
    public static PQCProfile fromName(String name) {
        for (PQCProfile profile : values()) {
            if (profile.profileName.equalsIgnoreCase(name.trim())) {
                return profile;
            }
        }
        throw new IllegalArgumentException("Unknown post-quantum profile '" + name + "'. Valid profiles: " + names());
    }

    /** All profile names, comma-separated. */
    public static String names() {
        StringBuilder sb = new StringBuilder();
        for (PQCProfile profile : values()) {
            if (sb.length() > 0) sb.append(", ");
            sb.append(profile.profileName);
        }
        return sb.toString();
    }

    /** Returns the parameter set of a post-quantum key, or null if it is not one. */
    public static String parameterSetOf(Key key) {
        if (key instanceof FalconKey) return ((FalconKey) key).getParameterSpec().getName();
        if (key instanceof DilithiumKey) return ((DilithiumKey) key).getParameterSpec().getName();
        if (key instanceof SPHINCSPlusKey) return ((SPHINCSPlusKey) key).getParameterSpec().getName();
        return null;
    }
}
