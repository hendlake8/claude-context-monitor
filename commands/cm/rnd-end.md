---
name: rnd-end
description: "R&D 세션 종료 - 마지막 Phase 저장 + FINAL_REPORT 통합 보고서"
category: session
complexity: advanced
mcp-servers: []
personas: []
---

# /cm:rnd-end - R&D 세션 종료

> R&D 세션을 종료하고, 마지막 Phase를 저장한 뒤 전체 통합 보고서를 작성합니다.

## Usage
```
/cm:rnd-end
```

## 행동 정의

1. `/cm:rnd-save`와 동일한 1~5 수행 (마지막 Phase 저장):
   - CHAT_LOG.md 생성 (Python 스크립트)
   - REPORT.md 작성 (`/sc:document` 활용, 기록 원칙 준수)
   - BRIEF.md 작성 (`/sc:document` 활용, 2-3KB 이내)
   - RND_STATE.json Phase 종료 기록

2. 모든 Phase의 `REPORT.md`를 읽어서 `FINAL_REPORT.md` 작성 (`/sc:document` 활용):
   - 파일 경로: `Docs/CM/RnD/{주제}/FINAL_REPORT.md`
   - 전 Phase의 R&D 흐름을 통합 정리
   - 최종 결론 및 다음 단계
   - R&D 주제에 따라 구조 유동적 판단
   - `/sc:document` 호출 예시:
     ```
     /sc:document Docs/CM/RnD/{주제}/FINAL_REPORT.md --type external --style detailed
     ```

3. `RND_STATE.json`의 `active`를 `false`로 변경

4. R&D 종료 알림:
   ```
   R&D 세션이 종료되었습니다.
   - 주제: {주제명}
   - 총 Phase: {N}
   - 결과물:
     Docs/CM/RnD/{주제}/
     ├── Phase_01/ (CHAT_LOG, REPORT, BRIEF)
     ├── Phase_02/ ...
     └── FINAL_REPORT.md
   ```

## R&D 기록 원칙

REPORT.md 작성 시 반드시 준수할 원칙:

1. **사용한 도구, 세팅, 파라미터를 전부 기록** — 사소해 보여도 추후 연구에 영향
2. **시도한 것과 결과를 빠짐없이 기록** — 실패한 시도도 포함
3. **요약하지 않고 일어난 일을 전부 서술** — 재현 가능하도록
4. **R&D 주제에 따라 구조를 유동적으로 판단** — 고정 템플릿 없음
5. **별도 페르소나 없음** — 기록 원칙 기반으로 작성

## Boundaries

**Will:**
- 마지막 Phase의 모든 대화와 도구 사용을 기록
- 전체 R&D 세션의 통합 보고서(FINAL_REPORT.md) 작성
- 세션 상태를 비활성으로 변경

**Will Not:**
- R&D 작업 자체를 수행 (기록/관리만 담당)
- REPORT.md/FINAL_REPORT.md 작성 시 내용을 요약하거나 생략
- 활성 R&D 세션이 없는 경우 실행 (경고 안내)
