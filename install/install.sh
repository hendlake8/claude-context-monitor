#!/bin/bash
# install.sh — Context Monitor 설치 스크립트 (Windows Git Bash / macOS / Linux)
#
# Claude Code의 Context Monitor를 글로벌(~/.claude/)에 설치한다.
# 기존 settings.json의 다른 설정은 보존하면서 cm hooks만 추가한다.
#
# 사용법:
#   cd claude-context-monitor
#   bash install/install.sh

set -e

CLAUDE_DIR="$HOME/.claude"
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
REPO_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"

echo "=== Context Monitor 설치 시작 ==="
echo ""

# ─── 사전 체크 ───

# 1. Python 확인
if ! command -v python &>/dev/null; then
    echo "[오류] Python이 설치되어 있지 않습니다."
    echo "  Context Monitor hooks는 Python이 필요합니다."
    echo "  https://www.python.org/downloads/ 에서 설치해주세요."
    exit 1
fi
echo "[OK] Python: $(python --version 2>&1)"

# 2. Claude Code 확인 (~/.claude 디렉토리)
if [ ! -d "$CLAUDE_DIR" ]; then
    echo "[오류] ~/.claude/ 디렉토리가 없습니다."
    echo "  Claude Code를 먼저 설치해주세요."
    echo "  https://docs.anthropic.com/en/docs/claude-code"
    exit 1
fi
echo "[OK] Claude Code: $CLAUDE_DIR"

# 3. 레포 파일 확인
if [ ! -d "$REPO_DIR/commands/cm" ] || [ ! -d "$REPO_DIR/hooks/cm" ]; then
    echo "[오류] 레포 구조가 올바르지 않습니다."
    echo "  사용법: cd claude-context-monitor && bash install/install.sh"
    exit 1
fi
echo "[OK] 레포 경로: $REPO_DIR"
echo ""

# ─── 디렉토리 생성 ───

mkdir -p "$CLAUDE_DIR/commands/cm"
mkdir -p "$CLAUDE_DIR/hooks/cm"

# ─── 커맨드 파일 복사 ───

echo "--- 커맨드 파일 복사 ---"
COPIED_CMDS=0
for cmdFile in "$REPO_DIR"/commands/cm/*.md; do
    if [ -f "$cmdFile" ]; then
        fileName=$(basename "$cmdFile")
        cp "$cmdFile" "$CLAUDE_DIR/commands/cm/$fileName"
        echo "  복사: commands/cm/$fileName"
        COPIED_CMDS=$((COPIED_CMDS + 1))
    fi
done

if [ "$COPIED_CMDS" -eq 0 ]; then
    echo "  [경고] 커맨드 파일이 없습니다."
else
    echo "  $COPIED_CMDS개 커맨드 파일 복사 완료"
fi

echo ""

# ─── Hook 파일 복사 ───

echo "--- Hook 파일 복사 ---"
COPIED_HOOKS=0
for hookFile in "$REPO_DIR"/hooks/cm/*; do
    if [ -f "$hookFile" ]; then
        fileName=$(basename "$hookFile")
        cp "$hookFile" "$CLAUDE_DIR/hooks/cm/$fileName"
        chmod +x "$CLAUDE_DIR/hooks/cm/$fileName"
        echo "  복사: hooks/cm/$fileName"
        COPIED_HOOKS=$((COPIED_HOOKS + 1))
    fi
done

if [ "$COPIED_HOOKS" -eq 0 ]; then
    echo "  [경고] Hook 파일이 없습니다."
else
    echo "  $COPIED_HOOKS개 Hook 파일 복사 완료"
fi

echo ""

# ─── settings.json Hook 설정 머지 ───

echo "--- settings.json Hook 설정 머지 ---"
python "$REPO_DIR/install/merge_hooks.py" \
    "$CLAUDE_DIR/settings.json" \
    "$REPO_DIR/install/hooks-config.json"

echo ""

# ─── 설치 완료 ───

echo "=== Context Monitor 설치 완료 ==="
echo ""
echo "설치된 파일:"
echo "  커맨드 ($COPIED_CMDS개):"
echo "    ~/.claude/commands/cm/rnd.md, rnd-start.md, rnd-save.md, rnd-end.md"
echo "    ~/.claude/commands/cm/cl.md, cl-start.md, cl-save.md, cl-end.md"
echo "    ~/.claude/commands/cm/bf.md, bf-start.md, bf-save.md, bf-end.md"
echo ""
echo "  Hook ($COPIED_HOOKS개):"
echo "    ~/.claude/hooks/cm/rnd_check_tokens.sh, rnd_precompact.sh, rnd_parse_jsonl.py"
echo "    ~/.claude/hooks/cm/cl_check_tokens.sh, cl_precompact.sh, cl_parse_jsonl.py"
echo "    ~/.claude/hooks/cm/bf_check_tokens.sh, bf_precompact.sh"
echo ""
echo "  설정:"
echo "    ~/.claude/settings.json (hooks 머지됨)"
echo ""
echo "사용법:"
echo "  /cm:rnd-start \"주제명\"    R&D 세션 시작 (CHAT_LOG + REPORT + BRIEF)"
echo "  /cm:cl-start \"주제명\"     채팅 기록 시작 (CHAT_LOG만)"
echo "  /cm:bf-start \"주제명\"     BRIEF 세션 시작 (BRIEF만)"
echo ""
echo "자세한 사용법: https://github.com/hendlake8/claude-context-monitor"
