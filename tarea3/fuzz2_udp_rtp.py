from scapy.all import IP, UDP, Raw, fuzz, send

IP_SERVIDOR = "172.19.0.2"

print(f"[*] Inyectando 50 paquetes UDP/RTP con fuzzing hacia {IP_SERVIDOR}:8000...")
paquete = IP(dst=IP_SERVIDOR) / fuzz(UDP(dport=8000)) / fuzz(Raw())
send(paquete, count=50, inter=0.05, iface="br-rtsp")
print("[*] Inyección finalizada.")
