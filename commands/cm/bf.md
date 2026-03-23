---
name: bf
description: "BRIEF 세션 관리 - /cm:bf-start, /cm:bf-save, /cm:bf-end 안내"
category: session
complexity: basic
mcp-servers: []
personas: []
---

# /cm:bf - BRIEF 세션 관리

> BRIEF 전용 세션 관리를 위한 개별 커맨드를 안내합니다.
> CHAT_LOG, REPORT 없이 BRIEF만 작성하여 Phase 간 맥락을 전달하는 최경량 모드입니다.

## 사용 가능한 커맨드

| 커맨드 | 설명 |
|--------|------|
| `/cm:bf-start "{주제명}"` | BRIEF 세션 시작 (폴더 생성, 상태 파일 초기화) |
| `/cm:bf-save` | 현재 Phase 수동 저장 (BRIEF만) |
| `/cm:bf-end` | 세션 종료 (마지막 Phase BRIEF 저장) |

## 사용 예시
```
/cm:bf-start "UI 리팩토링"        # 세션 시작
/cm:bf-save                       # 수동 저장
/cm:bf-end                        # 세션 종료
```

## 3가지 세션 모드 비교

| 항목 | R&D (`/sc:rnd`) | 채팅 기록 (`/sc:cl`) | BRIEF (`/sc:bf`) |
|------|-----------------|---------------------|------------------|
| CHAT_LOG | ✅ | ✅ | ❌ |
| REPORT.md | ✅ | ❌ | ❌ |
| BRIEF.md | ✅ | ❌ | ✅ |
| FINAL_REPORT | ✅ | ❌ | ❌ |
| 자동 토큰 감지 | ✅ 80% | ✅ 80% | ✅ 80% |
| Phase 전환 | ✅ | ✅ | ✅ |
| Claude 작업량 | 많음 | 없음 | 적음 |

## 참고
- 자동 저장: 토큰 80% 초과 시 hook이 Claude에게 BRIEF 작성 + `/compact` 안내 지시
- Phase 전환: `/compact` 후 다음 프롬프트에서 이전 BRIEF를 자동 주입
- R&D, CL 세션과 동시 사용 불가 (상호 배타)
