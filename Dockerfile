FROM python:3.12-slim

RUN apt-get update && apt-get install -y --no-install-recommends bash ca-certificates curl gnupg unzip && \
    curl -fsSL https://deb.nodesource.com/setup_24.x | bash - && \
    apt-get install -y --no-install-recommends nodejs && \
    npm install -g @anthropic-ai/claude-code @openai/codex && \
    curl -fsSL https://cli.kiro.dev/install | bash && \
    curl -fsSL https://cursor.com/install | bash && \
    rm -rf /var/lib/apt/lists/*

ENV PATH="/root/.local/bin:${PATH}"

WORKDIR /app
COPY pyproject.toml .
RUN pip install --no-cache-dir .
COPY src/ src/
RUN mkdir -p /app/review-guidance
COPY .kiro/ .kiro/
COPY scripts/ scripts/

ENTRYPOINT ["python"]
