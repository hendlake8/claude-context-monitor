# Context Monitor 기술 설계 (RND / CL / BF)

## 1. 아키텍처 개요

### 1.1 3가지 모드 비교

| 항목 | RND (R&D) | CL (채팅 기록) | BF (BRIEF) |
|------|-----------|---------------|------------|
| **용도** | 연구/개발 기록 | 대화 원문 보존 | 맥락 전달만 |
| **저장 경로** | `Docs/CM/RnD/{주제}/` | `Docs/CM/{주제}/` | `Docs/CM/Brief/{주제}/` |
| **상태 파일** | `RND_STATE.json` | `CL_STATE.json` | `BF_STATE.json` |
| **Phase별 산출물** | CHAT_LOG + REPORT + BRIEF | CHAT_LOG만 | BRIEF만 |
| **종료 시 산출물** | + FINAL_REPORT | 없음 | 없음 |
| **자동 저장 시** | Hook→CHAT_LOG, Claude→REPORT+BRIEF | Hook→CHAT_LOG, Claude→STATE 업데이트 | Claude→BRIEF+STATE 업데이트 |
| **Phase 전환 주입** | BRIEF.md 내용 | CHAT_LOG 경로 안내 | BRIEF.md 내용 |
| **JSONL 파서** | `rnd_parse_jsonl.py` | `cl_parse_jsonl.py` | 없음 |
| **커맨드** | 4개 (rnd, start, save, end) | 4개 (cl, start, save, end) | 4개 (bf, start, save, end) |
| **Hook** | 2개 (check_tokens, precompact) + 1 파서 | 2개 + 1 파서 | 2개 (파서 없음) |

### 1.2 3방향 상호 배타

RND, CL, BF 세션은 **동시에 하나만** 활성 가능. 각 `-start` 커맨드에서 다른 두 모드의 활성 상태를 검사한다.

```
상호 배타 검사 glob 패턴:
  RND: Docs/CM/RnD/*/RND_STATE.json
  CL:  Docs/CM/*/CL_STATE.json
  BF:  Docs/CM/Brief/*/BF_STATE.json
```

### 1.3 RND 모드 아키텍처

```
┌──────────────────────────────────────────────────────────────┐
│              /cm:rnd Commands (개별 커맨드 파일)                │
│              ~/.claude/commands/cm/rnd*.md                    │
│                                                              │
│  rnd.md       ──→ 디스패처 (3개 커맨드 안내)                  │
│  rnd-start.md ──→ 초기화 + Hook 등록 안내                     │
│  rnd-save.md  ──→ /sc:document로 3파일 작성 + /compact 안내   │
│  rnd-end.md   ──→ /sc:document로 3파일 + FINAL_REPORT 작성   │
└──────────────┬───────────────────────────┬───────────────────┘
               │                           │
    ┌──────────▼──────────┐     ┌──────────▼──────────┐
    │ UserPromptSubmit    │     │  PreCompact Hook    │
    │ rnd_check_tokens.sh │     │  rnd_precompact.sh  │
    │                     │     │  (안전망)           │
    │ [A] Phase 전환 감지 │     │ saving=False 상태에서│
    │   saving+ended →    │     │ 100% 도달 시        │
    │   BRIEF 주입        │     │ CHAT_LOG.md 자동생성│
    │                     │     │                     │
    │ [B] 토큰 사용률검사 │     └─────────────────────┘
    │   80%↑ → CHAT_LOG   │
    │   + Claude 지시주입  │
    └──────────┬──────────┘
               │
    ┌──────────▼──────────┐
    │  rnd_parse_jsonl.py │
    │  JSONL 파서 스크립트 │
    │  (Python)           │
    └─────────────────────┘

    ┌─────────────────────────────────────────┐
    │          RND_STATE.json                  │
    │  Docs/CM/RnD/{주제}/RND_STATE.json       │
    │  {active, topic, phase, sessionId,      │
    │   triggerPercent, ...}                   │
    └─────────────────────────────────────────┘
```

### 1.4 CL 모드 아키텍처

```
┌──────────────────────────────────────────────────────────────┐
│              /cm:cl Commands (개별 커맨드 파일)                 │
│              ~/.claude/commands/cm/cl*.md                     │
│                                                              │
│  cl.md       ──→ 디스패처 (3개 커맨드 안내)                   │
│  cl-start.md ──→ 초기화 + Hook 등록 안내                      │
│  cl-save.md  ──→ CHAT_LOG만 생성 + /compact 안내              │
│  cl-end.md   ──→ CHAT_LOG 생성 + 세션 종료                    │
└──────────────┬───────────────────────────┬───────────────────┘
               │                           │
    ┌──────────▼──────────┐     ┌──────────▼──────────┐
    │ UserPromptSubmit    │     │  PreCompact Hook    │
    │ cl_check_tokens.sh  │     │  cl_precompact.sh   │
    │                     │     │  (안전망)           │
    │ [A] Phase 전환 감지 │     │ saving=False 상태에서│
    │   saving+ended →    │     │ 100% 도달 시        │
    │   CHAT_LOG 경로 안내│     │ CHAT_LOG.md 자동생성│
    │                     │     │                     │
    │ [B] 토큰 사용률검사 │     └─────────────────────┘
    │   80%↑ → CHAT_LOG   │
    │   + /compact 안내   │
    └──────────┬──────────┘
               │
    ┌──────────▼──────────┐
    │  cl_parse_jsonl.py  │
    │  JSONL 파서 스크립트 │
    │  (Python)           │
    └─────────────────────┘

    ┌─────────────────────────────────────────┐
    │          CL_STATE.json                   │
    │  Docs/CM/{주제}/CL_STATE.json            │
    │  {active, topic, phase, sessionId,      │
    │   triggerPercent, ...}                   │
    └─────────────────────────────────────────┘
```

**RND와의 차이:**
- 자동 저장 시 CHAT_LOG만 생성, REPORT/BRIEF 작성 지시 없음
- Phase 전환 시 BRIEF 대신 CHAT_LOG 경로를 context에 주입
- 종료 시 FINAL_REPORT 없음

### 1.5 BF 모드 아키텍처

