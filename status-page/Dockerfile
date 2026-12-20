FROM python:3.12-slim
WORKDIR /srv
COPY server.py index.html styles.css ./
EXPOSE 8081
ENV STATUS_PAGE_PORT=8081
CMD ["python3", "server.py"]
