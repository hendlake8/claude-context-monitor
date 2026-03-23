---
name: rnd
description: "R&D session management - use /cm:rnd-start, /cm:rnd-save, /cm:rnd-end"
category: session
complexity: basic
mcp-servers: []
personas: []
---

# /cm:rnd - R&D 세션 관리

> R&D 세션 관리를 위한 개별 커맨드를 안내합니다.

## 사용 가능한 커맨드

| 커맨드 | 설명 |
|--------|------|
| `/cm:rnd-start "{주제명}"` | R&D 세션 시작 (폴더 생성, 상태 파일 초기화) |
| `/cm:rnd-save` | 현재 Phase 수동 저장 (CHAT_LOG, REPORT, BRIEF) |
| `/cm:rnd-end` | R&D 종료 (마지막 Phase 저장 + FINAL_REPORT) |

## 사용 예시
```
/cm:rnd-start "API 성능 최적화"    # 세션 시작
/cm:rnd-save                       # 수동 저장
/cm:rnd-end                        # 세션 종료
```

## 참고
- 자동 저장: 토큰 80% 초과 시 hook이 자동으로 CHAT_LOG 생성 및 저장 지시
- Phase 전환: `/compact` 후 다음 프롬프트에서 자동으로 새 Phase 시작
