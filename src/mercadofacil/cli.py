import argparse
import importlib
import os
import sys

ESTAGIOS = [
    "wordcount", "stream", "nosql", "rdd", "sql", "ml",
    "nlp", "dw", "viz", "pipeline", "api",
]


def main(argv=None):
    parser = argparse.ArgumentParser(prog="run.sh")
    parser.add_argument("estagio", choices=ESTAGIOS)
    parser.add_argument("--input", required=True)
    parser.add_argument("--output")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args(argv)

    if args.estagio != "api" and not args.output:
        parser.error("--output é obrigatório para este estágio")

    if not os.path.exists(args.input):
        print(f"erro: entrada não encontrada: {args.input}", file=sys.stderr)
        return 1

    try:
        modulo = importlib.import_module(f"mercadofacil.estagios.{args.estagio}")
        if args.estagio == "api":
            modulo.executar(args.input, args.port)
        else:
            pasta = os.path.dirname(os.path.abspath(args.output))
            os.makedirs(pasta, exist_ok=True)
            modulo.executar(args.input, args.output)
    except Exception as exc:
        print(f"erro no estágio {args.estagio}: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())