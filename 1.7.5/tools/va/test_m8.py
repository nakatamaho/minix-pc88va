"""Force vector 2 during four TVRAM operations in the M5 high-memory workload."""
import argparse
import json
import os

from emulate import BASE
from test_m5 import exercise
from test_system import symbols


def sites(root):
    # Check ACK's actual offsets and encodings before arming the injector.
    sym = symbols(root)
    binary = (root/"cross/root/usr/src/kernel/kernel").read_bytes()
    text = binary[binary[4]:]
    result = {}
    for site, label, displacement, encoding in (
        ("entry", "enter_te", 13, "ec3c41"),
        ("exit", "leave_te", 2, "eeec3c44"),
        ("movsw", "shift_ch", 6, "f226a5"),
        ("stosw", "fill_chu", 9, "f2ab"),
    ):
        ip = int(sym[label][5:], 16) + displacement
        if not text.startswith(bytes.fromhex(encoding), ip):
            raise ValueError(f"Unexpected {site} instruction at {ip:04x}")
        result[site] = ip
    return result


def check_nmi(out, root):
    def fields(line):
        return dict(token.split("=") for token in line.split() if "=" in token)

    lines = (out/"minix-observe.log").read_text().splitlines()
    vector, = [fields(line) for line in lines if line.startswith("vector irq 02 ")]
    if vector["total"] != "4" or vector["last"] != symbols(root)["_int02"]:
        raise ValueError("Expected four vector 2 deliveries to the kernel")
    high, = [fields(line) for line in lines if line.startswith("m5seg ")
             and "stage=1 " in line and int(fields(line)["fetch"])]
    kds = json.loads((root/"minix.json").read_text())["boot"]["KDS"]
    events = [line for line in lines if line.startswith("m8")]
    remaining = sites(root)
    if len(events) != 2 * len(remaining):
        raise ValueError(f"Missing or extra injections or returns: {events}")
    total_windows, = [int(fields(line)["tv_windows"]) for line in lines if line.startswith("m5 ")]
    previous_step = int(high["first"])
    # A window can contain one REP operation between selection and restoration.
    phase = {"entry": 0, "movsw": 1, "stosw": 1, "exit": 2}
    previous_position = (0, 2)
    for inject, resume in zip(events[::2], events[1::2]):
        print(inject, resume, sep="\n")
        if not inject.startswith("m8 ") or not resume.startswith("m8return "):
            raise ValueError("Expected alternating injections and returns")
        a, b = fields(inject), fields(resume)
        site = a["site"]
        if site not in remaining:
            raise ValueError(f"Unknown or repeated M8 site: {site}")
        window = int(a["window"])
        position = (window, phase[site])
        if (not previous_step < int(a["step"]) < int(b["step"]) < int(high["last"]) or
                not 1 <= window <= total_windows or position <= previous_position):
            raise ValueError("Invalid M8 step or TVRAM window order")
        previous_step, previous_position = int(b["step"]), position
        if (a["pc"] != f"1400:{remaining.pop(site):04x}" or
                a["high"] != high["cs"] or
                int(a["ss"], 16) != kds or int(a["flags"], 16) & 0x200 or
                int(b["flags"], 16) != (int(a["flags"], 16) | 2) or
                a["bank"] != "41" or b["bank"] != "41" or b["match"] != "1"):
            raise ValueError("Incorrect injection site or context restoration")
        if site in ("movsw", "stosw") and not 0 < int(a["cx"]) < 32:
            raise ValueError("Expected a partially completed 32-word REP")
        if site == "exit" and int(a["cx"]):
            raise ValueError("Expected completed REP before restoring the map")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", choices=("va", "va2"), required=True)
    args = parser.parse_args()
    root = BASE/"build/va-m5mm"
    ip = sites(root)
    os.environ.update(MINIX_M8="1", MINIX_M8_LEAVE=f"{ip['exit']:x}",
                      MINIX_M8_MOVS=f"{ip['movsw']:x}", MINIX_M8_STOS=f"{ip['stosw']:x}")
    check_nmi(exercise(args.model, True, expected_tv_irq=len(ip)), root)
