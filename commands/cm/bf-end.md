---
name: bf-end
description: "BRIEF 세션 종료 - 마지막 Phase BRIEF 저장"
category: session
complexity: advanced
mcp-servers: []
personas: []
---

# /cm:bf-end - BRIEF 세션 종료

> BRIEF 세션을 종료하고, 마지막 Phase의 BRIEF를 저장합니다.

## Usage
```
/cm:bf-end
```

## 행동 정의

1. BRIEF.md 작성 (Claude가 직접 작성):
   - 파일 경로: `Docs/CM/Brief/{주제}/Phase_{NN}/BRIEF.md`
   - 주제 및 현재 진행 상태
   - 완료 항목
   - 미해결 문제 및 다음 단계
   - 관련 파일 경로

2. `BF_STATE.json` 업데이트:
   - 현재 Phase의 `endedAt`, `trigger: "manual"`, `files.brief` 기록
   - `active`를 `false`로 변경

3. 세션 종료 알림:
   ```
   BRIEF 세션이 종료되었습니다.
   - 주제: {주제명}
   - 총 Phase: {N}
   - 결과물:
     Docs/CM/Brief/{주제}/
     ├── Phase_01/ (BRIEF)
     ├── Phase_02/ ...
     └── ...
   ```

## Boundaries

**Will:**
- 마지막 Phase의 BRIEF를 저장
- 세션 상태를 비활성으로 변경

**Will Not:**
- CHAT_LOG.md, REPORT.md, FINAL_REPORT.md를 작성하지 않음
- 활성 BF 세션이 없는 경우 실행 (경고 안내)
