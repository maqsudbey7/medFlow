FROM python:3.14-slim
WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN useradd --system medflow
USER medflow
EXPOSE 8000
CMD ["python", "start.py"]
