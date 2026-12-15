FROM python:3.12-slim

WORKDIR /app

# Szükséges rendszerkönyvtárak (pl. tudományos Python csomagokhoz)
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Függőségek telepítése (réteggyorsítótárazáshoz külön lépésben)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Alkalmazáskód és a betanított modellek másolása
COPY app ./app

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]