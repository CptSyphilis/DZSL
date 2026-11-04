import sys

from dzsl.cli import handle


if __name__ == "__main__":
    code = handle(sys.argv)
    if code is not None:
        raise SystemExit(code)
    from dzsl.application import main
    raise SystemExit(main())