```
┌──────────────────────────────────────────────────────────────┐
│              /cm:bf Commands (개별 커맨드 파일)                 │
│              ~/.claude/commands/cm/bf*.md                     │
│                                                              │
│  bf.md       ──→ 디스패처 (3개 커맨드 안내)                   │
│  bf-start.md ──→ 초기화 + Hook 등록 안내                      │
│  bf-save.md  ──→ Claude가 BRIEF 직접 작성 + /compact 안내     │
│  bf-end.md   ──→ BRIEF 작성 + 세션 종료                      │
└──────────────┬───────────────────────────┬───────────────────┘
               │                           │
    ┌──────────▼──────────┐     ┌──────────▼──────────┐
    │ UserPromptSubmit    │     │  PreCompact Hook    │
    │ bf_check_tokens.sh  │     │  bf_precompact.sh   │
    │                     │     │  (경고만 출력)      │
    │ [A] Phase 전환 감지 │     │ BRIEF는 Claude만    │
    │   saving+ended →    │     │ 작성 가능 → 자동    │
    │   BRIEF 주입        │     │ 생성 불가, 경고만   │
    │                     │     │                     │
    │ [B] 토큰 사용률검사 │     └─────────────────────┘
    │   80%↑ → Claude에게 │
    │   BRIEF 작성 지시   │
    └─────────────────────┘

    (JSONL 파서 없음 — CHAT_LOG를 생성하지 않으므로)

    ┌─────────────────────────────────────────┐
    │          BF_STATE.json                   │
    │  Docs/CM/Brief/{주제}/BF_STATE.json      │
    │  {active, topic, phase, sessionId,      │
    │   triggerPercent, ...}                   │
    └─────────────────────────────────────────┘
```

**RND/CL과의 차이:**
- JSONL 파서 없음 (CHAT_LOG 미생성)
- 자동 저장 시 Hook이 CHAT_LOG를 생성하지 않고, Claude에게 BRIEF 작성만 지시
- PreCompact 안전망이 CHAT_LOG를 자동 생성할 수 없음 → 경고 메시지만 출력
- Phase 전환 시 BRIEF.md 내용을 context에 주입 (RND와 동일)

---

## 2. 컴포넌트 상세 설계

### 2.1 커맨드 파일 (4개 분리)

**위치:** `~/.claude/commands/cm/`

**커맨드 분리 이유:** 슬래시 커맨드에서 서브커맨드(인자)는 커맨드 목록에 표시되지 않음. 개별 파일로 분리해야 `/cm:rnd-start`, `/cm:rnd-save`, `/cm:rnd-end`가 커맨드 목록에 노출됨.

#### `rnd.md` (디스패처)
- 3개 개별 커맨드를 안내하는 역할만 수행

#### `rnd-start.md`
1. 프로젝트 루트에서 `Docs/CM/RnD/{주제명}/Phase_01/` 폴더 생성
2. `RND_STATE.json` 생성 (초기 상태)
3. hooks 설정이 필요하다면 사용자에게 안내
4. "R&D 세션 시작" 알림

#### `rnd-save.md`
1. `RND_STATE.json` 읽어서 현재 상태 확인
2. `rnd_parse_jsonl.py` 실행 → `CHAT_LOG.md` 생성
3. `/sc:document`를 호출하여 `REPORT.md` 작성 (기록 원칙 적용)
4. `/sc:document`를 호출하여 `BRIEF.md` 작성 (2-3KB 이내)
5. `RND_STATE.json` 업데이트 (Phase 종료 기록)
6. 사용자에게 "/compact를 입력해주세요" **필수** 안내
7. 자동 저장 감지 시 행동 정의 (hook 주입 메시지 처리)
8. /compact 후 Phase 전환 행동 정의 (BRIEF 주입 처리)

#### `rnd-end.md`
1. rnd-save와 동일한 1~5 수행
2. 모든 Phase의 `REPORT.md`를 읽어서 `/sc:document`로 `FINAL_REPORT.md` 작성
3. `RND_STATE.json`의 `active`를 `false`로 변경
4. R&D 종료 알림 + 결과물 경로 표시

---

### 2.2 상태 파일: `RND_STATE.json`

**위치:** `Docs/CM/RnD/{주제명}/RND_STATE.json`

**구조:**
```json
{
  "active": true,
  "topic": "주제명",
  "phase": 1,
  "sessionId": "abc-def-123",
  "projectPath": "D:\\ClaudeEtc",
  "outputDir": "Docs/CM/RnD/주제명",
  "triggerPercent": 80,
  "startedAt": "2026-03-23T14:00:00.000Z",
  "phases": [
    {
      "phase": 1,
      "startedAt": "2026-03-23T14:00:00.000Z",
      "endedAt": null,
      "trigger": null,
      "files": {
        "chatLog": null,
        "report": null,
        "brief": null
      }
    }
  ]
}
```

**Phase 완료 시 업데이트:**
```json
{
  "phase": 2,
  "phases": [
    {
      "phase": 1,
      "startedAt": "2026-03-23T14:00:00.000Z",
      "endedAt": "2026-03-23T15:30:00.000Z",
      "trigger": "auto_80pct",
      "pendingPrompt": "CFG를 10으로 올려볼까?",
      "files": {
        "chatLog": "Phase_01/CHAT_LOG.md",
        "report": "Phase_01/REPORT.md",
        "brief": "Phase_01/BRIEF.md"
      }
    },
    {
      "phase": 2,
      "startedAt": "2026-03-23T15:30:00.000Z",
      "endedAt": null,
      "trigger": null,
      "pendingPrompt": null,
      "files": {
        "chatLog": null,
        "report": null,
        "brief": null
      }
    }
  ]
}
```

---

### 2.3 JSONL 파서: `rnd_parse_jsonl.py`

**위치:** `~/.claude/hooks/cm/rnd_parse_jsonl.py`

**실행:** `python rnd_parse_jsonl.py --state <RND_STATE.json 경로>`

**역할:** 세션 JSONL 파일에서 현재 Phase 범위의 대화를 추출하여 CHAT_LOG.md 생성

**입력:**
- `RND_STATE.json` 경로 (여기서 sessionId, phase, startedAt 등 추출)
- 세션 JSONL: `~/.claude/projects/{project}/{sessionId}.jsonl`

**처리 흐름:**

```
1. RND_STATE.json 읽기
   → sessionId, 현재 phase의 startedAt 추출

2. JSONL 파일 열기
   → ~/.claude/projects/{projectKey}/{sessionId}.jsonl

3. 메시지 필터링
   → timestamp >= phase.startedAt 인 메시지만 추출

4. 메시지 타입별 변환
   → "user" 타입: blockquote 형식 (> **사용자** | 타임스탬프)
   → "assistant" 타입: 일반 텍스트 (**Claude** | 타임스탬프)
   → tool_use/tool_result: <details> 태그로 감싸기

5. 슬래시 커맨드 확장 내용 축약
   → user 메시지에 "ARGUMENTS:" 패턴 감지
   → 커맨드 파일 전체 대신 `/sc:커맨드명` + 인자만 표시
   → 커맨드명 추출: # /sc:xxx 헤더, name: frontmatter, 본문 내 /sc:xxx 정규식 순

6. CHAT_LOG.md 파일 쓰기
   → Docs/CM/RnD/{주제}/Phase_{NN}/CHAT_LOG.md
```

