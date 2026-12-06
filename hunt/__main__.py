"""hunt            open the dashboard (run searches from its button)
hunt run        search, evaluate and tailor resumes now, in the terminal
hunt refresh    re-evaluate the last search from cached postings, no new searching
hunt resumes    rebuild every resume from facts.json (after you edit it)
hunt applied ID mark a role applied        hunt dismiss ID  hide a role"""
import sys

from . import run, server


def main(argv):
    cmd = argv[0] if argv else "serve"
    if cmd == "serve":
        server.serve(open_browser="--no-open" not in argv)
    elif cmd == "run":
        run.run()
    elif cmd == "refresh":
        run.run(search=False)
    elif cmd == "resumes":
        run.rebuild_resumes()
    elif cmd in ("applied", "dismiss") and len(argv) == 2:
        print(run.set_status(argv[1], "applied" if cmd == "applied" else "dismissed")["title"], "->", cmd)
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
