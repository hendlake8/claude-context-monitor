---
name: cl
description: "채팅 기록 세션 관리 - /cm:cl-start, /cm:cl-save, /cm:cl-end 안내"
category: session
complexity: basic
mcp-servers: []
personas: []
---

# /cm:cl - 채팅 기록 세션 관리

> 채팅 기록 세션 관리를 위한 개별 커맨드를 안내합니다.
> R&D 모드와 달리 REPORT/BRIEF 없이 CHAT_LOG만 기록하는 경량 모드입니다.

## 사용 가능한 커맨드

| 커맨드 | 설명 |
|--------|------|
| `/cm:cl-start "{주제명}"` | 채팅 기록 세션 시작 (폴더 생성, 상태 파일 초기화) |
| `/cm:cl-save` | 현재 Phase 수동 저장 (CHAT_LOG만) |
| `/cm:cl-end` | 세션 종료 (마지막 Phase CHAT_LOG 저장) |

## 사용 예시
```
/cm:cl-start "API 리팩토링"       # 세션 시작
/cm:cl-save                       # 수동 저장
/cm:cl-end                        # 세션 종료
```

## R&D 모드와의 차이

| 항목 | R&D (`/sc:rnd`) | 채팅 기록 (`/sc:cl`) |
|------|-----------------|---------------------|
| CHAT_LOG | ✅ | ✅ |
| REPORT.md | ✅ | ❌ |
| BRIEF.md | ✅ | ❌ |
| FINAL_REPORT | ✅ | ❌ |
| 자동 토큰 감지 | ✅ 80% | ✅ 80% |
| Phase 전환 | ✅ | ✅ |

## 참고
- 자동 저장: 토큰 80% 초과 시 hook이 자동으로 CHAT_LOG 생성 및 `/compact` 안내
- Phase 전환: `/compact` 후 다음 프롬프트에서 자동으로 새 Phase 시작
- R&D 세션과 동시 사용 불가 (상호 배타)
