"""Check the track item count on the operator-selected synthetic PCB."""
import argparse
import json
import os


def inspect(client, expected):
    observed = len(client.get_board().get_tracks())
    return {"expected_tracks": expected, "observed_tracks": observed, "matches": observed == expected}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expected", type=int, required=True)
    args = parser.parse_args()
    if args.expected < 0:
        parser.error("Expected track count must be nonnegative.")
    if not all(os.environ.get(ref) for ref in ("KICAD_API_SOCKET", "KICAD_API_TOKEN")):
        parser.exit(2, "Use the selected PCB editor's plugin environment.\n")
    try:
        from kipy import KiCad
        result = inspect(KiCad(socket_path=os.environ["KICAD_API_SOCKET"],
                              kicad_token=os.environ["KICAD_API_TOKEN"]), args.expected)
    except ImportError:
        parser.exit(2, "Use the lab's pinned kicad-python environment.\n")
    except Exception:
        parser.exit(2, "The selected PCB editor did not answer. Check its API setting, open board and busy state.\n")
    print(json.dumps(result))
    return 0 if result["matches"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
