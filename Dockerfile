FROM python:3.12-slim-bookworm AS cad

ENV PYTHONDONTWRITEBYTECODE=1 XDG_CACHE_HOME=/tmp/.cache
RUN apt-get update \
    && apt-get install -y --no-install-recommends fontconfig libexpat1 libgl1 libx11-6 \
    && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir --only-binary=:all: build123d==0.11.0

WORKDIR /work
CMD ["python", "mount.py"]

FROM cad AS viewer
RUN pip install --no-cache-dir --only-binary=:all: ocp-viewer==1.4.0
CMD ["python", "live_view.py"]
