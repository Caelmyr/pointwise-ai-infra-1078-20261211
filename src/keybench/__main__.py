"""KeyBench executable."""

import argparse
import os
import sys
from pathlib import Path

from keybench.console.commands import READS, WRITES, decode, invoke
from keybench.console.http import serve
from keybench.console.store import Store
from keybench.values import Problem, canonical
from keybench.workloads import bench, demo, fuzz


def main(argv=None):
    parser = argparse.ArgumentParser(prog="keybench")
    parser.add_argument("--db", default=os.getenv("KEYBENCH_DB", "keybench.sqlite3"))
    subcommands = parser.add_subparsers(dest="entry", required=True)
    command = subcommands.add_parser("call", help="execute a production command")
    command.add_argument("operation", choices=sorted(READS.keys() | WRITES.keys()))
    source = command.add_mutually_exclusive_group(required=True)
    source.add_argument("--file", help="load JSON from a file or - for stdin")
    source.add_argument("--json", help="use the given JSON object")
    server = subcommands.add_parser("serve", help="start the production HTTP interface")
    server.add_argument("--host", default="127.0.0.1")
    server.add_argument("--port", type=int, default=22200)
    trial = subcommands.add_parser("demo", help="trial press and dispatch in a temporary bench")
    trial.add_argument("--tray", default="trial")
    timing = subcommands.add_parser("bench", help="time piece processing at a selected volume")
    timing.add_argument("--size", type=int, default=256)
    replay = subcommands.add_parser("fuzz", help="compare shuffled reference upload on fresh benches")
    replay.add_argument("--rounds", type=int, default=30)
    replay.add_argument("--seed", type=int, default=17)
    args = parser.parse_args(argv)
    if args.entry == "serve":
        try:
            serve(args.db, args.host, args.port)
        except KeyboardInterrupt:
            return 0
        return 0
    if args.entry in {"demo", "bench", "fuzz"}:
        return run_workload(args)
    try:
        if args.file == "-":
            raw = sys.stdin.buffer.read()
        elif args.file:
            raw = Path(args.file).read_bytes()
        else:
            raw = args.json
        request = decode(raw)
        store = Store(args.db)
        try:
            result = invoke(store, args.operation, request)
        finally:
            store.close()
        print(canonical(result))
        return 0
    except (Problem, OSError) as error:
        print(canonical({"error": str(error)}), file=sys.stderr)
        return 2


def run_workload(args):
    try:
        if args.entry == "fuzz":
            result = fuzz(args.rounds, args.seed)
        else:
            store = Store(":memory:")
            try:
                result = demo(store, args.tray) if args.entry == "demo" else bench(store, args.size)
            finally:
                store.close()
        print(canonical(result))
        return 0
    except Problem as error:
        print(canonical({"error": str(error)}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
