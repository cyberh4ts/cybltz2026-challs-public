package cryptoutil

import (
	"crypto/aes"
	"crypto/cipher"
	"crypto/sha256"
	"strconv"
	"time"
)

// KeyAndNonce derives the AES-256 key and CTR nonce from the victim and the
// check-in time, all of which the operators' panel already has.
func KeyAndNonce(hostname, mac string, t time.Time) (key, nonce []byte) {
	k := sha256.Sum256([]byte(hostname + "|" + mac + "|" + strconv.FormatInt(t.Unix(), 10)))
	n := sha256.Sum256(k[:])
	return k[:], n[:aes.BlockSize]
}

func EncryptAESCTR(plaintext, key, nonce []byte) ([]byte, error) {
	block, err := aes.NewCipher(key)
	if err != nil {
		return nil, err
	}
	out := make([]byte, len(plaintext))
	cipher.NewCTR(block, nonce).XORKeyStream(out, plaintext)
	return out, nil
}
