FROM python:3.11-slim

RUN apt-get update && apt-get install -y \
    iptables iproute2 tcpdump libnetfilter-queue-dev gcc python3-dev \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir scapy NetfilterQueue

WORKDIR /scripts
CMD ["bash"]
