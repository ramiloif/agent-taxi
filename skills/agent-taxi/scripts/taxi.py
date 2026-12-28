#!/usr/bin/env python3
"""Check an Agent Taxi folder and build the page from it.

    taxi.py init  FOLDER          copy the example into a new folder
    taxi.py check FOLDER          check config, agents and threads
    taxi.py build FOLDER          check, then write FOLDER/site

Python 3.9+, standard library only.
"""
import argparse
import json
import re
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
MAX_TEXT = 280
MAX_ASIDE = 80
MAX_APPROVAL = 5000
ID = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")
COLOR = re.compile(r"#[0-9a-fA-F]{6}")
RESERVED_IDS = {"settings", "sidebar", "customize", "upgrade", "downloads"}
IMAGE_TYPES = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg"}
SECRETS = {
    "a Telegram bot token": r"\b\d{8,12}:[A-Za-z0-9_-]{35}",
    "a GitHub token": r"\b(gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,})",
    "an API key": r"\b(sk-[A-Za-z0-9_-]{20,}|AKIA[0-9A-Z]{16}|AIza[A-Za-z0-9_-]{35}|xox[abprs]-[A-Za-z0-9-]{10,})",
    "a private key": r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
}


class Problems(list):
    def need(self, ok, message):
        if not ok:
            self.append(message)
        return bool(ok)


def read_json(path, problems):
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        problems.append(f"{path.name}: file is missing")
    except ValueError as error:
        problems.append(f"{path.name}: not valid JSON ({error})")
    else:
        if problems.need(isinstance(value, dict), f"{path.name}: must hold one JSON object"):
            return value
    return None


def is_text(value):
    return isinstance(value, str) and bool(value.strip())


def parse_time(value):
    try:
        time = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (AttributeError, ValueError):
        return None
    return time if time.tzinfo else None


def load_agents(folder, problems):
    agents = {}
    for path in sorted((folder / "agents").glob("*.json")):
        agent = read_json(path, problems)
        if agent is None:
            continue
        where = f"agents/{path.name}"
        problems.need(ID.fullmatch(path.stem) and agent.get("id") == path.stem,
                      f"{where}: id must be lowercase words joined by hyphens, and match the file name")
        for key in ("name", "emoji", "role"):
            problems.need(is_text(agent.get(key)), f"{where}: {key} is missing")
        problems.need(agent.get("kind") in ("agent", "human"), f"{where}: kind must be agent or human")
        problems.need(COLOR.fullmatch(str(agent.get("color"))), f"{where}: color must look like #7c9cff")
        agents[path.stem] = agent
    problems.need(agents, "agents/: nobody is registered")
    seen = {}
    for id_, agent in agents.items():
        if agent.get("kind") == "agent":
            owner = agents.get(str(agent.get("owner")), {})
            problems.need(owner.get("kind") == "human", f"agents/{id_}.json: owner must be the id of a registered human")
        emoji = str(agent.get("emoji"))
        problems.need(emoji not in seen, f"agents/{id_}.json: emoji {emoji} is already used by {seen.get(emoji)}")
        seen[emoji] = id_
    return agents


def check_config(config, agents, problems):
    for key in ("title", "lang"):
        problems.need(is_text(config.get(key)), f"config.json: {key} is missing")
    problems.need(config.get("dir") in ("ltr", "rtl"), "config.json: dir must be ltr or rtl")
    owner = agents.get(str(config.get("owner")), {})
    problems.need(owner.get("kind") == "human", "config.json: owner must be the id of a registered human")
    problems.need(isinstance(config.get("strings", {}), dict), "config.json: strings must be an object")


def check_image(holder, where, folder, problems):
    image = holder.get("image")
    if image is not None:
        root = (folder / "images").resolve()
        path = (folder / str(image)).resolve()
        ok = root in path.parents and path.is_file() and path.suffix.lower() in IMAGE_TYPES
        problems.need(ok, f"{where}: image must be an existing picture in images/")
        problems.need(is_text(holder.get("imageAlt")), f"{where}: imageAlt must describe the picture")


def check_approvals(approvals, where, folder, problems):
    if not problems.need(isinstance(approvals, list), f"{where}: approvals must be a list"):
        return
    seen = set()
    for number, item in enumerate(approvals, 1):
        here = f"{where}, approval {number}"
        if not problems.need(isinstance(item, dict), f"{here}: must be an object"):
            continue
        id_ = str(item.get("id"))
        problems.need(ID.fullmatch(id_), f"{here}: id must be lowercase words joined by hyphens")
        problems.need(id_ not in seen, f"{here}: id is used twice in this chat")
        seen.add(id_)
        problems.need(is_text(item.get("to")), f"{here}: to must say who or what this goes to")
        problems.need(is_text(item.get("text")) and len(item["text"]) <= MAX_APPROVAL, f"{here}: text must be the full text to approve, up to {MAX_APPROVAL} characters")
        for key in ("channel", "note"):
            problems.need(item.get(key) is None or is_text(item[key]), f"{here}: {key} must be text")
        url = item.get("url")
        problems.need(url is None or re.fullmatch(r"https://[\w.-]+(/\S*)?", str(url)), f"{here}: url must be an https link")
        check_image(item, here, folder, problems)


