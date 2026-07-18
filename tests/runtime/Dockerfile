FROM python:3.12.10-slim-bookworm

ARG VERIFIER_SOURCE_SHA256=unbound
LABEL io.local-llm.verifier-source-sha256="${VERIFIER_SOURCE_SHA256}"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

RUN groupadd --system verifier \
    && useradd --system --gid verifier --home-dir /app verifier

WORKDIR /app
COPY tests/runtime/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir --requirement /app/requirements.txt

COPY tests/runtime/verify_stack.py /app/verify_stack.py
RUN chown -R verifier:verifier /app
USER verifier

ENTRYPOINT ["python", "/app/verify_stack.py"]
