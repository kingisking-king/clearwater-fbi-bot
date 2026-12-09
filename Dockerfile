# For true 24/7 hosting (Railway, a VPS, Oracle free tier, etc). Set BOT_TOKEN and GUILD_ID as environment variables.
FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends fonts-dejavu-core && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
CMD ["python", "-m", "fbi.main"]
