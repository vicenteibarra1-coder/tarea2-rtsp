from netfilterqueue import NetfilterQueue
from scapy.all import IP, UDP

contador = 0

def procesar(pkt):
    global contador
    scapy_pkt = IP(pkt.get_payload())
    contador += 1
    if contador <= 10:
        print(f"[{contador}] Interceptado: {scapy_pkt.src}:{scapy_pkt[UDP].sport} -> {scapy_pkt.dst}:{scapy_pkt[UDP].dport}")
    pkt.accept()

nfq = NetfilterQueue()
nfq.bind(1, procesar)
print("Esperando paquetes en cola 1... (Ctrl+C para salir)")
try:
    nfq.run()
except KeyboardInterrupt:
    nfq.unbind()
