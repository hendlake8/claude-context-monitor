# Context Monitor 요구사항 스펙

## 1. 개요

### 목적
Claude Code 세션에서 발생하는 대화, 도구 사용, 발견사항을 체계적으로 기록하고 보존하는 Context Monitor(`cm:`) 독립 스킬. 용도에 따라 3가지 모드를 제공한다.

### 해결하려는 문제
- Claude Code의 context 압축 시 이전 대화 내용이 손실됨
- R&D 작업의 시행착오, 세팅, 파라미터 등 세부 사항이 유실됨
- 장시간 세션의 연속성 유지가 어려움
- 용도별로 다른 수준의 기록이 필요함 (전체 기록 vs 대화만 vs 요약만)

### 3가지 모드

| 모드 | 네임스페이스 | 용도 | Phase별 산출물 |
|------|-------------|------|---------------|
| **RND** (R&D) | `/cm:rnd-*` | 연구/개발 기록 | CHAT_LOG + REPORT + BRIEF |
| **CL** (채팅 기록) | `/cm:cl-*` | 대화 원문 보존 | CHAT_LOG만 |
| **BF** (BRIEF) | `/cm:bf-*` | 맥락 전달 | BRIEF만 |

### 상호 배타
RND, CL, BF 세션은 **동시에 하나만** 활성 가능. 다른 모드가 활성 상태이면 시작 시 종료 안내 후 중단.

---

## 2. 커맨드 구성

### 2.1 RND 모드 (R&D 기록)

| 커맨드 | 용도 | 설명 |
|--------|------|------|
| `/cm:rnd-start "{주제명}"` | R&D 시작 | 모니터링 시작, Phase 01 진입 |
| `/cm:rnd-save` | 수동 Phase 종료 | CHAT_LOG + REPORT + BRIEF 저장 + /compact 안내 |
| `/cm:rnd-end` | R&D 종료 | 마지막 Phase 저장 + FINAL_REPORT 생성 |
| `/cm:rnd` | 안내 | 사용 가능한 커맨드 목록 표시 |

### 2.2 CL 모드 (채팅 기록)

| 커맨드 | 용도 | 설명 |
|--------|------|------|
| `/cm:cl-start "{주제명}"` | CL 시작 | 모니터링 시작, Phase 01 진입 |
| `/cm:cl-save` | 수동 Phase 종료 | CHAT_LOG만 저장 + /compact 안내 |
| `/cm:cl-end` | CL 종료 | 마지막 Phase CHAT_LOG 저장 |
| `/cm:cl` | 안내 | 사용 가능한 커맨드 목록 표시 |

### 2.3 BF 모드 (BRIEF 전용)

| 커맨드 | 용도 | 설명 |
|--------|------|------|
| `/cm:bf-start "{주제명}"` | BF 시작 | 모니터링 시작, Phase 01 진입 |
| `/cm:bf-save` | 수동 Phase 종료 | BRIEF만 저장 + /compact 안내 |
| `/cm:bf-end` | BF 종료 | 마지막 Phase BRIEF 저장 |
| `/cm:bf` | 안내 | 사용 가능한 커맨드 목록 표시 |

**커맨드 분리 이유:** Claude Code의 슬래시 커맨드는 서브커맨드를 지원하지 않음. 독립 커맨드로 분리하면 각 커맨드가 자체 행동 정의를 가져 명확하고 유지보수가 쉬움.

### 2.4 RND 사용 흐름

```
/cm:rnd-start "주제명"       <- R&D 시작, Phase 01 진입
  ... R&D 작업 진행 ...
  ⚠️ 토큰 80% 도달           <- 자동 Phase 저장 + /compact 필수 안내
  사용자: /compact            <- Phase 전환
  ... R&D 작업 계속 ...
/cm:rnd-save                  <- 수동 Phase 종료 + /compact 필수 안내
  사용자: /compact            <- Phase 전환
  ... R&D 작업 계속 ...
/cm:rnd-end                   <- 마지막 Phase 저장 + FINAL_REPORT 생성
```

### 2.5 CL 사용 흐름

