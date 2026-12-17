FROM python:3.13-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
ENV PYTHONPATH=src MPLCONFIGDIR=/tmp/mplconfig

# Offline-first: raw data is committed; `make all` analyzes it.
# To refresh from the publishers instead: docker run ... make data all
CMD ["make", "all"]
