package main

import (
	"fmt"
	"os"
	"syscall"
	"time"
)

const cameraUDC = "/sys/class/udc/2aa00000.usb"

// On the failed R72 run DWC3 published ttyGS0 with GEVNTADR and GEVNTSIZ
// both zero. Ask the bound Linux driver to set up its own DMA buffer again.
// Run outside PID 1 and the power-switch worker.
func cameraUSBRecovery() error {
	if !isZ50() {
		return fmt.Errorf("requires Nikon Z50")
	}
	for {
		_, err := os.Stat("/dev/ttyGS0")
		if err == nil && read(cameraUDC+"/state") != "?" {
			break
		}
		time.Sleep(time.Second)
	}
	f, err := os.OpenFile("/dev/mem", os.O_RDONLY|os.O_SYNC, 0)
	if err != nil {
		return err
	}
	defer f.Close()
	page, err := syscall.Mmap(int(f.Fd()), 0x2aa0c000, 4096, syscall.PROT_READ, syscall.MAP_SHARED)
	if err != nil {
		return err
	}
	defer syscall.Munmap(page)
	var stalled time.Time
	var attempts int
	var lastState string
	// Each read of the UDC state wakes the DWC3, so the working loop
	// polls every 3 s instead of 1 s; the state is read once per pass
	// and the MMIO page only while enumeration is pending.
	const workPeriod = 3 * time.Second
	for {
		time.Sleep(workPeriod)
		state := read(cameraUDC + "/state")
		if state != lastState {
			fmt.Printf("stage=usb.state state=%q\n", state)
			lastState = state
		}
		if state == "configured" {
			attempts = 0
		}
		if !usbEnumerationPending(state) {
			stalled = time.Time{}
			continue
		}
		address, size := read32(page, 0x400), read32(page, 0x408)&0xffff
		if address != 0 && size != 0 {
			stalled = time.Time{}
			continue
		}
		if stalled.IsZero() {
			stalled = time.Now()
			fmt.Printf("stage=usb.event-buffer-empty address=%08x size=%d\n", address, size)
		}
		if attempts == 2 || time.Since(stalled) < 8*time.Second {
			continue
		}
		if !usbEnumerationPending(read(cameraUDC+"/state")) || (read32(page, 0x400) != 0 && read32(page, 0x408)&0xffff != 0) {
			stalled = time.Time{}
			continue
		}
		attempts++
		fmt.Printf("stage=usb.reconnect attempt=%d\n", attempts)
		if err := os.WriteFile(cameraUDC+"/soft_connect", []byte("disconnect"), 0); err != nil {
			return fmt.Errorf("USB disconnect: %w", err)
		}
		time.Sleep(350 * time.Millisecond)
		if err := os.WriteFile(cameraUDC+"/soft_connect", []byte("connect"), 0); err != nil {
			return fmt.Errorf("USB reconnect: %w", err)
		}
		fmt.Printf("stage=usb.reconnect-returned address=%08x size=%d\n", read32(page, 0x400), read32(page, 0x408)&0xffff)
		stalled = time.Time{}
	}
}

func usbEnumerationPending(state string) bool {
	switch state {
	case "not attached", "attached", "powered", "default", "addressed":
		return true
	}
	return false
}
