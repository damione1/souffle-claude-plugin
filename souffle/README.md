# Soufflé plugin for Claude

**Ask Claude about the meetings that [Soufflé](https://usesouffle.app) saved on your Mac.**

Soufflé is a free and open source Mac app for dictation and meeting transcription. It works locally, and it has its own read-only MCP server. This plugin teaches Claude to use that server well, with three skills:

- **find-decision**: finds what was decided, with the meeting title, the date and the exact words.
- **prepare-follow-up**: turns one meeting into decisions, actions, open questions and a draft message.
- **meeting-to-tickets**: drafts tickets from a meeting, as text. It never creates them.

## Privacy

Soufflé keeps your meetings and dictations on your Mac. With this plugin, the text that Claude reads to answer you (meetings, their titles and participants, and dictations) is sent to Anthropic, or to the provider you set up, like anything else in your conversation. That can include words from other people. Claude also keeps a copy of the conversation on your Mac: deleting a meeting in Soufflé does not delete that copy. The plugin itself sends nothing anywhere else, stores nothing and cannot change your meetings.

To find a meeting by its title, Claude reads a list of your meetings, so their titles, dates and participants are sent too. Claude can also read up to 200 dictations in one call, with their full text.

To send less: give a short period, ask for the summary first, and refuse a tool call you do not want. To send nothing, do not use the plugin, and search in Soufflé.

See also [Soufflé's privacy page](https://usesouffle.app/docs/privacy-and-data/).

## Requirements

- A Mac with Apple silicon
- Soufflé 0.24.0 or later, in `/Applications`, opened at least once: `brew install --cask damione1/tap/souffle`
- Claude Code, or Cowork on that same Mac

It was tried with Claude Code. In Cowork, it has not been tried yet with a server connected from Soufflé.

## Install

**1. Connect Soufflé to Claude, once.** The server is inside the app, not in this plugin. If Claude can already read your meetings, skip this step.

For Claude Code, run this in a terminal:

```bash
claude mcp add --scope user souffle "/Applications/Soufflé.app/Contents/MacOS/souffle-mcp"
```

For the Claude desktop app, open Soufflé's settings, then System, MCP server, and follow "Claude Desktop Config".

**2. Install the plugin** in Claude Code:

```text
/plugin install souffle --marketplace damione1/souffle-claude-plugin
```

Then start a new session.

For Cowork, zip the `souffle` folder, then choose Add, Upload plugin on the [plugins page](https://claude.ai/customize/plugins/yours).

## Use

Ask in your own words, for example:

- "What did we decide about the launch date in November?"
- "Prepare a follow-up for my last meeting."
- "Draft tickets from Tuesday's meeting about the office move."

With its default permissions, Claude Code asks before it calls a Soufflé tool. If a follow-up or tickets could come from several meetings, Claude asks which one you mean.

## What it runs

Nothing. The plugin holds only text: three skills and this page. Claude reads your meetings through Soufflé's server, which you connect yourself. That server reads Soufflé's database and cannot write to it. If a meeting is being recorded, it asks the open app to save the latest words first.

## Limits

- Search covers transcripts only, not titles, notes or summaries.
- Dictations cannot be searched. Claude can only read the latest ones, 200 at most.
- Speakers are labelled only "Me" and "Them", when labelled at all. A transcript edited by hand is returned as it was typed. There are no times.
- The decisions and actions in a summary were written by Soufflé's summary model. Check them before you send them.
- A summary can be older than its transcript. If you corrected the transcript later, the summary may still hold the old words, and Claude cannot see that.
- Soufflé Nightly is not supported.

## Troubleshooting

- **Claude says that Soufflé is not connected.** Check that Soufflé is in `/Applications` and that you opened it once. Then do step 1 of the installation, and start a new session.
- **It works in one folder only.** The server was added for that folder. Run the command of step 1, which has `--scope user`.
- **You just connected Soufflé and it still fails.** Claude Code can skip a server that failed for 15 minutes. Use Reconnect in `/mcp`, or wait.
- **A message says that the database is newer than the server.** Update Soufflé, then start a new session.

## Support

Report a problem in [Soufflé's issues](https://github.com/damione1/souffle/issues). Do not paste private meeting text there.

## License

[MIT](LICENSE). Soufflé is a separate app with its own license.
