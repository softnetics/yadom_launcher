"""Serial monitor that never resets an ESP32 USB-Serial/JTAG board (DTR/RTS stay low).
Reconnects by itself after a reset.  python -u tools/serial_mon.py [COM9] [115200]"""
import sys, time
import serial

port = sys.argv[1] if len(sys.argv) > 1 else "COM9"
baud = int(sys.argv[2]) if len(sys.argv) > 2 else 115200
lost = False
while True:
    try:
        s = serial.Serial()
        s.port, s.baudrate, s.timeout = port, baud, 0.2
        s.dtr = False; s.rts = False          # set before open: no reset into download mode
        s.open()
        print(f"[{port} open, Ctrl+C to quit]", flush=True)
        lost = False
        while True:
            d = s.read(4096)
            if d:
                sys.stdout.write(d.decode(errors="replace")); sys.stdout.flush()
    except KeyboardInterrupt:
        break
    except Exception as e:
        if not lost:
            print(f"[{port} lost: {e.__class__.__name__}, waiting]", flush=True)
            lost = True
        time.sleep(1)
