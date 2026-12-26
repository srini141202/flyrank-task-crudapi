FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY main.py repository.py auth.py .
COPY llm/ llm/
COPY prompts/ prompts/
CMD ["fastapi", "run", "main.py", "--port", "3000"]