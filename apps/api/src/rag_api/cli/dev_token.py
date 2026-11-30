import argparse

from rag_api.auth import create_access_token
from rag_api.config import get_settings


def main() -> None:
    parser = argparse.ArgumentParser(description="Emit a development JWT.")
    parser.add_argument("--user-id", required=True)
    parser.add_argument("--tenant-id", required=True)
    args = parser.parse_args()
    token = create_access_token(
        user_id=args.user_id,
        tenant_id=args.tenant_id,
        settings=get_settings(),
    )
    print(token)


if __name__ == "__main__":
    main()
