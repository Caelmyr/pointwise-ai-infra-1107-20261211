FROM python:3.11-slim
WORKDIR /work
ENV PYTHONPATH=/work/src PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY src /work/src
COPY examples /work/examples
EXPOSE 22622
CMD ["python3", "-m", "fiberbath", "--journal", "/state/bath.sqlite3", "serve", "--bind", "0.0.0.0", "--port", "22622"]