```
/cm:cl-start "주제명"        <- CL 시작, Phase 01 진입
  ... 대화 진행 ...
  ⚠️ 토큰 80% 도달           <- CHAT_LOG 자동 생성 + /compact 안내
  사용자: /compact            <- Phase 전환
  ... 대화 계속 ...
/cm:cl-end                    <- 마지막 Phase CHAT_LOG 저장
```

### 2.6 BF 사용 흐름

```
/cm:bf-start "주제명"        <- BF 시작, Phase 01 진입
  ... 작업 진행 ...
  ⚠️ 토큰 80% 도달           <- Claude가 BRIEF 작성 + /compact 안내
  사용자: /compact            <- Phase 전환
  ... 작업 계속 ...
/cm:bf-end                    <- 마지막 Phase BRIEF 저장
```

---

## 3. Phase 시스템

### Phase 정의
- 하나의 Phase = Phase 시작점 ~ Phase 저장 시점까지의 구간
- Phase 번호는 01부터 순차 증가
- Phase 전환은 `/compact` 실행 후 완료됨

### Phase 전환 트리거

| 트리거 | 시점 | 사용자 개입 |
|--------|------|-----------|
| `UserPromptSubmit` hook | 토큰 사용률이 지정 비율(기본 80%) 이상일 때 | 자동 감지 → /compact 필수 |
| `/cm:rnd-save` (또는 cl-save, bf-save) | 사용자가 원할 때 | 수동 → /compact 필수 |

### Phase 전환 시 수행 작업

```
Phase 저장 트리거 발생 (자동 80% 감지 또는 수동 save)
    |
    v
1. CHAT_LOG.md 생성 (JSONL 파싱 - 셸 스크립트)
2. REPORT.md 생성 (Claude 작성 - 현재 context 보유 상태)
3. BRIEF.md 생성 (Claude 작성 - 보류된 질문 포함)
4. RND_STATE.json 업데이트 (Phase 종료 기록)
    |
    v
5. Claude가 사용자에게 "/compact를 입력해주세요" 필수 안내
    |
    v
사용자: /compact
    |
    v
6. /compact 후 첫 프롬프트에서 UserPromptSubmit hook [A] 분기 실행
   → saving=true + Phase 종료 감지 → BRIEF.md context에 주입
7. Phase 번호 증가, 새 Phase 시작
8. 보류된 질문이 있으면 자동 이어가기
```

### /compact 필수 정책
- Phase 저장 후 `/compact`는 **필수**임 (선택 아님)
- `/compact` 없이 계속 작업하면 80%~100% 구간에서 자투리 Phase가 생김
- Claude는 저장 완료 후 반드시 "'/compact'를 입력해주세요"라고 안내
- `/compact` 미입력 시에도 100% 도달 시 자동 압축 → PreCompact hook이 CHAT_LOG 최소 보존 (안전망), 이후 UserPromptSubmit [A]가 Phase 전환

---

## 4. 자동 Phase 저장 메커니즘

### 토큰 사용량 모니터링

**데이터 소스:** `~/.claude/debug/{sessionId}.txt`
```
[DEBUG] autocompact: tokens=140000 threshold=167000 effectiveWindow=180000
```

**모니터링 방식:** `UserPromptSubmit` hook
- 사용자가 프롬프트를 입력할 때마다 hook이 실행됨
- 디버그 로그에서 최신 `autocompact` 라인을 읽어 토큰 사용률 계산
- 사용률 = tokens / threshold × 100

**트리거 비율:** 기본 80% (RND_STATE.json에서 설정 가능)
- 80%면 ~134,000 토큰 → 남은 ~33,000 토큰으로 REPORT+BRIEF 작성 충분
- 필요 시 70~90% 범위에서 조정 가능

### 자동 감지 시 동작

