---
name: cl-save
description: "채팅 기록 Phase 수동 저장 - CHAT_LOG만 생성"
category: session
complexity: advanced
mcp-servers: []
personas: []
---

# /cm:cl-save - 채팅 기록 Phase 수동 저장

> 현재 Phase의 대화 로그(CHAT_LOG)만 저장합니다. REPORT/BRIEF는 생성하지 않습니다.

## Usage
```
/cm:cl-save
```

## 행동 정의

1. `CL_STATE.json` 읽어서 현재 상태 확인

2. CHAT_LOG.md 생성 (Bash로 Python 스크립트 실행):
   ```bash
   python ~/.claude/hooks/cl_parse_jsonl.py --state "Docs/CM/{주제}/CL_STATE.json"
   ```

3. `CL_STATE.json` 업데이트:
   - 현재 Phase의 `endedAt`, `trigger: "manual"`, `files.chatLog` 기록
   - `saving: false` 유지

4. **필수 안내**:
   ```
   Phase {NN} 저장 완료.
   - CHAT_LOG.md ✅

   /compact를 입력해주세요. (필수)
   다음 Phase에서 이어갑니다.
   ```

## 자동 저장 감지 시 행동

UserPromptSubmit hook이 토큰 80% 초과를 감지하면, 사용자 프롬프트와 함께 다음 메시지가 context에 주입됩니다:

```
[CL AUTO-SAVE] Context 사용률 XX%. Phase 자동 저장을 시작합니다.
CHAT_LOG.md가 자동 생성되었습니다.
지금 즉시 수행해야 할 작업:
1. CL_STATE.json 업데이트 (Phase 종료 기록, trigger: "auto_80pct", pendingPrompt 기록)
2. /compact 필수 안내
3. 사용자의 원래 질문에는 답변하지 마세요
[보류된 질문: ...]
```

**이 메시지를 수신하면 반드시:**
1. CL_STATE.json 업데이트 (Phase 종료 기록, trigger: "auto_80pct", pendingPrompt 기록)
2. 사용자에게 "/compact를 입력해주세요" 필수 안내
3. 사용자의 원래 질문에는 **답변하지 않음** (다음 Phase에서 이어감)

## /compact 후 Phase 전환 행동

/compact 실행 후 첫 프롬프트에서 UserPromptSubmit hook이 Phase 전환을 감지하고 이전 Phase의 CHAT_LOG 경로를 context에 주입합니다:

```
=== CL Phase {N} 시작 (이전 Phase Phase_{NN}) ===
이전 CHAT_LOG 경로: {경로}
=== 채팅 기록을 이어갑니다 ===
=== 보류된 질문이 있다면 먼저 처리하세요 ===
```

**이 메시지를 수신하면:**
1. 보류된 질문이 있으면 해당 질문에 먼저 답변
2. "Phase {N}을 시작합니다." 안내 후 작업 이어가기

## Boundaries

**Will:**
- CHAT_LOG만 생성하여 대화 기록 보존
- 자동 토큰 사용량 감지로 Phase를 자동 저장
- Phase 간 연속성을 유지

**Will Not:**
- REPORT.md, BRIEF.md를 작성하지 않음
- /compact 없이 Phase 전환 (필수)