**주의:** Windows Git Bash 환경에서 Python stdout 한글 깨짐 방지를 위해 `export PYTHONIOENCODING=utf-8` 필수.

**JSONL 메시지 구조 처리:**

```python
# JSONL 라인별 구조
{
  "type": "user",           # 또는 "assistant"
  "message": {
    "role": "user",
    "content": "텍스트" 또는 [{"type": "text", "text": "..."}, ...]
  },
  "timestamp": "2026-03-23T14:05:12.000Z"
}

# assistant 메시지의 content가 배열인 경우
{
  "type": "assistant",
  "message": {
    "role": "assistant",
    "content": [
      {"type": "text", "text": "Claude 응답 텍스트"},
      {"type": "tool_use", "name": "Read", "input": {"file_path": "..."}},
      {"type": "tool_result", "content": "파일 내용..."}
    ]
  }
}
```

**마크다운 변환 규칙:**

| JSONL 타입 | 마크다운 출력 |
|-----------|-------------|
| `type: "user"` | `> **사용자** \| yyyy-MM-dd HH:mm:ss` + blockquote |
| `type: "assistant"`, text | `**Claude** \| yyyy-MM-dd HH:mm:ss` + 본문 |
| `tool_use` | `<details><summary>도구: {name} — {params 요약}</summary>` |
| `tool_result` | details 내부에 결과 본문 + `</details>` |

**타임스탬프 변환:**
- ISO 8601 (`2026-03-23T14:05:12.000Z`) → `2026-03-23 23:05:12` (UTC+9, 24시간제)

**에러 처리:**
- JSONL 파일 없음 → 에러 메시지 출력 + exit 1
- 빈 Phase (메시지 0개) → 빈 CHAT_LOG.md 생성 + 경고
- 파싱 불가 라인 → 스킵 + 로그

---

### 2.4 Hooks 설정

**위치:** `~/.claude/settings.json` (전역) 또는 프로젝트 `.claude/settings.json`

#### UserPromptSubmit Hook (토큰 사용량 검사 + Phase 전환)

**참고:** Claude Code 스키마에 `PostCompact` hook이 존재하지 않으므로, UserPromptSubmit에서 두 가지 역할을 모두 처리한다.
- **(A) Phase 전환**: saving=true + 현재 Phase 종료됨 → BRIEF 주입 + 새 Phase 시작
- **(B) 토큰 검사**: 80% 초과 시 CHAT_LOG 생성 + 저장 지시

```json
{
  "hooks": {
    "UserPromptSubmit": [
      {
        "matcher": "",
        "hooks": [
          {
            "type": "command",
            "command": "bash ~/.claude/hooks/cm/rnd_check_tokens.sh",
            "timeout": 15
          }
        ]
      }
    ],
    "PreCompact": [
      {
        "matcher": "",
        "hooks": [
          {
            "type": "command",
            "command": "bash ~/.claude/hooks/cm/rnd_precompact.sh",
            "timeout": 15
          }
        ]
      }
    ]
  }
}
```

#### `rnd_check_tokens.sh` 동작:

```bash
#!/bin/bash
# UserPromptSubmit hook — 매 프롬프트 입력 시 실행

# 한글 stdout 깨짐 방지 (Windows Git Bash/MSYS 환경 필수)
export PYTHONIOENCODING=utf-8

# 1. stdin에서 입력 JSON 읽기 (session_id 등)
INPUT=$(cat)
SESSION_ID=$(echo "$INPUT" | python -c "import sys,json; print(json.load(sys.stdin).get('session_id',''))")

# 2. 활성 R&D 세션 찾기
STATE_FILE=$(find "$CLAUDE_PROJECT_DIR/Docs/RnD" -name "RND_STATE.json" 2>/dev/null | head -1)

if [ -z "$STATE_FILE" ]; then
  exit 0  # R&D 비활성 → 아무것도 안 함
fi

ACTIVE=$(python -c "import json; d=json.load(open('$STATE_FILE')); print(d.get('active', False))")
if [ "$ACTIVE" != "True" ]; then
  exit 0
fi

# 3. 이미 저장 진행 중인지 확인 (중복 트리거 방지)
SAVING=$(python -c "import json; d=json.load(open('$STATE_FILE')); print(d.get('saving', False))")
if [ "$SAVING" == "True" ]; then
  exit 0
fi

# 4. 디버그 로그에서 토큰 사용량 읽기
DEBUG_LOG="$HOME/.claude/debug/$SESSION_ID.txt"
if [ ! -f "$DEBUG_LOG" ]; then
  exit 0
fi

# 최신 autocompact 라인에서 토큰/임계값 추출
LAST_LINE=$(grep "autocompact:" "$DEBUG_LOG" | tail -1)
if [ -z "$LAST_LINE" ]; then
  exit 0
fi

TOKENS=$(echo "$LAST_LINE" | grep -oP 'tokens=\K[0-9]+')
THRESHOLD=$(echo "$LAST_LINE" | grep -oP 'threshold=\K[0-9]+')

if [ -z "$TOKENS" ] || [ -z "$THRESHOLD" ]; then
  exit 0
fi

# 5. 사용률 계산
TRIGGER_PCT=$(python -c "import json; d=json.load(open('$STATE_FILE')); print(d.get('triggerPercent', 80))")
USAGE_PCT=$(python -c "print(int($TOKENS / $THRESHOLD * 100))")

if [ "$USAGE_PCT" -lt "$TRIGGER_PCT" ]; then
  exit 0  # 임계값 미만 → 정상 진행
fi

# 6. 80% 초과! CHAT_LOG 생성 + Claude에게 저장 지시
python ~/.claude/hooks/cm/rnd_parse_jsonl.py --state "$STATE_FILE"

# saving 플래그 설정 (중복 트리거 방지)
python -c "
import json
with open('$STATE_FILE', 'r+') as f:
    d = json.load(f)
    d['saving'] = True
    f.seek(0); json.dump(d, f, indent=2, ensure_ascii=False); f.truncate()
"

# 7. stdout → Claude context에 주입
PHASE=$(python -c "import json; d=json.load(open('$STATE_FILE')); print(d['phase'])")
PHASE_DIR=$(printf "Phase_%02d" $PHASE)
OUTPUT_DIR=$(python -c "import json; d=json.load(open('$STATE_FILE')); print(d['outputDir'])")

# 사용자의 원래 프롬프트 추출
USER_PROMPT=$(echo "$INPUT" | python -c "
import sys, json
data = json.load(sys.stdin)
content = data.get('message', {}).get('content', '')
if isinstance(content, list):
    texts = [c.get('text','') for c in content if c.get('type')=='text']
    print(' '.join(texts))
else:
    print(content)
" 2>/dev/null)

cat <<EOF
[R&D AUTO-SAVE] Context 사용률 ${USAGE_PCT}% (${TOKENS}/${THRESHOLD} 토큰). Phase 자동 저장을 시작합니다.

CHAT_LOG.md가 자동 생성되었습니다: ${OUTPUT_DIR}/${PHASE_DIR}/CHAT_LOG.md

지금 즉시 수행해야 할 작업:
1. ${OUTPUT_DIR}/${PHASE_DIR}/REPORT.md 작성 (현재 Phase의 R&D 보고서, 기록 원칙 적용)
2. ${OUTPUT_DIR}/${PHASE_DIR}/BRIEF.md 작성 (2-3KB 핵심 요약 + 아래 보류된 질문 포함)
3. 작성 완료 후 사용자에게 "/compact를 입력해주세요" 필수 안내
4. 사용자의 원래 질문에는 답변하지 마세요 — 다음 Phase에서 이어갑니다

[보류된 질문: ${USER_PROMPT}]
EOF
```

