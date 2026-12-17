FROM debian:bookworm-slim
ENV DEBIAN_FRONTEND=noninteractive PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
RUN apt-get update && apt-get install -y --no-install-recommends \
    python3 python3-pip python3-venv python-is-python3 git curl wget ca-certificates \
    bash coreutils findutils build-essential pkg-config ffmpeg nodejs npm tini procps \
    iproute2 nano vim-tiny unzip zip \
    && rm -rf /var/lib/apt/lists/* \
    && printf '%s\n' '#!/bin/bash' 'set -e' 'cmd="${1:-}"; if [ "$#" -gt 0 ]; then shift; fi' \
       'args=()' 'for p in "$@"; do if [ "$p" = "python" ]; then args+=("python3"); else args+=("$p"); fi; done' \
       'case "$cmd" in update) exec apt-get update ;; upgrade) exec apt-get upgrade -y "${args[@]}" ;; install) exec apt-get install -y "${args[@]}" ;; *) exec apt-get "$cmd" "${args[@]}" ;; esac' \
       > /usr/local/bin/pkg && chmod +x /usr/local/bin/pkg
WORKDIR /app
COPY requirements.txt /app/requirements.txt
RUN pip3 install --break-system-packages -r /app/requirements.txt
COPY app.py /app/app.py
COPY template /app/template
RUN mkdir -p /workspace/sessions
ENV PORT=8000 WORKSPACE_ROOT=/workspace
EXPOSE 8000
ENTRYPOINT ["/usr/bin/tini","--"]
CMD ["python3","-m","uvicorn","app:app","--host","0.0.0.0","--port","8000"]
