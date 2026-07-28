from __future__ import annotations

import os

import requests
from dotenv import load_dotenv
from flask import Flask, Response, jsonify, render_template, request


def create_frontend_app() -> Flask:
    load_dotenv()
    app = Flask(__name__)
    app.config["BACKEND_URL"] = os.getenv("BACKEND_URL", "http://127.0.0.1:8000").rstrip("/")

    @app.get("/")
    def index():
        return render_template("index.html")

    @app.post("/api/query")
    def query():
        try:
            response = requests.post(
                f"{app.config['BACKEND_URL']}/api/query",
                json=request.get_json(silent=True) or {},
                timeout=45,
            )
            payload = response.json()
            return jsonify(payload), response.status_code
        except (requests.RequestException, ValueError):
            return (
                jsonify(
                    {
                        "detail": (
                            "The research service is temporarily unavailable. "
                            "Please confirm that the backend is running."
                        )
                    }
                ),
                502,
            )

    @app.post("/api/page")
    def page():
        try:
            response = requests.post(
                f"{app.config['BACKEND_URL']}/api/page",
                json=request.get_json(silent=True) or {},
                timeout=45,
            )
            return jsonify(response.json()), response.status_code
        except (requests.RequestException, ValueError):
            return (
                jsonify({"detail": "The research service is temporarily unavailable."}),
                502,
            )

    @app.post("/api/export")
    def export():
        try:
            response = requests.post(
                f"{app.config['BACKEND_URL']}/api/export",
                json=request.get_json(silent=True) or {},
                timeout=90,
                stream=True,
            )
            streamed_response = Response(
                response.iter_content(chunk_size=64 * 1024),
                status=response.status_code,
                content_type=response.headers.get(
                    "Content-Type", "application/octet-stream"
                ),
                headers={
                    "Content-Disposition": response.headers.get(
                        "Content-Disposition",
                        'attachment; filename="provenance-results.csv"',
                    )
                },
                direct_passthrough=True,
            )
            streamed_response.call_on_close(response.close)
            return streamed_response
        except requests.RequestException:
            return jsonify(
                {"detail": "The research service is temporarily unavailable."}
            ), 502

    return app


app = create_frontend_app()


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