#### Phase 전환 로직 (UserPromptSubmit hook 내 [A] 분기):

`rnd_check_tokens.sh`가 `saving=True + phaseEnded=True`를 감지하면:
1. `saving` 플래그 해제 + 새 Phase 추가 (RND_STATE.json 업데이트)
2. 이전 Phase의 BRIEF.md를 읽어서 stdout으로 출력 → context에 주입
3. 이전 Phase의 `pendingPrompt`가 있으면 "보류된 작업을 즉시 재개하세요: {내용}" 지시 주입
4. BRIEF가 없으면 CHAT_LOG 경로를 안내 (pendingPrompt는 동일하게 주입)

#### `rnd_precompact.sh` 동작 (안전망):

```bash
#!/bin/bash
# PreCompact hook — context 압축 직전에 실행 (안전망)
# saving 플래그 없이 100% 도달 시 최소한 CHAT_LOG.md라도 보존
# 활성 R&D 세션이 있고, saving=False이고, 현재 Phase CHAT_LOG가 없으면 자동 생성
```

---

### 2.5 CL 모드 컴포넌트

#### 커맨드 파일 (4개)

**위치:** `~/.claude/commands/cm/`

| 파일 | 역할 |
|------|------|
| `cl.md` | 디스패처 (3개 커맨드 안내) |
| `cl-start.md` | 초기화 — 상호 배타 체크 + `CL_STATE.json` 생성 + Hook 확인 |
| `cl-save.md` | CHAT_LOG만 생성 + `CL_STATE.json` 업데이트 + `/compact` 안내 |
| `cl-end.md` | CHAT_LOG 생성 + `active: false` + 세션 종료 알림 |

**RND와의 차이:**
- `cl-save`: REPORT/BRIEF 작성 없음. Hook이 CHAT_LOG를 자동 생성하고 Claude는 STATE 업데이트 + `/compact` 안내만 수행
- `cl-end`: FINAL_REPORT 작성 없음

#### 상태 파일: `CL_STATE.json`

**위치:** `Docs/CM/{주제명}/CL_STATE.json`

**RND_STATE.json과의 차이:**
- `files` 필드에 `chatLog`만 존재 (report, brief 없음)

```json
{
  "active": true,
  "topic": "주제명",
  "phase": 1,
  "sessionId": "abc-def-123",
  "projectPath": "D:\\ClaudeEtc",
  "outputDir": "Docs/CM/주제명",
  "triggerPercent": 80,
  "saving": false,
  "startedAt": "2026-03-23T14:00:00.000Z",
  "phases": [
    {
      "phase": 1,
      "startedAt": "2026-03-23T14:00:00.000Z",
      "endedAt": null,
      "trigger": null,
      "pendingPrompt": null,
      "files": { "chatLog": null }
    }
  ]
}
```

#### JSONL 파서: `cl_parse_jsonl.py`

**위치:** `~/.claude/hooks/cm/cl_parse_jsonl.py`

`rnd_parse_jsonl.py`와 동일한 구조. 상태 파일명(`CL_STATE.json`)과 출력 경로(`Docs/CM/{주제}/`)만 다름.

#### CL Hook 동작

**`cl_check_tokens.sh`** (UserPromptSubmit):
- 구조는 `rnd_check_tokens.sh`와 동일 (A/B 이중 역할)
- 차이점:
  - 상태 파일 탐색: `Docs/CM/*/CL_STATE.json` glob 패턴
  - **[A] Phase 전환**: BRIEF 주입 대신 **이전 CHAT_LOG 경로를 안내**
  - **[B] 자동 저장**: CHAT_LOG 생성 후 Claude에게 STATE 업데이트 + `/compact` 안내만 지시 (REPORT/BRIEF 작성 지시 없음)

```
# [A] Phase 전환 시 context 주입 내용
=== CL Phase {N} 시작 (이전 Phase Phase_{NN}) ===
이전 CHAT_LOG 경로: {경로}

# pendingPrompt가 있을 때:
=== 보류된 작업을 즉시 재개하세요: {pendingPrompt} ===
# pendingPrompt가 없을 때:
=== 채팅 기록을 이어갑니다 ===

# [B] 자동 저장 시 context 주입 내용
[CL AUTO-SAVE] Context 사용률 XX% (tokens/threshold 토큰).
CHAT_LOG.md가 자동 생성되었습니다.
지금 즉시 수행할 작업:
1. CL_STATE.json 업데이트 (Phase 종료 기록)
2. /compact 필수 안내
3. 사용자의 원래 질문에는 답변하지 마세요
[보류된 질문: ...]
```

**`cl_precompact.sh`** (PreCompact 안전망):
- `rnd_precompact.sh`와 동일 구조
- 상태 파일 탐색: `Docs/CM/*/CL_STATE.json`
- saving=False + CHAT_LOG 미생성 → `cl_parse_jsonl.py`로 CHAT_LOG 자동 생성

---

### 2.6 BF 모드 컴포넌트

#### 커맨드 파일 (4개)

**위치:** `~/.claude/commands/cm/`

| 파일 | 역할 |
|------|------|
| `bf.md` | 디스패처 (3개 커맨드 안내) |
| `bf-start.md` | 초기화 — 상호 배타 체크 + `BF_STATE.json` 생성 + Hook 확인 |
| `bf-save.md` | Claude가 BRIEF 직접 작성 + `BF_STATE.json` 업데이트 + `/compact` 안내 |
| `bf-end.md` | BRIEF 작성 + `active: false` + 세션 종료 알림 |

