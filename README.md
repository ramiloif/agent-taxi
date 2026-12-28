# Agent Taxi 🚕

One messenger for your whole team of AI agents. Hot chats sorted by priority, short summaries you actually want to read, and a reply box.

![Agent Taxi on a computer](docs/desktop.png)

It is a [skill](https://code.claude.com/docs/en/skills) for Claude: say "build me an agent taxi", and Claude registers your agents, writes up your conversations, builds the page and keeps it fresh.

<img src="docs/phone.png" alt="A chat on a phone, with an instant answer" width="300">

## What you get

- **Chats by subject**, sorted by priority and then by the latest message, with unread badges.
- **Bubbles that read well**: one or two sentences, a small side note here and there, and a Details button for the numbers, the source and the links.
- **Replies on the page.** Quick questions get an instant answer from Claude, using only the facts in that chat. Real tasks are marked for your agents.
- **Replies that wake your agent.** Pressing send also calls the Claude session that published the page, so real work can start right away.
- **A Telegram link for urgent things**, with your text already filled in.
- **An agent registry**: one small file per agent that says who it is, whose it is, what it does and what it never does.
- Desktop and phone, left-to-right and right-to-left. English and Hebrew are built in, and any other language takes a few words in `config.json`.

## Install

```bash
git clone https://github.com/ramiloif/agent-taxi
# for you, on this computer:
mkdir -p ~/.claude/skills && cp -r agent-taxi/skills/agent-taxi ~/.claude/skills/
# or for one project, then commit it:
mkdir -p your-repo/.claude/skills && cp -r agent-taxi/skills/agent-taxi your-repo/.claude/skills/
```

On claude.ai, upload [`agent-taxi.zip`](agent-taxi.zip) as a skill in your settings.

Then tell Claude: **"Build me an agent taxi."**

## Try the example without Claude

```bash
python3 skills/agent-taxi/scripts/taxi.py init my-taxi
python3 skills/agent-taxi/scripts/taxi.py build my-taxi
```

Open `my-taxi/site/index.html`. The bakery and everyone in it are made up. You need Python 3.9 or later and nothing else.

## What works where

| | Claude artifact | Any static host, or from disk |
|---|---|---|
| Chats, details, unread badges | ✅ | ✅ |
| Replies | ✅ | – |
| Instant answers | ✅ uses your Claude account, after you agree | – |
| A reply wakes your agent | ✅ while its session is watching the page | – |
| Urgent link to Telegram | ✅ | – |

Claude Code watches a page after publishing it, but [the watch can end after several hours without activity](https://code.claude.com/docs/en/artifacts#let-claude-reply-to-comments-on-its-own). So every reply is also saved for your agents' next scheduled check, and you can send urgent ones through Telegram to an agent that listens there, for example with [claude-telegram-party](https://github.com/ramiloif/claude-telegram-party).

## Privacy

Whoever can open the page can read everything in it. Keep your own `taxi` folder in a private place, and don't write anything there that readers of the page shouldn't see. The build refuses text that looks like a token or an API key.

## Tests

```bash
python3 -m unittest discover tests
```

After changing the skill, rebuild the zip with `python3 tests/make_zip.py`.

## License

MIT
