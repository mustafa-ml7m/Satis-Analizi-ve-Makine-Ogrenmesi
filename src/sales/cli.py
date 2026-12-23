import argparse


def main():
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("ingest","all"):
        cmd = commands.add_parser(name)
        cmd.add_argument("--data-dir",default="data/raw/rossmann")
        cmd.add_argument("--reset",action="store_true")
    commands.add_parser("train").add_argument("--source",choices=["relational","json","both"],default="both")
    commands.add_parser("forecast")
    commands.add_parser("benchmark").add_argument("--repeats",type=int,default=10)
    commands.add_parser("smoke").add_argument("--api-url", default="http://127.0.0.1:8000")
    commands.add_parser("check-deliverables")
    args = parser.parse_args()
    if args.command=="check-deliverables":
        from .delivery import check
        return check()
    from .db import make_engine, writer_lock
    engine = make_engine()
    if args.command=="smoke":
        from .delivery import smoke
        return smoke(engine,args.api_url)
    with writer_lock(engine):
        if args.command in ("ingest","all"):
            from .ingest import ingest
            ingest(engine,args.data_dir,args.reset)
        if args.command in ("train","all"):
            from .train import train
            train(engine,getattr(args,"source","both"))
        if args.command in ("forecast","all"):
            from .forecast import forecast
            forecast(engine)
        if args.command in ("benchmark","all"):
            from .benchmark import benchmark
            benchmark(engine,getattr(args,"repeats",10))


if __name__ == "__main__":
    main()
