"""Add the stock i86 inet and SLIP configuration to a network HDI."""
from ipl import ROOT, Node


def configure(files, host):
    net = ROOT/"pc88va/net"

    def add(path, mode, data=b"", dev=0):
        files[path] = Node(mode, 0, 0, 1070000000, data, dev)

    add("dev/tty00", 0o20600, dev=4*256+16)
    for minor, name in enumerate(("psip", "ip", "tcp", "udp")):
        path = "dev/"+name
        add(path, 0o20600 if minor < 2 else 0o20666, dev=7*256+minor)
        files[path+"0"] = files[path]
    add("etc/inet.conf", 0o100644, b"psip0 { default; };\n")
    add("etc/vaip", 0o100644, f"10.0.0.{host}\n".encode())
    add("usr/src/vatcp.c", 0o100644, (net/"vatcp.c").read_bytes())
    add("usr/bin/vatcp", 0o100755, (ROOT/"build/net/root/tmp/vatcp").read_bytes())
    rc = files["etc/rc"]
    rc.data = (ROOT/"pc88va/rc").read_bytes().replace(b"    update &", b"""    update &
    inet &
    sleep 2
    read ip </etc/vaip
    if ifconfig -h "$ip" -n 255.255.255.0 -m 576; then
        slip /dev/psip </dev/tty00 >/dev/tty00 &
        echo "SLIP $ip on tty00"
    fi""")
