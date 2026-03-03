"""AI Leave Approval Assistant - Flask application entry point."""
import os
from flask import Flask
from flask_cors import CORS

from config import Config

def create_app(config_class=Config):
    app = Flask(__name__, static_folder="static", static_url_path="")
    app.config.from_object(config_class)
    CORS(app)

    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

    from routes.main import main_bp, api_bp
    app.register_blueprint(main_bp)
    app.register_blueprint(api_bp, url_prefix="/api")

    return app

app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
