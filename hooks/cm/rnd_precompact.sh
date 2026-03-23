#!/bin/bash
# rnd_precompact.sh — PreCompact hook (안전망)
#
# context 압축 직전에 실행된다.
# saving 플래그 없이 자동 압축이 발생하는 경우 (100% 도달),
# 최소한 CHAT_LOG.md라도 보존한다.

# 한글 stdout 깨짐 방지
export PYTHONIOENCODING=utf-8

PROJECT_DIR="${CLAUDE_PROJECT_DIR:-$(pwd)}"

# Python으로 상태 파일 탐색 + 상태 확인 (한글 경로 안전)
RESULT=$(RND_PROJECT_DIR="$PROJECT_DIR" python -c "
import os, json, glob

projectDir = os.environ.get('RND_PROJECT_DIR', '.')
if projectDir.startswith('/') and len(projectDir) > 2 and projectDir[2] == '/':
    projectDir = projectDir[1].upper() + ':' + projectDir[2:]

pattern = os.path.join(projectDir, 'Docs', 'CM', 'RnD', '*', 'RND_STATE.json')
for f in glob.glob(pattern):
    try:
        with open(f, encoding='utf-8') as fh:
            d = json.load(fh)
            if not d.get('active', False):
                continue
            saving = d.get('saving', False)
            phase = d.get('phase', 1)
            hasChatLog = False
            for p in d.get('phases', []):
                if p.get('phase') == phase:
                    hasChatLog = p.get('files', {}).get('chatLog') is not None
                    break
            print(f'{f}|{saving}|{hasChatLog}|{d.get(\"outputDir\",\"\")}|{phase}')
            break
    except:
        pass
" 2>/dev/null)

if [ -z "$RESULT" ]; then
  exit 0
fi

STATE_FILE=$(echo "$RESULT" | cut -d'|' -f1)
SAVING=$(echo "$RESULT" | cut -d'|' -f2)
HAS_CHATLOG=$(echo "$RESULT" | cut -d'|' -f3)
OUTPUT_DIR=$(echo "$RESULT" | cut -d'|' -f4)
PHASE=$(echo "$RESULT" | cut -d'|' -f5)

# saving=True이면 이미 저장 진행 중 → 스킵
if [ "$SAVING" == "True" ]; then
  exit 0
fi

# 이미 CHAT_LOG 있으면 스킵
if [ "$HAS_CHATLOG" == "True" ]; then
  exit 0
fi

# 안전망: CHAT_LOG.md 생성 + saving 플래그 설정
python ~/.claude/hooks/cm/rnd_parse_jsonl.py --state "$STATE_FILE" 2>/dev/null

RND_STATE_FILE="$STATE_FILE" python -c "
import os, json
stateFile = os.environ['RND_STATE_FILE']
with open(stateFile, 'r+', encoding='utf-8') as f:
    d = json.load(f)
    d['saving'] = True
    f.seek(0)
    json.dump(d, f, indent=2, ensure_ascii=False)
    f.truncate()
" 2>/dev/null

PHASE_DIR=$(printf "Phase_%02d" "$PHASE")

cat <<EOF
[R&D 안전망] 자동 context 압축이 감지되었습니다. CHAT_LOG.md를 자동 생성했습니다.
경로: ${OUTPUT_DIR}/${PHASE_DIR}/CHAT_LOG.md

압축 후 REPORT.md와 BRIEF.md를 작성해야 합니다.
CHAT_LOG.md를 참고하여 작성해주세요.
EOF
