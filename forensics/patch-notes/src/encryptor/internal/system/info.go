package system

import (
	"fmt"
	"net"
	"os"
	"sort"
	"strings"
)

func Hostname() (string, error) {
	hostname, err := os.Hostname()
	if err != nil {
		return "", err
	}

	hostname = strings.TrimSpace(hostname)
	if hostname == "" {
		return "", fmt.Errorf("hostname is empty")
	}

	return hostname, nil
}

func PrimaryMACAddress() (string, error) {
	interfaces, err := net.Interfaces()
	if err != nil {
		return "", err
	}

	macs := make([]string, 0, len(interfaces))
	for _, iface := range interfaces {
		if iface.Flags&net.FlagLoopback != 0 {
			continue
		}
		if len(iface.HardwareAddr) == 0 {
			continue
		}

		mac := strings.ToLower(iface.HardwareAddr.String())
		if mac == "" {
			continue
		}

		macs = append(macs, mac)
	}

	if len(macs) == 0 {
		return "", fmt.Errorf("no non-loopback MAC address found")
	}

	sort.Strings(macs)
	return macs[0], nil
}
