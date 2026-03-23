#!/bin/bash
# bf_check_tokens.sh — UserPromptSubmit hook (BRIEF 전용 모드)
#
# 두 가지 역할:
# A) Phase 전환 감지: saving=true + 현재 Phase endedAt 설정됨 → BRIEF 주입 + Phase 전환
# B) 토큰 사용률 검사: 80% 초과 시 Claude에게 BRIEF 작성 + /compact 안내 지시
#
# R&D/CL hook과의 차이: CHAT_LOG 자동 생성 없음, Claude가 BRIEF만 작성

# 한글 stdout 깨짐 방지
export PYTHONIOENCODING=utf-8

# 1. stdin에서 입력 JSON 읽기
INPUT=$(cat)
SESSION_ID=$(echo "$INPUT" | python -c "import sys,json; print(json.load(sys.stdin).get('session_id',''))" 2>/dev/null)

# 2. 활성 BF 세션 찾기
PROJECT_DIR="${CLAUDE_PROJECT_DIR:-$(pwd)}"

STATE_FILE=$(BF_PROJECT_DIR="$PROJECT_DIR" python -c "
import os, json, glob
projectDir = os.environ.get('BF_PROJECT_DIR', '.')
if projectDir.startswith('/') and len(projectDir) > 2 and projectDir[2] == '/':
    projectDir = projectDir[1].upper() + ':' + projectDir[2:]
pattern = os.path.join(projectDir, 'Docs', 'CM', 'Brief', '*', 'BF_STATE.json')
for f in glob.glob(pattern):
    try:
        with open(f, encoding='utf-8') as fh:
            d = json.load(fh)
            if d.get('active', False):
                print(f)
                break
    except:
        pass
" 2>/dev/null)

# BF 비활성 → 즉시 종료
if [ -z "$STATE_FILE" ]; then
  exit 0
fi

# 3. 상태 확인
STATE_INFO=$(BF_STATE_FILE="$STATE_FILE" python -c "
import os, json
stateFile = os.environ['BF_STATE_FILE']
with open(stateFile, encoding='utf-8') as f:
    d = json.load(f)
    saving = d.get('saving', False)
    phase = d.get('phase', 1)
    outputDir = d.get('outputDir', '')
    sessionId = d.get('sessionId', '')
    triggerPct = d.get('triggerPercent', 80)
    phaseEnded = False
    for p in d.get('phases', []):
        if p.get('phase') == phase and p.get('endedAt') is not None:
            phaseEnded = True
            break
    print(f'{saving}|{phase}|{phaseEnded}|{outputDir}|{sessionId}|{triggerPct}')
" 2>/dev/null)

SAVING=$(echo "$STATE_INFO" | cut -d'|' -f1)
PHASE=$(echo "$STATE_INFO" | cut -d'|' -f2)
PHASE_ENDED=$(echo "$STATE_INFO" | cut -d'|' -f3)
OUTPUT_DIR=$(echo "$STATE_INFO" | cut -d'|' -f4)
STATE_SESSION_ID=$(echo "$STATE_INFO" | cut -d'|' -f5)
TRIGGER_PCT=$(echo "$STATE_INFO" | cut -d'|' -f6)

# STATE_INFO 파싱 실패 시 안전 종료
if [ -z "$STATE_INFO" ] || [ -z "$PHASE" ] || [ -z "$TRIGGER_PCT" ]; then
  exit 0
fi

# 세션 ID: stdin 우선, 없으면 STATE에서
if [ -z "$SESSION_ID" ]; then
  SESSION_ID="$STATE_SESSION_ID"
fi

# ═══════════════════════════════════════════════════════
# [A] Phase 전환 감지: saving=True + 현재 Phase가 종료됨
# ═══════════════════════════════════════════════════════
if [ "$SAVING" == "True" ] && [ "$PHASE_ENDED" == "True" ]; then
  # Phase 전환 수행
  BF_STATE_FILE="$STATE_FILE" python -c "
import os, json
from datetime import datetime, timezone
stateFile = os.environ['BF_STATE_FILE']
with open(stateFile, 'r+', encoding='utf-8') as f:
    d = json.load(f)
    d['saving'] = False
    current = d['phase']
    newPhase = current + 1
    d['phase'] = newPhase
    d['phases'].append({
        'phase': newPhase,
        'startedAt': datetime.now(timezone.utc).isoformat(),
        'endedAt': None,
        'trigger': None,
        'pendingPrompt': None,
        'files': {'brief': None}
    })
    f.seek(0)
    json.dump(d, f, indent=2, ensure_ascii=False)
    f.truncate()
" 2>/dev/null

  # BRIEF 주입
  BRIEF_OUTPUT=$(BF_STATE_FILE="$STATE_FILE" BF_PROJECT_DIR="$PROJECT_DIR" BF_PHASE="$PHASE" python -c "
import os, json
stateFile = os.environ['BF_STATE_FILE']
projectDir = os.environ.get('BF_PROJECT_DIR', '.')
phase = int(os.environ['BF_PHASE'])
if projectDir.startswith('/') and len(projectDir) > 2 and projectDir[2] == '/':
    projectDir = projectDir[1].upper() + ':' + projectDir[2:]
with open(stateFile, encoding='utf-8') as f:
    d = json.load(f)
outputDir = d.get('outputDir', '')
prevPhaseDir = f'Phase_{phase:02d}'
briefPath = os.path.join(projectDir, outputDir, prevPhaseDir, 'BRIEF.md')
newPhase = phase + 1
# 이전 Phase의 pendingPrompt 읽기
pendingPrompt = None
for p in d.get('phases', []):
    if p.get('phase') == phase:
        pendingPrompt = p.get('pendingPrompt')
        break

if os.path.isfile(briefPath):
    with open(briefPath, encoding='utf-8') as bf:
        content = bf.read()
    print(f'=== BF Phase {newPhase} 시작 (이전 Phase {prevPhaseDir} BRIEF) ===')
    print(content)
    print()
    if pendingPrompt:
        print(f'=== 보류된 작업을 즉시 재개하세요: {pendingPrompt} ===')
    else:
        print('=== 위 BRIEF를 참고하여 작업을 이어가세요 ===')
else:
    print(f'[BF] Phase {newPhase} 시작. 이전 Phase의 BRIEF가 없습니다.')
    if pendingPrompt:
        print(f'[BF] 보류된 작업을 즉시 재개하세요: {pendingPrompt}')
    else:
        print(f'[BF] 맥락 없이 작업을 이어갑니다.')
" 2>/dev/null)

  echo "$BRIEF_OUTPUT"
  exit 0
fi

# saving=True인데 Phase 미종료 → Claude가 BRIEF 작성 중 → 스킵
if [ "$SAVING" == "True" ]; then
  exit 0
fi

# ═══════════════════════════════════════════════════════
# [B] 토큰 사용률 검사 → 자동 저장 트리거
# ═══════════════════════════════════════════════════════
if [ -z "$SESSION_ID" ]; then
  exit 0
fi

# 디버그 로그에서 토큰 사용량 읽기
DEBUG_LOG="$HOME/.claude/debug/$SESSION_ID.txt"
if [ ! -f "$DEBUG_LOG" ]; then
  exit 0
fi

LAST_LINE=$(grep "autocompact:" "$DEBUG_LOG" | tail -1)
if [ -z "$LAST_LINE" ]; then
  exit 0
fi

# Python으로 토큰 파싱
TOKEN_INFO=$(echo "$LAST_LINE" | python -c "
import sys, re
line = sys.stdin.read()
tm = re.search(r'tokens=(\d+)', line)
thm = re.search(r'threshold=(\d+)', line)
if tm and thm:
    tokens = int(tm.group(1))
    threshold = int(thm.group(1))
    pct = int(tokens / threshold * 100)
    print(f'{tokens}|{threshold}|{pct}')
else:
    print('||')
" 2>/dev/null)

TOKENS=$(echo "$TOKEN_INFO" | cut -d'|' -f1)
THRESHOLD=$(echo "$TOKEN_INFO" | cut -d'|' -f2)
USAGE_PCT=$(echo "$TOKEN_INFO" | cut -d'|' -f3)

if [ -z "$USAGE_PCT" ] || [ "$USAGE_PCT" -lt "$TRIGGER_PCT" ]; then
  exit 0
fi

# 80% 초과! saving 플래그 설정 (CHAT_LOG 자동 생성 없음 — Claude가 BRIEF 작성)
BF_STATE_FILE="$STATE_FILE" python -c "
import os, json
stateFile = os.environ['BF_STATE_FILE']
with open(stateFile, 'r+', encoding='utf-8') as f:
    d = json.load(f)
    d['saving'] = True
    f.seek(0)
    json.dump(d, f, indent=2, ensure_ascii=False)
    f.truncate()
" 2>/dev/null

PHASE_DIR=$(printf "Phase_%02d" "$PHASE")

# 사용자 프롬프트 추출
USER_PROMPT=$(echo "$INPUT" | python -c "
import sys, json
try:
    data = json.load(sys.stdin)
    content = data.get('message', {}).get('content', '')
    if isinstance(content, list):
        texts = [c.get('text','') for c in content if c.get('type')=='text']
        print(' '.join(texts))
    else:
        print(content)
except:
    print('')
" 2>/dev/null)

# stdout → Claude context에 주입
cat <<EOF
[BF AUTO-SAVE] Context 사용률 ${USAGE_PCT}% (${TOKENS}/${THRESHOLD} 토큰). Phase 자동 저장을 시작합니다.

지금 즉시 수행해야 할 작업:
1. ${OUTPUT_DIR}/${PHASE_DIR}/BRIEF.md 작성 (현재 대화 맥락 요약 — 주제, 완료 항목, 미해결, 파일 경로)
2. BF_STATE.json 업데이트 (Phase 종료 기록, trigger: "auto_80pct", pendingPrompt 기록)
3. 사용자에게 "/compact를 입력해주세요" 필수 안내
4. 사용자의 원래 질문에는 답변하지 마세요 — 다음 Phase에서 이어갑니다

[보류된 질문: ${USER_PROMPT}]
EOF