**RND/CL과의 차이:**
- JSONL 파서 없음 (CHAT_LOG를 생성하지 않음)
- BRIEF는 Claude만 작성 가능 — Hook에서 자동 생성 불가
- `bf-save/end`: Claude가 현재 대화 맥락을 요약하여 BRIEF.md 직접 작성

#### 상태 파일: `BF_STATE.json`

**위치:** `Docs/CM/Brief/{주제명}/BF_STATE.json`

**RND_STATE.json과의 차이:**
- `files` 필드에 `brief`만 존재 (chatLog, report 없음)

```json
{
  "active": true,
  "topic": "주제명",
  "phase": 1,
  "sessionId": "abc-def-123",
  "projectPath": "D:\\ClaudeEtc",
  "outputDir": "Docs/CM/Brief/주제명",
  "triggerPercent": 80,
  "saving": false,
  "startedAt": "2026-03-23T14:00:00.000Z",
  "phases": [
    {
      "phase": 1,
      "startedAt": "2026-03-23T14:00:00.000Z",
      "endedAt": null,
      "trigger": null,
      "pendingPrompt": null,
      "files": { "brief": null }
    }
  ]
}
```

#### BF Hook 동작

**`bf_check_tokens.sh`** (UserPromptSubmit):
- 구조는 `rnd_check_tokens.sh`와 동일 (A/B 이중 역할)
- 차이점:
  - 상태 파일 탐색: `Docs/CM/Brief/*/BF_STATE.json` glob 패턴
  - **[A] Phase 전환**: 이전 Phase의 BRIEF.md를 읽어서 context 주입 (RND와 동일)
  - **[B] 자동 저장**: CHAT_LOG 자동 생성 없음. saving 플래그만 설정하고 Claude에게 BRIEF 작성 + STATE 업데이트 지시

```
# [A] Phase 전환 시 context 주입 내용
=== BF Phase {N} 시작 (이전 Phase Phase_{NN} BRIEF) ===
(BRIEF.md 내용)

# pendingPrompt가 있을 때:
=== 보류된 작업을 즉시 재개하세요: {pendingPrompt} ===
# pendingPrompt가 없을 때:
=== 위 BRIEF를 참고하여 작업을 이어가세요 ===

# [B] 자동 저장 시 context 주입 내용
[BF AUTO-SAVE] Context 사용률 XX% (tokens/threshold 토큰).
지금 즉시 수행할 작업:
1. BRIEF.md 작성 (현재 대화 맥락 요약)
2. BF_STATE.json 업데이트 (Phase 종료 기록)
3. /compact 필수 안내
4. 사용자의 원래 질문에는 답변하지 마세요
[보류된 질문: ...]
```

**`bf_precompact.sh`** (PreCompact 안전망):
- **RND/CL과의 핵심 차이**: BRIEF는 Claude만 작성 가능 → 자동 생성 불가
- saving=False + BRIEF 미작성 → **경고 메시지만 출력**, CHAT_LOG 자동 생성 없음
- 경고 내용: "BRIEF가 작성되지 않았습니다. 압축 후 즉시 BRIEF.md를 작성해주세요."

---

## 3. 데이터 흐름 상세

### 3.1 `/cm:rnd-start "주제명"` 흐름

```
[사용자 입력] /cm:rnd-start "ComfyUI LoRA 테스트"
         │
         ▼
[Claude] rnd-start.md 프롬프트 활성화
         │
         ├── 1. mkdir -p Docs/CM/RnD/ComfyUI_LoRA_Test/Phase_01
         │
         ├── 2. RND_STATE.json 생성
         │      {
         │        "active": true,
         │        "topic": "ComfyUI LoRA 테스트",
         │        "phase": 1,
         │        "triggerPercent": 80,
         │        "sessionId": (현재 세션 ID 추출),
         │        ...
         │      }
         │
         ├── 3. hooks 설정 확인
         │      └── 미설정 시: "hooks 설정이 필요합니다" 안내 + 설정 방법 제시
         │
         └── 4. "R&D 세션 시작됨" 알림
              - 주제: ComfyUI LoRA 테스트
              - Phase: 01
              - 자동 저장 트리거: 80%
              - 출력: Docs/CM/RnD/ComfyUI_LoRA_Test/
```

**세션 ID 추출 방법:**
- 환경 변수 `$CLAUDE_SESSION_ID` (가용 시)
- 또는 `~/.claude/projects/{project}/` 에서 가장 최근 JSONL 파일명

### 3.2 `/cm:rnd-save` 수동 흐름

```
[사용자 입력] /cm:rnd-save
         │
         ▼
[Claude] RND_STATE.json 읽기
         │
         ├── 1. Phase 폴더 확인/생성
         │      mkdir -p Docs/CM/RnD/{주제}/Phase_01
         │
         ├── 2. CHAT_LOG.md 생성
         │      python ~/.claude/hooks/cm/rnd_parse_jsonl.py \
         │        --state Docs/CM/RnD/{주제}/RND_STATE.json
         │
         ├── 3. REPORT.md 작성 (/sc:document 활용)
         │      - 현재 context의 모든 R&D 내용을 구조화
         │      - 기록 원칙 적용
         │
         ├── 4. BRIEF.md 작성 (/sc:document 활용)
         │      - 2-3KB 핵심 요약
         │      - 다음 Phase context 주입용
         │
         ├── 5. RND_STATE.json 업데이트
         │      - 현재 Phase 종료 기록
         │      - trigger: "manual"
         │
         └── 6. 필수 안내
              "Phase 01 저장 완료.
               /compact를 입력해주세요. (필수)
               다음 Phase에서 R&D를 이어갑니다."
         │
         ▼
[사용자] /compact
         │
         ▼
[PreCompact hook (안전망): rnd_precompact.sh]
         │ (saving=False 상태에서 CHAT_LOG 미생성 시에만 자동 생성)
         │
         ▼
[사용자 다음 프롬프트 입력]
         │
         ▼
[UserPromptSubmit hook: rnd_check_tokens.sh — [A] Phase 전환 분기]
         │
         ├── saving=true + 현재 Phase 종료됨 감지
         ├── saving 플래그 해제
         ├── 새 Phase 추가 (RND_STATE.json 업데이트)
         ├── BRIEF.md 읽어서 stdout → context 주입
         │
         ▼
[Claude] "Phase 02 시작. 이전 BRIEF 기반으로 계속합니다."
```

### 3.3 자동 Phase 저장 흐름 (UserPromptSubmit)

