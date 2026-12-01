"""Local JSON transport. Exit 0 includes engineering failures in valid plans."""

import argparse
import json
import os
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile
from time import perf_counter

from . import InputError, ReferenceError, calculate_geometry_plan, describe_geometry_library, diagnostics_for_plan


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON object key.")
        result[key] = value
    return result


def _save(path, text):
    # Replace only after a complete write in the same directory.
    tmp = None
    try:
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as stream:
            tmp = stream.name
            stream.write(text)
        os.replace(tmp, path)
    finally:
        if tmp and os.path.exists(tmp):
            os.unlink(tmp)


class JsonArgumentParser(argparse.ArgumentParser):
    def error(self, message):
        _error("request.arguments", "", message)
        raise SystemExit(2)


def main(argv=None):
    parser = JsonArgumentParser(description=__doc__)
    parser.add_argument("request", nargs="?", help="JSON request file or '-' for stdin")
    parser.add_argument("--describe", action="store_true", help="Emit the read-only library manifest")
    parser.add_argument("--output", type=Path, help="Write the JSON result to this file")
    parser.add_argument("--timings", action="store_true", help="Write calculation and serialization timings to stderr")
    parser.add_argument("--diagnostics-only", action="store_true", help="Emit checks and diagnostics without geometry")
    args = parser.parse_args(argv)
    if args.describe == (args.request is not None) or (args.describe and args.diagnostics_only):
        parser.error("Choose a request file, '-' for stdin or --describe.")
    try:
        started = perf_counter()
        if args.describe:
            result = describe_geometry_library()
        else:
            try:
                payload = sys.stdin.read() if args.request == "-" else Path(args.request).read_text(encoding="utf-8")
                request = json.loads(payload, object_pairs_hook=_unique_object)
            except (ValueError, UnicodeError, RecursionError) as error:
                raise InputError("request.json","",str(error)) from error
            started = perf_counter()
            result = calculate_geometry_plan(request)
            if args.diagnostics_only:
                result = diagnostics_for_plan(result)
        serialization = perf_counter()
        encoded = json.dumps(result,ensure_ascii=True,allow_nan=False,separators=(",",":")) + "\n"
        if args.output:
            _save(args.output, encoded)
        else:
            sys.stdout.write(encoded)
        if args.timings:
            print(json.dumps({"timings": {
                "pipelineMs": (serialization - started) * 1000,
                "serializationMs": (perf_counter() - serialization) * 1000,
            }}), file=sys.stderr)
    except InputError as error:
        _error(error.code,error.path,str(error))
        return 2
    except ReferenceError as error:
        _error(error.code,"",str(error))
        return 3
    except (OSError, ValueError, RuntimeError) as error:
        _error("execution.failed","",str(error))
        return 3
    return 0


def _error(code, path, reason):
    print(json.dumps({"error":{"code":code,"path":path,"reason":reason}},ensure_ascii=True),file=sys.stderr)


if __name__ == "__main__":
    sys.exit(main())
