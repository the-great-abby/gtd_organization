# GTD API: run with repo mounted at /gtd so bin, zsh, mcp, api are available.
# From gtd-chat-tui-unified: docker compose builds with context GTD_REPO_PATH.
FROM python:3.12-slim

WORKDIR /gtd
COPY api/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt

# Code is mounted at /gtd at run time; run uvicorn from /gtd/api
WORKDIR /gtd/api
EXPOSE 8765
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8765"]
