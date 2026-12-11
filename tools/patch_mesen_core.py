#!/usr/bin/env python3
"""Patch Mesen libretro core for LibretroDroid compatibility and HD Pack load progress.

1. Libretro/libretro.cpp: LibretroDroid calls retro_set_video_refresh/audio/input
   BEFORE retro_init(), where Mesen dereferences _console/_keyManager -> SIGSEGV.
2. Core/HdPackLoader.cpp: Write atomic load percentage (0..99) to .load_progress
   inside the HD Pack directory so the Android UI can display real progress.
"""
import pathlib
import sys


def rep(src: str, old: str, new: str, label: str) -> str:
    if src.count(old) != 1:
        raise SystemExit(f"[PATCH:{label}] target not found exactly once: {old!r}")
    return src.replace(old, new, 1)


def patch_libretro_cpp(path: pathlib.Path) -> None:
    src = path.read_text(encoding="utf-8")

    src = rep(
        src,
        "RETRO_API void retro_init()",
        "static retro_video_refresh_t _pendingVideoCb = nullptr;\n"
        "\tstatic retro_audio_sample_batch_t _pendingAudioCb = nullptr;\n"
        "\tstatic retro_input_poll_t _pendingPollCb = nullptr;\n"
        "\tstatic retro_input_state_t _pendingStateCb = nullptr;\n\n"
        "\tRETRO_API void retro_init()",
        "libretro.cpp",
    )

    src = rep(
        src,
        "if (env_cb(RETRO_ENVIRONMENT_GET_INPUT_BITMASKS, NULL))",
        "if(_pendingVideoCb) _console->GetVideoRenderer()->SetVideoCallback(_pendingVideoCb);\n"
        "\t\tif(_pendingAudioCb) _console->GetSoundMixer()->SetSendAudioSample(_pendingAudioCb);\n"
        "\t\tif(_pendingPollCb) _keyManager->SetPollInput(_pendingPollCb);\n"
        "\t\tif(_pendingStateCb) _keyManager->SetGetInputState(_pendingStateCb);\n\n"
        "\t\tif (env_cb(RETRO_ENVIRONMENT_GET_INPUT_BITMASKS, NULL))",
        "libretro.cpp",
    )

    src = rep(
        src,
        "_console->GetVideoRenderer()->SetVideoCallback(sendFrame);",
        "_pendingVideoCb = sendFrame;\n"
        "\t\tif(_console) _console->GetVideoRenderer()->SetVideoCallback(sendFrame);",
        "libretro.cpp",
    )
    src = rep(
        src,
        "_console->GetSoundMixer()->SetSendAudioSample(audioSampleBatch);",
        "_pendingAudioCb = audioSampleBatch;\n"
        "\t\tif(_console) _console->GetSoundMixer()->SetSendAudioSample(audioSampleBatch);",
        "libretro.cpp",
    )
    src = rep(
        src,
        "_keyManager->SetPollInput(pollInput);",
        "_pendingPollCb = pollInput;\n"
        "\t\tif(_keyManager) _keyManager->SetPollInput(pollInput);",
        "libretro.cpp",
    )
    src = rep(
        src,
        "_keyManager->SetGetInputState(getInputState);",
        "_pendingStateCb = getInputState;\n"
        "\t\tif(_keyManager) _keyManager->SetGetInputState(getInputState);",
        "libretro.cpp",
    )

    path.write_text(src, encoding="utf-8")
    print(f"[PATCH] OK -> {path}")