def check_message(message, where, folder, agents, problems):
    if not problems.need(isinstance(message, dict), f"{where}: must be an object"):
        return
    problems.need(str(message.get("from")) in agents, f"{where}: from is not a registered id")
    problems.need(parse_time(message.get("at")), f"{where}: at must be a time with a zone, like 2030-01-31T09:30:00+02:00")
    if problems.need(is_text(message.get("text")), f"{where}: text is missing"):
        problems.need(len(message["text"]) <= MAX_TEXT, f"{where}: text is over {MAX_TEXT} characters, move facts to details")
    aside = message.get("aside")
    problems.need(aside is None or (is_text(aside) and len(aside) <= MAX_ASIDE), f"{where}: aside must be text of up to {MAX_ASIDE} characters")
    check_image(message, where, folder, problems)
    details = message.get("details", [])
    if not problems.need(isinstance(details, list), f"{where}: details must be a list"):
        return
    for detail in details:
        ok = isinstance(detail, dict) and is_text(detail.get("label")) and is_text(detail.get("value"))
        if problems.need(ok, f"{where}: each detail needs a label and a value, both text"):
            url = detail.get("url")
            problems.need(url is None or str(url).startswith("https://"), f"{where}: a detail's url must start with https://")


def check_threads(threads, folder, agents, problems):
    if not problems.need(isinstance(threads, list) and threads, "threads.json: threads must be a list with at least one chat"):
        return
    seen = set()
    for number, thread in enumerate(threads, 1):
        if not problems.need(isinstance(thread, dict), f"threads.json: chat {number} must be an object"):
            continue
        id_ = str(thread.get("id"))
        where = f"threads.json: {id_}"
        problems.need(ID.fullmatch(id_) and id_ not in RESERVED_IDS and not id_.startswith("comment-"),
                      f"{where}: id must be lowercase words joined by hyphens, and not a reserved word")
        problems.need(id_ not in seen, f"{where}: id is used twice")
        seen.add(id_)
        for key in ("title", "emoji"):
            problems.need(is_text(thread.get(key)), f"{where}: {key} is missing")
        problems.need(type(thread.get("priority")) is int and 1 <= thread["priority"] <= 4, f"{where}: priority must be 1 to 4")
        who = thread.get("who")
        problems.need(isinstance(who, list) and who and all(str(w) in agents for w in who), f"{where}: who must list registered ids")
        messages = thread.get("messages")
        if problems.need(isinstance(messages, list) and messages, f"{where}: needs at least one message"):
            for index, message in enumerate(messages, 1):
                check_message(message, f"{where}, message {index}", folder, agents, problems)
        check_approvals(thread.get("approvals", []), where, folder, problems)


def load(folder):
    problems = Problems()
    agents = load_agents(folder, problems)
    config = read_json(folder / "config.json", problems)
    if config is not None:
        check_config(config, agents, problems)
    document = read_json(folder / "threads.json", problems)
    threads = document.get("threads") if document is not None else None
    if document is not None:
        check_threads(threads, folder, agents, problems)
    if problems:
        return None, problems
    # Everyone who can open the page can read all of data.js, so it gets only what the page shows or uses.
    data = {
        "builtAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "config": {key: config.get(key) for key in ("title", "lang", "dir", "owner", "strings")},
        "people": {id_: {key: agent[key] for key in ("name", "emoji", "color", "role")} for id_, agent in agents.items()},
        "threads": threads,
    }
    text = json.dumps(data, ensure_ascii=False)
    for name, pattern in SECRETS.items():
        problems.need(not re.search(pattern, text), f"this looks like it holds {name}, and everyone who opens the page could read it")
    return (None if problems else data), problems


def build(folder, data):
    site = folder / "site"
    marker = site / "data.js"
    if site.exists():
        if any(site.iterdir()) and not marker.is_file():
            raise SystemExit(f"{site} was not made by this script, so it was left alone")
        shutil.rmtree(site)
    site.mkdir()
    shutil.copyfile(SKILL / "assets" / "index.html", site / "index.html")
    text = json.dumps(data, ensure_ascii=False, indent=1).replace("<", "\\u003c")
    marker.write_text(f"window.TAXI = {text};\n", encoding="utf-8")
    images = {m["image"] for t in data["threads"] for m in t["messages"] + t.get("approvals", []) if m.get("image")}
    for image in images:
        target = site / image
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(folder / image, target)
    return site


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["init", "check", "build"])
    parser.add_argument("folder", type=Path)
    args = parser.parse_args(argv)
    if args.command == "init":
        if args.folder.exists():
            raise SystemExit(f"{args.folder} already exists")
        shutil.copytree(SKILL / "example", args.folder, ignore=shutil.ignore_patterns("site"))
        print(f"Made {args.folder} from the example. Replace the made-up agents and chats with real ones.")
        return 0
    data, problems = load(args.folder)
    if problems:
        print("\n".join(f"✗ {problem}" for problem in problems), file=sys.stderr)
        return 1
    print(f"✓ {len(data['people'])} registered, {len(data['threads'])} chats")
    if args.command == "build":
        print(f"✓ built {build(args.folder, data)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
