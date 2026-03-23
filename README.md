[English](README.md) | [한국어](README.ko.md)

[![License MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

# Claude Context Monitor

**Automatically save your Claude Code conversations before context compaction loses them.**

Claude Code compresses old messages when the context window fills up. Context Monitor hooks into this process to automatically save chat logs, R&D reports, and session briefs — so nothing is lost across compactions.

## Features

Three modes for different needs:

| Mode | Commands | What it saves | Use case |
|------|----------|---------------|----------|
| **RND** (R&D) | `/cm:rnd-*` | CHAT_LOG + REPORT + BRIEF | Research, experiments, detailed work logs |
| **CL** (Chat Log) | `/cm:cl-*` | CHAT_LOG only | Preserve raw conversation history |
| **BF** (Brief) | `/cm:bf-*` | BRIEF only | Lightweight context carry-over |

### How it works

1. You start a session: `/cm:rnd-start "my topic"`
2. You work normally with Claude
3. At 80% context usage, the hook automatically:
   - Saves a CHAT_LOG (parsed from Claude's JSONL)
   - Tells Claude to write a REPORT and BRIEF
   - Prompts you to run `/compact`
4. After `/compact`, the next prompt auto-injects the BRIEF so Claude picks up where it left off
5. Repeat — each cycle is a "Phase" with its own saved artifacts

### Key behaviors

- **Mutual exclusion**: Only one mode can be active at a time
- **Auto-save at 80%**: Hook monitors token usage and triggers before compaction
- **PreCompact safety net**: If you `/compact` without saving, CHAT_LOG is generated automatically
- **Pending prompt carry-over**: Your interrupted question is preserved and auto-resumed in the next phase

## Prerequisites

- [Claude Code](https://docs.anthropic.com/en/docs/claude-code) installed (`~/.claude/` exists)
- Python 3.6+
- Git Bash (Windows) or Bash (macOS/Linux)

## Installation

```bash
git clone https://github.com/hendlake8/claude-context-monitor.git
cd claude-context-monitor
bash install/install.sh
```

The installer:
- Copies 14 command files to `~/.claude/commands/cm/`
- Copies 10 hook scripts to `~/.claude/hooks/cm/`
- Merges 6 hook entries into `~/.claude/settings.json` (existing settings preserved, backup created)

## Quick Start

### R&D Mode (full recording)

```
/cm:rnd-start "API optimization research"
... work with Claude ...
... at 80% context, auto-save triggers ...
/compact
... Claude auto-resumes with BRIEF context ...
/cm:rnd-end
```

Output:
```
Docs/CM/RnD/API optimization research/
├── Phase_01/
│   ├── CHAT_LOG.md
│   ├── REPORT.md
│   └── BRIEF.md
├── Phase_02/
│   └── ...
└── FINAL_REPORT.md
```

### Chat Log Mode (conversation only)

```
/cm:cl-start "debug session"
... work with Claude ...
/cm:cl-end
```

### Brief Mode (lightweight)

```
/cm:bf-start "quick task"
... work with Claude ...
/cm:bf-end
```

## Commands Reference

| Command | Description |
|---------|-------------|
| `/cm:rnd-start "topic"` | Start R&D session |
| `/cm:rnd-save` | Manual phase save (CHAT_LOG + REPORT + BRIEF) |
| `/cm:rnd-end` | End R&D (save + FINAL_REPORT) |
| `/cm:cl-start "topic"` | Start chat log session |
| `/cm:cl-save` | Manual phase save (CHAT_LOG only) |
| `/cm:cl-end` | End chat log session |
| `/cm:bf-start "topic"` | Start brief session |
| `/cm:bf-save` | Manual phase save (BRIEF only) |
| `/cm:bf-end` | End brief session |
| `/cm:rnd` | Show RND commands |
| `/cm:cl` | Show CL commands |
| `/cm:bf` | Show BF commands |

## Output Paths

| Mode | Path |
|------|------|
| RND | `Docs/CM/RnD/{topic}/Phase_NN/` |
| CL | `Docs/CM/{topic}/Phase_NN/` |
| BF | `Docs/CM/Brief/{topic}/Phase_NN/` |

## How Auto-Save Works

```
[You type a prompt]
    ↓
[UserPromptSubmit hook checks token usage]
    ↓
[If ≥ 80%]
    ├── CHAT_LOG.md auto-generated from JSONL
    ├── Claude writes REPORT + BRIEF (RND mode)
    ├── Your original prompt saved as pendingPrompt
    └── Claude tells you to /compact
    ↓
[You: /compact]
    ↓
[PreCompact hook — safety net if save was missed]
    ↓
[Context compressed]
    ↓
[You type anything]
    ↓
[UserPromptSubmit hook detects phase transition]
    ├── New phase created
    ├── Previous BRIEF injected into context
    ├── pendingPrompt: "Resume this task immediately: ..."
    └── Claude auto-resumes your interrupted work
```

## Configuration

The trigger threshold (default 80%) can be changed in the state file:

```json
{
  "triggerPercent": 80
}
```

## Uninstall

```bash
# Remove command files
rm -rf ~/.claude/commands/cm/

# Remove hook files
rm -rf ~/.claude/hooks/cm/

# Remove hooks from settings.json manually
# (edit ~/.claude/settings.json and remove cm-related entries)
```

## Optional Dependency

Context Monitor can use `/sc:document` (from [SuperClaude](https://github.com/nickbaumann98/superClaude)) for generating REPORT and BRIEF files. If not installed, Claude writes them directly — no functionality is lost.

## License

MIT

