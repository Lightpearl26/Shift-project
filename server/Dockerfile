FROM python:3.13-alpine
COPY relay.py /relay.py
USER nobody
EXPOSE 50506/udp
HEALTHCHECK --interval=60s --timeout=10s CMD ["python", "/relay.py", "--check", "127.0.0.1"]
CMD ["python", "/relay.py"]
