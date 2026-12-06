# Off by One

## Challenge Description

Category: Crypto

Our ECDSA signing service (with SHA-256 and NIST's P-256 curve) passed its audit with flying colors: "Nonces are never reused." We checked, they aren't. But there's something off...check out the two given signatures and retrieve the private signing key. The flag is obtained by XORing the given ciphertext with the retrieved key.

## Hints

- What does ECDSA need from its nonce besides uniqueness?
- Write out the signing equation for both signatures.
- Two equations, two unknowns.

## Author

@sbakiras
