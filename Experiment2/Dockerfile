FROM python:3.11-slim
ARG PROFILE=lite
ARG PIP_INDEX_URL=https://pypi.org/simple
WORKDIR /app
COPY requirements-*.txt ./
RUN if [ "$PROFILE" = lite ]; then \
      python -m pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu torch==2.6.0; \
    else \
      python -m pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cu124 torch==2.6.0 torchvision==0.21.0; \
    fi && if [ "$PROFILE" = text ]; then \
      python -m pip install --no-cache-dir --no-deps -r requirements-vllm.txt; \
    else \
      python -m pip install --no-cache-dir -r requirements-${PROFILE}.txt; \
    fi
COPY main.py ./
COPY backend/ backend/
COPY scripts/ scripts/
COPY frontend/dist/ frontend/dist/
ENV LUMEN_PROFILE=${PROFILE} PYTHONUNBUFFERED=1
EXPOSE 8765
CMD ["python","main.py","serve","--host","0.0.0.0"]
