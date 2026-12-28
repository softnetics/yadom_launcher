#!/usr/bin/env python3
"""Terminal to the shooter over WiFi (main/console.c). Ctrl+C to quit.

    python tools/net_term.py [host]      # default yadom.local
"""
import socket
import sys
import threading
import time

PORT = 23


def show(sock):
    while True:
        try:
            data = sock.recv(1024)
        except OSError:
            return
        if not data:
            return
        sys.stdout.write(data.decode(errors="replace"))
        sys.stdout.flush()


def main():
    host = sys.argv[1] if len(sys.argv) > 1 else "yadom.local"
    threading.Thread(target=type_lines, daemon=True).start()
    while True:
        try:
            with socket.create_connection((host, PORT), timeout=5) as sock:
                sock.settimeout(None)
                # a board that lost power sends nothing: notice it and reconnect
                sock.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
                if hasattr(socket, "SIO_KEEPALIVE_VALS"):
                    sock.ioctl(socket.SIO_KEEPALIVE_VALS, (1, 3000, 1000))
                print(f"--- connected to {host}")
                state["sock"] = sock
                show(sock)
            print("--- connection lost, retrying")
        except OSError as e:
            print(f"--- can't reach {host}: {e}, retrying")
        state["sock"] = None
        time.sleep(1)


state = {"sock": None}


def type_lines():
    for line in sys.stdin:
        sock = state["sock"]
        if sock:
            try:
                sock.sendall(line.encode())
            except OSError:
                pass
        else:
            print("--- not connected")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
