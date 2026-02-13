FROM python:3.11-slim

# Install build deps for scikit-learn, pandas, and optionally TensorFlow CPU.
RUN apt-get update && apt-get install -y build-essential git curl wget libsndfile1 ffmpeg \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt ./
RUN pip install \
    --no-cache-dir \
    --default-timeout=600 \
    --retries 10 \
    -i https://pypi.tuna.tsinghua.edu.cn/simple \
    -r requirements.txt
COPY app_mfrl_dense.py ./

# create folders
RUN mkdir -p datasets "Testing Real Datasets" artifacts

EXPOSE 7860
ENV FLASK_ENV=production
CMD ["python", "app_mfrl_dense.py"]
