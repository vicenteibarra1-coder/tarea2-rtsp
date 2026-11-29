from scapy.all import IP, TCP, Raw, fuzz, send

IP_SERVIDOR = "172.19.0.2"

print(f"[*] Inyectando 50 paquetes TCP con fuzzing hacia {IP_SERVIDOR}:8554...")
paquete = IP(dst=IP_SERVIDOR) / fuzz(TCP(dport=8554)) / fuzz(Raw())
send(paquete, count=50, inter=0.05, iface="br-rtsp")
print("[*] Inyección finalizada.")
