FROM python:3.11-slim
WORKDIR /app
RUN pip install --no-cache-dir 'lxml>=5,<7' 'bibtexparser>=1.4,<2' 'rispy>=0.9,<1'
COPY src/reflint ./src/reflint
COPY addin/shared/pair.html addin/shared/style.css ./addin/shared/
RUN mkdir data && chown nobody data
USER nobody
ENV PYTHONPATH=/app/src REFLINT_CONTAINER=1 PYTHONDONTWRITEBYTECODE=1
CMD ["python", "-m", "reflint.addin_api", "--web", "--editor-bridge", "--port", "8767", "--no-ml"]
