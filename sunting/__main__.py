"""Command line: python -m sunting [serve | doctor | demo | edit <folder>]"""

from __future__ import annotations

import argparse
import sys

from . import __version__, analyze, core, doctor, ingest, planner, render, style


def edit(args) -> int:
    """Footage folder in, video out, in one command (what the app does step by step)."""
    job = core.QuietJob(echo=True)
    project = ingest.new_project(args.name or args.folder.rstrip("/\\").split("\\")[-1].split("/")[-1], args.folder)
    ingest.ingest(project, job)
    project["whisper"] = args.whisper
    print(analyze.analyze(project, job, args.whisper, args.language))
    look = style.get_style(args.style)
    template = planner.get_template(args.template)
    params = {"day": args.day, "title": args.title, "outro": args.outro, "music": args.music, "target": args.seconds}
    project["style"], project["template"], project["params"] = look["id"], template["id"], params
    project["edl"] = planner.plan(project, look, template, params)
    project["first_cut"] = planner.first_cut(project["edl"])
    core.save_project(project)
    print(planner.summary(project["edl"]))
    record = render.render(project, look, job, "final" if args.final else "preview", args.engine)
    print(f"done: {record['path']}  ({record['seconds']} s, {record['width']}x{record['height']})")
    print(f"project '{project['id']}' is on the Review Board: python -m sunting serve")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="sunting", description=f"Sunting {__version__}: local AI video editor")
    sub = parser.add_subparsers(dest="command")
    serve = sub.add_parser("serve", help="open the app in the browser (default)")
    serve.add_argument("--port", type=int, default=8787)
    serve.add_argument("--no-browser", action="store_true")
    sub.add_parser("app", help="open the editor in its own window (needs pywebview)")
    check = sub.add_parser("doctor", help="check ffmpeg, whisper and the rest")
    check.add_argument("--fix", action="store_true", help="download ffmpeg if it is missing")
    sample = sub.add_parser("demo", help="make sample footage to try the app with")
    sample.add_argument("--folder", default="")
    sample.add_argument("--phone", action="store_true", help="clips built like an iPhone 15 Pro's files instead")
    one = sub.add_parser("edit", help="edit a folder of clips in one go")
    one.add_argument("folder")
    one.add_argument("--name", default="")
    one.add_argument("--style", default="founder-pov")
    one.add_argument("--template", default="day-diary")
    one.add_argument("--day", default="1")
    one.add_argument("--title", default="")
    one.add_argument("--outro", default="")
    one.add_argument("--music", default="")
    one.add_argument("--seconds", type=float, default=0)
    one.add_argument("--whisper", default="base", help="tiny, base, small, medium or off")
    one.add_argument("--language", default="")
    one.add_argument("--engine", default="builtin")
    one.add_argument("--final", action="store_true", help="full resolution from the camera files")
    extra = sub.add_parser("engines", help="list the title engines, or install Remotion / HyperFrames")
    extra.add_argument("--install", default="", choices=["", "remotion", "hyperframes"])
    args = parser.parse_args(argv)
    if args.command == "engines":
        from . import engines

        if args.install:
            print(engines.install(args.install))
        for row in engines.status():
            print(f"{row['name']:12} {'ready' if row['ready'] else 'off':6} {row['note'] or row['blurb']}")
        return 0
    if args.command == "app":
        from . import desktop

        return desktop.run()
    if args.command == "doctor":
        return doctor.report(args.fix)
    if args.command == "demo":
        from . import demo

        if args.phone:
            folder = demo.make_phone(args.folder or core.data_root() / "sample-phone-footage")
        else:
            folder = demo.make(args.folder or core.data_root() / "sample-footage")
        print(f"sample footage: {folder}")
        return 0
    if args.command == "edit":
        return edit(args)
    from . import server

    return server.serve(getattr(args, "port", 8787), not getattr(args, "no_browser", False))


if __name__ == "__main__":
    sys.exit(main())
