#!/usr/bin/env python3
"""
merge_hooks.py — settings.json에 Context Monitor hooks를 머지한다.
기존 설정을 보존하면서 cm hook만 추가. 이미 있으면 스킵 (멱등성).

사용법:
  python merge_hooks.py <settings.json 경로> <hooks-config.json 경로>
"""
import json
import os
import shutil
import sys


def LoadJson(path):
    """JSON 파일을 읽어 반환한다. 없으면 빈 dict."""
    if not os.path.isfile(path):
        return {}
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def SaveJson(path, data):
    """JSON 파일을 저장한다."""
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")


def IsCmHook(hookEntry):
    """hook 엔트리가 Context Monitor hook인지 판별한다."""
    CM_PATTERNS = [
        "rnd_check_tokens", "rnd_precompact",
        "cl_check_tokens", "cl_precompact",
        "bf_check_tokens", "bf_precompact",
    ]
    for h in hookEntry.get("hooks", []):
        command = h.get("command", "")
        for pattern in CM_PATTERNS:
            if pattern in command:
                return True
    return False


def GetCmHookType(hookEntry):
    """CM hook의 종류를 반환한다 (rnd/cl/bf + check_tokens/precompact)."""
    for h in hookEntry.get("hooks", []):
        command = h.get("command", "")
        for prefix in ("rnd", "cl", "bf"):
            for suffix in ("check_tokens", "precompact"):
                if f"{prefix}_{suffix}" in command:
                    return f"{prefix}_{suffix}"
    return None


def MergeHooks(settingsPath, configPath):
    """settings.json에 hooks-config.json의 hook을 머지한다."""
    settings = LoadJson(settingsPath)
    config = LoadJson(configPath)

    if "hooks" not in config:
        print("[cm] hooks-config.json에 hooks 키가 없습니다.")
        return False

    # 기존 settings.json 백업
    if os.path.isfile(settingsPath):
        backupPath = settingsPath + ".bak"
        shutil.copy2(settingsPath, backupPath)
        print(f"[cm] 백업 생성: {backupPath}")

    if "hooks" not in settings:
        settings["hooks"] = {}

    configHooks = config["hooks"]
    added = 0

    for eventName, hookEntries in configHooks.items():
        if eventName not in settings["hooks"]:
            settings["hooks"][eventName] = []

        existingHooks = settings["hooks"][eventName]

        # 기존 CM hook 종류 수집
        existingCmTypes = set()
        for existing in existingHooks:
            hookType = GetCmHookType(existing)
            if hookType:
                existingCmTypes.add(hookType)

        for newEntry in hookEntries:
            newType = GetCmHookType(newEntry)
            if newType and newType in existingCmTypes:
                print(f"[cm] {eventName}에 {newType} hook이 이미 존재 — 스킵")
            else:
                existingHooks.append(newEntry)
                added += 1
                hookLabel = newType or "unknown"
                print(f"[cm] {eventName}에 {hookLabel} hook 추가 완료")

    SaveJson(settingsPath, settings)

    if added > 0:
        print(f"[cm] settings.json 머지 완료 ({added}개 hook 추가)")
    else:
        print("[cm] 변경 없음 (이미 최신)")

    return True


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python merge_hooks.py <settings.json 경로> <hooks-config.json 경로>")
        sys.exit(1)

    settingsPath = sys.argv[1]
    configPath = sys.argv[2]

    if not os.path.isfile(configPath):
        print(f"[cm] 오류: {configPath} 파일을 찾을 수 없습니다.")
        sys.exit(1)

    success = MergeHooks(settingsPath, configPath)
    sys.exit(0 if success else 1)
