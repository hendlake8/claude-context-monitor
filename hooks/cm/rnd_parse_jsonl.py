#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
rnd_parse_jsonl.py — R&D 세션 JSONL 파서

세션 JSONL 파일에서 현재 Phase 범위의 대화를 추출하여 CHAT_LOG.md를 생성한다.

사용법:
    python rnd_parse_jsonl.py --state <RND_STATE.json 경로>
"""

import argparse
import json
import os
import re
import sys
from datetime import datetime, timezone, timedelta

# UTC+9 (KST)
KST = timezone(timedelta(hours=9))

# 도구 결과 최대 크기 (바이트)
MAX_RESULT_SIZE = 10 * 1024
# 잘라낼 때 앞부분 크기
TRUNCATE_KEEP = 5 * 1024


def ParseArgs():
    parser = argparse.ArgumentParser(description="R&D 세션 JSONL → CHAT_LOG.md 변환")
    parser.add_argument("--state", required=True, help="RND_STATE.json 파일 경로")
    return parser.parse_args()


def LoadState(statePath):
    """RND_STATE.json을 읽어서 필요한 정보를 추출한다."""
    with open(statePath, "r", encoding="utf-8") as f:
        state = json.load(f)

    sessionId = state.get("sessionId", "")
    projectPath = state.get("projectPath", "")
    outputDir = state.get("outputDir", "")
    topic = state.get("topic", "")
    currentPhase = state.get("phase", 1)

    # 현재 Phase의 startedAt 추출
    phaseStartedAt = None
    for p in state.get("phases", []):
        if p.get("phase") == currentPhase:
            phaseStartedAt = p.get("startedAt")
            break

    return {
        "sessionId": sessionId,
        "projectPath": projectPath,
        "outputDir": outputDir,
        "topic": topic,
        "phase": currentPhase,
        "phaseStartedAt": phaseStartedAt,
    }


def BuildJsonlPath(projectPath, sessionId):
    """세션 JSONL 파일 경로를 조립한다."""
    # 프로젝트 키 변환: D:\ClaudeEtc → D--ClaudeEtc
    # Windows 경로 구분자 처리
    projectKey = projectPath.replace("\\", "-").replace("/", "-").replace(":", "")
    # 연속 하이픈 정리: D-\ClaudeEtc → D--ClaudeEtc가 아닌 D-ClaudeEtc일 수 있음
    # 실제 패턴 확인: D:\ClaudeEtc → D--ClaudeEtc
    # : 제거 후 \ → - 변환 → D-ClaudeEtc... 아닌데
    # 실제로는 경로 구분자를 --로 변환
    projectKey = projectPath.replace(":", "").replace("\\", "--").replace("/", "--")
    # 앞에 드라이브 문자 남김: D--ClaudeEtc

    homeDir = os.path.expanduser("~")
    jsonlPath = os.path.join(homeDir, ".claude", "projects", projectKey, f"{sessionId}.jsonl")
    return jsonlPath


def ParseTimestamp(tsStr):
    """ISO 8601 타임스탬프를 datetime으로 변환한다."""
    if not tsStr:
        return None
    try:
        # 다양한 ISO 형식 처리
        tsStr = tsStr.replace("Z", "+00:00")
        if "." in tsStr:
            # 밀리초가 있는 경우
            dotIdx = tsStr.index(".")
            plusIdx = tsStr.find("+", dotIdx)
            if plusIdx == -1:
                plusIdx = tsStr.find("-", dotIdx + 1)
            if plusIdx != -1:
                # 밀리초 부분 정리 (최대 6자리)
                msStr = tsStr[dotIdx + 1:plusIdx]
                msStr = msStr[:6].ljust(6, "0")
                tsStr = tsStr[:dotIdx + 1] + msStr + tsStr[plusIdx:]
        return datetime.fromisoformat(tsStr)
    except (ValueError, IndexError):
        return None


def FormatTimestamp(dt):
    """datetime을 KST 문자열로 변환한다."""
    if dt is None:
        return "시간 불명"
    kstDt = dt.astimezone(KST)
    return kstDt.strftime("%Y-%m-%d %H:%M:%S")


def SummarizeTool(name, inputData):
    """도구 파라미터를 요약 문자열로 만든다.
    반환값에 줄바꿈이 포함되면 <summary> 태그가 깨지므로
    최종적으로 줄바꿈을 공백으로 치환한다."""
    if not isinstance(inputData, dict):
        return name

    result = name
    if name == "Read":
        result = f"Read — {inputData.get('file_path', '?')}"
    elif name == "Write":
        result = f"Write — {inputData.get('file_path', '?')}"
    elif name == "Edit":
        result = f"Edit — {inputData.get('file_path', '?')}"
    elif name == "Grep":
        pattern = inputData.get("pattern", "?")
        path = inputData.get("path", ".")
        result = f'Grep — "{pattern}" in {path}'
    elif name == "Glob":
        pattern = inputData.get("pattern", "?")
        result = f'Glob — "{pattern}"'
    elif name == "Bash":
        cmd = inputData.get("command", "?")
        if len(cmd) > 80:
            cmd = cmd[:80] + "..."
        result = f"Bash — {cmd}"
    elif name == "Agent":
        desc = inputData.get("description", "?")
        result = f"Agent — {desc}"
    else:
        # 기타: 첫 번째 키=값
        for k, v in inputData.items():
            vStr = str(v)
            if len(vStr) > 60:
                vStr = vStr[:60] + "..."
            result = f"{name} — {k}={vStr}"
            break

    # summary 태그 내 줄바꿈 방지: 줄바꿈 → 공백으로 치환
    return result.replace("\n", " ").replace("\r", "")


def ExtractSlashCommand(text):
    """슬래시 커맨드 확장 내용에서 커맨드명과 ARGUMENTS만 추출한다.

    슬래시 커맨드 실행 시 커맨드 파일 전체가 user 메시지로 기록되는데,
    CHAT_LOG에서는 커맨드명 + 인자만 보여주면 충분하다.

    Returns:
        (commandName, arguments) 튜플. 슬래시 커맨드가 아니면 (None, None).
    """
    # ARGUMENTS: 패턴이 없으면 일반 메시지
    argIdx = text.find("\nARGUMENTS:")
    if argIdx == -1:
        return None, None

    # 커맨드명 추출
    textLines = text.split("\n")
    commandName = None

    for tl in textLines:
        tl = tl.strip()
        if not tl or tl == "---":
            continue
        # "# /sc:research - Deep Research Command" → "/sc:research"
        if tl.startswith("# /"):
            parts = tl[2:].split(" ", 1)
            commandName = parts[0].strip()
            break
        # "# sc:research" 형태
        elif tl.startswith("# "):
            parts = tl[2:].split(" ", 1)
            candidate = parts[0].strip()
            if ":" in candidate:
                commandName = f"/{candidate}"
                break
        # frontmatter: "name: sc:recommend"
        elif tl.startswith("name:"):
            candidate = tl[5:].strip()
            if ":" in candidate:
                commandName = f"/{candidate}"
                break

    # 위에서 못 찾으면 본문에서 /sc:xxx 패턴 탐색
    if not commandName:
        match = re.search(r"/sc:[\w-]+", text[:500])
        if match:
            commandName = match.group(0)

    if not commandName:
        commandName = "/sc:unknown"

    # ARGUMENTS: 이후 텍스트 추출
    arguments = text[argIdx + len("\nARGUMENTS:"):].strip()
    return commandName, arguments


def TruncateResult(text):
    """10KB 초과 결과를 잘라낸다."""
    if not isinstance(text, str):
        return text
    if len(text.encode("utf-8")) > MAX_RESULT_SIZE:
        # 바이트가 아닌 문자 기준으로 대략적으로 자르기
        keepChars = TRUNCATE_KEEP
        return text[:keepChars] + "\n\n... (truncated, 원본 10KB 초과) ..."
    return text


def ExtractToolResultText(content):
    """tool_result의 content에서 텍스트를 추출한다."""
    if isinstance(content, str):
        return content
    elif isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, dict):
                text = item.get("text", "")
                if text:
                    parts.append(text)
            elif isinstance(item, str):
                parts.append(item)
        return "\n".join(parts)
    return str(content)


def ProcessMessages(jsonlPath, phaseStartedAt):
    """JSONL 파일을 읽어서 메시지 목록을 반환한다."""
    startDt = ParseTimestamp(phaseStartedAt)
    messages = []
    # 열려 있는 tool_use 추적 (id → summary)
    mPendingTools = {}
    lineErrors = 0

    with open(jsonlPath, "r", encoding="utf-8") as f:
        for lineNum, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue

            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                lineErrors += 1
                continue

            msgType = obj.get("type", "")

            # 대화에 필요한 타입만 처리
            if msgType not in ("user", "assistant"):
                continue

            # 타임스탬프 필터링
            ts = obj.get("timestamp")
            msgDt = ParseTimestamp(ts)
            if startDt and msgDt and msgDt < startDt:
                continue

            msg = obj.get("message", {})
            if not isinstance(msg, dict):
                continue

            role = msg.get("role", "")
            content = msg.get("content", "")
            tsFormatted = FormatTimestamp(msgDt)

            # content가 문자열인 경우 (단순 텍스트)
            if isinstance(content, str):
                if not content.strip():
                    continue
                # command-message 태그 제거 (slash command 메타 정보)
                if "<command-message>" in content:
                    continue
                if role == "user":
                    # 슬래시 커맨드 확장 내용 축약
                    cmdName, cmdArgs = ExtractSlashCommand(content)
                    if cmdName:
                        content = f"`{cmdName}` {cmdArgs}" if cmdArgs else f"`{cmdName}`"
                    messages.append({
                        "type": "user_text",
                        "text": content,
                        "timestamp": tsFormatted,
                    })
                elif role == "assistant":
                    messages.append({
                        "type": "assistant_text",
                        "text": content,
                        "timestamp": tsFormatted,
                    })
                continue

            # content가 배열인 경우
            if isinstance(content, list):
                for block in content:
                    if not isinstance(block, dict):
                        continue

                    blockType = block.get("type", "")

                    if blockType == "thinking":
                        # Claude 내부 사고 → 스킵
                        continue

                    elif blockType == "text":
                        text = block.get("text", "").strip()
                        if not text:
                            continue
                        # system-reminder 태그가 포함된 텍스트 스킵
                        if "<system-reminder>" in text:
                            continue
                        if role == "user":
                            # 슬래시 커맨드 확장 내용 축약
                            cmdName, cmdArgs = ExtractSlashCommand(text)
                            if cmdName:
                                text = f"`{cmdName}` {cmdArgs}" if cmdArgs else f"`{cmdName}`"
                            messages.append({
                                "type": "user_text",
                                "text": text,
                                "timestamp": tsFormatted,
                            })
                        elif role == "assistant":
                            messages.append({
                                "type": "assistant_text",
                                "text": text,
                                "timestamp": tsFormatted,
                            })

                    elif blockType == "tool_use":
                        toolName = block.get("name", "unknown")
                        toolInput = block.get("input", {})
                        toolId = block.get("id", "")
                        summary = SummarizeTool(toolName, toolInput)
                        mPendingTools[toolId] = summary
                        messages.append({
                            "type": "tool_use",
                            "toolId": toolId,
                            "summary": summary,
                            "timestamp": tsFormatted,
                        })

                    elif blockType == "tool_result":
                        toolUseId = block.get("tool_use_id", "")
                        resultContent = block.get("content", "")
                        resultText = ExtractToolResultText(resultContent)
                        resultText = TruncateResult(resultText)
                        summary = mPendingTools.pop(toolUseId, None)
                        messages.append({
                            "type": "tool_result",
                            "toolUseId": toolUseId,
                            "summary": summary,
                            "text": resultText,
                            "timestamp": tsFormatted,
                        })

    return messages, lineErrors


def RenderMarkdown(messages, topic, sessionId, phase, phaseStartedAt):
    """메시지 목록을 CHAT_LOG.md 마크다운으로 변환한다."""
    lines = []

    # 헤더
    phaseStr = f"{phase:02d}"
    startFormatted = FormatTimestamp(ParseTimestamp(phaseStartedAt)) if phaseStartedAt else "N/A"
    endFormatted = FormatTimestamp(datetime.now(timezone.utc))

    lines.append(f"# CHAT_LOG — {topic} (Phase {phaseStr})")
    lines.append("")
    lines.append(f"- **세션 ID**: `{sessionId}`")
    lines.append(f"- **Phase**: {phaseStr}")
    lines.append(f"- **기간**: {startFormatted} ~ {endFormatted} (KST)")
    lines.append("")
    lines.append("---")
    lines.append("")

    # 메시지 렌더링
    # tool_use는 ID별로 별도 버퍼에 저장하고, tool_result가 올 때 매칭하여 출력
    # 복수 tool_use가 연속으로 오고 tool_result가 나중에 오는 패턴 처리
    mToolBuffers = {}  # toolId → {"summary": str, "lines": []}
    mToolOrder = []    # 열린 순서 추적

    for msg in messages:
        if msg["type"] == "user_text":
            # 열린 tool이 있으면 모두 플러시
            for toolId in mToolOrder:
                buf = mToolBuffers.pop(toolId, None)
                if buf:
                    lines.append("<details>")
                    lines.append(f"<summary>도구: {buf['summary']}</summary>")
                    lines.append("")
                    lines.append("*(결과 대기 중 — 다른 메시지에서 반환됨)*")
                    lines.append("")
                    lines.append("</details>")
                    lines.append("")
            mToolOrder.clear()

            lines.append(f"> **사용자** | {msg['timestamp']}")
            lines.append(">")
            for textLine in msg["text"].split("\n"):
                lines.append(f"> {textLine}")
            lines.append("")

        elif msg["type"] == "assistant_text":
            lines.append(f"**Claude** | {msg['timestamp']}")
            lines.append("")
            lines.append(msg["text"])
            lines.append("")

        elif msg["type"] == "tool_use":
            toolId = msg.get("toolId", "")
            mToolBuffers[toolId] = {"summary": msg["summary"]}
            mToolOrder.append(toolId)

        elif msg["type"] == "tool_result":
            toolUseId = msg.get("toolUseId", "")
            resultText = msg["text"].strip() if msg["text"] else "(빈 결과)"
            buf = mToolBuffers.pop(toolUseId, None)
            if toolUseId in mToolOrder:
                mToolOrder.remove(toolUseId)

            if buf:
                lines.append("<details>")
                lines.append(f"<summary>도구: {buf['summary']}</summary>")
                lines.append("")
                lines.append(resultText)
                lines.append("")
                lines.append("</details>")
                lines.append("")
            else:
                # 매칭 tool_use 없음 (summary가 ProcessMessages에서 전달될 수 있음)
                summary = msg.get("summary", "도구 결과")
                label = f"도구 결과: {summary}" if summary else "도구 결과"
                lines.append("<details>")
                lines.append(f"<summary>{label}</summary>")
                lines.append("")
                lines.append(resultText)
                lines.append("")
                lines.append("</details>")
                lines.append("")

    # 마지막에 열린 tool이 있으면 플러시
    for toolId in mToolOrder:
        buf = mToolBuffers.pop(toolId, None)
        if buf:
            lines.append("<details>")
            lines.append(f"<summary>도구: {buf['summary']}</summary>")
            lines.append("")
            lines.append("*(결과 없음)*")
            lines.append("")
            lines.append("</details>")
            lines.append("")

    return "\n".join(lines)


def Main():
    args = ParseArgs()
    statePath = args.state

    # 1. 상태 파일 읽기
    if not os.path.isfile(statePath):
        print(f"[오류] RND_STATE.json을 찾을 수 없습니다: {statePath}", file=sys.stderr)
        sys.exit(1)

    state = LoadState(statePath)
    sessionId = state["sessionId"]
    projectPath = state["projectPath"]
    outputDir = state["outputDir"]
    topic = state["topic"]
    phase = state["phase"]
    phaseStartedAt = state["phaseStartedAt"]

    if not sessionId:
        print("[오류] sessionId가 비어있습니다.", file=sys.stderr)
        sys.exit(1)

    # 2. JSONL 파일 경로 조립
    jsonlPath = BuildJsonlPath(projectPath, sessionId)
    if not os.path.isfile(jsonlPath):
        print(f"[오류] JSONL 파일을 찾을 수 없습니다: {jsonlPath}", file=sys.stderr)
        print(f"  프로젝트 경로: {projectPath}", file=sys.stderr)
        print(f"  세션 ID: {sessionId}", file=sys.stderr)
        sys.exit(1)

    # 3. 메시지 파싱
    messages, lineErrors = ProcessMessages(jsonlPath, phaseStartedAt)

    if lineErrors > 0:
        print(f"[경고] {lineErrors}개 라인 파싱 실패 (스킵됨)", file=sys.stderr)

    if len(messages) == 0:
        print(f"[경고] Phase {phase:02d}에 해당하는 메시지가 없습니다.", file=sys.stderr)

    # 4. Phase 폴더 생성
    phaseDir = f"Phase_{phase:02d}"
    outputPath = os.path.join(projectPath, outputDir, phaseDir)
    os.makedirs(outputPath, exist_ok=True)

    # 5. CHAT_LOG.md 작성
    markdown = RenderMarkdown(messages, topic, sessionId, phase, phaseStartedAt)
    chatLogPath = os.path.join(outputPath, "CHAT_LOG.md")
    with open(chatLogPath, "w", encoding="utf-8") as f:
        f.write(markdown)

    print(f"CHAT_LOG.md 생성 완료: {chatLogPath}")
    print(f"  메시지 수: {len(messages)}")


if __name__ == "__main__":
    Main()
