FROM python:3.12-slim
RUN pip install --no-cache-dir numpy==2.5.5 pyvrp==0.14.1 ortools==9.15.6755
WORKDIR /bench
ENV OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
USER 65534:65534
ENTRYPOINT ["python", "-m", "experiments.w2.worker"]
