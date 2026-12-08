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
import java.io.FileInputStream;
import java.io.IOException;
import java.security.KeyFactory;
import java.security.NoSuchAlgorithmException;
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.cert.CertificateException;
import java.security.spec.InvalidKeySpecException;
import java.security.spec.PKCS8EncodedKeySpec;
import java.security.spec.X509EncodedKeySpec;

public class PQCKeyLoader implements KeyLoader {

    private String path;
    private int id;
    private String signatureAlgorithm;
    private boolean defaultKeys;

    public PQCKeyLoader(int id, String configHome, boolean defaultKeys, String signatureAlgorithm) {
        this.id = id;
        this.defaultKeys = defaultKeys;
        this.signatureAlgorithm = signatureAlgorithm;
        
        if (configHome == null || configHome.equals("")) {
            configHome = "config";
        }
        
        this.path = configHome + System.getProperty("file.separator") + "keysPQC" 
                  + System.getProperty("file.separator") + signatureAlgorithm + System.getProperty("file.separator");
    }

    private byte[] readFile(String filepath) throws IOException {
        File file = new File(filepath);
        byte[] data = new byte[(int) file.length()];
        try (FileInputStream fis = new FileInputStream(file)) {
            fis.read(data);
        }
        return data;
    }

    @Override
    public PublicKey loadPublicKey(int id) throws IOException, NoSuchAlgorithmException, InvalidKeySpecException, CertificateException {
        int keyId = defaultKeys ? 0 : id;
        byte[] keyBytes = readFile(this.path + "public_key_" + keyId);
        X509EncodedKeySpec spec = new X509EncodedKeySpec(keyBytes);
        
        String jcaAlgorithmName = getJcaAlgorithmName(signatureAlgorithm);
        KeyFactory kf;
        try {
            kf = KeyFactory.getInstance(jcaAlgorithmName, "BCPQC");
        } catch (Exception e) {
            kf = KeyFactory.getInstance(jcaAlgorithmName); // Fallback
        }
        return kf.generatePublic(spec);
    }

    @Override
    public PublicKey loadPublicKey() throws IOException, NoSuchAlgorithmException, InvalidKeySpecException, CertificateException {
        return loadPublicKey(this.id);
    }

    @Override
    public PrivateKey loadPrivateKey() throws IOException, NoSuchAlgorithmException, InvalidKeySpecException {
        int keyId = defaultKeys ? 0 : this.id;
        byte[] keyBytes = readFile(this.path + "private_key_" + keyId);
        PKCS8EncodedKeySpec spec = new PKCS8EncodedKeySpec(keyBytes);
        
        String jcaAlgorithmName = getJcaAlgorithmName(signatureAlgorithm);
        KeyFactory kf;
        try {
            kf = KeyFactory.getInstance(jcaAlgorithmName, "BCPQC");
        } catch (Exception e) {
            kf = KeyFactory.getInstance(jcaAlgorithmName); // Fallback
        }
        return kf.generatePrivate(spec);
    }

    @Override
    public String getSignatureAlgorithm() {
        return getJcaAlgorithmName(this.signatureAlgorithm);
    }

    private String getJcaAlgorithmName(String sigAlg) {
        if (sigAlg.equalsIgnoreCase("Falcon-512") || sigAlg.equalsIgnoreCase("Falcon") || sigAlg.equalsIgnoreCase("Falcon-1024")) {
            return "Falcon";
        } else if (sigAlg.equalsIgnoreCase("ML-DSA-65") || sigAlg.equalsIgnoreCase("ML-DSA") || sigAlg.equalsIgnoreCase("Dilithium") || sigAlg.equalsIgnoreCase("ML-DSA-44") || sigAlg.equalsIgnoreCase("ML-DSA-87")) {
            return "Dilithium";
        } else if (sigAlg.equalsIgnoreCase("SLH-DSA") || sigAlg.equalsIgnoreCase("SPHINCS+") || sigAlg.equalsIgnoreCase("SPHINCS+-SHA-128f")) {
            return "SPHINCSPlus";
        }
        return sigAlg;
    }
}