```
[사용자 입력] "CFG를 10으로 올려볼까?"
         │
         ▼
[Hook: rnd_check_tokens.sh]
         │
         ├── 1. RND_STATE.json → active: true
         ├── 2. 디버그 로그 → tokens=140000, threshold=167000
         ├── 3. 사용률: 83.8% → 80% 초과!
         ├── 4. rnd_parse_jsonl.py → CHAT_LOG.md 생성
         ├── 5. saving 플래그 설정 (중복 방지)
         │
         └── 6. stdout → Claude context에 주입:
              "[R&D AUTO-SAVE] Context 사용률 83%.
               CHAT_LOG.md 생성됨.
               REPORT.md + BRIEF.md 작성하세요.
               사용자 원래 질문에 답하지 마세요.
               [보류된 질문: CFG를 10으로 올려볼까?]"
         │
         ▼
[Claude] hook 주입 내용 + 사용자 프롬프트를 함께 받음
         │
         ├── REPORT.md 작성 (/sc:document 활용, 현재 context 전체 보유 — 최상 품질)
         ├── BRIEF.md 작성 (/sc:document 활용, 보류된 질문 포함)
         ├── RND_STATE.json 업데이트
         │
         └── "Phase 01 저장 완료.
              /compact를 입력해주세요. (필수)
              다음 Phase에서 'CFG를 10으로 올려볼까?'에 답변하겠습니다."
         │
         ▼
[사용자] /compact
         │
         ▼
[PreCompact hook (안전망): rnd_precompact.sh]
         │ (saving=False 상태에서 CHAT_LOG 미생성 시에만 자동 생성)
         │
         ▼
[사용자 다음 프롬프트 입력]
         │
         ▼
[UserPromptSubmit hook: rnd_check_tokens.sh — [A] Phase 전환 분기]
         │
         ├── saving=true + 현재 Phase 종료됨 감지
         ├── saving 플래그 해제
         ├── 새 Phase 추가 (RND_STATE.json 업데이트)
         ├── BRIEF.md 읽어서 stdout → context 주입
         ├── pendingPrompt 있으면 "보류된 작업을 즉시 재개하세요: {내용}" 주입
         │
         ▼
[Claude] "Phase 02 시작.
         보류된 작업 'CFG를 10으로 올려볼까?'를 재개합니다..."
```

### 3.4 CL 모드 데이터 흐름

#### `/cm:cl-save` 수동 흐름

```
[사용자 입력] /cm:cl-save
         │
         ▼
[Claude] CL_STATE.json 읽기
         │
         ├── 1. CHAT_LOG.md 생성
         │      python ~/.claude/hooks/cm/cl_parse_jsonl.py \
         │        --state Docs/CM/{주제}/CL_STATE.json
         │
         ├── 2. CL_STATE.json 업데이트
         │      - Phase 종료 기록, trigger: "manual"
         │
         └── 3. 필수 안내
              "Phase 01 저장 완료. CHAT_LOG.md ✅
               /compact를 입력해주세요. (필수)"
```

**RND와의 차이:** REPORT/BRIEF 작성 단계 없음 → 저장이 빠름

#### CL 자동 저장 흐름

```
[사용자 입력] "어떤 질문"
         │
         ▼
[Hook: cl_check_tokens.sh]
         │
         ├── 80% 초과 감지
         ├── cl_parse_jsonl.py → CHAT_LOG.md 생성
         ├── saving=true 설정
         │
         └── stdout → Claude context 주입:
              "[CL AUTO-SAVE] CHAT_LOG.md 생성됨.
               CL_STATE.json 업데이트 + /compact 안내하세요."
         │
         ▼
[Claude] CL_STATE.json 업데이트만 수행 (REPORT/BRIEF 없음)
         └── "/compact를 입력해주세요."
```

#### CL Phase 전환 흐름

```
[/compact 후 사용자 프롬프트]
         │
         ▼
[Hook: cl_check_tokens.sh — [A] 분기]
         │
         ├── saving=true + Phase 종료됨 감지
         ├── saving 해제 + 새 Phase 추가
         ├── 이전 CHAT_LOG 경로 안내 (BRIEF 대신)
         │
         ▼
[Claude] "Phase 02 시작. 이전 CHAT_LOG: 경로"
```

---

### 3.5 BF 모드 데이터 흐름

#### `/cm:bf-save` 수동 흐름

```
[사용자 입력] /cm:bf-save
         │
         ▼
[Claude] BF_STATE.json 읽기
         │
         ├── 1. BRIEF.md 작성 (Claude가 직접 작성)
         │      - 주제 및 현재 진행 상태
         │      - 완료 항목 / 미해결 문제
         │      - 관련 파일 경로
         │
         ├── 2. BF_STATE.json 업데이트
         │      - Phase 종료 기록, trigger: "manual"
         │
         └── 3. 필수 안내
              "Phase 01 저장 완료. BRIEF.md ✅
               /compact를 입력해주세요. (필수)"
```

**RND와의 차이:** CHAT_LOG/REPORT 없음, Claude가 BRIEF만 직접 작성

#### BF 자동 저장 흐름

```
[사용자 입력] "어떤 질문"
         │
         ▼
[Hook: bf_check_tokens.sh]
         │
         ├── 80% 초과 감지
         ├── saving=true 설정
         ├── (CHAT_LOG 자동 생성 없음!)
         │
         └── stdout → Claude context 주입:
              "[BF AUTO-SAVE] BRIEF.md 작성 + STATE 업데이트하세요."
         │
         ▼
[Claude] BRIEF.md 직접 작성 + BF_STATE.json 업데이트
         └── "/compact를 입력해주세요."
```

**핵심 차이:** RND/CL은 Hook이 CHAT_LOG를 자동 생성하지만, BF는 Claude만 BRIEF를 작성할 수 있으므로 Hook은 saving 플래그만 설정하고 Claude에게 위임

#### BF Phase 전환 흐름

```
[/compact 후 사용자 프롬프트]
         │
         ▼
[Hook: bf_check_tokens.sh — [A] 분기]
         │
         ├── saving=true + Phase 종료됨 감지
         ├── saving 해제 + 새 Phase 추가
         ├── 이전 BRIEF.md 내용을 읽어서 context 주입 (RND와 동일)
         │
         ▼
[Claude] "Phase 02 시작. 이전 BRIEF 기반으로 작업 이어감."
```

---

## 4. 파일 배치 설계

### 4.1 설치 파일 목록

