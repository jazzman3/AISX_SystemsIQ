FROM python:3.13-slim
WORKDIR /app
RUN groupadd -r aisx && useradd -r -g aisx aisx
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app app
RUN mkdir data && chown aisx:aisx data
USER aisx
EXPOSE 8000
CMD ["python","-m","uvicorn","app.main:app","--host","0.0.0.0","--port","8000","--no-access-log"]
