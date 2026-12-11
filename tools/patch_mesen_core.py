#!/usr/bin/env python3
"""Patch Mesen libretro core for LibretroDroid compatibility, speed, and load progress.

1. Libretro/libretro.cpp: LibretroDroid calls retro_set_video_refresh/audio/input
   BEFORE retro_init(), where Mesen dereferences _console/_keyManager -> SIGSEGV.
2. Core/HdPackLoader.cpp:
   - Write atomic load percentage (0..99) to .load_progress inside the HD Pack folder.
   - Replace O(N*M) linear condition name scan with O(1) unordered_map lookup.
   - Decode PNG images in parallel across worker threads when loading from loose files.
   - Reuse token buffers and reserve containers to avoid millions of reallocations.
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
        "#include <atomic>\n#include <cstdio>\n#include <mutex>\n#include <thread>\n#include <unordered_map>",
        "HdPackLoader.cpp",
    )

    old_load_body = (
        "\tstring currentLine;\n"
        "\ttry {\n"
        "\t\tvector<uint8_t> hdDefinition;\n"
        "\t\tif(!LoadFile(\"hires.txt\", hdDefinition)) {\n"
        "\t\t\treturn false;\n"
        "\t\t}\n\n"
        "\t\tInitializeGlobalConditions();\n\n"
        "\t\tfor(string lineContent : StringUtilities::Split(string(hdDefinition.data(), hdDefinition.data() + hdDefinition.size()), '\\n')) {\n"
        "\t\t\tif(lineContent.empty()) {\n"
        "\t\t\t\tcontinue;\n"
        "\t\t\t}\n\n"
        "\t\t\tif(lineContent[lineContent.size() - 1] == '\\r') {\n"
        "\t\t\t\tlineContent = lineContent.substr(0, lineContent.size() - 1);\n"
        "\t\t\t}\n"
        "\t\t\tcurrentLine = lineContent;\t\t\t\n\n"
        "\t\t\tvector<HdPackCondition*> conditions;\n"
        "\t\t\tif(lineContent.substr(0, 1) == \"[\") {\n"
        "\t\t\t\tsize_t endOfCondition = lineContent.find_first_of(']', 1);\n"
        "\t\t\t\tconditions = ParseConditionString(lineContent.substr(1, endOfCondition - 1), _data->Conditions);\n"
        "\t\t\t\tlineContent = lineContent.substr(endOfCondition + 1);\n"
        "\t\t\t}\n\n"
        "\t\t\tvector<string> tokens;\n"
        "\t\t\tif(lineContent.substr(0, 5) == \"<ver>\") {\n"
        "\t\t\t\t_data->Version = stoi(lineContent.substr(5));\n"
        "\t\t\t\tif(_data->Version > HdNesPack::CurrentVersion)\n"
        "\t\t\t\t\treturn false;\n"
        "\t\t\t} else if(lineContent.substr(0, 7) == \"<scale>\") {\n"
        "\t\t\t\tlineContent = lineContent.substr(7);\n"
        "\t\t\t\t_data->Scale = std::stoi(lineContent);\n"
        "\t\t\t} else if(lineContent.substr(0, 10) == \"<overscan>\") {\n"
        "\t\t\t\ttokens = StringUtilities::Split(lineContent.substr(10), ',');\n"
        "\t\t\t\tProcessOverscanTag(tokens);\n"
        "\t\t\t} else if(lineContent.substr(0, 5) == \"<img>\") {\n"
        "\t\t\t\tlineContent = lineContent.substr(5);\n"
        "\t\t\t\tconvertPathToNative(lineContent);\n"
        "\t\t\t\tif(!ProcessImgTag(lineContent)) {\n"
        "\t\t\t\t\treturn false;\n"
        "\t\t\t\t}\n"
        "\t\t\t} else if(lineContent.substr(0, 7) == \"<patch>\") {\n"
        "\t\t\t\ttokens = StringUtilities::Split(lineContent.substr(7), ',');\n"
        "\t\t\t\tconvertPathToNativeVector(tokens, 0);\n"
        "\t\t\t\tProcessPatchTag(tokens);\n"
        "\t\t\t} else if(lineContent.substr(0, 12) == \"<background>\") {\n"
        "\t\t\t\ttokens = StringUtilities::Split(lineContent.substr(12), ',');\n"
        "\t\t\t\tconvertPathToNativeVector(tokens, 0);\n"
        "\t\t\t\tProcessBackgroundTag(tokens, conditions);\n"
        "\t\t\t} else if(lineContent.substr(0, 11) == \"<condition>\") {\n"
        "\t\t\t\ttokens = StringUtilities::Split(lineContent.substr(11), ',');\n"
        "\t\t\t\tProcessConditionTag(tokens, false);\n"
        "\t\t\t\tProcessConditionTag(tokens, true);\n"
        "\t\t\t} else if(lineContent.substr(0, 6) == \"<tile>\") {\n"
        "\t\t\t\ttokens = StringUtilities::Split(lineContent.substr(6), ',');\n"
        "\t\t\t\tProcessTileTag(tokens, conditions);\n"
        "\t\t\t} else if(lineContent.substr(0, 9) == \"<options>\") {\n"
        "\t\t\t\ttokens = StringUtilities::Split(lineContent.substr(9), ',');\n"
        "\t\t\t\tProcessOptionTag(tokens);\n"
        "\t\t\t} else if(lineContent.substr(0, 5) == \"<bgm>\") {\n"
        "\t\t\t\ttokens = StringUtilities::Split(lineContent.substr(5), ',');\n"
        "\t\t\t\tconvertPathToNativeVector(tokens, 2);\n"
        "\t\t\t\tProcessBgmTag(tokens);\n"
        "\t\t\t} else if(lineContent.substr(0, 5) == \"<sfx>\") {\n"
        "\t\t\t\ttokens = StringUtilities::Split(lineContent.substr(5), ',');\n"
        "\t\t\t\tconvertPathToNativeVector(tokens, 2);\n"
        "\t\t\t\tProcessSfxTag(tokens);\n"
        "\t\t\t}\n"
        "\t\t}\n\n"
        "\t\tLoadCustomPalette();\n"
        "\t\tInitializeHdPack();\n\n"
        "\t\treturn true;"
    )

    new_load_body = (
        "\tstring currentLine;\n"
        "\tint lastProgressPct = -1;\n"
        "\tstd::mutex progressMutex;\n"
        "\tauto writeLoadProgress = [&](int pct) {\n"
        "\t\tstd::lock_guard<std::mutex> lock(progressMutex);\n"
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
        "\tauto splitInto = [](const string &input, size_t start, char delimiter, vector<string> &result) {\n"
        "\t\tresult.clear();\n"
        "\t\tsize_t index = start;\n"
        "\t\tsize_t lastIndex = start;\n"
        "\t\twhile((index = input.find(delimiter, index)) != string::npos) {\n"
        "\t\t\tresult.emplace_back(input, lastIndex, index - lastIndex);\n"
        "\t\t\tindex++;\n"
        "\t\t\tlastIndex = index;\n"
        "\t\t}\n"
        "\t\tresult.emplace_back(input, lastIndex, string::npos);\n"
        "\t};\n"
        "\ttry {\n"
        "\t\twriteLoadProgress(2);\n"
        "\t\tvector<uint8_t> hdDefinition;\n"
        "\t\tif(!LoadFile(\"hires.txt\", hdDefinition)) {\n"
        "\t\t\treturn false;\n"
        "\t\t}\n"
        "\t\twriteLoadProgress(5);\n\n"
        "\t\tInitializeGlobalConditions();\n"
        "\t\tunordered_map<string, HdPackCondition*> conditionMap;\n"
        "\t\tfor(unique_ptr<HdPackCondition> &cond : _data->Conditions) {\n"
        "\t\t\tconditionMap[cond->Name] = cond.get();\n"
        "\t\t}\n\n"
        "\t\tvector<string> lines;\n"
        "\t\tlines.reserve(800000);\n"
        "\t\t{\n"
        "\t\t\tconst char* raw = (const char*)hdDefinition.data();\n"
        "\t\t\tsize_t len = hdDefinition.size();\n"
        "\t\t\tsize_t last = 0;\n"
        "\t\t\tfor(size_t i = 0; i < len; i++) {\n"
        "\t\t\t\tif(raw[i] == '\\n') {\n"
        "\t\t\t\t\tsize_t end = (i > last && raw[i - 1] == '\\r') ? (i - 1) : i;\n"
        "\t\t\t\t\tlines.emplace_back(raw + last, end - last);\n"
        "\t\t\t\t\tlast = i + 1;\n"
        "\t\t\t\t}\n"
        "\t\t\t}\n"
        "\t\t\tif(last <= len) {\n"
        "\t\t\t\tsize_t end = (len > last && raw[len - 1] == '\\r') ? (len - 1) : len;\n"
        "\t\t\t\tlines.emplace_back(raw + last, end - last);\n"
        "\t\t\t}\n"
        "\t\t}\n"
        "\t\tvector<uint8_t>().swap(hdDefinition);\n"
        "\t\twriteLoadProgress(8);\n\n"
        "\t\tvector<string> imgPaths;\n"
        "\t\tsize_t tileCount = 0;\n"
        "\t\tsize_t condCount = 0;\n"
        "\t\tfor(const string &l : lines) {\n"
        "\t\t\tif(l.compare(0, 5, \"<img>\") == 0) {\n"
        "\t\t\t\tstring p = l.substr(5);\n"
        "\t\t\t\tconvertPathToNative(p);\n"
        "\t\t\t\timgPaths.push_back(std::move(p));\n"
        "\t\t\t} else if(l.find(\"<tile>\") != string::npos) {\n"
        "\t\t\t\ttileCount++;\n"
        "\t\t\t} else if(l.compare(0, 11, \"<condition>\") == 0) {\n"
        "\t\t\t\tcondCount++;\n"
        "\t\t\t}\n"
        "\t\t}\n"
        "\t\tif(tileCount > 0) _data->Tiles.reserve(tileCount);\n"
        "\t\tif(condCount > 0) {\n"
        "\t\t\t_data->Conditions.reserve(_data->Conditions.size() + condCount * 2);\n"
        "\t\t\tconditionMap.reserve(_data->Conditions.size() + condCount * 2);\n"
        "\t\t}\n\n"
        "\t\tsize_t imgTotal = imgPaths.size();\n"
        "\t\tvector<HdPackBitmapInfo> preloadedBitmaps;\n"
        "\t\tif(!_loadFromZip && imgTotal > 0) {\n"
        "\t\t\tpreloadedBitmaps.resize(imgTotal);\n"
        "\t\t\tvector<uint8_t> okFlags(imgTotal, 0);\n"
        "\t\t\tstd::atomic<size_t> nextIdx(0);\n"
        "\t\t\tstd::atomic<size_t> doneCount(0);\n"
        "\t\t\tunsigned numThreads = std::thread::hardware_concurrency();\n"
        "\t\t\tif(numThreads < 2) numThreads = 2;\n"
        "\t\t\tif(numThreads > 8) numThreads = 8;\n"
        "\t\t\tif(numThreads > imgTotal) numThreads = (unsigned)imgTotal;\n\n"
        "\t\t\tauto worker = [&]() {\n"
        "\t\t\t\tvector<uint8_t> fileData;\n"
        "\t\t\t\tvector<uint8_t> pixelData;\n"
        "\t\t\t\ttry {\n"
        "\t\t\t\t\twhile(true) {\n"
        "\t\t\t\t\t\tsize_t idx = nextIdx.fetch_add(1);\n"
        "\t\t\t\t\t\tif(idx >= imgTotal) break;\n\n"
        "\t\t\t\t\t\tstring fullPath = FolderUtilities::CombinePath(_hdPackFolder, imgPaths[idx]);\n"
        "\t\t\t\t\t\tifstream file(fullPath, ios::in | ios::binary);\n"
        "\t\t\t\t\t\tif(!file.good()) continue;\n"
        "\t\t\t\t\t\tfile.seekg(0, ios::end);\n"
        "\t\t\t\t\t\tstd::streamoff fileSize = file.tellg();\n"
        "\t\t\t\t\t\tif(fileSize <= 0) continue;\n"
        "\t\t\t\t\t\tfile.seekg(0, ios::beg);\n"
        "\t\t\t\t\t\tfileData.resize((size_t)fileSize);\n"
        "\t\t\t\t\t\tfile.read((char*)fileData.data(), fileSize);\n"
        "\t\t\t\t\t\tfile.close();\n\n"
        "\t\t\t\t\t\tHdPackBitmapInfo &bmp = preloadedBitmaps[idx];\n"
        "\t\t\t\t\t\tif(PNGHelper::ReadPNG(fileData, pixelData, bmp.Width, bmp.Height)) {\n"
        "\t\t\t\t\t\t\tbmp.PixelData.resize(pixelData.size() / 4);\n"
        "\t\t\t\t\t\t\tmemcpy(bmp.PixelData.data(), pixelData.data(), bmp.PixelData.size() * sizeof(bmp.PixelData[0]));\n"
        "\t\t\t\t\t\t\tPremultiplyAlpha(bmp.PixelData);\n"
        "\t\t\t\t\t\t\tokFlags[idx] = 1;\n"
        "\t\t\t\t\t\t}\n"
        "\t\t\t\t\t\tsize_t done = doneCount.fetch_add(1) + 1;\n"
        "\t\t\t\t\t\twriteLoadProgress(8 + (int)((done * 62ULL) / imgTotal));\n"
        "\t\t\t\t\t}\n"
        "\t\t\t\t} catch(...) {\n"
        "\t\t\t\t}\n"
        "\t\t\t};\n\n"
        "\t\t\tvector<std::thread> workers;\n"
        "\t\t\tworkers.reserve(numThreads);\n"
        "\t\t\tfor(unsigned t = 0; t < numThreads; t++) {\n"
        "\t\t\t\tworkers.emplace_back(worker);\n"
        "\t\t\t}\n"
        "\t\t\tfor(std::thread &th : workers) {\n"
        "\t\t\t\tth.join();\n"
        "\t\t\t}\n"
        "\t\t\tfor(size_t i = 0; i < imgTotal; i++) {\n"
        "\t\t\t\tif(!okFlags[i]) {\n"
        "\t\t\t\t\treturn false;\n"
        "\t\t\t\t}\n"
        "\t\t\t}\n"
        "\t\t}\n\n"
        "\t\tsize_t imgDone = 0;\n"
        "\t\tsize_t totalLines = lines.size();\n"
        "\t\tvector<string> tokens;\n"
        "\t\ttokens.reserve(16);\n"
        "\t\tvector<HdPackCondition*> conditions;\n"
        "\t\tconditions.reserve(8);\n\n"
        "\t\tfor(size_t lineIdx = 0; lineIdx < totalLines; lineIdx++) {\n"
        "\t\t\tstring &lineContent = lines[lineIdx];\n"
        "\t\t\tif((lineIdx & 2047) == 0 && totalLines > 0 && imgDone >= imgTotal) {\n"
        "\t\t\t\twriteLoadProgress(70 + (int)((lineIdx * 25ULL) / totalLines));\n"
        "\t\t\t}\n"
        "\t\t\tif(lineContent.empty()) {\n"
        "\t\t\t\tcontinue;\n"
        "\t\t\t}\n\n"
        "\t\t\tif(lineContent[lineContent.size() - 1] == '\\r') {\n"
        "\t\t\t\tlineContent.pop_back();\n"
        "\t\t\t\tif(lineContent.empty()) continue;\n"
        "\t\t\t}\n"
        "\t\t\tcurrentLine = lineContent;\n\n"
        "\t\t\tconditions.clear();\n"
        "\t\t\tsize_t tagStart = 0;\n"
        "\t\t\tif(lineContent[0] == '[') {\n"
        "\t\t\t\tsize_t endOfCondition = lineContent.find(']', 1);\n"
        "\t\t\t\tif(endOfCondition != string::npos) {\n"
        "\t\t\t\t\tsize_t pos = 1;\n"
        "\t\t\t\t\twhile(pos < endOfCondition) {\n"
        "\t\t\t\t\t\tsize_t amp = lineContent.find('&', pos);\n"
        "\t\t\t\t\t\tif(amp == string::npos || amp > endOfCondition) amp = endOfCondition;\n"
        "\t\t\t\t\t\tsize_t end = amp;\n"
        "\t\t\t\t\t\twhile(end > pos && (lineContent[end - 1] == ' ' || lineContent[end - 1] == '\\t' || lineContent[end - 1] == '\\r' || lineContent[end - 1] == '\\n')) {\n"
        "\t\t\t\t\t\t\tend--;\n"
        "\t\t\t\t\t\t}\n"
        "\t\t\t\t\t\tauto condIt = conditionMap.find(lineContent.substr(pos, end - pos));\n"
        "\t\t\t\t\t\tif(condIt != conditionMap.end()) {\n"
        "\t\t\t\t\t\t\tconditions.push_back(condIt->second);\n"
        "\t\t\t\t\t\t}\n"
        "\t\t\t\t\t\tpos = amp + 1;\n"
        "\t\t\t\t\t}\n"
        "\t\t\t\t\ttagStart = endOfCondition + 1;\n"
        "\t\t\t\t}\n"
        "\t\t\t}\n\n"
        "\t\t\tif(lineContent.compare(tagStart, 5, \"<ver>\") == 0) {\n"
        "\t\t\t\t_data->Version = stoi(lineContent.substr(tagStart + 5));\n"
        "\t\t\t\tif(_data->Version > HdNesPack::CurrentVersion)\n"
        "\t\t\t\t\treturn false;\n"
        "\t\t\t} else if(lineContent.compare(tagStart, 7, \"<scale>\") == 0) {\n"
        "\t\t\t\t_data->Scale = std::stoi(lineContent.substr(tagStart + 7));\n"
        "\t\t\t} else if(lineContent.compare(tagStart, 10, \"<overscan>\") == 0) {\n"
        "\t\t\t\tsplitInto(lineContent, tagStart + 10, ',', tokens);\n"
        "\t\t\t\tProcessOverscanTag(tokens);\n"
        "\t\t\t} else if(lineContent.compare(tagStart, 5, \"<img>\") == 0) {\n"
        "\t\t\t\tif(!preloadedBitmaps.empty()) {\n"
        "\t\t\t\t\t_hdNesBitmaps.push_back(std::move(preloadedBitmaps[imgDone]));\n"
        "\t\t\t\t} else {\n"
        "\t\t\t\t\tstring imgPath = lineContent.substr(tagStart + 5);\n"
        "\t\t\t\t\tconvertPathToNative(imgPath);\n"
        "\t\t\t\t\tif(!ProcessImgTag(imgPath)) {\n"
        "\t\t\t\t\t\treturn false;\n"
        "\t\t\t\t\t}\n"
        "\t\t\t\t}\n"
        "\t\t\t\timgDone++;\n"
        "\t\t\t\tif(imgTotal > 0 && preloadedBitmaps.empty()) {\n"
        "\t\t\t\t\twriteLoadProgress(8 + (int)((imgDone * 62ULL) / imgTotal));\n"
        "\t\t\t\t}\n"
        "\t\t\t} else if(lineContent.compare(tagStart, 7, \"<patch>\") == 0) {\n"
        "\t\t\t\tsplitInto(lineContent, tagStart + 7, ',', tokens);\n"
        "\t\t\t\tconvertPathToNativeVector(tokens, 0);\n"
        "\t\t\t\tProcessPatchTag(tokens);\n"
        "\t\t\t} else if(lineContent.compare(tagStart, 12, \"<background>\") == 0) {\n"
        "\t\t\t\tsplitInto(lineContent, tagStart + 12, ',', tokens);\n"
        "\t\t\t\tconvertPathToNativeVector(tokens, 0);\n"
        "\t\t\t\tProcessBackgroundTag(tokens, conditions);\n"
        "\t\t\t} else if(lineContent.compare(tagStart, 11, \"<condition>\") == 0) {\n"
        "\t\t\t\tsplitInto(lineContent, tagStart + 11, ',', tokens);\n"
        "\t\t\t\tsize_t prevCondCount = _data->Conditions.size();\n"
        "\t\t\t\tProcessConditionTag(tokens, false);\n"
        "\t\t\t\tProcessConditionTag(tokens, true);\n"
        "\t\t\t\tfor(size_t ci = prevCondCount; ci < _data->Conditions.size(); ci++) {\n"
        "\t\t\t\t\tconditionMap[_data->Conditions[ci]->Name] = _data->Conditions[ci].get();\n"
        "\t\t\t\t}\n"
        "\t\t\t} else if(lineContent.compare(tagStart, 6, \"<tile>\") == 0) {\n"
        "\t\t\t\tsplitInto(lineContent, tagStart + 6, ',', tokens);\n"
        "\t\t\t\tProcessTileTag(tokens, conditions);\n"
        "\t\t\t} else if(lineContent.compare(tagStart, 9, \"<options>\") == 0) {\n"
        "\t\t\t\tsplitInto(lineContent, tagStart + 9, ',', tokens);\n"
        "\t\t\t\tProcessOptionTag(tokens);\n"
        "\t\t\t} else if(lineContent.compare(tagStart, 5, \"<bgm>\") == 0) {\n"
        "\t\t\t\tsplitInto(lineContent, tagStart + 5, ',', tokens);\n"
        "\t\t\t\tconvertPathToNativeVector(tokens, 2);\n"
        "\t\t\t\tProcessBgmTag(tokens);\n"
        "\t\t\t} else if(lineContent.compare(tagStart, 5, \"<sfx>\") == 0) {\n"
        "\t\t\t\tsplitInto(lineContent, tagStart + 5, ',', tokens);\n"
        "\t\t\t\tconvertPathToNativeVector(tokens, 2);\n"
        "\t\t\t\tProcessSfxTag(tokens);\n"
        "\t\t\t}\n"
        "\t\t}\n\n"
        "\t\tvector<string>().swap(lines);\n"
        "\t\tvector<HdPackBitmapInfo>().swap(preloadedBitmaps);\n\n"
        "\t\twriteLoadProgress(95);\n"
        "\t\tLoadCustomPalette();\n"
        "\t\tInitializeHdPack();\n"
        "\t\twriteLoadProgress(99);\n\n"
        "\t\treturn true;"
    )
    src = rep(src, old_load_body, new_load_body, "HdPackLoader.cpp")

    old_init = (
        "void HdPackLoader::InitializeHdPack()\n"
        "{\n"
        "\tfor(unique_ptr<HdPackTileInfo> &tileInfo : _data->Tiles) {\n"
        "\t\tauto tiles = _data->TileByKey.find(tileInfo->GetKey(false));\n"
        "\t\tif(tiles == _data->TileByKey.end()) {\n"
        "\t\t\t_data->TileByKey[tileInfo->GetKey(false)] = vector<HdPackTileInfo*>();\n"
        "\t\t}\n"
        "\t\t_data->TileByKey[tileInfo->GetKey(false)].push_back(tileInfo.get());\n\n"
        "\t\tif(tileInfo->DefaultTile) {\n"
        "\t\t\tauto tiles = _data->TileByKey.find(tileInfo->GetKey(true));\n"
        "\t\t\tif(tiles == _data->TileByKey.end()) {\n"
        "\t\t\t\t_data->TileByKey[tileInfo->GetKey(true)] = vector<HdPackTileInfo*>();\n"
        "\t\t\t}\n"
        "\t\t\t_data->TileByKey[tileInfo->GetKey(true)].push_back(tileInfo.get());\n"
        "\t\t}\n"
        "\t}\n"
        "}"
    )
    new_init = (
        "void HdPackLoader::InitializeHdPack()\n"
        "{\n"
        "\t_data->TileByKey.reserve(_data->Tiles.size());\n"
        "\tfor(unique_ptr<HdPackTileInfo> &tileInfo : _data->Tiles) {\n"
        "\t\t_data->TileByKey[tileInfo->GetKey(false)].push_back(tileInfo.get());\n\n"
        "\t\tif(tileInfo->DefaultTile) {\n"
        "\t\t\t_data->TileByKey[tileInfo->GetKey(true)].push_back(tileInfo.get());\n"
        "\t\t}\n"
        "\t}\n"
        "}"
    )
    src = rep(src, old_init, new_init, "HdPackLoader.cpp")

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