```
사용자: "CFG를 10으로 올려볼까?"
         |
[UserPromptSubmit hook]
  토큰: 140,000 / 167,000 = 83.8% → 80% 초과!
  → CHAT_LOG.md 스크립트로 생성
  → stdout 주입:
    "[R&D] Context 사용률 83.8%. Phase 자동 저장을 시작합니다.
     CHAT_LOG.md가 자동 생성되었습니다.
     REPORT.md와 BRIEF.md를 작성한 후 /compact를 안내해주세요.
     [보류된 질문: CFG를 10으로 올려볼까?]"
         |
Claude:
  1. REPORT.md 작성 (현재 context 전체 보유 — 최상 품질)
  2. BRIEF.md 작성 (보류된 질문 포함)
  3. "/compact를 입력해주세요" 안내
         |
사용자: /compact
         |
[/compact 후 첫 프롬프트]
         |
[UserPromptSubmit hook — [A] Phase 전환 분기]
  saving=true + Phase 종료 감지
  → Phase 번호 증가, saving=false
  → BRIEF.md 주입 + pendingPrompt 있으면 "보류된 작업을 즉시 재개하세요: {내용}" 주입
         |
Claude:
  "Phase 02를 시작합니다.
   보류된 작업 'CFG를 10으로 올려볼까?'를 재개합니다..."
```

### 자동 vs 수동의 품질 차이

| | 자동 (80% 감지) | 수동 (/cm:rnd save) |
|---|---|---|
| Claude context 상태 | 전체 보유 | 전체 보유 |
| REPORT 품질 | **최상** | **최상** |
| BRIEF 품질 | **최상** | **최상** |
| 차이 | 없음 | 없음 |

기존 PreCompact 기반 설계에서는 수동/자동 품질 차이가 있었으나, UserPromptSubmit 방식으로 변경하여 **동일한 품질**을 달성.

---

## 5. 출력 파일 명세

### 5.1 폴더 구조

#### RND 모드
```
Docs/CM/RnD/{주제명}/
├── RND_STATE.json            <- 세션 상태 (설정값 포함)
├── Phase_01/
│   ├── CHAT_LOG.md           <- 대화 원문 전체
│   ├── REPORT.md             <- R&D 보고서
│   └── BRIEF.md              <- 핵심 요약 (context 주입용)
├── Phase_02/
│   └── ...
└── FINAL_REPORT.md           <- 전 Phase 통합 보고서
```

#### CL 모드
```
Docs/CM/{주제명}/
├── CL_STATE.json             <- 세션 상태
├── Phase_01/
│   └── CHAT_LOG.md           <- 대화 원문 전체
├── Phase_02/
│   └── ...
└── (FINAL_REPORT 없음)
```

#### BF 모드
```
Docs/CM/Brief/{주제명}/
├── BF_STATE.json             <- 세션 상태
├── Phase_01/
│   └── BRIEF.md              <- 맥락 요약 (Claude 작성)
├── Phase_02/
│   └── ...
└── (FINAL_REPORT 없음)
```

### 5.2 CHAT_LOG.md — 대화 원문 기록

**생성 방식:** JSONL 파싱 (Python 스크립트, Claude 토큰 소모 없음)

**데이터 소스:** `~/.claude/projects/{project}/{sessionId}.jsonl`

**형식:**

```markdown
# R&D 대화 기록 — {주제명}

- 세션 ID: {sessionId}
- Phase: {N}
- 기간: {시작 타임스탬프} ~ {종료 타임스탬프}

---

## 대화 기록

---

> **사용자** | 2026-03-23 17:23:44
>
> (사용자 발화 전문)

---

**Claude** | 2026-03-23 17:24:12

(Claude 응답 전문)

<details>
<summary>도구: Read — D:\path\to\file.md</summary>

(파일 내용 전문)

</details>

<details>
<summary>도구: Grep — "pattern" 검색 결과</summary>

(검색 결과)

</details>

(Claude 응답 계속)

---
```

**포함 내용:**
- 사용자 발화: 전문 그대로
  - **슬래시 커맨드 축약**: 슬래시 커맨드(`/cm:xxx`, `/sc:xxx` 등) 실행 시 커맨드 파일 전체가 user 메시지로 JSONL에 기록됨. 파서가 `ARGUMENTS:` 패턴을 감지하여 `` `/커맨드명` 인자 `` 형식으로 축약 표시. 커맨드명 추출은 3단계: (1) `# /xxx:yyy` 헤더, (2) `name:` frontmatter, (3) 본문 내 `/[\w]+:[\w-]+` 정규식.
- Claude 응답: 전문 그대로 (마크다운 서식 유지)
- 도구 호출 결과: `<details>` 태그로 접을 수 있게 포함
  - 도구명 + 파라미터를 summary에 표시
  - 실행 결과를 details 내부에 전문 포함
