[English](README.md) | [한국어](README.ko.md)

[![License MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

# Claude Context Monitor

**Claude Code의 대화 내용을 context 압축 전에 자동으로 저장합니다.**

Claude Code는 context window가 가득 차면 이전 메시지를 압축합니다. Context Monitor는 이 과정에 hook을 걸어 채팅 로그, R&D 보고서, 세션 브리프를 자동으로 저장합니다. 압축으로 인한 정보 손실을 방지합니다.

## 기능

용도에 따른 3가지 모드:

| 모드 | 커맨드 | 저장 내용 | 사용 사례 |
|------|--------|----------|----------|
| **RND** (R&D) | `/cm:rnd-*` | CHAT_LOG + REPORT + BRIEF | 연구, 실험, 상세 작업 기록 |
| **CL** (채팅 기록) | `/cm:cl-*` | CHAT_LOG만 | 대화 원문 보존 |
| **BF** (BRIEF) | `/cm:bf-*` | BRIEF만 | 경량 맥락 전달 |

### 동작 방식

1. 세션 시작: `/cm:rnd-start "주제명"`
2. Claude와 평소처럼 작업
3. context 사용률 80% 도달 시 hook이 자동으로:
   - CHAT_LOG 저장 (Claude의 JSONL에서 파싱)
   - Claude에게 REPORT + BRIEF 작성 지시
   - `/compact` 입력 안내
4. `/compact` 후 다음 프롬프트에서 BRIEF가 자동 주입되어 Claude가 이어서 작업
5. 반복 — 각 사이클이 "Phase"이며 산출물이 개별 저장됨

### 주요 특성

- **상호 배타**: 한 번에 하나의 모드만 활성 가능
- **80% 자동 저장**: hook이 토큰 사용량을 모니터링하고 압축 전에 트리거
- **PreCompact 안전망**: 저장 없이 `/compact` 실행 시 CHAT_LOG 자동 생성
- **보류 프롬프트 이어가기**: 중단된 질문이 보존되어 다음 Phase에서 자동 재개

## 사전 요구사항

- [Claude Code](https://docs.anthropic.com/en/docs/claude-code) 설치됨 (`~/.claude/` 존재)
- Python 3.6+
- Git Bash (Windows) 또는 Bash (macOS/Linux)

## 설치

```bash
git clone https://github.com/hendlake8/claude-context-monitor.git
cd claude-context-monitor
bash install/install.sh
```

설치 스크립트가 수행하는 작업:
- 14개 커맨드 파일을 `~/.claude/commands/cm/`에 복사
- 10개 hook 스크립트를 `~/.claude/hooks/cm/`에 복사
- 6개 hook 항목을 `~/.claude/settings.json`에 머지 (기존 설정 보존, 백업 생성)

## 빠른 시작

### RND 모드 (전체 기록)

```
/cm:rnd-start "API 최적화 연구"
... Claude와 작업 ...
... context 80%에서 자동 저장 트리거 ...
/compact
... Claude가 BRIEF 기반으로 자동 재개 ...
/cm:rnd-end
```

출력:
```
Docs/CM/RnD/API 최적화 연구/
├── Phase_01/
│   ├── CHAT_LOG.md
│   ├── REPORT.md
│   └── BRIEF.md
├── Phase_02/
│   └── ...
└── FINAL_REPORT.md
```

### CL 모드 (대화만 기록)

```
/cm:cl-start "디버그 세션"
... Claude와 작업 ...
/cm:cl-end
```

### BF 모드 (경량)

```
/cm:bf-start "간단한 작업"
... Claude와 작업 ...
/cm:bf-end
```

## 커맨드 레퍼런스

| 커맨드 | 설명 |
|--------|------|
| `/cm:rnd-start "주제"` | R&D 세션 시작 |
| `/cm:rnd-save` | 수동 Phase 저장 (CHAT_LOG + REPORT + BRIEF) |
| `/cm:rnd-end` | R&D 종료 (저장 + FINAL_REPORT) |
| `/cm:cl-start "주제"` | 채팅 기록 세션 시작 |
| `/cm:cl-save` | 수동 Phase 저장 (CHAT_LOG만) |
| `/cm:cl-end` | 채팅 기록 세션 종료 |
| `/cm:bf-start "주제"` | BRIEF 세션 시작 |
| `/cm:bf-save` | 수동 Phase 저장 (BRIEF만) |
| `/cm:bf-end` | BRIEF 세션 종료 |
| `/cm:rnd` | RND 커맨드 안내 |
| `/cm:cl` | CL 커맨드 안내 |
| `/cm:bf` | BF 커맨드 안내 |

## 저장 경로

| 모드 | 경로 |
|------|------|
| RND | `Docs/CM/RnD/{주제}/Phase_NN/` |
| CL | `Docs/CM/{주제}/Phase_NN/` |
| BF | `Docs/CM/Brief/{주제}/Phase_NN/` |

## 자동 저장 흐름

```
[사용자 프롬프트 입력]
    ↓
[UserPromptSubmit hook — 토큰 사용량 검사]
    ↓
[80% 이상이면]
    ├── CHAT_LOG.md 자동 생성 (JSONL 파싱)
    ├── Claude가 REPORT + BRIEF 작성 (RND 모드)
    ├── 원래 프롬프트를 pendingPrompt로 저장
    └── Claude가 /compact 안내
    ↓
[사용자: /compact]
    ↓
[PreCompact hook — 저장 누락 시 안전망]
    ↓
[context 압축]
    ↓
[사용자 아무 입력]
    ↓
[UserPromptSubmit hook — Phase 전환 감지]
    ├── 새 Phase 생성
    ├── 이전 BRIEF를 context에 주입
    ├── pendingPrompt: "보류된 작업을 즉시 재개하세요: ..."
    └── Claude가 중단된 작업을 자동 재개
```

## 설정

자동 저장 트리거 임계값 (기본 80%)은 상태 파일에서 변경 가능:

```json
{
  "triggerPercent": 80
}
```

## 제거

```bash
# 커맨드 파일 제거
rm -rf ~/.claude/commands/cm/

# Hook 파일 제거
rm -rf ~/.claude/hooks/cm/

# settings.json에서 cm 관련 hook 항목 수동 제거
# (~/.claude/settings.json을 편집하여 cm 관련 항목 삭제)
```

## 선택적 의존성

Context Monitor는 REPORT, BRIEF 파일 생성 시 `/sc:document` ([SuperClaude](https://github.com/nickbaumann98/superClaude))를 활용할 수 있습니다. 미설치 시 Claude가 직접 작성하므로 기능에는 영향 없습니다.

## 라이선스

MIT

