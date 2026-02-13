
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install \
    --no-cache-dir \
    --default-timeout=600 \
    --retries 10 \
    -i https://pypi.tuna.tsinghua.edu.cn/simple \
    -r requirements.txt
COPY . .
EXPOSE 5000
ENV FLASK_ENV=production
CMD ["python", "app.py"]
