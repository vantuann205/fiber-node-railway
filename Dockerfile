FROM debian:bookworm-slim

ARG FNN_VERSION=v0.10.1

RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates \
    curl \
    openssl \
    python3 \
    && rm -rf /var/lib/apt/lists/*

RUN curl -fsSL "https://github.com/nervosnetwork/fiber/releases/download/${FNN_VERSION}/fnn_${FNN_VERSION}-x86_64-linux-portable.tar.gz" -o /tmp/fnn.tar.gz \
    && mkdir -p /tmp/fnn \
    && tar -xzf /tmp/fnn.tar.gz -C /tmp/fnn \
    && find /tmp/fnn -type f \( -name "fnn" -o -name "fnn-cli" \) -exec cp {} /usr/local/bin/ \; \
    && chmod +x /usr/local/bin/fnn /usr/local/bin/fnn-cli \
    && rm -rf /tmp/fnn /tmp/fnn.tar.gz

WORKDIR /app
COPY config.testnet.yml /app/config.testnet.yml
COPY rpc_proxy.py /app/rpc_proxy.py
COPY entrypoint.sh /app/entrypoint.sh
RUN chmod +x /app/entrypoint.sh

EXPOSE 8227 8228

ENTRYPOINT ["/app/entrypoint.sh"]
