// Can an unbundled, ad-hoc-signed binary get a PERSISTENT Secure Enclave key?
//
// VERDICT, measured 2026-10-13 on macOS 27.2 (arm64, Signature=adhoc):
//   create ephemeral SE key ............ WORKS
//   sign with it ....................... WORKS  (real ECDSA, ~70 bytes)
//   persist it ......................... FAILS, both routes, different errors:
//     kSecAttrIsPermanent:true ......... -34018  "failed to add key to
//                                        keychain: <SecKeyRef:('com.apple.setoken')>"
//     SecItemAdd + kSecValueRef
//       dataProtection=true ............ -34018  entitlement
//       dataProtection=false ........... -25304  errSecInvalidItemRef
//
// WHY BOTH ROUTES MATTER: Apple's own DTS threads appear to disagree -- one says
// Secure Enclave needs a provisioning-profile-authorized App ID, another suggests
// filing an SE key into the FILE-BASED keychain via kSecUseDataProtectionKeychain
// =false. Both are correct and describe different keychains: the data-protection
// keychain can hold an SE key and is entitlement-gated; the legacy file keychain
// is not gated but cannot hold a reference to a com.apple.setoken item at all.
//
// CONSEQUENCE, and the reason this probe is kept: a fresh key per process can
// sign, but ANY local process can also mint one and sign anything. Without a
// pinned persistent key a signature proves nothing about authorship, so SE
// signing adds nothing over writing the log line. Do not describe such a record
// as "attested".
//
// Build + run (creates nothing that survives; purges at both ends):
//   swiftc -O -o /tmp/se_probe scripts/probes/probe_secure_enclave_persistence.swift
//   /tmp/se_probe
import Foundation
import Security

let TAG = "dev.kage.se-probe".data(using: .utf8)!

func purge(_ why: String) {
    for dp in [false, true] {
        let q: [String: Any] = [kSecClass as String: kSecClassKey,
                                kSecAttrApplicationTag as String: TAG,
                                kSecUseDataProtectionKeychain as String: dp]
        if SecItemDelete(q as CFDictionary) == errSecSuccess {
            print("  purge(\(why), dataProtection=\(dp)): removed a leftover")
        }
    }
}

func msg(_ s: OSStatus) -> String { (SecCopyErrorMessageString(s, nil) as String?) ?? "" }
func pad(_ s: String) -> String { s.padding(toLength: 46, withPad: " ", startingAt: 0) }

func ephemeral() -> SecKey? {
    let p: [String: Any] = [
        kSecAttrKeyType as String: kSecAttrKeyTypeECSECPrimeRandom,
        kSecAttrKeySizeInBits as String: 256,
        kSecAttrTokenID as String: kSecAttrTokenIDSecureEnclave,
        kSecPrivateKeyAttrs as String: [kSecAttrIsPermanent as String: false],
    ]
    var e: Unmanaged<CFError>?
    return SecKeyCreateRandomKey(p as CFDictionary, &e)
}

purge("before")

print("A. ephemeral SE key -- create and sign")
if let k = ephemeral() {
    var e: Unmanaged<CFError>?
    let m = "kage switch record".data(using: .utf8)! as CFData
    let sig = SecKeyCreateSignature(k, .ecdsaSignatureMessageX962SHA256, m, &e)
    print("  \(pad("create + sign")) \(sig != nil ? "OK, \((sig! as Data).count) bytes" : "sign failed")")
} else {
    print("  \(pad("create")) FAILED")
}

print("\nB. persist via kSecAttrIsPermanent:true")
for (label, acl) in [("no ACL", nil as SecAccessControl?),
                     ("biometryCurrentSet ACL",
                      SecAccessControlCreateWithFlags(nil, kSecAttrAccessibleWhenUnlockedThisDeviceOnly,
                                                      [.privateKeyUsage, .biometryCurrentSet], nil))] {
    var priv: [String: Any] = [kSecAttrIsPermanent as String: true,
                               kSecAttrApplicationTag as String: TAG]
    if let a = acl { priv[kSecAttrAccessControl as String] = a }
    let p: [String: Any] = [
        kSecAttrKeyType as String: kSecAttrKeyTypeECSECPrimeRandom,
        kSecAttrKeySizeInBits as String: 256,
        kSecAttrTokenID as String: kSecAttrTokenIDSecureEnclave,
        kSecPrivateKeyAttrs as String: priv,
    ]
    var e: Unmanaged<CFError>?
    if SecKeyCreateRandomKey(p as CFDictionary, &e) != nil {
        print("  \(pad(label)) STORED (unexpected -- investigate)")
    } else {
        let n = e!.takeRetainedValue() as Error as NSError
        print("  \(pad(label)) FAILED OSStatus=\(n.code)")
    }
}

print("\nC. persist via SecItemAdd + kSecValueRef (the 'file keychain' route)")
for dp in [false, true] {
    guard let k = ephemeral() else { continue }
    let add: [String: Any] = [kSecClass as String: kSecClassKey,
                              kSecValueRef as String: k,
                              kSecAttrApplicationTag as String: TAG,
                              kSecUseDataProtectionKeychain as String: dp]
    let s = SecItemAdd(add as CFDictionary, nil)
    print("  \(pad("dataProtection=\(dp)")) \(s == errSecSuccess ? "STORED (unexpected)" : "FAILED OSStatus=\(s)  \(msg(s))")")
}

purge("after")
print("\n(no 'removed a leftover' lines above == nothing persisted, as expected)")
