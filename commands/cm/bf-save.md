---
name: bf-save
description: "BRIEF Phase 수동 저장 - BRIEF만 작성"
category: session
complexity: advanced
mcp-servers: []
personas: []
---

# /cm:bf-save - BRIEF Phase 수동 저장

> 현재 Phase의 BRIEF만 작성합니다. CHAT_LOG, REPORT는 생성하지 않습니다.

## Usage
```
/cm:bf-save
```

## 행동 정의

1. `BF_STATE.json` 읽어서 현재 상태 확인

2. BRIEF.md 작성 (Claude가 직접 작성):
   - 파일 경로: `Docs/CM/Brief/{주제}/Phase_{NN}/BRIEF.md`
   - R&D BRIEF와 동일한 구조:
     - 주제 및 현재 진행 상태
     - 완료 항목
     - 미해결 문제 및 다음 단계
     - 관련 파일 경로

3. `BF_STATE.json` 업데이트:
   - 현재 Phase의 `endedAt`, `trigger: "manual"`, `files.brief` 기록
   - `saving: false` 유지

4. **필수 안내**:
   ```
   Phase {NN} 저장 완료.
   - BRIEF.md ✅

   /compact를 입력해주세요. (필수)
   다음 Phase에서 이어갑니다.
   ```

## 자동 저장 감지 시 행동

UserPromptSubmit hook이 토큰 80% 초과를 감지하면, 사용자 프롬프트와 함께 다음 메시지가 context에 주입됩니다:

```
[BF AUTO-SAVE] Context 사용률 XX%. Phase 자동 저장을 시작합니다.
지금 즉시 수행해야 할 작업:
1. BRIEF.md 작성 (현재 대화 맥락 요약)
2. BF_STATE.json 업데이트 (Phase 종료 기록, trigger: "auto_80pct", pendingPrompt 기록)
3. /compact 필수 안내
4. 사용자의 원래 질문에는 답변하지 마세요
[보류된 질문: ...]
```

**이 메시지를 수신하면 반드시:**
1. BRIEF.md 작성 (현재 대화 맥락을 요약)
2. BF_STATE.json 업데이트
3. 사용자에게 "/compact를 입력해주세요" 필수 안내
4. 사용자의 원래 질문에는 **답변하지 않음**

## /compact 후 Phase 전환 행동

/compact 실행 후 첫 프롬프트에서 UserPromptSubmit hook이 Phase 전환을 감지하고 BRIEF.md를 context에 주입합니다:

```
=== BF Phase {N} 시작 (이전 Phase Phase_{NN} BRIEF) ===
(BRIEF.md 내용)
=== 위 BRIEF를 참고하여 작업을 이어가세요 ===
=== 보류된 질문이 있다면 먼저 처리하세요 ===
```

**이 메시지를 수신하면:**
1. BRIEF 내용을 기반으로 맥락 파악
2. 보류된 질문이 있으면 먼저 답변
3. "Phase {N}을 시작합니다." 안내 후 작업 이어가기

## Boundaries

**Will:**
- BRIEF만 작성하여 대화 맥락 보존
- 자동 토큰 사용량 감지로 Phase를 자동 저장
- Phase 간 연속성을 BRIEF로 유지

**Will Not:**
- CHAT_LOG.md, REPORT.md를 작성하지 않음
- /compact 없이 Phase 전환 (필수)
