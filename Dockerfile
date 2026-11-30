FROM python:3.12-slim

WORKDIR /app

# Non-root, and only the package files land in the layer.
RUN useradd --create-home --uid 10001 mcp

COPY pyproject.toml README.md LICENSE ./
COPY src ./src
RUN pip install --no-cache-dir .

USER mcp

# Default: stdio mode (MCP client connects via subprocess)
# For hosted mode, use the unified-researchdata-mcp server instead.
ENTRYPOINT ["datatagger-mcp"]