def patch_hdpack_loader(path: pathlib.Path) -> None:
    src = path.read_text(encoding="utf-8")

    src = rep(
        src,
        "#include <unordered_map>",
        "#include <cstdio>\n#include <unordered_map>",
        "HdPackLoader.cpp",
    )

    old_load_head = (
        "\tstring currentLine;\n"
        "\ttry {\n"
        "\t\tvector<uint8_t> hdDefinition;\n"
        "\t\tif(!LoadFile(\"hires.txt\", hdDefinition)) {\n"
        "\t\t\treturn false;\n"
        "\t\t}\n\n"
        "\t\tInitializeGlobalConditions();\n\n"
        "\t\tfor(string lineContent : StringUtilities::Split(string(hdDefinition.data(), hdDefinition.data() + hdDefinition.size()), '\\n')) {"
    )
    new_load_head = (
        "\tstring currentLine;\n"
        "\tint lastProgressPct = -1;\n"
        "\tauto writeLoadProgress = [&](int pct) {\n"
        "\t\tif(pct <= lastProgressPct || _loadFromZip || _hdPackFolder.empty()) return;\n"
        "\t\tlastProgressPct = pct;\n"
        "\t\tstring progressPath = FolderUtilities::CombinePath(_hdPackFolder, \".load_progress\");\n"
        "\t\tstring tmpPath = progressPath + \".tmp\";\n"
        "\t\tif(FILE* fp = fopen(tmpPath.c_str(), \"w\")) {\n"
        "\t\t\tfprintf(fp, \"%d\\n\", pct);\n"
        "\t\t\tfclose(fp);\n"
        "\t\t\tstd::rename(tmpPath.c_str(), progressPath.c_str());\n"
        "\t\t}\n"
        "\t};\n"
        "\ttry {\n"
        "\t\twriteLoadProgress(2);\n"
        "\t\tvector<uint8_t> hdDefinition;\n"
        "\t\tif(!LoadFile(\"hires.txt\", hdDefinition)) {\n"
        "\t\t\treturn false;\n"
        "\t\t}\n"
        "\t\twriteLoadProgress(5);\n\n"
        "\t\tInitializeGlobalConditions();\n\n"
        "\t\tvector<string> lines = StringUtilities::Split(string(hdDefinition.data(), hdDefinition.data() + hdDefinition.size()), '\\n');\n"
        "\t\tsize_t imgTotal = 0;\n"
        "\t\tfor(const string &l : lines) {\n"
        "\t\t\tif(l.compare(0, 5, \"<img>\") == 0) {\n"
        "\t\t\t\timgTotal++;\n"
        "\t\t\t}\n"
        "\t\t}\n"
        "\t\tsize_t imgDone = 0;\n"
        "\t\tsize_t totalLines = lines.size();\n"
        "\t\twriteLoadProgress(8);\n\n"
        "\t\tfor(size_t lineIdx = 0; lineIdx < totalLines; lineIdx++) {\n"
        "\t\t\tstring lineContent = lines[lineIdx];\n"
        "\t\t\tif((lineIdx & 2047) == 0 && totalLines > 0 && imgDone >= imgTotal) {\n"
        "\t\t\t\twriteLoadProgress(70 + (int)((lineIdx * 25ULL) / totalLines));\n"
        "\t\t\t}"
    )
    src = rep(src, old_load_head, new_load_head, "HdPackLoader.cpp")

    old_img_block = (
        "\t\t\t\tif(!ProcessImgTag(lineContent)) {\n"
        "\t\t\t\t\treturn false;\n"
        "\t\t\t\t}"
    )
    new_img_block = (
        "\t\t\t\tif(!ProcessImgTag(lineContent)) {\n"
        "\t\t\t\t\treturn false;\n"
        "\t\t\t\t}\n"
        "\t\t\t\timgDone++;\n"
        "\t\t\t\tif(imgTotal > 0) {\n"
        "\t\t\t\t\twriteLoadProgress(8 + (int)((imgDone * 62ULL) / imgTotal));\n"
        "\t\t\t\t}"
    )
    src = rep(src, old_img_block, new_img_block, "HdPackLoader.cpp")

    old_end = (
        "\t\tLoadCustomPalette();\n"
        "\t\tInitializeHdPack();\n\n"
        "\t\treturn true;"
    )
    new_end = (
        "\t\twriteLoadProgress(95);\n"
        "\t\tLoadCustomPalette();\n"
        "\t\tInitializeHdPack();\n"
        "\t\twriteLoadProgress(99);\n\n"
        "\t\treturn true;"
    )
    src = rep(src, old_end, new_end, "HdPackLoader.cpp")

    path.write_text(src, encoding="utf-8")
    print(f"[PATCH] OK -> {path}")


def main() -> None:
    libretro_path = pathlib.Path(sys.argv[1])
    patch_libretro_cpp(libretro_path)

    hdpack_path = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else libretro_path.resolve().parent.parent / "Core" / "HdPackLoader.cpp"
    if not hdpack_path.exists():
        raise SystemExit(f"[PATCH] HdPackLoader.cpp not found at {hdpack_path}")
    patch_hdpack_loader(hdpack_path)


if __name__ == "__main__":
    main()
