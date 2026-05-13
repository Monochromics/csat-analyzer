import argparse

from flask import Flask

from ..config import load_config
from .jobs import JobRegistry
from .routes import bp


def create_app() -> Flask:
    app = Flask(__name__)
    app.config["CSAT_CONFIG"] = load_config()
    app.config["JOB_REGISTRY"] = JobRegistry()
    app.config["MAX_CONTENT_LENGTH"] = 32 * 1024 * 1024  # 32 MB upload cap
    app.register_blueprint(bp)
    return app


def main() -> int:
    parser = argparse.ArgumentParser(prog="csat-web", description="Run the CSAT analyzer web UI")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=5000)
    parser.add_argument("--debug", action="store_true")
    args = parser.parse_args()
    app = create_app()
    app.run(host=args.host, port=args.port, debug=args.debug)
    return 0


if __name__ == "__main__":
    main()
