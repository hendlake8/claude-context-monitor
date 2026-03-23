---
name: rnd-save
description: "R&D Phase 수동 저장 - CHAT_LOG, REPORT, BRIEF 생성"
category: session
complexity: advanced
mcp-servers: []
personas: []
---

# /cm:rnd-save - R&D Phase 수동 저장

> 현재 R&D Phase의 대화 로그, 보고서, 브리프를 저장합니다.

## Usage
```
/cm:rnd-save
```

## 행동 정의

1. `RND_STATE.json` 읽어서 현재 상태 확인

2. CHAT_LOG.md 생성 (Bash로 Python 스크립트 실행):
   ```bash
   python ~/.claude/hooks/rnd_parse_jsonl.py --state "Docs/CM/RnD/{주제}/RND_STATE.json"
   ```

3. REPORT.md 작성 (`/sc:document` 활용):
   - `/sc:document`를 호출하여 작성 (Skill 도구 사용)
   - **기록 원칙 준수** (아래 섹션 참조)
   - 파일 경로: `Docs/CM/RnD/{주제}/Phase_{NN}/REPORT.md`
   - `/sc:document` 호출 예시:
     ```
     /sc:document Docs/CM/RnD/{주제}/Phase_{NN}/REPORT.md --type external --style detailed
     ```

4. BRIEF.md 작성 (`/sc:document` 활용, 2-3KB 이내):
   - `/sc:document`를 호출하여 작성 (Skill 도구 사용)
   - R&D 주제와 현재 진행 상태
   - 핵심 발견사항 및 결론
   - 미해결 문제 및 다음 단계
   - Phase 번호 및 이전 Phase 파일 경로
   - 파일 경로: `Docs/CM/RnD/{주제}/Phase_{NN}/BRIEF.md`
   - `/sc:document` 호출 예시:
     ```
     /sc:document Docs/CM/RnD/{주제}/Phase_{NN}/BRIEF.md --type external --style brief
     ```

5. `RND_STATE.json` 업데이트:
   - 현재 Phase의 `endedAt`, `trigger: "manual"`, `files` 기록
   - `saving: false` 유지

6. **필수 안내**:
   ```
   Phase {NN} 저장 완료.
   - CHAT_LOG.md ✅
   - REPORT.md ✅
   - BRIEF.md ✅

   /compact를 입력해주세요. (필수)
   다음 Phase에서 R&D를 이어갑니다.
   ```

## 자동 저장 감지 시 행동

UserPromptSubmit hook이 토큰 80% 초과를 감지하면, 사용자 프롬프트와 함께 다음 메시지가 context에 주입됩니다:

```
[R&D AUTO-SAVE] Context 사용률 XX%. Phase 자동 저장을 시작합니다.
CHAT_LOG.md가 자동 생성되었습니다.
지금 즉시 수행해야 할 작업:
1. REPORT.md 작성
2. BRIEF.md 작성 (보류된 질문 포함)
3. /compact 필수 안내
4. 사용자의 원래 질문에는 답변하지 마세요
[보류된 질문: ...]
```

**이 메시지를 수신하면 반드시:**
1. REPORT.md 작성 (`/sc:document` 활용, 기록 원칙 준수)
2. BRIEF.md 작성 (`/sc:document` 활용, 보류된 질문을 "보류된 작업" 섹션에 포함)
3. RND_STATE.json 업데이트 (Phase 종료 기록, trigger: "auto_80pct", pendingPrompt 기록)
4. 사용자에게 "/compact를 입력해주세요" 필수 안내
5. 사용자의 원래 질문에는 **답변하지 않음** (다음 Phase에서 이어감)

## /compact 후 Phase 전환 행동

/compact 실행 후 첫 프롬프트에서 UserPromptSubmit hook이 Phase 전환을 감지하고 BRIEF.md를 context에 주입합니다:

```
=== R&D Phase {N} 시작 (이전 Phase BRIEF) ===
(BRIEF.md 내용)
=== 위 BRIEF를 참고하여 R&D를 이어가세요 ===
=== 보류된 질문이 있다면 먼저 처리하세요 ===
```

**이 메시지를 수신하면:**
1. BRIEF 내용을 기반으로 R&D 맥락 파악
2. "보류된 작업" 섹션에 질문이 있으면 해당 질문에 먼저 답변
3. "Phase {N}을 시작합니다." 안내 후 R&D 이어가기

## R&D 기록 원칙

REPORT.md 작성 시 반드시 준수할 원칙:

1. **사용한 도구, 세팅, 파라미터를 전부 기록** — 사소해 보여도 추후 연구에 영향
2. **시도한 것과 결과를 빠짐없이 기록** — 실패한 시도도 포함
3. **요약하지 않고 일어난 일을 전부 서술** — 재현 가능하도록
4. **R&D 주제에 따라 구조를 유동적으로 판단** — 고정 템플릿 없음
5. **별도 페르소나 없음** — 기록 원칙 기반으로 작성

## Boundaries

**Will:**
- R&D 세션의 모든 대화와 도구 사용을 기록하고 보존
- 자동 토큰 사용량 감지로 Phase를 자동 저장
- Phase 간 연속성을 BRIEF.md로 유지
- 보류된 질문을 다음 Phase에서 자동 이어가기

**Will Not:**
- R&D 작업 자체를 수행 (기록/관리만 담당)
- /compact 없이 Phase 전환 (필수)
- REPORT.md 작성 시 내용을 요약하거나 생략
