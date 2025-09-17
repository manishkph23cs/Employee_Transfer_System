from waitress import serve # pyright: ignore[reportMissingModuleSource]
from app import app  # import your Flask app

if __name__ == "__main__":
    serve(app, host="0.0.0.0", port=8000)  # accessible on all network devices
