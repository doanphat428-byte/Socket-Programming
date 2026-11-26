import argparse
from config import TCP_PORT, UDP_PORT
from peer import PeerNode
from ui import print_event


def main(argv=None):
    parser = argparse.ArgumentParser(description="LAN peer chat and file sharing")
    parser.add_argument("--name", help="Display name (prompted if omitted)")
    parser.add_argument("--tcp-port", type=int, default=TCP_PORT)
    parser.add_argument("--udp-port", type=int, default=UDP_PORT)
    parser.add_argument("--ip", help="IP Radmin VPN (vd: 26.x.x.x)")
    parser.add_argument("--broadcast-ip", default="26.255.255.255", help="Broadcast IP")
    args = parser.parse_args(argv)
    
    if not 1 <= args.tcp_port <= 65535 or not 1 <= args.udp_port <= 65535:
        parser.error("Ports must be between 1 and 65535.")
        
    name = args.name or input("Your name: ").strip()
    node = PeerNode(name, args.tcp_port, args.udp_port, ip=args.ip, broadcast_ip=args.broadcast_ip)
    try:
        node.start()
    except OSError as exc:
        print_event(f"Could not start peer: {exc}")
        raise SystemExit(1) from exc


if __name__ == "__main__":
    main()
