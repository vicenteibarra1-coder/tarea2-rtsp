# Tarea 3 – Modificación de tráfico RTSP y métricas de red

Se analiza qué ocurre con el servicio RTSP (MediaMTX + FFmpeg) al interceptar, inyectar y modificar su tráfico con Scapy, y al modificar métricas de red.

## Video de demostración

[Ver en YouTube](https://youtu.be/hFOerQ4Gb_Q) — https://youtu.be/hFOerQ4Gb_Q

Muestra el proceso de interceptación, las 3 modificaciones de campos del protocolo, las 2 inyecciones con fuzzing y sus repercusiones sobre el servicio.

## Cambio en los Dockerfiles

Los Dockerfiles de `servidor/` y `cliente/` usaban `ubuntu:24.04` como imagen base. Desde la red usada para esta tarea, los repositorios de Ubuntu (`archive.ubuntu.com`, `security.ubuntu.com`) no respondían (ni por HTTP ni por HTTPS), por lo que `apt-get update` fallaba al construir las imágenes.

Se cambió la imagen base a `debian:trixie-slim`, cuyo repositorio (`deb.debian.org`) sí respondía. Los comandos de instalación (`apt-get install wget ca-certificates`, `apt-get install ffmpeg`) son los mismos.

```bash
sed -i 's/ubuntu:24.04/debian:trixie-slim/' servidor/Dockerfile cliente/Dockerfile
```

## Levantar el servicio

```bash
docker compose build
docker compose up -d
docker ps
```

Contenedores esperados: `rtsp-servidor`, `rtsp-publicador`, `rtsp-lector`.

Para verificar que hay tráfico, revisar el log del servidor:

```bash
docker logs rtsp-servidor
```

Debe mostrar que el publicador está publicando (`is publishing to path 'stream'`) y que el lector está leyendo (`is reading from path 'stream', with UDP`).

### Direcciones en la red `br-rtsp`

| Contenedor | IP | Puertos observados |
|---|---|---|
| rtsp-servidor (MediaMTX) | 172.19.0.2 | 8554/TCP (RTSP), 8000/UDP (RTP), 8001/UDP (RTCP) |
| rtsp-publicador (FFmpeg) | 172.19.0.3 | 32536/UDP y 32538/UDP (envío RTP) |
| rtsp-lector (FFmpeg) | 172.19.0.4 | 17640/UDP y 17642/UDP (recepción RTP) |

> Las IPs y puertos pueden cambiar cada vez que se levantan los contenedores.

## Contenedor de Scapy

Scapy se ejecuta en un contenedor propio (`scapy/Dockerfile`), basado en `python:3.13-slim`, con `tcpdump`, `iproute2` e `iptables`. Versión de Scapy instalada: **2.8.0**.

Construir la imagen:

```bash
docker build -t scapy-rtsp ./scapy
```

Ejecutar el contenedor conectado a la red del host (para ver la interfaz `br-rtsp`) y con permisos de red:

```bash
docker run -it --rm --name scapy \
  --network host \
  --cap-add NET_ADMIN --cap-add NET_RAW \
  -v "$PWD/scapy:/scripts" \
  scapy-rtsp
```

Verificar versión e interfaz dentro del contenedor:

```bash
python -c "import scapy; print(scapy.__version__)"
ip link show br-rtsp
```

## Interceptar el tráfico con Scapy

Captura simple de 15 paquetes en la red RTSP:

```bash
python -c "from scapy.all import *; sniff(iface='br-rtsp', count=15, prn=lambda p: p.summary())"
```

Se observan dos tramos del flujo RTP sobre UDP:

- Publicador (172.19.0.3) → Servidor (172.19.0.2:8000)
- Servidor (172.19.0.2:8000) → Lector (172.19.0.4:17640 / 17642)

Para ver los campos RTP (payload type, número de secuencia, timestamp, SSRC) se usa el script `scapy/ver_rtp.py`:

```bash
python ver_rtp.py
```

Resultado observado (dos flujos RTP independientes):

| Flujo | Payload Type | Puertos | SSRC | Incremento de timestamp |
|---|---|---|---|---|
| Video (H264) | 96 | 32536 → 8000 → 17640 | 0x54175456 | 3600 por paquete (reloj 90 kHz / 25 fps) |
| Audio (AAC) | 97 | 32538 → 8000 → 17642 | 0x97090462 | 6144 entre paquetes observados |

El servidor MediaMTX reenvía al lector los paquetes con el mismo número de secuencia, timestamp y SSRC que recibe del publicador.

## Métricas de red

Se modifican métricas de red con `tc`/`netem` y se mide el throughput del stream en cada nivel, capturando 10 s de tráfico en `br-rtsp` con Scapy y sumando los bytes.

### Dónde se aplica el netem (hallazgo importante)

Aplicar `netem` sobre `br-rtsp` **no afecta** el tráfico entre contenedores: el tráfico reenviado entre dos puertos del bridge no egresa por la interfaz del bridge, sino por la `veth` del contenedor destino. Además, `netem` solo moldea el tráfico de **salida** (egress). Por eso la regla debe ir sobre la **`veth` del servidor** (lado host), por donde egresa el tráfico que llega a MediaMTX. La `veth` se identifica así:

```bash
# En el host (terminal con docker):
docker exec rtsp-servidor cat /sys/class/net/eth0/iflink   # devuelve un índice, p.ej. 166
# En el contenedor scapy (red del host):
ip link show | grep '^166:'                                # devuelve veth473189a@if2
tc qdisc add dev veth473189a root netem <regla>
```

> El nombre de la `veth` cambia cada vez que se reinician los contenedores.

### Medición del throughput (Scapy)

```python
pkts = sniff(iface='br-rtsp', timeout=10)
total = sum(len(p) for p in pkts)
print(f"Throughput: {total*8/10/1000:.1f} kbps  ({len(pkts)} paquetes en 10 s)")
```

Throughput base (sin degradar): **602.5 kbps**.

### Métrica 1 — Latencia (delay)

Regla: `tc qdisc change dev <veth> root netem delay <X>ms`

| Latencia | Throughput | Estado del lector |
|---|---|---|
| 0 ms (base) | 602.5 kbps | normal |
| 200 ms | 600.5 kbps | normal |
| 1000 ms | 596.8 kbps | normal |
| 5000 ms | 648.2 kbps | normal |
| 11000 ms | 496.0 kbps | degradado (buffer desbordado, missed packets) |

**Cota de desempeño: ~10–11 s.** El throughput es insensible a la latencia hasta varios segundos, porque el emisor RTP/UDP empuja a tasa constante (no espera confirmación). La degradación recién aparece cuando el buffer de `netem` se desborda (~10–11 s) y descarta paquetes. Gráfico: `grafico_latencia_vs_throughput.png`.

### Métrica 2 — Pérdida de paquetes (loss)

Regla: `tc qdisc change dev <veth> root netem loss <X>%`

| Pérdida | Throughput | Estado del lector |
|---|---|---|
| 0% (base) | 602.5 kbps | normal |
| 5% | 565.6 kbps | leve |
| 10% | 560.4 kbps | degradado (missed packets) |
| 20% | 544.6 kbps | degradado |
| 40% | 490.7 kbps | muy degradado |
| 70% | 393.4 kbps | crítico |

**Cota de desempeño: ~10%.** A diferencia de la latencia, la pérdida degrada el throughput de forma directa y gradual: cada paquete perdido es video que falta (RTP/UDP no retransmite). Desde ~10% el lector reporta `RTP: missed packets` y `max delay reached`. Gráfico: `grafico_perdida_vs_throughput.png`.

### Comparación

Las dos métricas miden aspectos distintos de la red y afectan el servicio de forma distinta: la **latencia** no reduce el throughput (solo atrasa) hasta un umbral muy alto, mientras que la **pérdida** lo reduce desde valores bajos. Esto refleja la naturaleza de RTP/UDP: tolerante al retardo, sensible a la pérdida.

## Limpieza

Al terminar las mediciones, quitar la regla de red:

```bash
tc qdisc del dev <veth> root
```

## Pendiente

- Video de demostración (6–8 min) con las inyecciones/modificaciones y sus efectos.
- Informe en Canvas.