```
~/.claude/
├── commands/cm/
│   ├── rnd.md                    ← RND 디스패처
│   ├── rnd-start.md              ← RND 세션 시작
│   ├── rnd-save.md               ← RND Phase 수동 저장
│   ├── rnd-end.md                ← RND 세션 종료
│   ├── cl.md                     ← CL 디스패처
│   ├── cl-start.md               ← CL 세션 시작
│   ├── cl-save.md                ← CL Phase 수동 저장
│   ├── cl-end.md                 ← CL 세션 종료
│   ├── bf.md                     ← BF 디스패처
│   ├── bf-start.md               ← BF 세션 시작
│   ├── bf-save.md                ← BF Phase 수동 저장
│   └── bf-end.md                 ← BF 세션 종료
├── hooks/cm/
│   ├── rnd_check_tokens.sh       ← RND UserPromptSubmit hook
│   ├── rnd_precompact.sh         ← RND PreCompact 안전망
│   ├── rnd_parse_jsonl.py        ← RND JSONL 파서
│   ├── cl_check_tokens.sh        ← CL UserPromptSubmit hook
│   ├── cl_precompact.sh          ← CL PreCompact 안전망
│   ├── cl_parse_jsonl.py         ← CL JSONL 파서
│   ├── bf_check_tokens.sh        ← BF UserPromptSubmit hook
│   └── bf_precompact.sh          ← BF PreCompact (경고만)
└── settings.json                 ← 6개 hook 등록
```

### 4.2 런타임 생성 파일 (모드별)

#### RND 세션
```
{프로젝트 루트}/Docs/CM/RnD/{주제명}/
├── RND_STATE.json                ← 세션 상태 + 설정
├── Phase_01/
│   ├── CHAT_LOG.md               ← 대화 전문 (스크립트 생성)
│   ├── REPORT.md                 ← R&D 보고서 (Claude 작성)
│   └── BRIEF.md                  ← 핵심 요약 (Claude 작성)
├── Phase_02/
│   └── ...
└── FINAL_REPORT.md               ← 통합 보고서 (Claude 작성, end 시)
```

#### CL 세션
```
{프로젝트 루트}/Docs/CM/{주제명}/
├── CL_STATE.json                 ← 세션 상태 + 설정
├── Phase_01/
│   └── CHAT_LOG.md               ← 대화 전문 (스크립트 생성)
├── Phase_02/
│   └── ...
└── (FINAL_REPORT 없음)
```

#### BF 세션
```
{프로젝트 루트}/Docs/CM/Brief/{주제명}/
├── BF_STATE.json                 ← 세션 상태 + 설정
├── Phase_01/
│   └── BRIEF.md                  ← 맥락 요약 (Claude 작성)
├── Phase_02/
│   └── ...
└── (FINAL_REPORT 없음)
```

---

## 5. 핵심 설계 결정 및 근거

### 5.1 트리거: UserPromptSubmit (토큰 사전 감지)

| 대안 | 장점 | 단점 | 선택 |
|------|------|------|------|
| **UserPromptSubmit** | Claude가 context 보유, 최상 품질 | 매 프롬프트마다 실행 | **선택** |
| PreCompact | 정확한 시점 | context 가득 참, Claude 작업 불가 | 기각 |
| PostCompact | 작업 가능 | 스키마에 존재하지 않음 | 기각 |

**근거:** 80% 시점에서 감지하면 Claude가 아직 context를 전부 보유한 상태이므로 REPORT/BRIEF를 최상 품질로 작성 가능. 수동 save와 동일한 품질.

### 5.2 /compact 필수 정책

| 대안 | 장점 | 단점 | 선택 |
|------|------|------|------|
| **필수** | 깨끗한 Phase 전환, 자투리 없음 | 사용자 1회 입력 필요 | **선택** |
| 선택 | 사용자 편의 | 80~100% 자투리 Phase 발생 | 기각 |

**근거:** /compact 없이 작업하면 80~100% 구간이 미미한 Phase가 되어 비효율적. /compact로 즉시 전환해야 새 Phase를 충분한 context로 시작.

### 5.3 상태 관리: 파일 기반 (RND_STATE.json)

| 대안 | 장점 | 단점 | 선택 |
|------|------|------|------|
| RND_STATE.json (파일) | hook에서 접근 가능, 단순 | 동시성 이슈 가능 | **선택** |
| 환경 변수 | 빠름 | 세션 간 유지 안 됨 | 기각 |
| Serena Memory | MCP 연동 | hook에서 MCP 호출 불가 | 기각 |

**근거:** hook 스크립트(bash/python)에서 직접 읽고 쓸 수 있어야 하므로 파일 기반이 유일한 선택.

### 5.4 JSONL 파서: Python

| 대안 | 장점 | 단점 | 선택 |
|------|------|------|------|
| Python | JSON 파싱 내장, 유니코드 | Python 필요 | **선택** |
| Bash + jq | 경량 | 복잡한 변환 어려움, jq 필요 | 기각 |
| Node.js | JSON 네이티브 | 설치 필요 | 기각 |

**근거:** JSONL의 복잡한 구조(중첩 content 배열, tool_use/tool_result)를 안정적으로 파싱하려면 Python이 최적. Windows 환경에서 시스템 Python 또는 ComfyUI 내장 Python 사용 가능.

### 5.5 중복 트리거 방지: saving 플래그

`RND_STATE.json`에 `"saving": true` 플래그를 설정하여, 저장 진행 중 다음 프롬프트에서 또 80% 검사가 트리거되는 것을 방지.

```
프롬프트 1 → 83% 감지 → saving=true → 저장 시작
프롬프트 2 (저장 중) → saving=true 확인 → skip
/compact → PreCompact (안전망) → context 압축
프롬프트 3 → UserPromptSubmit [A] → saving=true+ended 감지 → saving=false + Phase 전환
프롬프트 4 → 새 Phase, 토큰 적음 → skip
```

### 5.6 3가지 모드 설계 근거

| 항목 | 결정 | 근거 |
|------|------|------|
| **RND 전용 REPORT/BRIEF** | REPORT+BRIEF 작성 | R&D는 실험 과정이 중요 → 구조화된 기록 필요 |
| **CL은 CHAT_LOG만** | REPORT/BRIEF 미작성 | 대화 원문 보존이 목적 → 가공 없이 빠른 저장 |
| **BF는 BRIEF만** | CHAT_LOG/REPORT 미작성 | 맥락 전달이 목적 → 최소 산출물로 경량화 |
| **BF PreCompact 경고만** | 자동 생성 불가 | BRIEF는 Claude만 작성 가능 → 스크립트로 대체 불가 |
| **CL Phase 전환에 경로만** | BRIEF 대신 경로 안내 | CL은 BRIEF를 작성하지 않으므로 CHAT_LOG 경로만 전달 |
| **상호 배타 3방향** | 동시 1개만 | 상태 파일이 프로젝트별 → 충돌 방지 |

---

## 6. 설정 통합 설계

