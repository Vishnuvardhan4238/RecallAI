import argparse

import uvicorn

from app.core.config import Settings


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the RecallAI API.")
    parser.add_argument("--reload", action="store_true", help="Watch Python files for changes.")
    options = parser.parse_args()
    settings = Settings()
    uvicorn.run(
        "app.main:app",
        host=settings.backend_host,
        port=settings.backend_port,
        reload=options.reload,
        access_log=False,
    )


if __name__ == "__main__":
    main()