- bash 명령어 자체는 불필요하지만 검색 결과, 파일 읽기 결과 등은 포함
- 타임스탬프: 24시간제 (yyyy-MM-dd HH:mm:ss)

**실행 환경 주의:**
- `PYTHONIOENCODING=utf-8` 필수 — Windows Git Bash/MSYS 환경에서 Python stdout 한글 깨짐 방지

### 5.3 REPORT.md — R&D 보고서

**생성 방식:** Claude 작성 (/sc:document 활용)

**작성 원칙:**
- 사용한 도구, 세팅, 파라미터를 전부 기록
- 시도한 것과 결과를 빠짐없이 기록 (실패 포함)
- 요약하지 않고 일어난 일을 전부 서술
- 추후 재현 가능하도록 구체적으로 작성
- R&D 주제에 따라 Claude가 구조를 유동적으로 판단
- 사소해 보이는 세팅/파라미터도 반드시 기록 (추후 연구에 영향)

**페르소나:** 별도 페르소나 없음. 기록 원칙 기반으로 작성.

### 5.4 BRIEF.md — 핵심 요약

**생성 방식:** Claude 작성 (/sc:document 활용)

**목적:** 다음 Phase 시작 시 context에 주입하여 연속성 유지

**크기 제한:** 2-3KB (context 토큰 절약)

**포함 내용:**
- R&D 주제와 현재 진행 상태
- 핵심 발견사항 및 결론
- 미해결 문제 및 다음 단계
- Phase 번호 및 이전 Phase 파일 경로
- **보류된 질문/작업** (자동 저장 시 사용자의 원래 프롬프트 보존)

### 5.5 FINAL_REPORT.md — 통합 보고서

**생성 시점:** `/cm:rnd end` 실행 시

**생성 방식:** Claude 작성 (/sc:document 활용)

**내용:**
- 모든 Phase의 REPORT.md를 통합
- 전체 R&D 흐름 정리
- 최종 결론 및 다음 단계
- R&D 주제에 따라 구조 유동적 판단

---

## 6. 기술 구현 요소

### 6.1 Hook 시스템

**모드별 6개 hook** (3가지 모드 × 2가지 이벤트):

| Hook | 모드 | 용도 |
|------|------|------|
| `rnd_check_tokens.sh` | RND | [A] Phase 전환 (BRIEF 주입), [B] 토큰 검사 (CHAT_LOG + REPORT/BRIEF 지시) |
| `rnd_precompact.sh` | RND | 안전망: CHAT_LOG 자동 생성 |
| `cl_check_tokens.sh` | CL | [A] Phase 전환 (CHAT_LOG 경로 안내), [B] 토큰 검사 (CHAT_LOG + /compact 안내) |
| `cl_precompact.sh` | CL | 안전망: CHAT_LOG 자동 생성 |
| `bf_check_tokens.sh` | BF | [A] Phase 전환 (BRIEF 주입), [B] 토큰 검사 (BRIEF 작성 지시) |
| `bf_precompact.sh` | BF | 안전망: 경고만 (BRIEF는 자동 생성 불가) |

**Hook 위치:** `~/.claude/hooks/cm/`

각 hook은 자기 모드의 상태 파일이 비활성이면 즉시 exit 0. 상호 배타로 동시 동작하는 hook은 최대 1개.

### 6.2 하이브리드 처리 방식

| 파일 | 처리 주체 | 이유 |
|------|----------|------|
| CHAT_LOG.md | Python 스크립트 (JSONL 파싱) | Claude 토큰 소모 없음 |
| REPORT.md | Claude (/sc:document) | 내용 이해 및 구조화 필요 |
| BRIEF.md | Claude (/sc:document) | 핵심 판단 + 보류 질문 포함 |
| FINAL_REPORT.md | Claude (/sc:document) | 통합 분석 필요 |

### 6.3 데이터 소스

| 데이터 | 위치 | 형식 |
|--------|------|------|
| 대화 기록 | `~/.claude/projects/{project}/{sessionId}.jsonl` | JSONL |
| 토큰 사용량 | `~/.claude/debug/{sessionId}.txt` | 텍스트 로그 |
| 토큰 임계값 | `autocompact: threshold=167000` | 디버그 로그 내 |

### 6.4 Context 압축 관련

