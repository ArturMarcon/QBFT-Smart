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

import java.io.File;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Paths;
import java.security.Key;
import java.security.KeyFactory;
import java.security.NoSuchAlgorithmException;
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.Security;
import java.security.cert.CertificateException;
import java.security.spec.InvalidKeySpecException;
import java.security.spec.PKCS8EncodedKeySpec;
import java.security.spec.X509EncodedKeySpec;

import org.bouncycastle.pqc.jcajce.provider.BouncyCastlePQCProvider;

/**
 * Loads post-quantum keys from config/keysPQC/<profile>/public_key_<id> (X.509)
 * and private_key_<id> (PKCS#8).
 */
public class PQCKeyLoader implements KeyLoader {

    private final String path;
    private final int id;
    private final PQCProfile profile;
    private final boolean defaultKeys;

    /**
     * @param signatureAlgorithm the profile name, e.g. ML-DSA-65 (see PQCProfile)
     * @throws IllegalArgumentException if it is not a known profile
     */
    public PQCKeyLoader(int id, String configHome, boolean defaultKeys, String signatureAlgorithm) {
        this.id = id;
        this.defaultKeys = defaultKeys;
        this.profile = PQCProfile.fromName(signatureAlgorithm);

        if (configHome == null || configHome.equals("")) {
            configHome = "config";
        }

        this.path = configHome + File.separator + "keysPQC" + File.separator + profile.getName() + File.separator;

        if (Security.getProvider(PQCProfile.PROVIDER) == null) {
            Security.addProvider(new BouncyCastlePQCProvider());
        }
    }

    @Override
    public PublicKey loadPublicKey(int id) throws IOException, NoSuchAlgorithmException, InvalidKeySpecException, CertificateException {
        String file = "public_key_" + (defaultKeys ? 0 : id);
        PublicKey key = keyFactory().generatePublic(new X509EncodedKeySpec(Files.readAllBytes(Paths.get(path + file))));
        checkParameterSet(key, file);
        return key;
    }

    @Override
    public PublicKey loadPublicKey() throws IOException, NoSuchAlgorithmException, InvalidKeySpecException, CertificateException {
        return loadPublicKey(this.id);
    }

    @Override
    public PrivateKey loadPrivateKey() throws IOException, NoSuchAlgorithmException, InvalidKeySpecException {
        String file = "private_key_" + (defaultKeys ? 0 : this.id);
        PrivateKey key = keyFactory().generatePrivate(new PKCS8EncodedKeySpec(Files.readAllBytes(Paths.get(path + file))));
        checkParameterSet(key, file);
        return key;
    }

    @Override
    public String getSignatureAlgorithm() {
        return profile.getAlgorithm();
    }

    private KeyFactory keyFactory() throws NoSuchAlgorithmException {
        return KeyFactory.getInstance(profile.getAlgorithm(), Security.getProvider(PQCProfile.PROVIDER));
    }

    // One KeyFactory serves all parameter sets of an algorithm (e.g. Dilithium), so a
    // dilithium2 key in the ML-DSA-65 directory would otherwise be accepted silently.
    private void checkParameterSet(Key key, String file) throws InvalidKeySpecException {
        String keyParameterSet = PQCProfile.parameterSetOf(key);
        if (!profile.getParameterSet().equals(keyParameterSet)) {
            throw new InvalidKeySpecException(path + file + " has parameter set " + keyParameterSet
                    + ", but profile " + profile.getName() + " requires " + profile.getParameterSet());
        }
    }
}
