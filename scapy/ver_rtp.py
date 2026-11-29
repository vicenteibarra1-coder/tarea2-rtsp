from scapy.all import *

def mostrar(p):
    if UDP in p and Raw in p:
        rtp = RTP(bytes(p[UDP].payload))
        print(f"{p[IP].src}:{p[UDP].sport} > {p[IP].dst}:{p[UDP].dport} | "
              f"PT={rtp.payload_type} seq={rtp.sequence} "
              f"ts={rtp.timestamp} SSRC={hex(rtp.sourcesync)}")

sniff(iface='br-rtsp', filter='udp', count=20, prn=mostrar)
