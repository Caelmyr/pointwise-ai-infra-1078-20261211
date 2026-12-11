FROM python:3.11-slim
WORKDIR /bench
ENV PYTHONPATH=/bench/src PYTHONDONTWRITEBYTECODE=1
COPY src /bench/src
COPY samples /bench/samples
EXPOSE 22200
CMD ["python", "-m", "keybench", "--db", "/state/bench.sqlite3", "serve", "--host", "0.0.0.0", "--port", "22200"]
