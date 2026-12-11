FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY src/requirements.txt /tmp/requirements.txt
RUN python -m pip install --no-cache-dir -r /tmp/requirements.txt
COPY AgentCard.json engine.py policies.py policymaker.py ./
COPY src/analyst.py ./src/analyst.py
COPY evidence/ripple-demo-1330/03-world.json ./evidence/ripple-demo-1330/03-world.json
COPY evidence/ripple-stress-1400/03-world.json ./evidence/ripple-stress-1400/03-world.json
USER 10001:10001
EXPOSE 8000
CMD ["python","-m","uvicorn","src.analyst:app","--host","0.0.0.0","--port","8000"]
