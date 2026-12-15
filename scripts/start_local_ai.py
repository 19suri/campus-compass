"""Run an already downloaded GGUF with a user-supplied llama.cpp server.

No downloads, cloud calls, credentials, database access or shell execution.
Keep this terminal open while using Campus Compass; Ctrl+C stops the server.
"""
import argparse
from pathlib import Path
import subprocess


def existing_file(value):
    path = Path(value).expanduser().resolve()
    if not path.is_file():
        raise argparse.ArgumentTypeError(f"File does not exist: {path}")
    return path


def positive_int(value):
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("Must be a positive integer.")
    return number


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--server", type=existing_file, required=True,
                        help="Path to your extracted llama-server.exe (or llama-server).")
    parser.add_argument("--model", type=existing_file, required=True,
                        help="Path to your downloaded instruction/chat .gguf file.")
    parser.add_argument("--port", type=positive_int, default=8084)
    parser.add_argument("--context-size", type=positive_int, default=8192)
    parser.add_argument("--threads", type=positive_int, default=4)
    parser.add_argument("--gpu-layers", type=int, default=0,
                        help="Default 0 uses CPU. Set a positive number for a compatible GPU runtime.")
    args = parser.parse_args(argv)
    if args.model.suffix.lower() != ".gguf":
        parser.error("Choose a .gguf instruction/chat model.")
    if args.port > 65535 or args.gpu_layers < 0:
        parser.error("Port must be 1-65535 and GPU layers must be nonnegative.")
    command = [str(args.server), "--model", str(args.model), "--host", "127.0.0.1",
               "--port", str(args.port), "--alias", "campus-local",
               "--ctx-size", str(args.context_size), "--threads", str(args.threads),
               "--n-gpu-layers", str(args.gpu_layers)]
    print(f"Loading your GGUF model at http://127.0.0.1:{args.port}/v1", flush=True)
    print("After loading: Detect local AI > Use campus-local > Test my model connection.", flush=True)
    print("Keep this terminal open. Ctrl+C stops inference. No API key is needed.", flush=True)
    try:
        return subprocess.call(command, shell=False)
    except KeyboardInterrupt:
        return 130
    except OSError as error:
        parser.exit(1, f"Could not start your llama.cpp runtime: {error}\n")


if __name__ == "__main__":
    raise SystemExit(main())
