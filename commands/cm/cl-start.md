---
name: cl-start
description: "채팅 기록 세션 시작 - 폴더 생성, 상태 파일 초기화, hooks 확인"
category: session
complexity: advanced
mcp-servers: []
personas: []
---

# /cm:cl-start - 채팅 기록 세션 시작

> 채팅 기록 세션을 시작하고 필요한 폴더, 상태 파일, hooks 설정을 초기화합니다.
> R&D 모드와 달리 REPORT/BRIEF 없이 CHAT_LOG만 기록하는 경량 모드입니다.

## Usage
```
/cm:cl-start "{주제명}"
```

## 행동 정의

1. **상호 배타 체크**:
   - `Docs/CM/RnD/*/RND_STATE.json`에서 `active: true` → "활성 R&D 세션이 있습니다. 먼저 `/cm:rnd-end`로 종료해주세요." 안내 후 중단
   - `Docs/CM/Brief/*/BF_STATE.json`에서 `active: true` → "활성 BF 세션이 있습니다. 먼저 `/cm:bf-end`로 종료해주세요." 안내 후 중단
   - `Docs/CM/*/CL_STATE.json`에서 `active: true` → 이미 활성 CL 세션 경고 후 중단

2. 프로젝트 루트에서 폴더 생성:
   ```
   Docs/CM/{주제명}/Phase_01/
   ```

3. `Docs/CM/{주제명}/CL_STATE.json` 생성:
   ```json
   {
     "active": true,
     "topic": "{주제명}",
     "phase": 1,
     "sessionId": "{현재 세션 ID}",
     "projectPath": "{프로젝트 루트 절대경로}",
     "outputDir": "Docs/CM/{주제명}",
     "triggerPercent": 80,
     "saving": false,
     "startedAt": "{ISO 8601 타임스탬프}",
     "phases": [
       {
         "phase": 1,
         "startedAt": "{ISO 8601 타임스탬프}",
         "endedAt": null,
         "trigger": null,
         "pendingPrompt": null,
         "files": { "chatLog": null }
       }
     ]
   }
   ```

4. 세션 ID 추출 방법:
   - `~/.claude/projects/{projectKey}/` 에서 가장 최근 수정된 `.jsonl` 파일명 (확장자 제외)
   - projectKey = 프로젝트 경로에서 구분자를 `--`로 치환 (예: `D:\ClaudeEtc` → `D--ClaudeEtc`)

5. hooks 설정 확인:
   - `~/.claude/settings.json`에 `UserPromptSubmit`, `PreCompact` hook 중 cl 관련 hook이 있는지 확인
   - 미설정 시: "hooks 설정이 필요합니다. 설정 방법을 안내할까요?" 안내

6. 채팅 기록 세션 시작 알림 출력:
   ```
   채팅 기록 세션이 시작되었습니다.
   - 주제: {주제명}
   - Phase: 01
   - 자동 저장 트리거: 80%
   - 출력 경로: Docs/CM/{주제명}/
   - 모드: 채팅 기록 (CHAT_LOG만 생성)
   ```

## Boundaries

**Will:**
- 채팅 기록 세션 폴더와 상태 파일을 생성
- hooks 설정 상태를 확인하고 안내
- R&D 세션과의 상호 배타 체크

**Will Not:**
- 작업 자체를 수행 (세션 초기화만 담당)
- 이미 활성 세션(CL 또는 R&D)이 있는 경우 중복 생성
