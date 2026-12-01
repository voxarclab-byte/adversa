import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "packages" / "sdk"))
from redteam_sdk import RedTeamClient


def main() -> None:
    parser = argparse.ArgumentParser(description="Adversa command line")
    parser.add_argument("--api", default="http://127.0.0.1:43111")
    sub = parser.add_subparsers(dest="command", required=True)

    login = sub.add_parser("login")
    login.add_argument("--email", required=True)
    login.add_argument("--password", required=True)

    register = sub.add_parser("register")
    register.add_argument("--email", required=True)
    register.add_argument("--password", required=True)
    register.add_argument("--name", required=True)
    register.add_argument("--url", required=True)
    register.add_argument("--attestation", required=True)

    test = sub.add_parser("test")
    test.add_argument("--email", required=True)
    test.add_argument("--password", required=True)
    test.add_argument("--target-id", required=True)
    test.add_argument("--idempotency-key", required=True)

    args = parser.parse_args()
    client = RedTeamClient(args.api)
    client.login(args.email, args.password)
    if args.command == "login":
        print(client.token)
        return
    if args.command == "register":
        print(client.register_target(args.name, args.url, args.attestation)["id"])
        return
    if args.command == "test":
        body = client.run_test(args.target_id, args.idempotency_key)
        print(body["id"])


if __name__ == "__main__":
    main()