### 6.1 hooks 설정 (6개 hook 전체)

`~/.claude/settings.json` — 3가지 모드 × 2가지 이벤트 = **6개 hook**:

```json
{
  "env": {
    "ENABLE_CLAUDEAI_MCP_SERVERS": "false"
  },
  "hooks": {
    "UserPromptSubmit": [
      {
        "matcher": "",
        "hooks": [
          {
            "type": "command",
            "command": "bash ~/.claude/hooks/cm/rnd_check_tokens.sh",
            "timeout": 15
          }
        ]
      },
      {
        "matcher": "",
        "hooks": [
          {
            "type": "command",
            "command": "bash ~/.claude/hooks/cm/cl_check_tokens.sh",
            "timeout": 15
          }
        ]
      },
      {
        "matcher": "",
        "hooks": [
          {
            "type": "command",
            "command": "bash ~/.claude/hooks/cm/bf_check_tokens.sh",
            "timeout": 15
          }
        ]
      }
    ],
    "PreCompact": [
      {
        "matcher": "",
        "hooks": [
          {
            "type": "command",
            "command": "bash ~/.claude/hooks/cm/rnd_precompact.sh",
            "timeout": 15
          }
        ]
      },
      {
        "matcher": "",
        "hooks": [
          {
            "type": "command",
            "command": "bash ~/.claude/hooks/cm/cl_precompact.sh",
            "timeout": 15
          }
        ]
      },
      {
        "matcher": "",
        "hooks": [
          {
            "type": "command",
            "command": "bash ~/.claude/hooks/cm/bf_precompact.sh",
            "timeout": 15
          }
        ]
      }
    ]
  }
}
```

**설계 포인트:**
- 6개 hook 모두 **매 프롬프트/compact마다** 실행됨
- 각 hook은 자기 모드의 상태 파일이 없거나 비활성이면 즉시 exit 0 → 오버헤드 최소화
- 3방향 상호 배타로 실제 동작하는 hook은 항상 1개 이하
- timeout: 15초 (디버그 로그 파싱 + JSONL 변환 시간 확보)

---

## 7. CHAT_LOG.md 변환 상세 설계

### 7.1 JSONL content 타입별 변환 매핑

```python
# content가 문자열인 경우 (단순 텍스트)
{"content": "안녕하세요"}
→ 그대로 출력

# content가 배열인 경우 (복합 메시지)
{"content": [
  {"type": "text", "text": "분석하겠습니다."},
  {"type": "tool_use", "id": "x", "name": "Read", "input": {"file_path": "/path"}},
  {"type": "tool_result", "tool_use_id": "x", "content": "파일 내용..."},
  {"type": "text", "text": "결과를 확인했습니다."}
]}
→
분석하겠습니다.

<details>
<summary>도구: Read — /path</summary>

파일 내용...

</details>

결과를 확인했습니다.
```

### 7.2 도구 파라미터 요약 규칙

| 도구 | summary 표시 |
|------|-------------|
| Read | `도구: Read — {file_path}` |
| Write | `도구: Write — {file_path}` |
| Edit | `도구: Edit — {file_path}` |
| Grep | `도구: Grep — "{pattern}" in {path}` |
| Glob | `도구: Glob — "{pattern}"` |
| Bash | `도구: Bash — {command의 처음 80자}` |
| Agent | `도구: Agent — {description}` |
| 기타 | `도구: {name} — {input의 첫 번째 키=값}` |

### 7.3 대형 도구 결과 처리

JSONL의 tool_result가 `<persisted-output>` 태그를 포함하는 경우:
- 외부 파일 참조가 있으면 해당 파일 경로를 표시
- 내용이 너무 길면 (10KB 초과) 앞 5KB + "... (truncated)" 처리

---

## 8. 에러 처리 설계

| 상황 | 처리 |
|------|------|
| JSONL 파일 없음 | "세션 JSONL 파일을 찾을 수 없습니다" + 경로 안내 |
| RND_STATE.json 손상 | 백업에서 복구 시도 + 실패 시 수동 복구 안내 |
| JSONL 파싱 에러 (개별 라인) | 해당 라인 스킵 + CHAT_LOG에 `[파싱 실패: line N]` 표시 |
| Phase 폴더 이미 존재 | 덮어쓰기 전 사용자 확인 |
| Python 미설치 | "Python이 필요합니다" + ComfyUI Python 경로 안내 |
| Hook 타임아웃 (15초) | 토큰 검사 실패 → 다음 프롬프트에서 재시도 |
| 디버그 로그 없음 | 토큰 검사 skip → 수동 save에 의존 |
| 중복 트리거 | saving 플래그로 방지 |
| /compact 미입력 | 100% 도달 시 자동 압축 → PreCompact hook (안전망) 안전망 |

---

## 9. 구현 순서 (권장)

### Phase 1: 핵심 기능 (최소 동작)
1. `rnd.md` 커맨드 파일 작성
2. `RND_STATE.json` 생성/관리 로직 (커맨드 내)
3. 수동 save/end 동작 (Claude가 직접 파일 작성)

### Phase 2: JSONL 파서
4. `rnd_parse_jsonl.py` 구현
5. CHAT_LOG.md 자동 생성 테스트

### Phase 3: Hook 연동 (RND)
6. `rnd_check_tokens.sh` 구현 (UserPromptSubmit)
7. `rnd_precompact.sh` 구현 (PreCompact)
8. `settings.json` hooks 설정 (RND 2개)

### Phase 4: RND 통합 테스트
9. 전체 흐름 테스트 (start → 작업 → save → /compact → 작업 → end)
10. 자동 save (80% 감지) 시나리오 테스트
11. 보류된 질문 이어가기 테스트

### Phase 5: CL 모드 구현
12. `cl.md`, `cl-start.md`, `cl-save.md`, `cl-end.md` 커맨드 작성
13. `cl_parse_jsonl.py` 구현 (rnd 파서 기반)
14. `cl_check_tokens.sh`, `cl_precompact.sh` 구현
15. `settings.json` hooks 추가 (CL 2개)
16. CL 통합 테스트

### Phase 6: BF 모드 구현
17. `bf.md`, `bf-start.md`, `bf-save.md`, `bf-end.md` 커맨드 작성
18. `bf_check_tokens.sh`, `bf_precompact.sh` 구현
19. `settings.json` hooks 추가 (BF 2개)
20. BF 통합 테스트

### Phase 7: 3방향 상호 배타 + 전체 검증
21. 상호 배타 검증 (RND 활성 시 CL/BF 시작 차단 등)
22. 3가지 모드 전환 시나리오 테스트
23. AUTO-SAVE 모드별 동작 확인

---