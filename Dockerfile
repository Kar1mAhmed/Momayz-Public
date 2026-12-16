FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .
RUN python manage.py collectstatic --noinput

RUN useradd --create-home momayz
USER momayz

EXPOSE 8000
CMD ["daphne", "project.asgi:application", "--bind", "0.0.0.0", "--port", "8000"]