- `/compact`는 프로그래밍적으로 호출 불가 (Claude Code 내부 명령어)
- Phase 저장 완료 후 사용자에게 `/compact` 입력 **필수** 안내
- `/compact` 미입력 시에도 100% 도달 → 자동 압축 → PreCompact hook이 CHAT_LOG 최소 보존 (안전망), 이후 UserPromptSubmit [A]가 Phase 전환

### 6.5 Skill 연동

| Skill | 연동 방식 |
|-------|----------|
| `/sc:document` | REPORT, BRIEF, FINAL_REPORT 작성 시 내부 호출 (RND, BF 모드) |

**소프트 의존성:** `/sc:document`는 SuperClaude 스킬이며 미설치 환경에서도 Claude가 직접 작성으로 대체 가능.

---

## 7. 커맨드별 상세 동작

### 7.1 `/cm:rnd-start "{주제명}"`

1. **상호 배타 체크** (CL/BF 활성 세션 확인 → 있으면 중단)
2. R&D 세션 초기화
3. 주제명으로 출력 폴더 생성: `Docs/CM/RnD/{주제명}/`
4. RND_STATE.json 생성 (Phase 01, 트리거 비율 설정 포함)
5. hooks 설정 확인 → 미설정 시 안내
6. R&D 모니터링 시작 알림

### 7.2 `/cm:rnd-save`

1. CHAT_LOG.md 생성 (JSONL 파싱, 현재 Phase 시작점 ~ 현재)
2. REPORT.md 생성 (Claude, /sc:document 활용, 현재 context 전체 보유 상태)
3. BRIEF.md 생성 (Claude, /sc:document 활용, 보류 질문 없음)
4. RND_STATE.json 업데이트 (Phase 종료 기록)
5. 사용자에게 "/compact를 입력해주세요" **필수** 안내
6. 사용자 /compact 입력 → 다음 프롬프트에서 UserPromptSubmit [A] → BRIEF.md 주입 → 새 Phase 시작

### 7.3 자동 Phase 저장 (UserPromptSubmit hook)

1. 토큰 사용률 ≥ 80% 감지
2. CHAT_LOG.md 자동 생성 (스크립트)
3. Claude에게 Phase 저장 지시 주입 (사용자 원래 질문 보류)
4. Claude가 REPORT.md + BRIEF.md 작성 (/sc:document 활용, 현재 context 전체 보유 — 최상 품질)
5. 사용자에게 "/compact를 입력해주세요" **필수** 안내
6. 사용자 /compact 입력 → 다음 프롬프트에서 UserPromptSubmit [A] → BRIEF.md 주입 + pendingPrompt 명시적 재개 지시 → 새 Phase 시작
7. pendingPrompt가 있으면 Claude가 보류된 작업을 즉시 자동 재개

### 7.4 `/cm:rnd-end`

1. CHAT_LOG.md 생성 (마지막 Phase)
2. REPORT.md 생성 (마지막 Phase)
3. BRIEF.md 생성 (마지막 Phase)
4. FINAL_REPORT.md 생성 (전 Phase 통합)
5. RND_STATE.json의 `active`를 `false`로 변경
6. R&D 종료 알림 + 결과물 경로 표시

### 7.5 `/cm:cl-start "{주제명}"`

1. **상호 배타 체크** (RND/BF 활성 세션 확인 → 있으면 중단)
2. CL 세션 초기화
3. 출력 폴더 생성: `Docs/CM/{주제명}/`
4. CL_STATE.json 생성 (files에 chatLog만)
5. hooks 설정 확인 → 미설정 시 안내
6. CL 모니터링 시작 알림 (모드: 채팅 기록)

### 7.6 `/cm:cl-save`

1. CHAT_LOG.md 생성 (JSONL 파싱)
2. CL_STATE.json 업데이트 (Phase 종료 기록)
3. "/compact를 입력해주세요" **필수** 안내

**RND와의 차이:** REPORT/BRIEF 작성 없음 → 저장이 빠름

### 7.7 CL 자동 Phase 저장 (UserPromptSubmit hook)

1. 토큰 사용률 ≥ 80% 감지
2. CHAT_LOG.md 자동 생성 (스크립트)
3. Claude에게 CL_STATE.json 업데이트 + /compact 안내만 지시
4. Phase 전환 시 BRIEF 대신 **이전 CHAT_LOG 경로를 안내**

