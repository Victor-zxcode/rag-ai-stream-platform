import json
from pathlib import Path

from rag_api.main import create_app


def main() -> None:
    app = create_app()
    spec = app.openapi()
    target = Path(__file__).resolve().parents[5] / "packages" / "sdk" / "openapi.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(spec, indent=2), encoding="utf-8")
    print(target)


if __name__ == "__main__":
    main()
