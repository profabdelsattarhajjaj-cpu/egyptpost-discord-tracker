FROM python:3.12-slim
WORKDIR /app
COPY . .
RUN useradd --system tracker && mkdir -p /app/data && chown -R tracker:tracker /app
USER tracker
CMD ["python", "-m", "tracker.app"]
