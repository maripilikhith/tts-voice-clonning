"""Local process entry point with a graceful, localhost-only shutdown route."""
import uvicorn
from .main import app

server = uvicorn.Server(uvicorn.Config(app, host='127.0.0.1', port=8765, log_level='info', limit_concurrency=32))
app.state.server = server


if __name__ == '__main__':
    server.run()
