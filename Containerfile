# Check image for Honeypot: git, Python and a YAML parser for the repository checks.
FROM docker.io/library/python:3.15.2-slim-trixie@sha256:fd2aef5e0d8438208de9fe154ab5b331a2428fc0c9838d41611e611fd7a80d85

RUN apt-get update \
    && apt-get install -y --no-install-recommends git \
    && rm -rf /var/lib/apt/lists/* \
    && pip install --no-cache-dir --disable-pip-version-check --root-user-action=ignore PyYAML==6.0.3

ENV PYTHONDONTWRITEBYTECODE=1
WORKDIR /workspace
