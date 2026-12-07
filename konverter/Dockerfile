# Konverter mit Firebird 3 (gbak + eingebetteter Zugriff), ohne Cadwork.
#   docker build -t shb-konverter konverter
#   docker run --rm -v /pfad/eingang:/eingang -v /pfad/ablage:/ablage shb-konverter beobachten /eingang -o /ablage
FROM python:3.12-slim
RUN apt-get update \
 && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends firebird3.0-utils firebird3.0-server-core \
 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY pyproject.toml ./
COPY shb_konverter ./shb_konverter
RUN pip install --no-cache-dir .
ENV FIREBIRD_LOCK=/tmp/shb-konverter-fb-lock
ENTRYPOINT ["shb-konverter"]
CMD ["--help"]
