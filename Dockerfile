FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY main.py repository.py auth.py .
CMD ["fastapi", "run", "main.py", "--port", "3000"]