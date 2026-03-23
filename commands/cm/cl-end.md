---
name: cl-end
description: "채팅 기록 세션 종료 - 마지막 Phase CHAT_LOG 저장"
category: session
complexity: advanced
mcp-servers: []
personas: []
---

# /cm:cl-end - 채팅 기록 세션 종료

> 채팅 기록 세션을 종료하고, 마지막 Phase의 CHAT_LOG를 저장합니다.

## Usage
```
/cm:cl-end
```

## 행동 정의

1. CHAT_LOG.md 생성 (Python 스크립트):
   ```bash
   python ~/.claude/hooks/cl_parse_jsonl.py --state "Docs/CM/{주제}/CL_STATE.json"
   ```

2. `CL_STATE.json` 업데이트:
   - 현재 Phase의 `endedAt`, `trigger: "manual"`, `files.chatLog` 기록
   - `active`를 `false`로 변경

3. 채팅 기록 종료 알림:
   ```
   채팅 기록 세션이 종료되었습니다.
   - 주제: {주제명}
   - 총 Phase: {N}
   - 결과물:
     Docs/CM/{주제}/
     ├── Phase_01/ (CHAT_LOG)
     ├── Phase_02/ ...
     └── ...
   ```

## Boundaries

**Will:**
- 마지막 Phase의 CHAT_LOG를 저장
- 세션 상태를 비활성으로 변경

**Will Not:**
- REPORT.md, BRIEF.md, FINAL_REPORT.md를 작성하지 않음
- 활성 CL 세션이 없는 경우 실행 (경고 안내)
