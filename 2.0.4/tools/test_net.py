"""Verify the same TCP exchange in the i86 batch machine and VAEG."""
import argparse
import os
import subprocess
import time
from disk import ROOT, symbols
import emulate
import netpair


def check_stream(path, side, message):
    """Verify addresses, opening handshake and payload on the actual SLIP link."""
    source = bytes([10, 0, 0, side])
    dest = bytes([10, 0, 0, 3-side])
    opening = data = False
    for frame in path.read_bytes().split(b"\xc0"):
        if not frame:
            continue
        packet = frame.replace(b"\xdb\xdc", b"\xc0").replace(b"\xdb\xdd", b"\xdb")
        if (len(packet) < 40 or packet[0] >> 4 != 4 or packet[9] != 6
                or packet[12:20] != source+dest):
            continue
        tcp = packet[(packet[0] & 15)*4:]
        if len(tcp) < 20:
            continue
        port = tcp[:2] if side == 1 else tcp[2:4]
        if int.from_bytes(port, "big") != 5678:
            continue
        if tcp[13] & 0x12 == (0x12 if side == 1 else 2):
            opening = True
        if opening and tcp[(tcp[12] >> 4)*4:] == (message+"\n").encode():
            data = True
    if not data:
        raise ValueError(f"Missing TCP handshake or payload on {path}")


def verify(out, vaeg):
    for side in (1, 2):
        host = out/str(side)
        if vaeg:
            text = emulate.screen(host/"end")
            stats = {r[2]: int(r[3]) for r in (line.split("\t") for line in
                     (host/"events.tsv").read_text().splitlines()) if r[0] == "counter"}
            print(stats)
            if stats["panic"] or not stats["rx"]:
                raise ValueError("Unexpected IRQ or panic counts")
        else:
            text = (host/"run.log").read_text()
        print(text, flush=True)
        expected = "fromVA2" if side == 1 else "fromVA"
        if "TCP received: "+expected not in text.splitlines():
            raise ValueError("Missing peer data")
        check_stream(out/f"tx{3-side}", 3-side, expected)
    print("TCP OK")


def run(vaeg):
    out = netpair.prepare()
    sym = symbols("net")
    procs = []
    try:
        for side in (1, 2):
            host = out/str(side)
            command = ("vatcp listen 5678 fromVA" if side == 1 else
                       "vatcp 10.0.0.1 5678 fromVA2")
            if vaeg:
                script = f"""debug-script 1
limit-frame 8100
counter rx {sym['_hwint04']}
counter panic {sym['_panic']}
wait-frame 2700
input-line root
wait-frame {3400 if side == 1 else 4600}
input-line {command}
wait-frame 7200
wait-pc {sym['_hwint00']} 1
capture end registers tvram screen
exit
"""
                procs.append(netpair.start(out, side, script))
            else:
                if side == 2:
                    # The two batch clocks have no common epoch. Boot the
                    # client only after the server has configured its port.
                    deadline = time.monotonic() + 60
                    while b"TCP listening\n" not in (out/"1/run.log").read_bytes():
                        if procs[0].poll() is not None or time.monotonic() > deadline:
                            raise RuntimeError("Listener failed to start")
                        time.sleep(0.05)
                env = dict(os.environ, VA_SERIAL_IN=str(out/f"tx{3-side}"),
                           VA_SERIAL_OUT=str(out/f"tx{side}"))
                args = [ROOT/"build/machine", netpair.disk(side), "disk.hdi",
                        command + " && sleep 5",
                        "--m5", sym["_va_put"]]
                with (host/"run.log").open("wb") as log:
                    procs.append(subprocess.Popen(args, cwd=host, env=env, stdout=log,
                                                  stderr=subprocess.STDOUT))
        deadline = time.monotonic() + (1200 if vaeg else 110)
        while any(p.poll() is None for p in procs):
            if any(p.returncode for p in procs):
                raise RuntimeError("Guest failed")
            if time.monotonic() > deadline:
                raise TimeoutError("Guest timeout")
            time.sleep(0.1)
        if any(p.returncode for p in procs):
            raise RuntimeError("Guest failed")
        verify(out, vaeg)
    finally:
        for p in procs:
            if p.poll() is None:
                p.kill()
                p.wait()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--vaeg", action="store_true")
    run(parser.parse_args().vaeg)