### 7.8 `/cm:cl-end`

1. CHAT_LOG.md 생성 (마지막 Phase)
2. CL_STATE.json의 `active`를 `false`로 변경
3. CL 종료 알림 + 결과물 경로 표시

### 7.9 `/cm:bf-start "{주제명}"`

1. **상호 배타 체크** (RND/CL 활성 세션 확인 → 있으면 중단)
2. BF 세션 초기화
3. 출력 폴더 생성: `Docs/CM/Brief/{주제명}/`
4. BF_STATE.json 생성 (files에 brief만)
5. hooks 설정 확인 → 미설정 시 안내
6. BF 모니터링 시작 알림 (모드: BRIEF 전용)

### 7.10 `/cm:bf-save`

1. Claude가 BRIEF.md 직접 작성 (주제/완료/미해결/경로)
2. BF_STATE.json 업데이트 (Phase 종료 기록)
3. "/compact를 입력해주세요" **필수** 안내

**RND/CL과의 핵심 차이:** JSONL 파서를 사용하지 않음. BRIEF는 Claude만 작성 가능.

### 7.11 BF 자동 Phase 저장 (UserPromptSubmit hook)

1. 토큰 사용률 ≥ 80% 감지
2. CHAT_LOG 자동 생성 **없음** (파서 없음)
3. Claude에게 BRIEF 작성 + BF_STATE.json 업데이트 지시
4. Phase 전환 시 이전 BRIEF.md 내용을 context에 주입 (RND와 동일)

### 7.12 `/cm:bf-end`

1. Claude가 BRIEF.md 작성 (마지막 Phase)
2. BF_STATE.json의 `active`를 `false`로 변경
3. BF 종료 알림 + 결과물 경로 표시

---

## 8. 제약사항 및 고려사항

### 검증 완료 사항
- ✅ UserPromptSubmit hook stdin에서 session_id 수신 — `json.load(sys.stdin).get('session_id','')` 정상 작동
- ✅ 디버그 로그 autocompact 파싱 — Phase 01, 02에서 AUTO-SAVE 2회 정상 트리거
- ✅ JSONL 파싱 Windows(Git Bash) 호환성 — `PYTHONIOENCODING=utf-8`로 한글 깨짐 해결
- ✅ JSONL 파싱 성능 — 193 메시지 세션에서 문제 없이 처리
- ✅ hook 실행 시간 — timeout 15초 설정, 실제 1~2초 내 완료 (UX 영향 무시 가능)
- ✅ CM 네임스페이스 전환 — `sc:` → `cm:` 이전 완료, AUTO-SAVE 정상 동작
- ✅ 3방향 상호 배타 — RND/CL/BF 시작 시 다른 모드 활성 여부 검사

### 의존성
- Claude Code hooks 시스템 (`UserPromptSubmit`, `PreCompact`)
- 세션 JSONL 파일 (`~/.claude/projects/{project}/{sessionId}.jsonl`)
- 디버그 로그 (`~/.claude/debug/{sessionId}.txt`)
- `/sc:document` skill (소프트 의존 — 미설치 시 Claude 직접 작성)

### 파일 배치
- 커맨드: `~/.claude/commands/cm/` (12개)
- Hook: `~/.claude/hooks/cm/` (8개)
- settings.json: 6개 hook 등록

---

## 9. 구현 현황

1. 기술 설계 ✅ 완료 (SC_RND_DESIGN.md — RND/CL/BF 3가지 모드)
2. RND 모드 구현 ✅ 완료 (hooks, commands, parser)
3. CL 모드 구현 ✅ 완료 (hooks, commands, parser)
4. BF 모드 구현 ✅ 완료 (hooks, commands)
5. CM 네임스페이스 전환 ✅ 완료 (`sc:` → `cm:`)
6. R&D 저장 경로 통합 ✅ 완료 (`Docs/RnD/` → `Docs/CM/RnD/`)
7. e2e 검증 ✅ 완료 — AUTO-SAVE → /compact → Phase 전환 흐름 실증
8. 3방향 상호 배타 ✅ 완료 — 각 `-start` 커맨드에서 다른 모드 검사
