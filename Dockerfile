FROM python:3.15.2-slim

WORKDIR /usr/src/devops-project
COPY requirements.txt /usr/src/devops-project/

RUN pip install --no-cache-dir -r requirements.txt
RUN useradd -m appuser

USER appuser

COPY app/ /usr/src/devops-project/app/

CMD ["gunicorn", "--bind", "0.0.0.0:5000", "app.main:app"]
