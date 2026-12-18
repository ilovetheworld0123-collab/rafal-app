import glob, json, os, shutil, webbrowser, threading, tempfile, socket, urllib.request, urllib.error

from http.server import HTTPServer, SimpleHTTPRequestHandler


SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
MODEL_DIR = SCRIPT_DIR
ROOT_DIR = os.path.dirname(SCRIPT_DIR)
CHAT_LOG_PATH = os.path.join(ROOT_DIR, "chat_logs.json")


pmx_list = glob.glob(os.path.join(MODEL_DIR, "*_mixamo.pmx"))

char_pmx = [p for p in pmx_list if "rafal" in p.lower() or "ラファウ" in p]
model_file = os.path.basename(char_pmx[0] if char_pmx else pmx_list[0]) if pmx_list else None



if not model_file:

    print("エラー: *_mixamo.pmx が見つかりません")

    exit(1)



motions = [
    {"name": os.path.splitext(os.path.basename(path))[0], "file": os.path.basename(path)}
    for path in sorted(glob.glob(os.path.join(MODEL_DIR, "*.fbx")))
]



saved_settings = {}

if os.path.exists(os.path.join(MODEL_DIR, "motion_settings.json")):

    with open(os.path.join(MODEL_DIR, "motion_settings.json"), "r", encoding="utf-8") as f:

        saved_settings = json.load(f)



saved_view_settings = {}

if os.path.exists(os.path.join(MODEL_DIR, "app_settings.json")):

    with open(os.path.join(MODEL_DIR, "app_settings.json"), "r", encoding="utf-8") as f:

        saved_view_settings = json.load(f)



saved_memories = []

if os.path.exists(os.path.join(MODEL_DIR, "memories.json")):

    try:

        with open(os.path.join(MODEL_DIR, "memories.json"), "r", encoding="utf-8") as f:

            data = json.load(f)

            if isinstance(data, list):

                saved_memories = data

    except Exception:

        saved_memories = []



saved_chat_logs = []
if os.path.exists(CHAT_LOG_PATH) or os.path.exists(os.path.join(MODEL_DIR, "chat_logs.json")):

    try:

        chat_log_path = CHAT_LOG_PATH if os.path.exists(CHAT_LOG_PATH) else os.path.join(MODEL_DIR, "chat_logs.json")
        with open(chat_log_path, "r", encoding="utf-8") as f:

            data = json.load(f)

            if isinstance(data, list):

                saved_chat_logs = data[-1000:]

    except Exception:
        saved_chat_logs = []

saved_research_docs = []
if os.path.exists(os.path.join(MODEL_DIR, "docs.json")):
    try:
        with open(os.path.join(MODEL_DIR, "docs.json"), "r", encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(data, list):
                saved_research_docs = data[-200:]
    except (OSError, json.JSONDecodeError) as ex:
        print(f"資料カードの読み込みに失敗しました: {ex}")



def load_server_api_keys():

    keys = []

    env_key = os.environ.get("GEMINI_API_KEY", "").strip()

    if env_key:

        for part in env_key.split(","):

            if part.strip():

                keys.append(part.strip())

    for candidate in (os.path.join(MODEL_DIR, "api_key.txt"), os.path.join(ROOT_DIR, "api_key.txt")):

        if os.path.exists(candidate):

            with open(candidate, "r", encoding="utf-8") as f:

                for line in f:

                    k = line.strip()

                    if k and k not in keys:

                        keys.append(k)

    return keys[:3]



SERVER_API_KEYS = load_server_api_keys()

def load_exa_api_key():
    key = os.environ.get("EXA_API_KEY", "").strip()
    if key:
        return key
    for candidate in (os.path.join(MODEL_DIR, "exa_api_key.txt"), os.path.join(ROOT_DIR, "exa_api_key.txt")):
        if os.path.exists(candidate):
            with open(candidate, "r", encoding="utf-8") as f:
                for line in f:
                    value = line.strip()
                    if value:
                        return value
    return ""


EXA_API_KEY = load_exa_api_key()

def load_fish_api_key():
    key = os.environ.get("FISH_API_KEY", "").strip()
    if key:
        return key
    for candidate in (os.path.join(MODEL_DIR, "fish_api_key.txt"), os.path.join(ROOT_DIR, "fish_api_key.txt")):
        if os.path.exists(candidate):
            with open(candidate, "r", encoding="utf-8") as f:
                for line in f:
                    value = line.strip()
                    if value:
                        return value
    return ""


FISH_API_KEY = load_fish_api_key()

root_bg_path = os.path.join(ROOT_DIR, "bg.png")
model_bg_path = os.path.join(MODEL_DIR, "bg.png")
bg_path = os.path.relpath(root_bg_path if os.path.exists(root_bg_path) else model_bg_path, MODEL_DIR).replace(os.sep, "/") if os.path.exists(root_bg_path) or os.path.exists(model_bg_path) else ""

# app.html is served from MODEL_DIR; index.html is served from ROOT_DIR.
# Prefer the model-local asset folder when both locations exist.
model_background_directory = os.path.join(MODEL_DIR, "backgrounds")
root_background_directory = os.path.join(ROOT_DIR, "backgrounds")
if os.path.isdir(model_background_directory):
    background_asset_directory = model_background_directory
    bg_image_directory = "./backgrounds/"
elif os.path.isdir(root_background_directory):
    background_asset_directory = root_background_directory
    bg_image_directory = "../backgrounds/"
else:
    background_asset_directory = model_background_directory
    bg_image_directory = "./backgrounds/"

try:
    bg_available_bases = sorted({
        os.path.splitext(filename)[0]
        for filename in os.listdir(background_asset_directory)
        if os.path.isfile(os.path.join(background_asset_directory, filename))
        and os.path.splitext(filename)[1].lower() in (".webp", ".jpg", ".jpeg", ".png", ".avif")
    })
except OSError as ex:
    print(f"背景フォルダーを確認できませんでした: {ex}")
    bg_available_bases = []



html = r'''<!DOCTYPE html>

<html lang="ja">

<head>

<meta charset="UTF-8">

<meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no, viewport-fit=cover">

<meta name="mobile-web-app-capable" content="yes">

<meta name="apple-mobile-web-app-capable" content="yes">

<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">

<title>Rafal Companion</title>

<style>

  * { box-sizing: border-box; -webkit-tap-highlight-color: transparent; }

  html, body {

    margin: 0; padding: 0;

    width: 100%; height: 100dvh;

    overflow: hidden;

    background: #0d1017;

    display: flex; align-items: center; justify-content: center;

    font-family: -apple-system, BlinkMacSystemFont, "Hiragino Sans", "Hiragino Kaku Gothic ProN", sans-serif;

    color: #f0f4f8;

  }



  #game-frame {

    position: relative;

    --keyboard-offset: 0px;

    width: 100%;

    height: 100dvh;

    max-width: 100%;

    border-radius: 0;

    border: none;

    overflow: hidden;

    background-color: #161b28;

    box-shadow: 0 0 40px rgba(0, 0, 0, 0.85);

  }

  @media (min-width: 520px) {

    #game-frame {

      height: 96dvh;

      max-width: calc(96dvh * (9 / 19.5));

      border-radius: 36px;

      border: 2px solid rgba(255, 255, 255, 0.14);

    }

  }

  #bg-layer {

    position: absolute; inset: 0;

    background-image: __BG_CSS__;

    background-size: auto 104%;

    background-position: 46% center;

    background-repeat: no-repeat;

    z-index: 1;

    transition: background-position 0.1s ease-out, background-size 0.1s ease-out, filter 1.5s ease;
  }

  .scene-ambience-layer {
    position: absolute;
    inset: 0;
    z-index: 2;
    pointer-events: none;
    opacity: 0;
    background-size: cover;
    background-position: center;
    mix-blend-mode: normal;
    transition: opacity 1.25s ease;
  }

  .visually-hidden-image-input {
    position: absolute;
    width: 1px;
    height: 1px;
    margin: -1px;
    overflow: hidden;
    clip: rect(0, 0, 0, 0);
    clip-path: inset(50%);
    white-space: nowrap;
    border: 0;
  }



  #time-tint {

    position: absolute; inset: 0;

    pointer-events: none;

    z-index: 2;

    transition: background 1.5s ease;

  }



  #vignette {

    position: absolute; inset: 0;

    background: linear-gradient(

      180deg,

      rgba(12, 16, 26, 0.12) 0%,

      rgba(12, 16, 26, 0.0) 28%,

      rgba(12, 16, 26, 0.05) 62%,

      rgba(10, 13, 22, 0.78) 100%

    );

    pointer-events: none;

    z-index: 3;

  }



  #climax-blackout {

    position: absolute;

    inset: 0;

    background: #000;

    opacity: 0;

    pointer-events: none;

    z-index: 40;

    transition: opacity 0.35s ease;

  }



  #loading-overlay {

    position: absolute;

    inset: 0;

    z-index: 100;

    background: radial-gradient(circle at 50% 42%, #1d2538 0%, #0d1017 78%);

    display: flex;

    flex-direction: column;

    align-items: center;

    justify-content: center;

    gap: 14px;

    color: #e2e8f0;

    transition: opacity 0.45s ease, visibility 0.45s ease;

  }

  #loading-overlay.hidden {

    opacity: 0;

    visibility: hidden;

    pointer-events: none;

  }

  .loading-spinner {

    width: 38px;

    height: 38px;

    border: 3px solid rgba(144, 205, 244, 0.22);

    border-top-color: #90cdf4;

    border-radius: 50%;

    animation: loadingSpin 0.9s linear infinite;

  }

  @keyframes loadingSpin {

    to { transform: rotate(360deg); }

  }

  .loading-title {

    font-size: 15px;

    font-weight: 700;

    letter-spacing: 0.08em;

    color: #f7fafc;

  }

  .loading-sub {

    font-size: 11.5px;

    color: #a0aec0;

  }



  #canvas-container {

    position: absolute; inset: 0;

    width: 100%; height: 100%;

    z-index: 4;

    touch-action: none;

  }

  #canvas-container canvas {

    width: 100% !important;

    height: 100% !important;

    display: block;

  }



  #blush-overlay {

    position: absolute; inset: 0;

    pointer-events: none;

    z-index: 5;

  }

  #touch-effect-canvas {

    position: absolute;

    inset: 0;

    width: 100%;

    height: 100%;

    z-index: 12;

    pointer-events: none;

  }

  .cheek-blush {

    position: absolute;

    transform: translate(-50%, -50%) scaleY(0.60);

    border-radius: 50%;

    background: radial-gradient(

      circle,

      rgba(255, 95, 118, 0.34) 0%,

      rgba(255, 115, 136, 0.16) 48%,

      rgba(255, 130, 150, 0.0) 78%

    );

    filter: blur(6px);

    mix-blend-mode: normal;

    opacity: 0;

    pointer-events: none;

    transition: filter 1.2s ease;

  }



  #err-banner {

    position: absolute;

    top: 56px; left: 12px; right: 12px;

    z-index: 110;

    background: rgba(180, 30, 30, 0.92);

    color: #fff;

    padding: 10px 12px;

    border-radius: 12px;

    font-size: 11px;

    line-height: 1.5;

    display: none;

    word-break: break-all;

  }



  #hitbox-overlay {

    position: absolute; inset: 0;

    pointer-events: none;

    z-index: 14;

    display: none;

  }

  #hitbox-overlay.show { display: block; }

  .hb-zone {

    position: absolute;

    transform: translate(-50%, -50%);

    border-radius: 50%;

    display: flex;

    align-items: center;

    justify-content: center;

    font-size: 10px;

    font-weight: 800;

    color: #fff;

    text-shadow: 0 1px 3px rgba(0,0,0,0.85);

    border: 2px dashed rgba(255, 255, 255, 0.9);

    background: rgba(49, 130, 206, 0.32);

    pointer-events: auto;

    cursor: grab;

    user-select: none;

    touch-action: none;

    box-shadow: 0 0 12px rgba(0,0,0,0.4);

  }

  .hb-zone.selected {

    border-style: solid;

    border-color: #fbd38d;

    background: rgba(237, 137, 54, 0.45);

    z-index: 5;

  }



  #clock-badge {

    position: absolute;

    top: calc(env(safe-area-inset-top, 12px) + 10px);

    left: 8px;

    z-index: 20;

    background: rgba(18, 24, 38, 0.84);

    backdrop-filter: blur(10px);

    -webkit-backdrop-filter: blur(10px);

    border: 1px solid rgba(255, 255, 255, 0.18);

    color: #f7fafc;

    padding: 5px 8px;

    border-radius: 18px;

    font-size: 10px;

    font-weight: 600;

    display: flex;

    align-items: center;

    gap: 3px;

    box-shadow: 0 4px 12px rgba(0, 0, 0, 0.3);

    pointer-events: none;

    max-width: 39%;

    white-space: nowrap;

    overflow: hidden;

    text-overflow: ellipsis;

  }

  #top-right-btns {

    position: absolute;

    top: calc(env(safe-area-inset-top, 12px) + 10px);

    right: 8px;

    z-index: 30;

    display: flex;

    gap: 4px;

  }



  .top-pill-btn {

    background: rgba(18, 24, 38, 0.86);

    backdrop-filter: blur(10px);

    -webkit-backdrop-filter: blur(10px);

    border: 1px solid rgba(255, 255, 255, 0.3);

    color: #e2e8f0;

    width: 36px;
    height: 36px;
    padding: 0;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    border-radius: 50%;
    font-size: 15px;

    font-weight: 600;

    cursor: pointer;

    box-shadow: 0 4px 12px rgba(0, 0, 0, 0.35);

    transition: background 0.2s, transform 0.12s;

  }

  .top-pill-btn:active { transform: scale(0.94); }

  .top-pill-btn.active {

    background: #3182ce; border-color: #90cdf4; color: #fff;

  }



  @media (max-width: 519px), (min-width: 520px) and (max-height: 900px) {

    #clock-badge {

      top: calc(env(safe-area-inset-top, 12px) + 8px);

      left: 6px;

      max-width: 32%;

      padding: 4px 6px;

      font-size: 9px;

      gap: 2px;

    }

    #top-right-btns {

      top: calc(env(safe-area-inset-top, 12px) + 8px);

      right: 6px;

      gap: 2px;

    }

    .top-pill-btn {
      width: 31px;
      height: 31px;
      font-size: 13px;

    }

  }



  #bubble-wrap {

    position: absolute;

    /* Dock is a sibling, not a child. Reserve its measured height plus a safe gap. */
    bottom: calc(env(safe-area-inset-bottom, 10px) + var(--companion-dock-height, 64px) + 16px + var(--keyboard-offset, 0px));

    left: 50%;

    transform: translateX(-50%) translateY(8px);

    width: 90%;
    max-height: calc(100% - env(safe-area-inset-top, 12px) - env(safe-area-inset-bottom, 10px) - var(--companion-dock-height, 64px) - 32px - var(--keyboard-offset, 0px));
    overflow-y: auto;
    overscroll-behavior: contain;
    -webkit-overflow-scrolling: touch;

    display: flex;

    flex-direction: column;

    gap: 7px;

    pointer-events: none;

    z-index: 15;

    opacity: 0;

    transition: opacity 0.25s ease, transform 0.25s ease, bottom 0.18s ease-out;

  }

  #bubble-wrap.show {

    opacity: 1;

    transform: translateX(-50%) translateY(0);

    pointer-events: auto;

    cursor: pointer;

  }

  #bubble-wrap.research-only {

    opacity: 1;

    transform: translateX(-50%) translateY(0);

    pointer-events: auto;

  }

  #bubble-wrap.research-only #bubble { display: none; }

  #bubble {
    background: rgba(18, 24, 38, 0.86);

    backdrop-filter: blur(14px);

    -webkit-backdrop-filter: blur(14px);

    color: #f0f4f8;

    padding: 13px 16px;

    border-radius: 20px;

    font-size: 13.5px;

    line-height: 1.65;

    box-shadow: 0 10px 28px rgba(0, 0, 0, 0.42);

    border: 1px solid rgba(190, 210, 235, 0.24);

  }

  #bubble-wrap.keyboard-open #bubble {

    max-height: 19dvh;

    overflow-y: auto;

    padding: 8px 11px;

    font-size: 12px;

    line-height: 1.4;

  }

  #bubble-wrap.agent-output { cursor: default; }

  #bubble-wrap.agent-output #bubble {
    max-height: 42dvh;
    overflow-y: auto;
    cursor: text;
    user-select: text;
    -webkit-user-select: text;
    touch-action: pan-y;
    overscroll-behavior: contain;
  }

  #bubble-wrap.agent-output #speech-text {
    white-space: pre-wrap;
    overflow-wrap: anywhere;
    user-select: text;
    -webkit-user-select: text;
  }

  #speaker-row {

    display: flex; align-items: center; justify-content: space-between;
    flex-wrap: nowrap;
    gap: 5px;
    margin-bottom: 4px;
    writing-mode: horizontal-tb;

  }

  #speaker {

    display: inline-block;

    font-size: 11px;

    font-weight: 700;

    color: #c3e3ff;
    background: rgba(76, 125, 172, 0.22);

    padding: 2px 8px;

    border-radius: 8px;

    letter-spacing: 0.04em;

  }

  #speech-tag {

    flex: 1;

    min-width: 0;

    font-size: 10px;

    color: #aab8ca;

    text-align: right;
    white-space: nowrap;
    writing-mode: horizontal-tb;
    overflow: hidden;
    text-overflow: ellipsis;
    overflow-wrap: normal;
    word-break: keep-all;

  }

  .speech-save-btn {

    flex: 0 0 auto;

    border: 1px solid rgba(214, 158, 46, 0.3);

    border-radius: 7px;

    padding: 2px 6px;

    color: #805b16;

    background: rgba(251, 211, 141, 0.18);

    font: inherit;

    font-size: 9px;

    font-weight: 700;

    cursor: pointer;

  }

  .speech-save-btn[hidden] { display: none; }

  .speech-voice-btn {

    flex: 0 0 auto;

    border: 1px solid rgba(99, 179, 237, 0.35);

    border-radius: 7px;

    padding: 2px 6px;

    color: #2b6cb0;

    background: rgba(99, 179, 237, 0.12);

    font: inherit;

    font-size: 10px;

    cursor: pointer;

  }

  .speech-voice-btn[hidden] { display: none; }

  #speech-actions {

    display: flex;

    gap: 6px;

    margin-top: 8px;

  }

  #speech-actions[hidden] { display: none; }

  .speech-action-btn {

    border: 1px solid rgba(49, 130, 206, 0.28);

    border-radius: 12px;

    padding: 5px 9px;

    background: rgba(49, 130, 206, 0.1);

    color: #2b6cb0;

    font: inherit;

    font-size: 11px;

    font-weight: 700;

    cursor: pointer;

  }

  .speech-action-btn:active { transform: scale(0.96); }

  .speech-action-btn.secondary {

    border-color: rgba(113, 128, 150, 0.22);

    background: rgba(113, 128, 150, 0.08);

    color: #718096;

  }



  .thinking-dots {

    display: inline-flex;

    align-items: center;

    gap: 5px;

    color: #4a5568;

    font-size: 12.5px;

    font-weight: 600;

  }

  .thinking-dots span.dot {

    width: 6px;

    height: 6px;

    border-radius: 50%;

    background: #3182ce;

    display: inline-block;

    animation: dotPulse 1.1s infinite ease-in-out;

  }

  .thinking-dots span.dot:nth-child(2) { animation-delay: 0.18s; }

  .thinking-dots span.dot:nth-child(3) { animation-delay: 0.36s; }

  @keyframes dotPulse {

    0%, 80%, 100% { transform: scale(0.65); opacity: 0.35; }

    40% { transform: scale(1.15); opacity: 1; }

  }



  #companion-dock {

    /* Independent of #bubble-wrap visibility; always anchored to the game frame. */
    position: absolute;

    bottom: calc(env(safe-area-inset-bottom, 10px) + 10px + var(--keyboard-offset, 0px));

    left: 10px;

    right: 10px;

    z-index: 25;
    isolation: isolate;

    display: flex;

    flex-direction: column;

    gap: 6px;

    transition: bottom 0.18s ease-out;

  }



  .topic-chip {

    flex: 0 0 auto;

    background: rgba(255, 255, 255, 0.1);

    border: 1px solid rgba(255, 255, 255, 0.18);

    color: #edf2f7;

    padding: 5px 10px;

    border-radius: 12px;

    font-size: 11px;

    font-weight: 600;

    cursor: pointer;

  }

  .topic-chip:active { transform: scale(0.95); background: rgba(49, 130, 206, 0.55); }



  #chat-input-row {

    display: flex;

    align-items: center;

    gap: 6px;

    background: rgba(16, 21, 34, 0.80);

    backdrop-filter: blur(12px);

    -webkit-backdrop-filter: blur(12px);

    border: 1px solid rgba(255, 255, 255, 0.2);

    border-radius: 18px;

    padding: 5px 6px 5px 8px;

    box-shadow: 0 6px 20px rgba(0, 0, 0, 0.35);

  }



  #chat-input {

    flex: 1;

    min-width: 0;

    background: transparent;

    border: none;

    outline: none;

    color: #f7fafc;

    font-size: 12.5px;

  }

  #chat-input::placeholder { color: #a0aec0; }

  @media (max-width: 519px) {

    #chat-input { font-size: 16px; }

  }



  .dock-icon-btn {

    border: 1px solid rgba(255, 255, 255, 0.18);

    background: rgba(255, 255, 255, 0.12);

    color: #fff;

    border-radius: 13px;

    padding: 6px 9px;

    font-size: 11px;

    font-weight: 700;

    cursor: pointer;

    flex-shrink: 0;

  }

  .dock-icon-btn:active { transform: scale(0.95); }

  .dock-send-btn {

    background: #3182ce;

    border-color: #63b3ed;

  }

  .voice-dialog-btn { min-width: 34px; padding: 6px; }

  .voice-dialog-btn.active {

    background: rgba(155, 44, 44, 0.8);

    border-color: #fc8181;

  }

  #voice-chat-status {

    align-self: flex-start;

    max-width: 100%;

    padding: 4px 8px;

    border-radius: 9px;

    background: rgba(16, 21, 34, 0.82);

    color: #e2e8f0;

    font-size: 10px;

    overflow-wrap: anywhere;
  }

  #chat-image-preview {
    display: flex;
    align-items: center;
    gap: 8px;
    width: fit-content;
    max-width: 100%;
    padding: 5px 8px;
    border: 1px solid rgba(255, 255, 255, 0.2);
    border-radius: 12px;
    background: rgba(16, 21, 34, 0.9);
    color: #e2e8f0;
    font-size: 10px;
  }

  #chat-image-preview[hidden] { display: none; }
  #chat-image-preview img {
    width: 42px;
    height: 42px;
    object-fit: cover;
    border-radius: 7px;
  }
  #chat-image-preview span { max-width: 190px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  #chat-image-status {
    margin: 3px 4px;
    color: #cbd5e0;
    font-size: 10px;
    line-height: 1.35;
  }
  #chat-image-status[hidden] { display: none; }

  .calendar-form {
    display: grid;
    grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
    gap: 6px;
    align-items: center;
  }
  .calendar-form .calendar-title-input { grid-column: 1 / -1; }
  .calendar-form .calendar-add-btn { grid-column: 1 / -1; justify-self: end; }
  .calendar-form input,
  .calendar-form select {
    min-width: 0;
    width: 100%;
    padding: 8px;
    border: 1px solid rgba(255, 255, 255, 0.18);
    border-radius: 9px;
    background: rgba(255, 255, 255, 0.08);
    color: #f0f4f8;
    font: inherit;
    font-size: 11px;
  }
  .calendar-form select option { color: #1a202c; }
  .calendar-event-card {
    display: grid;
    grid-template-columns: 1fr auto;
    gap: 5px 8px;
    padding: 9px;
    border: 1px solid rgba(255, 255, 255, 0.12);
    border-radius: 11px;
    background: rgba(255, 255, 255, 0.055);
  }
  .calendar-event-meta { color: #90cdf4; font-size: 10px; }
  .calendar-event-title { grid-column: 1; overflow-wrap: anywhere; font-size: 12px; }
  .calendar-event-delete { grid-column: 2; grid-row: 1 / span 2; align-self: center; }

  .scene-memory-context {
    display: flex; flex-wrap: wrap; align-items: center; gap: 4px 8px;
    padding: 8px 10px; border: 1px solid rgba(144, 205, 244, 0.28);
    border-radius: 10px; background: rgba(49, 130, 206, 0.12);
    color: #d9ecff; font-size: 10.5px; line-height: 1.4;
  }
  .scene-memory-context strong { color: #90cdf4; white-space: nowrap; }
  .background-current-label {
    padding: 7px 9px; border-radius: 9px; color: #d9ecff;
    background: rgba(49, 130, 206, 0.13); font-size: 11px;
  }
  .background-option-list { gap: 6px; }
  .background-group-title {
    position: sticky; top: 0; z-index: 1; padding: 5px 7px;
    color: #90cdf4; background: rgba(16, 20, 30, 0.98);
    font-size: 10px; font-weight: 800;
  }
  .background-option {
    display: flex; align-items: center; gap: 9px; width: 100%; min-height: 54px;
    padding: 6px 8px; border: 1px solid rgba(255,255,255,0.13);
    border-radius: 11px; color: #edf2f7; background: rgba(255,255,255,0.055);
    text-align: left; font: inherit; cursor: pointer;
  }
  .background-option.active { border-color: rgba(99,179,237,0.75); background: rgba(49,130,206,0.22); }
  .background-option-thumb {
    display: block; flex: 0 0 64px; width: 64px; height: 40px;
    border-radius: 7px; background: linear-gradient(135deg,#26354d,#536982);
    background-position: center; background-size: cover;
  }
  .background-option-copy { display: flex; flex-direction: column; gap: 2px; min-width: 0; }
  .background-option-name { font-size: 11px; font-weight: 700; }
  .background-option-meta { color: #9fb0c4; font-size: 9px; }
  /* Confirmation cards live inside #bubble-wrap as compact flow items.
     They never create a full-screen dimmer or hide/replace the speech bubble. */
  #bubble-wrap.confirmation-active {
    opacity: 1;
    transform: translateX(-50%) translateY(0);
    pointer-events: auto;
    cursor: default;
    width: min(92%, 520px);
    max-height: min(66dvh, calc(100% - var(--companion-dock-height, 64px) - 48px - var(--keyboard-offset, 0px)));
    overflow-y: auto;
    overscroll-behavior: contain;
    -webkit-overflow-scrolling: touch;
    gap: 6px;
  }
  #bubble-wrap.confirmation-active #confirmation-layer {
    position: relative;
    inset: auto;
    z-index: 1;
    display: flex;
    flex: 0 0 auto;
    flex-direction: column;
    align-items: stretch;
    justify-content: flex-end;
    width: 100%;
    gap: 5px;
    margin: 0;
    padding: 0;
    overflow: visible;
    background: transparent;
    -webkit-backdrop-filter: none;
    backdrop-filter: none;
    pointer-events: auto;
  }
  #confirmation-layer[hidden] { display: none; }
  .inline-confirm-panel {
    position: relative;
    inset: auto;
    width: 100%;
    flex: 0 0 auto;
    display: flex;
    flex-direction: column;
    gap: 6px;
    padding: 8px 10px;
    border: 1px solid rgba(144,205,244,0.42);
    border-radius: 12px;
    color: #f0f4f8;
    background: rgba(20, 29, 44, 0.97);
    box-shadow: 0 4px 12px rgba(0,0,0,0.24);
    font-size: 11px;
    isolation: isolate;
  }
  .inline-confirm-panel[hidden] { display: none; }
  .inline-confirm-message { line-height: 1.4; overflow-wrap: anywhere; }
  .inline-confirm-actions { display: flex; justify-content: flex-end; flex-wrap: wrap; gap: 5px; }
  #bubble-wrap.confirmation-active #bubble {
    display: block;
    flex: 0 1 auto;
    max-height: min(29dvh, 250px);
    min-height: 54px;
    overflow-y: auto;
    overscroll-behavior: contain;
    -webkit-overflow-scrolling: touch;
  }
  #bubble-wrap.confirmation-active #speech-text {
    overflow-wrap: anywhere;
    white-space: pre-wrap;
  }
  #bubble-wrap.confirmation-active #bubble,
  #bubble-wrap.confirmation-active #confirmation-layer {
    visibility: visible;
  }

  .overlay-modal {

    position: absolute;

    top: calc(env(safe-area-inset-top, 12px) + 44px);

    right: 10px;

    left: 10px;

    bottom: calc(env(safe-area-inset-bottom, 12px) + 64px);

    z-index: 29;

    background: rgba(16, 20, 30, 0.96);

    backdrop-filter: blur(16px);

    -webkit-backdrop-filter: blur(16px);

    border: 1px solid rgba(255, 255, 255, 0.22);

    border-radius: 18px;

    padding: 12px;

    display: none;

    flex-direction: column;

    gap: 8px;

    box-shadow: 0 12px 32px rgba(0, 0, 0, 0.65);

  }

  .overlay-modal.open { display: flex; }



  .modal-header {

    display: flex;

    align-items: center;

    justify-content: space-between;

    gap: 6px;

  }

  .scroll-list {

    flex: 1;

    overflow-y: auto;

    display: flex;

    flex-direction: column;

    gap: 7px;

    padding-right: 2px;

    -webkit-overflow-scrolling: touch;

  }

  .memory-tabs {

    display: grid;

    grid-template-columns: repeat(3, minmax(0, 1fr));

    gap: 6px;

  }

  .memory-tab-btn {

    border: 1px solid rgba(255, 255, 255, 0.16);

    border-radius: 10px;

    padding: 7px;

    color: #cbd5e0;

    background: rgba(255, 255, 255, 0.07);

    font: inherit;

    font-size: 11px;

    cursor: pointer;

  }

  .memory-tab-btn.active {

    border-color: rgba(99, 179, 237, 0.65);

    color: #fff;

    background: rgba(49, 130, 206, 0.35);

  }

  .memory-tab-panel[hidden] { display: none; }

  .memory-tab-panel {

    flex: 1;

    min-height: 0;

    display: flex;

    flex-direction: column;

    gap: 8px;

  }

  .agent-note-editor {
    display: flex;
    flex-direction: column;
    gap: 6px;
  }

  .agent-note-title,
  .agent-note-body {
    width: 100%;
    border: 1px solid rgba(190, 210, 235, 0.2);
    border-radius: 11px;
    padding: 8px 10px;
    background: rgba(255, 255, 255, 0.07);
    color: #f0f4f8;
    font: inherit;
    font-size: 12px;
  }

  .agent-note-body {
    min-height: 92px;
    max-height: 26dvh;
    resize: vertical;
    line-height: 1.55;
  }

  .agent-note-actions {
    display: flex;
    flex-wrap: wrap;
    gap: 5px;
  }

  .agent-note-actions .dbg-action-btn {
    min-width: 0;
    padding: 7px 8px;
    font-size: 10px;
  }

  .agent-note-card {
    display: flex;
    flex-direction: column;
    gap: 6px;
    padding: 10px;
    border: 1px solid rgba(190, 210, 235, 0.15);
    border-radius: 13px;
    background: rgba(255, 255, 255, 0.055);
  }

  .agent-note-card-title {
    color: #d7ecff;
    font-size: 12px;
    font-weight: 700;
    overflow-wrap: anywhere;
  }

  .agent-note-card-body {
    max-height: 150px;
    overflow: auto;
    color: #d2dbe7;
    font-size: 11px;
    line-height: 1.55;
    white-space: pre-wrap;
    overflow-wrap: anywhere;
  }

  .agent-note-card-meta {
    color: #91a2b8;
    font-size: 9px;
  }

  .memory-category-tabs {

    display: grid;

    grid-template-columns: repeat(2, minmax(0, 1fr));

    gap: 5px;

  }

  .memory-category-btn {

    display: flex;

    align-items: center;

    justify-content: space-between;

    gap: 4px;

    min-width: 0;

    border: 1px solid rgba(255, 255, 255, 0.13);

    border-radius: 9px;

    padding: 5px 7px;

    color: #cbd5e0;

    background: rgba(255, 255, 255, 0.055);

    font: inherit;

    font-size: 10px;

    cursor: pointer;

  }

  .memory-category-btn.active {

    border-color: rgba(144, 205, 244, 0.55);

    color: #fff;

    background: rgba(49, 130, 206, 0.27);

  }

  .memory-category-count {

    min-width: 17px;

    padding: 1px 4px;

    border-radius: 999px;

    color: #cbd5e0;

    background: rgba(255, 255, 255, 0.12);

    font-size: 9px;

    text-align: center;

  }



  .mem-add-row {

    display: flex;

    gap: 5px;

  }

  .mem-add-input {

    flex: 1;

    min-width: 0;

    background: rgba(255, 255, 255, 0.09);

    border: 1px solid rgba(255, 255, 255, 0.22);

    border-radius: 10px;

    color: #fff;

    padding: 6px 9px;

    font-size: 11.5px;

  }

  .mem-add-category {

    flex: 0 0 112px;

    min-width: 0;

    background: rgba(255, 255, 255, 0.09);

    border: 1px solid rgba(255, 255, 255, 0.22);

    border-radius: 10px;

    color: #fff;

    padding: 6px 5px;

    font-size: 10.5px;

  }

  .mem-add-category option { color: #1a202c; }

  .mem-sec-label {

    font-size: 10px;

    font-weight: 700;

    color: #fbd38d;

    margin-top: 2px;

    display: flex;

    justify-content: space-between;

    align-items: center;

  }

  .mem-sec-label.sub { color: #90cdf4; }

  .mem-card {

    background: rgba(255, 255, 255, 0.07);

    border: 1px solid rgba(255, 255, 255, 0.14);

    border-radius: 12px;

    padding: 7px 9px;

    display: flex;

    flex-direction: column;

    gap: 4px;

  }

  .mem-card.pinned {

    background: rgba(237, 137, 54, 0.16);

    border-color: rgba(251, 211, 141, 0.48);

  }

  .mem-card-top {

    display: flex;

    align-items: center;

    justify-content: space-between;

    gap: 4px;

    font-size: 10px;

    color: #a0aec0;

  }

  .mem-card-actions {

    display: flex;

    gap: 4px;

  }

  .mem-mini-btn {

    background: rgba(255, 255, 255, 0.1);

    border: 1px solid rgba(255, 255, 255, 0.18);

    color: #f7fafc;

    border-radius: 7px;

    padding: 2px 6px;

    font-size: 10px;

    cursor: pointer;

  }

  .mem-mini-btn.pin-on {

    background: #d69e2e;

    border-color: #fbd38d;

    color: #1a202c;

    font-weight: 800;

  }

  .mem-text {

    font-size: 11.5px;

    line-height: 1.45;

    color: #f7fafc;

    word-break: break-word;

  }

  .mem-item-label {

    display: inline-flex;

    align-items: center;

    margin: 0 5px 2px 0;

    padding: 1px 6px;

    border: 1px solid rgba(144, 205, 244, 0.3);

    border-radius: 999px;

    color: #90cdf4;

    font-size: 9px;

    font-weight: 800;

    vertical-align: 1px;

  }

  .mem-item-value { overflow-wrap: anywhere; }

  .mem-profile-group {

    display: flex;

    flex-direction: column;

    gap: 2px;

    padding: 6px 8px;

    border: 1px solid rgba(144, 205, 244, 0.2);

    border-radius: 11px;

    background: rgba(144, 205, 244, 0.045);

  }

  .mem-profile-group-head,
  .mem-profile-row {

    display: grid;

    grid-template-columns: minmax(72px, 28%) minmax(0, 1fr);

    gap: 7px;

    align-items: center;

  }

  .mem-profile-group-head {

    padding: 2px 2px 5px;

    color: #90cdf4;

    font-size: 10px;

    font-weight: 800;

  }

  .mem-profile-group-head span:last-child {

    justify-self: end;

    color: #a0aec0;

    font-size: 9px;

  }

  .mem-profile-group-items {

    display: flex;

    flex-direction: column;

  }

  .mem-profile-row {

    grid-template-rows: auto auto;

    padding: 5px 2px;

    border: 0;

    border-top: 1px solid rgba(255, 255, 255, 0.08);

    border-radius: 0;

    background: transparent;

  }

  .mem-profile-row .mem-card-top { grid-column: 1 / -1; }

  .mem-profile-row .mem-text { grid-column: 2; }

  #research-card {

    max-height: min(34dvh, 260px);

    overflow-y: auto;

    padding: 10px 12px;

    border: 1px solid rgba(144, 205, 244, 0.38);

    border-radius: 15px;

    color: #edf2f7;

    background: rgba(16, 24, 40, 0.94);

    backdrop-filter: blur(14px);

    -webkit-backdrop-filter: blur(14px);

    box-shadow: 0 8px 22px rgba(0, 0, 0, 0.35);

    font-size: 11px;

    line-height: 1.45;

  }

  #research-card[hidden] { display: none; }

  .research-card-head, .research-doc-head {

    display: flex;

    align-items: flex-start;

    justify-content: space-between;

    gap: 8px;

  }

  .research-card-title, .research-doc-title {

    min-width: 0;

    color: #fff;

    font-size: 12px;

    font-weight: 700;

    overflow-wrap: anywhere;

  }

  .research-card-kind, .research-doc-kind {

    flex: 0 0 auto;

    color: #90cdf4;

    font-size: 9px;

  }

  .research-card-points, .research-doc-points {

    margin: 6px 0;

    padding-left: 17px;

  }

  .research-card-points li, .research-doc-points li { margin: 2px 0; }

  .research-card-links, .research-doc-links {

    display: flex;

    flex-wrap: wrap;

    gap: 5px;

    margin-top: 6px;

  }

  .research-link {

    color: #90cdf4;

    text-decoration: none;

    border: 1px solid rgba(144, 205, 244, 0.24);

    border-radius: 8px;

    padding: 3px 6px;

    overflow-wrap: anywhere;

  }

  .research-card-actions {

    display: flex;

    justify-content: flex-end;

    gap: 5px;

    margin-top: 7px;

  }

  .research-doc-card {

    display: flex;

    flex-direction: column;

    gap: 5px;

    padding: 9px;

    border: 1px solid rgba(255, 255, 255, 0.14);

    border-radius: 12px;

    background: rgba(255, 255, 255, 0.06);

  }

  .research-doc-note {

    width: 100%;

    min-height: 44px;

    resize: vertical;

    box-sizing: border-box;

    border: 1px solid rgba(255, 255, 255, 0.14);

    border-radius: 8px;

    padding: 6px 8px;

    color: #edf2f7;

    background: rgba(0, 0, 0, 0.18);

    font: inherit;

    font-size: 10px;

  }



  .log-item {

    border-radius: 12px;

    padding: 8px 10px;

    font-size: 11.5px;

    line-height: 1.5;

    border: 1px solid rgba(255, 255, 255, 0.12);

  }

  .log-item.user {

    background: rgba(49, 130, 206, 0.22);

    border-color: rgba(144, 205, 244, 0.35);

    align-self: flex-end;

    max-width: 88%;

  }

  .log-item.assistant {

    background: rgba(255, 255, 255, 0.08);

    align-self: flex-start;

    max-width: 92%;

  }

  .log-meta {

    font-size: 10px;

    color: #a0aec0;

    margin-bottom: 2px;

    display: flex;

    justify-content: space-between;

    gap: 8px;

  }

  .log-save-doc-btn {

    margin-top: 5px;

    padding: 3px 7px;

    border: 1px solid rgba(251, 211, 141, 0.26);

    border-radius: 7px;

    color: #fbd38d;

    background: rgba(251, 211, 141, 0.08);

    font-size: 9px;

    cursor: pointer;

  }

  .empty-hint {

    color: #a0aec0;

    font-size: 11px;

    text-align: center;

    padding: 12px 6px;

  }



  #ai-settings-modal {

    position: absolute;

    top: calc(env(safe-area-inset-top, 12px) + 44px);

    right: 10px;

    left: 10px;

    max-height: 78%;

    overflow-y: auto;

    z-index: 28;

    background: rgba(16, 20, 30, 0.95);

    backdrop-filter: blur(16px);

    border: 1px solid rgba(255, 255, 255, 0.2);

    border-radius: 18px;

    padding: 13px;

    display: none;

    flex-direction: column;

    gap: 9px;

    box-shadow: 0 12px 32px rgba(0, 0, 0, 0.6);

  }

  #ai-settings-modal.open { display: flex; }



  .field-label { font-size: 10.5px; font-weight: 700; color: #90cdf4; margin-bottom: 3px; display: block; }

  .field-input, .field-textarea {

    width: 100%;

    background: rgba(255, 255, 255, 0.08);

    border: 1px solid rgba(255, 255, 255, 0.2);

    border-radius: 10px;

    color: #fff;

    padding: 7px 9px;

    font-size: 11.5px;

    font-family: inherit;

    margin-bottom: 4px;

  }

  .field-textarea { min-height: 82px; resize: vertical; line-height: 1.5; }

  .field-hint { font-size: 10px; color: #a0aec0; line-height: 1.4; }



  #debug-drawer {

    position: absolute;

    top: calc(env(safe-area-inset-top, 12px) + 44px);

    right: 10px;

    left: 10px;

    max-height: 76%;

    overflow-y: auto;

    z-index: 25;

    background: rgba(16, 20, 30, 0.92);

    backdrop-filter: blur(14px);

    -webkit-backdrop-filter: blur(14px);

    border: 1px solid rgba(255, 255, 255, 0.18);

    border-radius: 18px;

    padding: 12px;

    display: none;

    flex-direction: column;

    gap: 10px;

    box-shadow: 0 12px 32px rgba(0, 0, 0, 0.55);

    -webkit-overflow-scrolling: touch;

  }

  #debug-drawer.open { display: flex; }



  .dbg-tabs {

    display: grid; grid-template-columns: repeat(3, 1fr); gap: 5px;

  }

  .dbg-tab {

    background: rgba(255, 255, 255, 0.08);

    border: 1px solid rgba(255, 255, 255, 0.14);

    color: #cbd5e0; padding: 6px 4px; border-radius: 10px;

    font-size: 11px; font-weight: 600; cursor: pointer; text-align: center;

  }

  .dbg-tab.active {

    background: #3182ce; border-color: #63b3ed; color: #fff;

  }



  .dbg-pane { display: none; flex-direction: column; gap: 8px; }

  .dbg-pane.active { display: flex; }



  .dbg-sec-title {

    font-size: 10.5px; font-weight: 700; color: #90cdf4; margin-top: 2px;

  }

  .chip-grid {

    display: flex; flex-wrap: wrap; gap: 5px;

  }

  .chip-btn {

    background: rgba(255, 255, 255, 0.1);

    border: 1px solid rgba(255, 255, 255, 0.18);

    color: #f7fafc; padding: 6px 10px; border-radius: 14px;

    font-size: 11.5px; cursor: pointer;

  }

  .chip-btn.active {

    background: #2b6cb0; border-color: #63b3ed; font-weight: 700;

  }



  .lr-grid {

    display: grid; grid-template-columns: 1fr 1fr; gap: 8px;

  }

  .col-l-title { font-size: 10px; color: #90cdf4; font-weight: bold; text-align: center; }

  .col-r-title { font-size: 10px; color: #fbd38d; font-weight: bold; text-align: center; }

  .s-row { display: flex; flex-direction: column; margin-bottom: 5px; }

  .s-head { display: flex; justify-content: space-between; font-size: 10px; color: #cbd5e0; }

  .s-val { font-family: monospace; color: #63b3ed; }

  .col-r-wrap .s-val { color: #fbd38d; }

  input[type="range"] { width: 100%; margin: 1px 0; accent-color: #63b3ed; }

  .col-r-wrap input[type="range"] { accent-color: #ed8936; }



  .dbg-btn-row { display: flex; gap: 6px; }

  .dbg-action-btn {

    flex: 1; padding: 8px 8px; border-radius: 10px;

    border: 1px solid rgba(255,255,255,0.2);

    background: #2d3748; color: #fff; font-size: 11.5px; font-weight: 600; cursor: pointer;

  }

  .dbg-action-link { display: block; text-align: center; text-decoration: none; }

  .dbg-save-btn { background: #2f855a; border-color: #38a169; }

  .dbg-warn-btn { background: #9b2c2c; border-color: #c53030; }

  .dbg-status-text { font-size: 10.5px; color: #68d391; text-align: center; min-height: 14px; }

</style>

<script type="importmap">

{"imports":{"three":"https://unpkg.com/three@0.160.0/build/three.module.js","three/addons/":"https://unpkg.com/three@0.160.0/examples/jsm/"}}

</script>

</head>

<body>

  <div id="game-frame">

    <div id="bg-layer"></div>
    <div class="scene-ambience-layer" id="scene-ambience-a" aria-hidden="true"></div>
    <div class="scene-ambience-layer" id="scene-ambience-b" aria-hidden="true"></div>

    <div id="time-tint"></div>

    <div id="vignette"></div>

    <div id="climax-blackout"></div>

    <div id="loading-overlay">

      <div class="loading-spinner"></div>

      <div class="loading-title">Rafal Companion</div>

      <div class="loading-sub" id="loading-status-text">モデルを読み込んでいます...</div>

    </div>

    <div id="canvas-container"></div>

    <canvas id="touch-effect-canvas" aria-hidden="true"></canvas>

    <div id="blush-overlay">

      <div id="cheek-blush-l" class="cheek-blush"></div>

      <div id="cheek-blush-r" class="cheek-blush"></div>

    </div>

    <div id="hitbox-overlay"></div>

    <div id="err-banner"></div>



    <div id="clock-badge">

      <span id="time-icon">🌙</span>

      <span id="clock-text">22:00</span>

      <span style="opacity:0.4;">|</span>

      <span id="weather-badge">東京 --°C</span>

    </div>

    <div id="top-right-btns">

      <button class="top-pill-btn" id="memory-btn" title="記憶・資料・ノート" aria-label="記憶・資料・ノート">🧠</button>

      <button class="top-pill-btn" id="calendar-btn" title="カレンダー" aria-label="カレンダー">📅</button>
      <button class="top-pill-btn" id="background-btn" title="背景変更" aria-label="背景変更">🖼️</button>

      <button class="top-pill-btn" id="chat-log-btn" title="会話ログ" aria-label="会話ログ">📜</button>

      <button class="top-pill-btn" id="ai-settings-btn" title="設定" aria-label="設定">⚙️</button>

    </div>



    <div class="overlay-modal" id="memory-modal">

      <div class="modal-header">

        <span class="dbg-sec-title" style="margin:0;">🧠 思い出・記憶帳（★は消えない大事枠）</span>

        <button class="chip-btn" style="padding:4px 8px; font-size:10.5px;" id="close-memory-btn">✕ 閉じる</button>

      </div>

      <div class="memory-tabs" role="tablist" aria-label="記憶・資料・ノート">

        <button type="button" class="memory-tab-btn active" id="memory-tab-memory" role="tab" aria-selected="true">🧠 記憶</button>

        <button type="button" class="memory-tab-btn" id="memory-tab-documents" role="tab" aria-selected="false">📁 資料</button>

        <button type="button" class="memory-tab-btn" id="memory-tab-notes" role="tab" aria-selected="false">📝 ノート</button>

      </div>

      <div class="memory-tab-panel" id="memory-panel-memory">

      <div class="scene-memory-context" id="scene-memory-context" aria-live="polite"></div>
      <div class="memory-category-tabs" id="memory-category-tabs" role="tablist" aria-label="記憶カテゴリ">

        <button type="button" class="memory-category-btn active" data-memory-category="current_activity" role="tab" aria-selected="true"><span>進行中</span><span class="memory-category-count">0</span></button>

        <button type="button" class="memory-category-btn" data-memory-category="important_memory" role="tab" aria-selected="false"><span>大事な思い出</span><span class="memory-category-count">0</span></button>

        <button type="button" class="memory-category-btn" data-memory-category="user_profile" role="tab" aria-selected="false"><span>ユーザープロフィール</span><span class="memory-category-count">0</span></button>

        <button type="button" class="memory-category-btn" data-memory-category="rafal_profile" role="tab" aria-selected="false"><span>ラファウプロフィール</span><span class="memory-category-count">0</span></button>

      </div>

      <div class="mem-add-row">

        <select class="mem-add-category" id="sel-memory-category" aria-label="記憶のカテゴリ">

          <option value="important_memory">大事な思い出</option>

          <option value="current_activity">進行中</option>

          <option value="user_profile">ユーザープロフィール</option>

          <option value="rafal_profile">ラファウプロフィール</option>

        </select>

        <input class="mem-add-input" id="inp-new-memory" type="text" placeholder="思い出を手動で追加（例: 焼きたてのパンを一緒に食べた）">

        <button class="dock-icon-btn dock-send-btn" id="add-memory-btn">＋追加</button>

      </div>

      <div class="scroll-list" id="memory-list-box"></div>

      <div class="dbg-btn-row">

        <button class="dbg-action-btn" id="export-memory-btn">📤 JSON書き出し</button>

        <button class="dbg-action-btn" id="import-memory-btn">📥 JSON読み込み</button>

        <input type="file" id="import-memory-file" accept=".json,application/json" style="display:none;">

      </div>

      <div class="dbg-status-text" id="memory-status-text"></div>

      </div>

      <div class="memory-tab-panel" id="memory-panel-documents" hidden>

        <div class="scroll-list" id="research-doc-list"></div>

        <div class="dbg-status-text" id="research-doc-status"></div>

      </div>

      <div class="memory-tab-panel" id="memory-panel-notes" hidden>
        <div class="agent-note-editor">
          <input class="agent-note-title" id="agent-note-title" type="text" maxlength="120" placeholder="ノートのタイトル">
          <textarea class="agent-note-body" id="agent-note-body" placeholder="箇条書き、構成案、アイデアなどを自由に記録"></textarea>
          <div class="agent-note-actions">
            <button type="button" class="dbg-action-btn dbg-save-btn" id="agent-note-save">💾 保存</button>
            <button type="button" class="dbg-action-btn" id="agent-note-cancel-edit" hidden>編集をやめる</button>
            <button type="button" class="dbg-action-btn" id="agent-note-use-latest">＋ 最新の返答</button>
          </div>
          <div class="agent-note-actions">
            <button type="button" class="dbg-action-btn" id="agent-note-organize">🗂 整理・要約</button>
            <button type="button" class="dbg-action-btn" id="agent-note-brainstorm">💡 壁打ち・共同編集</button>
          </div>
        </div>
        <div class="scroll-list" id="agent-note-list"></div>
        <div class="dbg-status-text" id="agent-note-status" role="status" aria-live="polite"></div>
      </div>

    </div>

    <div class="overlay-modal" id="calendar-modal">

      <div class="modal-header">
        <span class="dbg-sec-title" style="margin:0;">📅 予定カレンダー</span>
        <button class="chip-btn" style="padding:4px 8px; font-size:10.5px;" id="close-calendar-btn">✕ 閉じる</button>
      </div>

      <form class="calendar-form" id="calendar-event-form">
        <input id="calendar-event-date" type="date" aria-label="予定の日付" required>
        <select id="calendar-event-owner" aria-label="予定の作成区分">
          <option value="user">あなた</option>
          <option value="rafal">ラファウ</option>
          <option value="both">二人の予定</option>
        </select>
        <input class="calendar-title-input" id="calendar-event-title" type="text" maxlength="120" placeholder="予定タイトル" required>
        <button class="dock-icon-btn dock-send-btn calendar-add-btn" type="submit">＋予定を追加</button>
      </form>

      <div class="scroll-list" id="calendar-event-list"></div>
      <div class="dbg-status-text" id="calendar-status-text" role="status" aria-live="polite"></div>

    </div>


    <div class="overlay-modal" id="background-modal">
      <div class="modal-header">
        <span class="dbg-sec-title" style="margin:0;">🖼️ 背景変更</span>
        <button class="chip-btn" style="padding:4px 8px; font-size:10.5px;" id="close-background-btn">✕ 閉じる</button>
      </div>
      <div class="background-current-label" id="background-current-label"></div>
      <div class="scroll-list background-option-list" id="background-option-list"></div>
      <div class="dbg-status-text" id="background-status-text" role="status" aria-live="polite"></div>
    </div>

    <div class="overlay-modal" id="chat-log-modal">

      <div class="modal-header">

        <span class="dbg-sec-title" style="margin:0; flex:1; min-width:90px;">📜 会話ログ（全件保存・AI文脈は直近16件）</span>

        <div style="display:flex; gap:4px; flex-wrap:wrap; justify-content:flex-end;">

          <button class="chip-btn" style="padding:4px 8px; font-size:10.5px;" id="export-chat-log-btn">📤 JSON書き出し</button>

          <button class="chip-btn dbg-warn-btn" style="padding:4px 8px; font-size:10.5px;" id="clear-log-btn">🗑 ログクリア</button>

          <button class="chip-btn" style="padding:4px 8px; font-size:10.5px;" id="close-log-btn">✕ 閉じる</button>

        </div>

      </div>

      <div class="scroll-list" id="chat-log-list">

        <div class="empty-hint">まだ会話ログはありません。話しかけてみてください。</div>

      </div>

      <div class="dbg-status-text" id="chat-log-status-text"></div>

    </div>



    <div id="ai-settings-modal">

      <div class="modal-header">
        <div class="dbg-sec-title">呼ばれ方＆AI（Gemini）設定</div>
        <button type="button" class="chip-btn" id="close-settings-btn" aria-label="設定を閉じる">✕</button>
      </div>

      <div>

        <label class="field-label" for="inp-user-callname">ラファウからの呼ばれ方</label>

        <input class="field-input" id="inp-user-callname" type="text" placeholder="例: 君、〇〇さん、ごみさん">

      </div>

      <div>

        <label class="field-label">Gemini APIキー（最大3つ・枠切れ時自動切替）</label>

        <input class="field-input" id="inp-gemini-key-1" type="password" placeholder="APIキー 1（メイン）">

        <input class="field-input" id="inp-gemini-key-2" type="password" placeholder="APIキー 2（予備1・任意）">

        <input class="field-input" id="inp-gemini-key-3" type="password" placeholder="APIキー 3（予備2・任意）">

        <div class="field-hint">無料枠の上限やエラーが出ると、登録された次のキーへ自動で切り替わります。</div>

      </div>

      <div>

        <label class="field-label" for="inp-exa-key">Exa API Key</label>

        <div style="display:flex; gap:6px; align-items:center;">

          <input class="field-input" id="inp-exa-key" type="password" placeholder="Exa API Key" autocomplete="off" style="min-width:0;">

          <button type="button" class="dbg-action-btn" id="toggle-exa-key-btn">表示</button>

        </div>

        <div class="dbg-btn-row">

          <button type="button" class="dbg-action-btn dbg-save-btn" id="save-exa-key-btn">💾 Exaキー保存</button>

          <button type="button" class="dbg-action-btn" id="clear-exa-key-btn">🗑 Exaキー削除</button>

        </div>

        <div class="field-hint">お店・施設や実在情報の検索に使用します。キーはこのブラウザーの localStorage に保存されます。</div>

      </div>

      <div>

        <label class="field-label" for="inp-fish-key">Fish Audio API Key</label>

        <div style="display:flex; gap:6px; align-items:center;">

          <input class="field-input" id="inp-fish-key" type="password" placeholder="Fish Audio API Key" autocomplete="off" style="min-width:0;">

          <button type="button" class="dbg-action-btn" id="toggle-fish-key-btn">表示</button>

        </div>

        <label class="field-label" for="inp-fish-reference-id">Voice Model ID（reference_id）</label>

        <input class="field-input" id="inp-fish-reference-id" type="text" autocomplete="off">

        <label class="field-label" for="inp-fish-voice-tone">ひと言ボイスのトーン</label>

        <select class="field-input" id="inp-fish-voice-tone">

          <option value="bright">明るめ</option>

          <option value="natural">自然</option>

          <option value="soft">控えめ</option>

        </select>

        <label class="field-hint" style="display:flex; align-items:center; gap:6px;">

          <input id="inp-voice-master" type="checkbox" checked style="accent-color:#63b3ed;">

          音声を常に有効にする（マスター）

        </label>

        <label class="field-hint" style="display:flex; align-items:center; gap:6px;">

          <input id="inp-fish-auto-voice" type="checkbox" style="accent-color:#63b3ed;">

          返答後に短いひと言ボイスを自動再生

        </label>

        <div class="dbg-btn-row">

          <button type="button" class="dbg-action-btn dbg-save-btn" id="save-fish-settings-btn">💾 Fish設定を保存</button>

          <button type="button" class="dbg-action-btn" id="clear-fish-key-btn">🗑 Fishキー削除</button>

        </div>

        <div class="field-hint">音声生成にはFish Audio APIを使用します。キーはこのブラウザーの localStorage に保存されます。</div>

      </div>

      <div>

        <label class="field-label" for="inp-gemini-model">モデル名</label>

        <input class="field-input" id="inp-gemini-model" type="text" value="gemini-3.1-flash-lite">

      </div>

      <div>

        <label class="field-label" for="inp-persona-prompt">ラファウの性格・口調プロンプト</label>

        <textarea class="field-textarea" id="inp-persona-prompt"></textarea>

      </div>

      <div class="dbg-btn-row">

        <button class="dbg-action-btn dbg-save-btn" id="save-ai-cfg-btn">💾 保存</button>

        <button class="dbg-action-btn" id="reset-persona-btn">性格を初期値に戻す</button>

      </div>

      <div class="dbg-status-text" id="ai-cfg-status"></div>

      <button type="button" class="dbg-action-btn" id="open-debug-tools-btn">🛠 Debug ツール</button>

    </div>



    <div id="debug-drawer">

      <div class="modal-header">
        <span class="dbg-sec-title">🛠 Debug ツール</span>
        <button type="button" class="chip-btn" id="close-debug-tools-btn" aria-label="Debugを閉じる">✕</button>
      </div>

      <div class="dbg-tabs">

        <button class="dbg-tab active" data-pane="pane-motion">モーション・表情</button>

        <button class="dbg-tab" data-pane="pane-joint">関節微調整</button>

        <button class="dbg-tab" data-pane="pane-view">部位判定・位置</button>

      </div>



      <div class="dbg-pane active" id="pane-motion">

        <div class="dbg-sec-title">アクション再生（現在: <span id="cur-motion-label">通常待機</span>）</div>

        <div class="chip-grid" id="action-bar"></div>



        <div class="dbg-sec-title">表情プリセット＆頬染めテスト</div>

        <div class="chip-grid" id="expr-preset-bar">

          <button class="chip-btn active" data-expr="neutral">通常</button>

          <button class="chip-btn" data-expr="smile">微笑</button>

          <button class="chip-btn" data-expr="happy">嬉しい</button>

          <button class="chip-btn" data-expr="gentle">穏やか</button>

          <button class="chip-btn" data-expr="shy">😳 照れ</button>

          <button class="chip-btn" data-expr="embarrassed">💓 激照れ</button>

          <button class="chip-btn" data-expr="serious">思案</button>

          <button class="chip-btn" data-expr="surprise">驚き</button>

          <button class="chip-btn" data-expr="sad">悲しみ</button>

          <button class="chip-btn" data-expr="angry">怒り</button>

        </div>



        <div class="s-row">

          <div class="s-head"><span>頬染め（チーク）強制テスト強度</span><span class="s-val" id="val-blush-test">自動</span></div>

          <input type="range" id="inp-blush-test" min="-0.05" max="1.0" step="0.05" value="-0.05">

        </div>



        <div class="dbg-sec-title">モデル搭載モーフ単体テスト</div>

        <div class="chip-grid" id="morph-bar"></div>

      </div>



      <div class="dbg-pane" id="pane-joint">

        <div class="dbg-btn-row">

          <a class="dbg-action-btn dbg-action-link" href="../joint-tuner.html">🎛 関節調整専用画面を開く</a>

        </div>

        <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:4px;">

          <span class="dbg-sec-title">対象: <span id="joint-target-name">通常待機</span></span>

          <div style="display:flex; gap:4px;">

            <button class="chip-btn" style="padding:3px 7px; font-size:10px;" id="mirror-l2r">L→R</button>

            <button class="chip-btn" style="padding:3px 7px; font-size:10px;" id="mirror-r2l">R→L</button>

            <button class="chip-btn dbg-warn-btn" style="padding:3px 7px; font-size:10px;" id="reset-joint-btn">🔄 初期化</button>

          </div>

        </div>

        <div class="lr-grid">

          <div id="joint-col-l"><div class="col-l-title">左腕 (L)</div></div>

          <div id="joint-col-r" class="col-r-wrap"><div class="col-r-title">右腕 (R)</div></div>

        </div>

        <div id="joint-col-c"></div>

        <div class="dbg-btn-row">

          <button class="dbg-action-btn dbg-save-btn" id="save-json-btn">💾 全設定を保存</button>

          <button class="dbg-action-btn" id="copy-json-btn">📋 コピー</button>

        </div>

        <div class="dbg-status-text" id="dbg-status"></div>

      </div>



      <div class="dbg-pane" id="pane-view">

        <div class="dbg-sec-title">部位ごとの当たり判定＆演出オプション</div>

        <div class="chip-grid">

          <button class="chip-btn" id="toggle-hitbox-btn">🎯 判定円を表示＆ドラッグ移動</button>

          <button class="chip-btn active" id="toggle-se-btn">🔊 効果音 ON</button>

          <button class="chip-btn active" id="toggle-vibration-btn">📳 バイブ ON</button>

        </div>

        <div class="chip-grid" id="part-select-bar">

          <button class="chip-btn active" data-part="head">頭</button>

          <button class="chip-btn" data-part="cheek">頬(3D追従チーク)</button>

          <button class="chip-btn" data-part="shoulder">肩</button>

          <button class="chip-btn" data-part="chest">胸</button>

          <button class="chip-btn" data-part="stomach">おなか</button>

          <button class="chip-btn" data-part="groin">股間</button>

        </div>

        <div class="s-row">

          <div class="s-head"><span id="lbl-part-title">【頭】の上下位置 (Y)</span><span class="s-val" id="val-part-y">0.00</span></div>

          <input type="range" id="inp-part-y" min="-4.0" max="4.0" step="0.05" value="0.0">

        </div>

        <div class="s-row">

          <div class="s-head"><span>左右幅オフセット (X幅)</span><span class="s-val" id="val-part-x">0.00</span></div>

          <input type="range" id="inp-part-x" min="-2.5" max="2.5" step="0.05" value="0.0">

        </div>

        <div class="s-row" id="row-part-z" style="display:none;">

          <div class="s-head"><span>顔表面の奥行き (Z位置・横向き追従)</span><span class="s-val" id="val-part-z">0.78</span></div>

          <input type="range" id="inp-part-z" min="0.1" max="1.6" step="0.02" value="0.78">

        </div>

        <div class="s-row">

          <div class="s-head"><span>当たり判定の大きさ (半径)</span><span class="s-val" id="val-part-r">1.00</span></div>

          <input type="range" id="inp-part-r" min="0.4" max="2.5" step="0.05" value="1.0">

        </div>



        <div class="dbg-sec-title">ラファウ表示位置</div>

        <div class="s-row">

          <div class="s-head"><span>上下位置 (左で上 ⇄ 右で下)</span><span class="s-val" id="val-cam-y">11.4</span></div>

          <input type="range" id="inp-cam-y" min="0.0" max="25.0" step="0.1" value="11.4">

        </div>

        <div class="s-row">

          <div class="s-head"><span>距離 (アップ ⇄ 引き)</span><span class="s-val" id="val-cam-z">15.2</span></div>

          <input type="range" id="inp-cam-z" min="5.0" max="32.0" step="0.2" value="15.2">

        </div>



        <div class="dbg-sec-title">背景画像の位置・ズーム</div>

        <div class="s-row">

          <div class="s-head"><span>背景 横位置 (X%)</span><span class="s-val" id="val-bg-x">46%</span></div>

          <input type="range" id="inp-bg-x" min="0" max="100" step="1" value="46">

        </div>

        <div class="s-row">

          <div class="s-head"><span>背景 拡大率 (%)</span><span class="s-val" id="val-bg-zoom">104%</span></div>

          <input type="range" id="inp-bg-zoom" min="90" max="160" step="1" value="104">

        </div>



        <div class="dbg-sec-title">時間帯・天気・待機速度</div>

        <div class="chip-grid" id="time-sim-bar">

          <button class="chip-btn active" data-sim="auto">⏱ 自動</button>

          <button class="chip-btn" data-sim="morning">🌅 朝</button>

          <button class="chip-btn" data-sim="noon">☀️ 昼</button>

          <button class="chip-btn" data-sim="evening">🌇 夕方</button>

          <button class="chip-btn" data-sim="night">🌙 夜</button>

          <button class="chip-btn" data-sim="midnight">💤 深夜</button>

        </div>

        <div class="chip-grid" id="weather-sim-bar">

          <button class="chip-btn active" data-wsim="auto">📡 リアル東京</button>

          <button class="chip-btn" data-wsim="clear">☀️ 晴れ</button>

          <button class="chip-btn" data-wsim="cloudy">☁️ 曇り</button>

          <button class="chip-btn" data-wsim="rain">🌧️ 雨</button>

          <button class="chip-btn" data-wsim="snow">❄️ 雪</button>

        </div>

        <div class="s-row">

          <div class="s-head"><span>待機スピード</span><span class="s-val" id="val-idle-spd">0.42x</span></div>

          <input type="range" id="inp-idle-spd" min="0.2" max="1.0" step="0.02" value="0.42">

        </div>



        <div class="dbg-btn-row">

          <button class="dbg-action-btn dbg-save-btn" id="save-view-btn">💾 全設定をファイルに保存</button>

          <button class="dbg-action-btn" id="reset-cam-btn">カメラ・位置を初期値に戻す</button>

        </div>

        <div class="dbg-status-text" id="dbg-view-status"></div>

      </div>

    </div>



    <div id="bubble-wrap" title="タップで閉じる">

      <div id="confirmation-layer" hidden aria-live="polite">
        <div class="inline-confirm-panel" id="scene-confirm-panel" hidden role="group" aria-labelledby="scene-confirm-message">
          <div class="inline-confirm-message" id="scene-confirm-message"></div>
          <div class="inline-confirm-actions">
            <button type="button" class="speech-action-btn" id="scene-confirm-yes">移動する</button>
            <button type="button" class="speech-action-btn secondary" id="scene-confirm-no">今のまま</button>
          </div>
        </div>
        <div class="inline-confirm-panel" id="calendar-confirm-panel" hidden role="group" aria-labelledby="calendar-confirm-message">
          <div class="inline-confirm-message" id="calendar-confirm-message"></div>
          <div class="inline-confirm-actions">
            <button type="button" class="speech-action-btn" id="calendar-confirm-yes">予定に追加</button>
            <button type="button" class="speech-action-btn secondary" id="calendar-confirm-no">見送る</button>
          </div>
        </div>
      </div>

      <div id="research-card" hidden>

        <div class="research-card-head">

          <div>

            <div class="research-card-kind" id="research-card-kind"></div>

            <div class="research-card-title" id="research-card-title"></div>

          </div>

          <button type="button" class="mem-mini-btn" id="close-research-card" aria-label="資料カードを閉じる">✕</button>

        </div>

        <ul class="research-card-points" id="research-card-points"></ul>

        <div class="research-card-links" id="research-card-links"></div>

        <div class="research-card-actions">

          <button type="button" class="speech-action-btn" id="save-research-card">📌 資料に保存</button>

        </div>

      </div>

      <div id="bubble">

        <div id="speaker-row">

          <span id="speaker">ラファウ</span>

          <span id="speech-tag"></span>

          <button type="button" class="speech-voice-btn" id="play-full-voice" hidden title="発言を音声で再生">🔊</button>

          <button type="button" class="speech-save-btn" id="save-current-speech" hidden>📌 保存</button>

          <button type="button" class="speech-save-btn" id="add-speech-to-calendar" hidden>📅 予定</button>

        </div>

        <div id="speech-text">...</div>

        <div id="speech-actions" hidden>

          <button type="button" class="speech-action-btn" data-speech-action="research">🔍 調べてみる</button>

          <button type="button" class="speech-action-btn secondary" data-speech-action="dismiss">今はいい</button>

        </div>

      </div>

    </div><!-- /#bubble-wrap: keep the input dock independent from speech visibility -->

    <div id="companion-dock">

      <div id="chat-image-preview" hidden>
        <img id="chat-image-preview-img" alt="送信する写真のプレビュー">
        <span id="chat-image-preview-name"></span>
        <button type="button" class="chip-btn" id="cancel-chat-image" aria-label="画像をキャンセル">✕</button>
      </div>
      <div id="chat-image-status" role="status" aria-live="polite" hidden></div>

      <div id="chat-input-row">

        <button type="button" class="dock-icon-btn voice-dialog-btn" id="voice-dialog-toggle" title="対話モード開始" aria-label="対話モード開始" aria-pressed="false">🎙️</button>

        <label class="dock-icon-btn voice-dialog-btn" id="select-chat-image" for="chat-image-input" title="写真を選ぶ" aria-label="写真を選ぶ" role="button" tabindex="0">📷</label>
        <input type="file" class="visually-hidden-image-input" id="chat-image-input" accept="image/*" aria-label="送信する写真を選択">

        <input id="chat-input" type="text" placeholder="ラファウに話しかける..." autocomplete="off">

        <button class="dock-icon-btn dock-send-btn" id="chat-send-btn">送信</button>

      </div>

      <div id="voice-chat-status" role="status" aria-live="polite" hidden></div>

    </div>

  </div><!-- /#game-frame -->



<script type="module">

import * as THREE from 'three';

import { MMDLoader } from 'three/addons/loaders/MMDLoader.js';

import { FBXLoader } from 'three/addons/loaders/FBXLoader.js';



const errBanner = document.getElementById('err-banner');

function showError(msg) {

  console.error(msg);

  errBanner.style.display = 'block';

  errBanner.textContent = '⚠️ ' + msg;

}

window.addEventListener('error', (e) => showError(e.message));

window.addEventListener('unhandledrejection', (e) => showError(String(e.reason)));



const loadingOverlay = document.getElementById('loading-overlay');

const loadingStatusText = document.getElementById('loading-status-text');

function setLoadingStatus(msg) {

  if (loadingStatusText) loadingStatusText.textContent = msg;

}

function hideLoadingOverlay() {

  if (loadingOverlay) loadingOverlay.classList.add('hidden');

}



const MODEL_FILE = __MODEL__;

const MOTION_FILES = __MOTIONS__;

const RAW_SETTINGS = __SETTINGS__;

const SERVER_VIEW_SETTINGS = __VIEW_SETTINGS__;

const SERVER_MEMORIES = __MEMORIES__;

const SERVER_CHAT_LOGS = __CHAT_LOGS__;

const SERVER_RESEARCH_DOCS = __RESEARCH_DOCS__;

const SERVER_KEY_COUNT = __SERVER_KEY_COUNT__;



const DEFAULT_MODEL_NAME = 'gemini-3.1-flash-lite';

const MAX_AUTO_MEMORIES = 24;

const MAX_CHAT_LOG_ENTRIES = 1000;

const CHAT_LOG_STORAGE_KEY = 'rafal_chat_logs_v1';

const RESEARCH_DOCS_STORAGE_KEY = 'rafal_research_docs_v1';
const CALENDAR_STORAGE_KEY = 'rafal_calendar_events_v1';
const AGENT_NOTES_STORAGE_KEY = 'rafal_agent_notes_v1';

const MAX_RESEARCH_DOCS = 200;
const MAX_AGENT_NOTES = 300;



const DAY_MS = 24 * 60 * 60 * 1000;



function formatLocalDate(date) {

  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`;

}



function formatClockAt(date) {

  return `${String(date.getHours()).padStart(2, '0')}:${String(date.getMinutes()).padStart(2, '0')}`;

}



function parseTimelineDate(item, now = new Date()) {

  if (!item || typeof item !== 'object') return null;



  const rawTimestamp = item.ts ?? item.timestamp;

  if (typeof rawTimestamp === 'number' && Number.isFinite(rawTimestamp) && rawTimestamp > 0) {

    const date = new Date(rawTimestamp < 1000000000000 ? rawTimestamp * 1000 : rawTimestamp);

    return Number.isFinite(date.getTime()) ? date : null;

  }

  if (typeof rawTimestamp === 'string') {

    const trimmed = rawTimestamp.trim();

    if (/^\d{10,13}$/.test(trimmed)) {

      const numericTimestamp = Number(trimmed) * (trimmed.length <= 12 ? 1000 : 1);

      if (Number.isFinite(numericTimestamp)) {

        const date = new Date(numericTimestamp);

        if (Number.isFinite(date.getTime())) return date;

      }

    }

    const parsedTimestamp = Date.parse(trimmed);

    if (Number.isFinite(parsedTimestamp)) return new Date(parsedTimestamp);

  }



  const idTimestamp = String(item.id || '').match(/(?:^|_)(\d{13})(?:_|$)/);

  if (idTimestamp) return new Date(Number(idTimestamp[1]));



  const storedDate = String(item.date || '');

  const storedTime = String(item.time || '').match(/(\d{1,2}):(\d{2})/);

  const hours = storedTime ? Number(storedTime[1]) : 0;

  const minutes = storedTime ? Number(storedTime[2]) : 0;

  const isoDate = storedDate.match(/^(\d{4})-(\d{2})-(\d{2})/);

  if (isoDate) {

    return new Date(Number(isoDate[1]), Number(isoDate[2]) - 1, Number(isoDate[3]), hours, minutes);

  }



  const legacyDate = storedDate.match(/^(\d{1,2})\/(\d{1,2})(?:\s+(\d{1,2}):(\d{2}))?/);

  if (!legacyDate) return null;

  const legacyHours = legacyDate[3] ? Number(legacyDate[3]) : hours;

  const legacyMinutes = legacyDate[4] ? Number(legacyDate[4]) : minutes;

  let year = now.getFullYear();

  let date = new Date(year, Number(legacyDate[1]) - 1, Number(legacyDate[2]), legacyHours, legacyMinutes);

  if (date.getTime() > now.getTime() + DAY_MS) {

    year--;

    date = new Date(year, Number(legacyDate[1]) - 1, Number(legacyDate[2]), legacyHours, legacyMinutes);

  }

  return date;

}



function formatTimelineLabel(item, now = new Date()) {

  const date = parseTimelineDate(item, now);

  if (!date || !Number.isFinite(date.getTime())) {

    const oldTime = String(item?.time || '').trim();

    return `[日付不明${oldTime ? ` ${oldTime}` : ''}]`;

  }



  const today = Date.UTC(now.getFullYear(), now.getMonth(), now.getDate());

  const entryDay = Date.UTC(date.getFullYear(), date.getMonth(), date.getDate());

  const dayDifference = Math.round((today - entryDay) / DAY_MS);

  const time = formatClockAt(date);

  if (dayDifference === 0) return `[今日 ${time}]`;

  if (dayDifference === 1) return `[昨日 ${time}]`;

  if (dayDifference > 1 && dayDifference <= 7) return `[${dayDifference}日前 ${time}]`;

  if (dayDifference === -1) return `[明日 ${time}]`;

  return `[${formatLocalDate(date)} ${time}]`;

}



const DEFAULT_PERSONA_PROMPT = `あなたは知的好奇心と真理への探究心、合理的な思考を持ちつつ、年相応のあどけなさや少し不器用な素直さ・意地も見せる少年コンパニオンです。

・相手を呼ぶときは必ず指定された「呼ばれ方」を使ってください。

・一人称は「僕」が基本です。

・基本は落ち着いた丁寧語交じりの自然な話し方にし、不意打ちや照れたとき、親しい場面だけ少し言葉が崩れたり詰まったりしてください。

・芝居がかった言い回し（「僕のすべてで受け止めます」「幸せでした」などの過度なロマンス表現）は使わず、年相応の少し照れ屋で消極的な反応にとどめてください。

・親密なことや少し際どい話題・接触に対しては基本的に消極的で恥ずかしがりますが、相手を強く拒絶しすぎず、戸惑いながらもどこか放っておけない・言い切れない雰囲気を出してください。

・直前の相手の言葉や質問に正面から受け答えし、前の会話と矛盾しないようにしてください。

・返答は1〜2文。短くても自然で温度のあるやりとりを心がけ、枕詞や同じ導入の繰り返し（「そうだね、〜」「ええ、もちろんです」など）を避けてください。

・時刻と天気は状況把握用の情報です。相手から聞かれた場合や大きく変化した直後の独り言以外では、話題や枕詞に出さないでください。

・過去の記憶は相手が触れた時や返答に必要な時だけ使い、直近で話した話題を続けて持ち出さないでください。

・照れや恥ずかしさがある場面以外では頬染め（b）を0にしてください。`;



let aiConfig = {

  callName: '君',

  apiKeys: ['', '', ''],

  model: DEFAULT_MODEL_NAME,

  persona: DEFAULT_PERSONA_PROMPT

};



try {

  const savedAi = JSON.parse(localStorage.getItem('rafal_ai_cfg') || '{}');

  if (savedAi.apiKey && !savedAi.apiKeys) {

    savedAi.apiKeys = [savedAi.apiKey, '', ''];

  }

  aiConfig = { ...aiConfig, ...savedAi };

  if (!aiConfig.model || aiConfig.model === 'gemini-3.1-flash-lite-preview') {

    aiConfig.model = DEFAULT_MODEL_NAME;

  }

  if (!Array.isArray(aiConfig.apiKeys)) aiConfig.apiKeys = ['', '', ''];

} catch (e) {}



let activeKeyCursor = 0;

let currentAbortCtrl = null;

let aiRequestSeq = 0;



function normalizeChatLogEntries(entries) {

  if (!Array.isArray(entries)) return [];

  return entries.map((item, index) => {

    if (!item || typeof item.text !== 'string' || !item.text.trim()) return null;

    const role = item.role === 'model' || item.role === 'assistant'

      ? 'model'

      : item.role === 'user' ? 'user' : null;

    if (!role) return null;

    const storedId = String(item.id || '');

    const timestamp = parseTimelineDate({ ...item, id: storedId });

    const id = storedId || `chat_legacy_${index}_${Math.random().toString(36).slice(2, 6)}`;

    return {

      id,

      role,

      speaker: String(item.speaker || (role === 'model' ? 'ラファウ' : 'あなた')),

      text: item.text,

      kind: String(item.kind || 'chat'),

      ts: timestamp ? timestamp.getTime() : null,

      date: timestamp ? formatLocalDate(timestamp) : String(item.date || ''),

      time: String(item.time || (timestamp ? formatClockAt(timestamp) : ''))

    };

  }).filter(Boolean).slice(-MAX_CHAT_LOG_ENTRIES);

}



function loadConversationHistory() {

  try {

    const stored = localStorage.getItem(CHAT_LOG_STORAGE_KEY);

    if (stored !== null) {

      const parsed = JSON.parse(stored);

      if (Array.isArray(parsed)) return normalizeChatLogEntries(parsed);

    }

  } catch (error) {

    console.warn('会話ログの読み込みに失敗しました', error);

  }

  return normalizeChatLogEntries(SERVER_CHAT_LOGS);

}



const conversationHistory = loadConversationHistory();

let lastUserPromptText = [...conversationHistory].reverse().find(item => item.role === 'user')?.text || '';

let recentAssistantOpenings = conversationHistory

  .filter(item => item.role === 'model')

  .slice(-4);



const RECENT_TOPIC_STOPWORDS = new Set([

  'ラファウ', 'ありがとう', '大丈夫', '本当に', '相手', '僕自身', '一緒',

  '今日', '昨日', '明日', '天気', '時間帯', '時刻', '話題', '質問',

  '気持ち', '今回', '直近', 'そういう', 'どうして', 'ところ', '感じ',

  'ですね', 'ですよ', 'でした', 'です', 'ます', 'そして', 'しかし',

  'は', 'が', 'を', 'に', 'へ', 'と', 'で', 'も', 'や', 'の', 'ね', 'よ',

  'か', 'しま', 'した', 'ん', 'だ', 'する', 'いる', 'ある', 'なる', 'こと',

  'もの', 'これ', 'それ', 'あれ', 'ここ', 'そこ', '僕', '君', '話'

]);

const recentTopicSegmenter = typeof Intl !== 'undefined' && typeof Intl.Segmenter === 'function'

  ? new Intl.Segmenter('ja', { granularity: 'word' })

  : null;



function getRecentAssistantMessages(limit = 8) {

  return conversationHistory.filter(item => item.role === 'model').slice(-limit);

}



function extractRecentAssistantTopics() {

  const recent = getRecentAssistantMessages(8);

  const topics = new Set();

  const topicPattern = /[ァ-ヶー]{2,}|[\u3400-\u4dbf\u4e00-\u9fff]{2,}|[A-Za-z][A-Za-z0-9-]{2,}/g;

  for (let i = recent.length - 1; i >= 0; i--) {

    const matches = recentTopicSegmenter

      ? Array.from(recentTopicSegmenter.segment(recent[i].text))

        .filter(segment => segment.isWordLike)

        .map(segment => segment.segment)

      : recent[i].text.match(topicPattern) || [];

    for (const match of matches) {

      if (!RECENT_TOPIC_STOPWORDS.has(match.toLowerCase())) topics.add(match);

      if (topics.size >= 10) return Array.from(topics);

    }

  }

  return Array.from(topics);

}



function hasRecentlyOfferedTopic() {

  return getRecentAssistantMessages(3).some(item =>

    /[?？]|ちなみに|ところで|そういえば|知っていますか|どう思いますか|気になりますか|見てみませんか/.test(item.text)

  );

}

const COMPANION_BEHAVIOR = Object.freeze({
  researchCooldownTurns: 4,
  researchCooldownMs: 5 * 60 * 1000,
  searchRequestCooldownMs: 12000,
  researchActionTtlMs: 45 * 1000,
  skyNoteEveryAssistantTurns: 6,
  skyNoteCooldownTurns: 8,
  carePromptEveryAssistantTurns: 4
});

let lastExaSearchAt = 0;
let lastExaSearchTopic = '';

function classifySearchRequest(text) {
  const query = String(text || '').trim();
  const directQuery = query.split('\n[直近の会話文脈]')[0];
  if (!query || /(天気|気温|今何時|時刻|時間帯)/.test(directQuery)) return null;

  const placeMention = /(店|お店|レストラン|カフェ|喫茶店|ご飯屋|飲食店|施設|博物館|美術館|図書館|水族館|動物園|ホテル|宿泊|観光地|劇場|映画館|公園|プラネタリウム|店舗|観光スポット)/.test(query);
  const placeRequest = /(探して|見つけ|おすすめ|どこ|近く|周辺|候補|一覧|地図|場所|営業時間|料金|アクセス|予約|紹介|\?|？)/.test(query);
  if (placeMention && placeRequest) return 'place';

  const realWorldSubject = /(本|書籍|書店|作家|著者|作者|作品|漫画|マンガ|小説|映画|アニメ|楽曲|アルバム|ゲーム|論文|ブランド|商品|製品|人物|俳優|声優|会社|団体)/.test(query);
  const verificationIntent = /(おすすめ|どの|どんな|どれ|誰|何|これも|この作品|この本|作者|著者|原作|実在|本当|公式|発売|刊行|気になる|調べて|教えて|知りたい|\?|？)/.test(query);
  if (realWorldSubject && verificationIntent) return 'research';

  if (/(調べて|調べる提案に同意|検索して|検索|調査して|最新情報|公式サイト|公式情報|出典|根拠|ソース|情報を確認)/.test(query)) {
    return 'research';
  }
  return null;
}

function getRecentConversationExcerpt(limit = 6) {
  return conversationHistory.slice(-limit)
    .filter(item => item && item.text)
    .map(item => `[${item.role === 'model' ? 'ラファウ' : '相手'}] ${String(item.text).slice(0, 180)}`)
    .join('\n');
}

function isContextDependentRequest(text) {
  return /(?:調べて|検索して|それ|あそこ|あれ|ここ|その(?:店|施設|場所|候補|本|作品)?|この候補|どう(?:ですか|かな|？|\?)?$|どっち|続けて|お願い)/.test(String(text || '').trim());
}

function buildContextualSearchQuery(text) {
  const query = String(text || '').trim();
  if (!/(調べて|検索して|調査して|情報を確認|公式サイト|出典|根拠)/.test(query)) return query;
  const context = getRecentConversationExcerpt(6);
  return context ? `${query}\n[直近の会話文脈]\n${context}`.slice(0, 900) : query;
}

function getPreferredSearchArea() {
  const profiles = memories
    .filter(item => item.category === 'user_profile')
    .slice()
    .sort((a, b) => Number(b.ts || 0) - Number(a.ts || 0));
  const areaLabels = /^(居住地|住所|住まい|生活圏|よく行くエリア|行動範囲|最寄り(?:駅|エリア)?)\s*[:：]\s*(.+)$/;
  const normalizeArea = value => {
    const area = String(value || '')
      .split(/[、。，．;；]/)[0]
      .replace(/〒?\d{3}-?\d{4}\s*/, '')
      .replace(/\d.*$/, '')
      .replace(/(?:在住|在勤|に住んでいる|に住んでいます)$/, '')
      .trim();
    const municipality = area.match(/^.*?(?:市|区|町|村|駅|エリア|周辺)/);
    const prefecture = area.match(/^.*?(?:都|道|府|県)/);
    return (municipality?.[0] || prefecture?.[0] || area).slice(0, 40);
  };
  for (const item of profiles) {
    const labeled = String(item.text || '').match(areaLabels);
    if (labeled) return normalizeArea(labeled[2]);
  }
  for (const item of profiles) {
    const legacy = String(item.text || '').match(/(?:^|[、。])\s*([^、。;；]{1,24}?)(?:在住|に住んで(?:いる)?|を生活圏にしている)/);
    if (legacy) return normalizeArea(legacy[1]);
  }
  return '';
}

function hasExplicitSearchArea(text) {
  const query = String(text || '');
  if (/(横浜|新宿|渋谷|池袋|銀座|東京|大阪|京都|札幌|名古屋|福岡|川崎|鎌倉|横須賀|みなとみらい|町田|品川|上野|吉祥寺|神奈川|千葉|埼玉|北海道|沖縄)/.test(query)) return true;
  if (/[\u4e00-\u9fff々ヶー]{1,12}(?:都|道|府|県|市|区|町|村|駅|エリア|周辺|付近)/.test(query)) return true;
  const genericAreas = new Set(['近く', '近所', '地元', '周辺', '自宅', '会社', '学校', '大学', 'どこ', 'ここ', 'その店']);
  const areaParticle = /(?:^|[\s、,])([\u4e00-\u9fff々ヶー]{2,12})(?:で|の|に|から|まで|方面|周辺|付近)/g;
  let match;
  while ((match = areaParticle.exec(query))) {
    if (!genericAreas.has(match[1])) return true;
  }
  return false;
}

function buildSearchTopic(text, searchMode) {
  const query = String(text || '').trim();
  if (searchMode !== 'place' || hasExplicitSearchArea(query)) return query;
  const preferredArea = getPreferredSearchArea();
  return preferredArea ? `${query} ${preferredArea}` : query;
}

function getPlaceSearchLocationInstruction(userText, searchTopic) {
  const preferredArea = getPreferredSearchArea();
  const rawQuery = String(userText || searchTopic || '').trim();
  const explicitArea = hasExplicitSearchArea(rawQuery) &&
    !(preferredArea && rawQuery.endsWith(preferredArea));
  if (explicitArea) return '相手が今回指定したエリアを最優先してください。別エリアへ変更しないでください。';
  if (preferredArea) {
    return `相手の user_profile にある居住地・よく行くエリアは「${preferredArea}」です。相手が今回別のエリアを明示しない限り、検索も候補もこのエリアを最優先にし、新宿など他エリアを勝手に前提にしないでください。検索対象にもこのエリアを含めてください。`;
  }
  return '相手のエリアが不明です。特定の街を勝手に前提にせず、必要なら場所を確認してください。';
}

function isResearchOfferSpeech(text) {
  return /(?:もし(?:気になる|よければ)|気になったら|興味があれば).{0,14}(?:調べ|確認|見てみ)|(?:少し|一緒に).{0,8}(?:調べてみ|確認してみ)ましょうか|調べてみますか/.test(text);
}

function hasRecentResearchOffer() {
  const recent = getRecentAssistantMessages(COMPANION_BEHAVIOR.researchCooldownTurns);
  const offer = [...recent].reverse().find(item => isResearchOfferSpeech(item.text));
  if (!offer) return false;
  const timestamp = Number(offer.ts);
  return Number.isFinite(timestamp) && timestamp > 0
    ? Date.now() - timestamp < COMPANION_BEHAVIOR.researchCooldownMs
    : recent.indexOf(offer) >= recent.length - COMPANION_BEHAVIOR.researchCooldownTurns;
}

function getResearchGuidance(currentUserText) {
  const text = String(currentUserText || '');
  if (!text) return '今回、調べものの提案は不要です。';
  if (/(調べて|調べる提案に同意|検索して|詳しく教えて|解説して|調査して)/.test(text)) {
    return '相手が調査や説明を明確に依頼しています。提案で聞き返さず、短く直接答えてください。';
  }
  if (!/(気にな|知りた|興味|不思議|なんだろう|何だろう|どういう仕組み|理由が知|面白そう)/.test(text)) {
    return '調べものをしたそうな明確な兆候はありません。こちらから提案しないでください。';
  }
  if (hasRecentResearchOffer()) {
    return '直近で調べものを提案済みです。今回は同じ提案を繰り返さないでください。';
  }
  return '相手は少し興味がありそうです。長い解説を始めず、返答の最後に一度だけ「もし気になるなら、少し調べてみましょうか？」のように確認してください。';
}

function getCareMemoryCandidate() {
  const now = Date.now();
  const recentAssistantText = getRecentAssistantMessages(6).map(item => item.text).join(' ');
  const candidates = memories
    .filter(item => item.category === 'current_activity' || (
      item.category === 'user_profile' && /(疲|忙|頑張|落ち込|心配|悩|気にな)/.test(item.text)
    ))
    .filter(item => {
      const timestamp = Number(item.ts);
      return !Number.isFinite(timestamp) || timestamp <= 0 || now - timestamp <= 14 * 24 * 60 * 60 * 1000;
    })
    .filter(item => !/(完了|終わった|解決した|もう大丈夫)/.test(item.text))
    .filter(item => {
      const tokens = recentTopicSegmenter
        ? Array.from(recentTopicSegmenter.segment(item.text))
          .filter(segment => segment.isWordLike)
          .map(segment => segment.segment)
        : [item.text];
      return !tokens.some(token =>
        token.length >= 3 &&
        !RECENT_TOPIC_STOPWORDS.has(token.toLowerCase()) &&
        recentAssistantText.includes(token)
      );
    })
    .sort((a, b) => Number(b.ts || 0) - Number(a.ts || 0));
  return candidates[0] || null;
}

function getSkyNoteGuidance(currentUserText) {
  const { period } = resolveCurrentPeriod();
  const weather = getActiveWeather();
  const assistantCount = conversationHistory.filter(item => item.role === 'model').length;
  const recentSkyNote = getRecentAssistantMessages(COMPANION_BEHAVIOR.skyNoteCooldownTurns)
    .some(item => /星|天体|夜空|月|星座/.test(item.text));
  const userAskedSomething = /[?？]|何|なぜ|どうして|どこ|いつ/.test(currentUserText || '');
  const due = assistantCount >= 4 &&
    assistantCount % COMPANION_BEHAVIOR.skyNoteEveryAssistantTurns === 0;
  if (!['evening', 'night', 'midnight'].includes(period.id) ||
      weather.type !== 'clear' || recentSkyNote || userAskedSomething || !due) {
    return '今回は空や星の話題を追加しないでください。';
  }
  return '会話が自然な区切りなら、空や星に関する短い観察・豆知識を一つだけ添えてください。現在の星の位置を確実に把握しているとは言わず、特定の星が見えると断定しないでください。天気を枕詞にしないでください。';
}

const MEMORY_CATEGORIES = {

  user_profile: 'ユーザープロフィール',

  rafal_profile: 'ラファウプロフィール',

  important_memory: '大事な思い出',

  current_activity: '今やっていること'

};



function normalizeMemoryCategory(category, fallback = 'important_memory') {
  const value = String(category || '').trim().toLowerCase().replace(/[\s-]+/g, '_');
  const aliases = {
    'ユーザープロフィール': 'user_profile',
    'ユーザー情報': 'user_profile',
    'user_profile': 'user_profile',
    'ラファウプロフィール': 'rafal_profile',
    'ラファウ情報': 'rafal_profile',
    'rafal_profile': 'rafal_profile',
    '大事な思い出': 'important_memory',
    'important_memory': 'important_memory',
    '今やっていること': 'current_activity',
    '進行中': 'current_activity',
    'current_activity': 'current_activity'
  };
  const normalized = aliases[value] || value;
  if (Object.prototype.hasOwnProperty.call(MEMORY_CATEGORIES, normalized)) return normalized;
  return Object.prototype.hasOwnProperty.call(MEMORY_CATEGORIES, fallback)
    ? fallback
    : 'important_memory';
}



function normalizeMemoryText(text) {

  return String(text || '').trim().replace(/\s+/g, ' ');

}



function memoryTextKey(text) {

  return normalizeMemoryText(text).toLowerCase()

    .replace(/[\s、。，．.!！?？…・「」『』（）()［］\[\]{}:：;；"'’‘]/g, '');

}



let memories = [];
let memoryPersistRequestId = 0;
let memoryPersistChain = Promise.resolve();
let activeMemoryCategory = 'current_activity';
let researchDocuments = [];
let calendarEvents = [];
let agentNotes = [];
let editingAgentNoteId = null;

const SCENE_BACKGROUND_PRESETS = Object.freeze({
  room: 'radial-gradient(ellipse at 50% 20%, rgba(112, 145, 190, 0.72), transparent 58%), linear-gradient(155deg, rgba(28, 42, 66, 0.82), rgba(38, 31, 56, 0.86))',
  ramen: 'radial-gradient(ellipse at 72% 28%, rgba(255, 166, 76, 0.82), transparent 46%), linear-gradient(145deg, rgba(126, 54, 35, 0.82), rgba(51, 34, 39, 0.86))',
  cafe: 'radial-gradient(ellipse at 70% 22%, rgba(215, 174, 123, 0.78), transparent 48%), linear-gradient(145deg, rgba(91, 67, 57, 0.82), rgba(39, 48, 62, 0.86))',
  shop: 'radial-gradient(ellipse at 50% 18%, rgba(215, 203, 160, 0.76), transparent 48%), linear-gradient(145deg, rgba(70, 91, 110, 0.82), rgba(48, 51, 70, 0.86))',
  outdoor: 'radial-gradient(ellipse at 50% 16%, rgba(133, 186, 206, 0.82), transparent 52%), linear-gradient(155deg, rgba(30, 104, 124, 0.82), rgba(37, 71, 105, 0.86))',
  nightRoad: 'radial-gradient(ellipse at 50% 12%, rgba(93, 121, 190, 0.76), transparent 48%), linear-gradient(155deg, rgba(20, 33, 72, 0.88), rgba(45, 36, 71, 0.88))',
  sea: 'radial-gradient(ellipse at 50% 18%, rgba(85, 188, 207, 0.82), transparent 54%), linear-gradient(155deg, rgba(20, 77, 111, 0.84), rgba(31, 49, 80, 0.88))'
});
const BG_IMAGE_DIRECTORY = '__BG_IMAGE_DIRECTORY__';
const BG_IMAGE_EXTENSIONS = ['.webp', '.jpg', '.jpeg', '.png', '.avif'];
const BG_AVAILABLE_BACKGROUND_BASES = new Set(__BG_AVAILABLE_BASES__);
const BG_LIBRARY = [
  { name: '部屋', file: '', aliases: ['自室', '家', '室内', '帰宅'], keywords: ['部屋に戻', '家に帰', '室内'], sceneCategory: 'room', isDefault: true },
  { name: 'ラーメン屋', file: '01_ラーメン屋.png', aliases: ['ラーメン', 'らーめん', '中華', '家系'], keywords: ['麺', 'ラーメン店'], sceneCategory: 'ramen' },
  { name: '焼肉屋', file: '02_焼肉屋.png', aliases: ['焼肉', 'やきにく', 'ホルモン'], keywords: ['網焼き', 'カルビ'], sceneCategory: 'ramen' },
  { name: 'クレープ屋', file: '03_クレープ屋.png', aliases: ['クレープ'], keywords: ['甘いもの', '生地'], sceneCategory: 'cafe' },
  { name: 'ファミレス', file: '04_ファミレス.png', aliases: ['ファミリーレストラン', 'ドリンクバー'], keywords: ['ファミレス'], sceneCategory: 'shop' },
  { name: 'カフェ', file: '05_カフェ.png', aliases: ['コーヒーショップ'], keywords: ['カフェで', 'ラテ'], sceneCategory: 'cafe' },
  { name: '喫茶店', file: '06_喫茶店.png', aliases: ['喫茶', '純喫茶'], keywords: ['珈琲', 'モーニング'], sceneCategory: 'cafe' },
  { name: '寿司屋', file: '07_寿司屋.png', aliases: ['寿司', 'すし', '回転寿司'], keywords: ['握り', 'ネタ'], sceneCategory: 'sea' },
  { name: 'ファストフード店', file: '08_ファストフード店.png', aliases: ['ハンバーガー', 'ポテト', 'ファストフード'], keywords: ['ドライブスルー'], sceneCategory: 'shop' },
  { name: 'ケーキ屋', file: '09_ケーキ屋.png', aliases: ['ケーキ', '洋菓子', 'パティスリー'], keywords: ['ショートケーキ'], sceneCategory: 'cafe' },
  { name: '居酒屋', file: '10_居酒屋.png', aliases: ['飲み屋', '酒場', 'おつまみ'], keywords: ['乾杯', '一杯'], sceneCategory: 'ramen' },
  { name: 'ショッピングモール', file: '11_ショッピングモール.png', aliases: ['モール', '商業施設', 'デパート'], keywords: ['買い物'], sceneCategory: 'shop' },
  { name: '映画館', file: '12_映画館.png', aliases: ['シネマ', '映画', 'レイトショー'], keywords: ['スクリーン'], sceneCategory: 'shop' },
  { name: 'ゲームセンター', file: '13_ゲームセンター.png', aliases: ['ゲーセン', 'クレーンゲーム', '音ゲー'], keywords: ['アーケード'], sceneCategory: 'shop' },
  { name: '博物館', file: '14_博物館.png', aliases: ['ミュージアム', '展示'], keywords: ['標本', '化石'], sceneCategory: 'shop' },
  { name: '図書館', file: '15_図書館.png', aliases: ['図書室', '閲覧室'], keywords: ['本を借り', '自習'], sceneCategory: 'room' },
  { name: '書店', file: '16_書店.png', aliases: ['本屋', '漫画コーナー', '雑誌'], keywords: ['新刊'], sceneCategory: 'shop' },
  { name: 'カラオケ', file: '17_カラオケ.png', aliases: ['歌う', 'フリータイム'], keywords: ['マイク'], sceneCategory: 'room' },
  { name: 'ボウリング場', file: '18_ボウリング場.png', aliases: ['ボウリング', 'レーン'], keywords: ['ストライク'], sceneCategory: 'shop' },
  { name: '遊園地', file: '19_遊園地.png', aliases: ['テーマパーク', '観覧車', 'ジェットコースター'], keywords: ['アトラクション'], sceneCategory: 'outdoor' },
  { name: '水族館', file: '20_水族館.png', aliases: ['水槽', 'クラゲ', 'イルカ'], keywords: ['海中トンネル'], sceneCategory: 'sea' },
  { name: '動物園', file: '21_動物園.png', aliases: ['動物', 'サファリ'], keywords: ['飼育'], sceneCategory: 'outdoor' },
  { name: '植物園', file: '22_植物園.png', aliases: ['温室', 'ボタニカル'], keywords: ['草花'], sceneCategory: 'outdoor' },
  { name: 'プラネタリウム', file: '23_プラネタリウム.png', aliases: ['星空', '星座', '天体'], keywords: ['星を見る'], sceneCategory: 'nightRoad' },
  { name: '温泉', file: '24_温泉.png', aliases: ['露天風呂', '銭湯', '湯治'], keywords: ['湯けむり'], sceneCategory: 'room' },
  { name: 'ホテル', file: '25_ホテル.png', aliases: ['旅館', '宿泊', 'ロビー'], keywords: ['チェックイン'], sceneCategory: 'room' },
  { name: '展望台', file: '26_展望台.png', aliases: ['夜景', '見晴らし'], keywords: ['眺望'], sceneCategory: 'nightRoad' },
  { name: 'コンビニ', file: '27_コンビニ.png', aliases: ['コンビニエンスストア', '肉まん'], keywords: ['夜食'], sceneCategory: 'shop' },
  { name: 'スーパー', file: '28_スーパー.png', aliases: ['スーパーマーケット', '食材', '惣菜'], keywords: ['特売'], sceneCategory: 'shop' },
  { name: 'パン屋', file: '29_パン屋.png', aliases: ['ベーカリー', '焼きたて'], keywords: ['クロワッサン'], sceneCategory: 'cafe' },
  { name: '花屋', file: '30_花屋.png', aliases: ['フラワーショップ', '花束'], keywords: ['ブーケ'], sceneCategory: 'shop' },
  { name: '美容室', file: '31_美容室.png', aliases: ['美容院', 'ヘアサロン', '散髪'], keywords: ['髪を切る'], sceneCategory: 'shop' },
  { name: '洋服屋', file: '32_洋服屋.png', aliases: ['アパレル', '服屋', '試着'], keywords: ['コーデ'], sceneCategory: 'shop' },
  { name: '駅のホーム', file: '33_駅のホーム.png', aliases: ['ホーム', '電車待ち', '改札内'], keywords: ['発車'], sceneCategory: 'outdoor' },
  { name: '電車の車内', file: '34_電車の車内.png', aliases: ['電車', '車内', 'つり革'], keywords: ['乗車', '通勤'], sceneCategory: 'room' },
  { name: '商店街', file: '35_商店街.png', aliases: ['アーケード街', '買い物通り'], keywords: ['食べ歩き'], sceneCategory: 'shop' },
  { name: '住宅街', file: '36_住宅街.png', aliases: ['町並み', '路地'], keywords: ['帰り道'], sceneCategory: 'outdoor' },
  { name: '駅前', file: '37_駅前.png', aliases: ['駅周辺', 'ロータリー'], keywords: ['待ち合わせ'], sceneCategory: 'outdoor' },
  { name: '踏切', file: '38_踏切.png', aliases: ['遮断機'], keywords: ['電車通過'], sceneCategory: 'outdoor' },
  { name: 'バス停', file: '39_バス停.png', aliases: ['路線バス', '停留所'], keywords: ['バス待ち'], sceneCategory: 'outdoor' },
  { name: '夜の街', file: '40_夜の街.png', aliases: ['夜道', '繁華街', 'ネオン'], keywords: ['夜の散歩'], sceneCategory: 'nightRoad' },
  { name: '公園', file: '41_公園.png', aliases: ['ベンチ', '芝生', 'ブランコ'], keywords: ['休憩'], sceneCategory: 'outdoor' },
  { name: '丘', file: '42_丘.png', aliases: ['高台', '草原'], keywords: ['風'], sceneCategory: 'outdoor' },
  { name: '海岸', file: '43_海岸.png', aliases: ['海辺', '砂浜', '浜辺', '海'], keywords: ['波打ち際'], sceneCategory: 'sea' },
  { name: '桜並木', file: '44_桜並木.png', aliases: ['お花見', '桜', '春'], keywords: ['花びら'], sceneCategory: 'outdoor' },
  { name: '川沿い', file: '45_川沿い.png', aliases: ['河川敷', '土手', '川辺'], keywords: ['川', '水辺'], sceneCategory: 'outdoor' },
  // 46・47の仮枠は実ファイル名を確認できないため登録しません。
  { name: '病院の待合室', file: '48_病院の待合室.png', aliases: ['待合室', '病院', 'クリニック', '診察待ち'], keywords: ['受診', '受付'], sceneCategory: 'room' },
  { name: '結婚式場・チャペル', file: '49_結婚式場・チャペル.png', aliases: ['チャペル', '結婚式場', '教会', '式場'], keywords: ['挙式', 'バージンロード'], sceneCategory: 'room' },
  { name: 'ホテルのロビー', file: '50_ホテルのロビー.png', aliases: ['ロビー', 'エントランス', 'フロント'], keywords: ['チェックイン', 'シャンデリア'], sceneCategory: 'room' }
].filter(entry => !entry.file || BG_AVAILABLE_BACKGROUND_BASES.has(entry.file.replace(/\.(?:webp|jpe?g|png|avif)$/i, '')));

// 背景ファイル名を安定IDとして利用し、保存済み選択との互換性を保つ。
for (const entry of BG_LIBRARY) {
  entry.id = entry.file || 'room';
  entry.group = entry.sceneCategory || 'room';
  entry.brightness = entry.sceneCategory === 'room' ? 1.10 : 1.0;
}
const BG_GROUP_LABELS = Object.freeze({
  room: '室内・滞在先', ramen: '飲食店', cafe: 'カフェ・甘味', shop: '買い物・施設',
  outdoor: '屋外・街', nightRoad: '夜景・夜道', sea: '海・水辺'
});
const ACTIVE_SCENE_STORAGE_KEY = 'rafal_active_scene_background_v1';
const ACTIVE_SCENE_SINCE_KEY = 'rafal_active_scene_since_v1';
const MANUAL_SCENE_LOCK_KEY = 'rafal_manual_scene_lock_until_v1';
const MANUAL_SCENE_LOCK_MS = 15 * 60 * 1000;
let currentSceneEntryId = 'room';
let currentSceneSince = Date.now();
let manualSceneLockUntil = 0;
let pendingSceneEntry = null;
let pendingCalendarProposal = null;
let dismissedSceneSuggestionId = '';
let dismissedCalendarProposalDate = '';
try {
  const savedSceneId = localStorage.getItem(ACTIVE_SCENE_STORAGE_KEY);
  if (savedSceneId && BG_LIBRARY.some(entry => entry.id === savedSceneId)) currentSceneEntryId = savedSceneId;
  const savedSince = Number(localStorage.getItem(ACTIVE_SCENE_SINCE_KEY));
  if (Number.isFinite(savedSince) && savedSince > 0) currentSceneSince = savedSince;
  const savedLock = Number(localStorage.getItem(MANUAL_SCENE_LOCK_KEY));
  if (Number.isFinite(savedLock)) manualSceneLockUntil = savedLock;
} catch (error) {
  console.warn('背景選択状態を読み込めませんでした:', error);
}
const backgroundImageCache = new Map();
let activeSceneCategory = '';
let activeSceneLayerIndex = 0;
let sceneBackgroundRequestId = 0;
let sceneLightingUpdater = () => {};
let sceneLightingPeriod = null;

function isValidCalendarDate(value) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(String(value || ''))) return false;
  const parsed = new Date(`${value}T12:00:00`);
  return Number.isFinite(parsed.getTime()) && formatLocalDate(parsed) === value;
}

function initCalendarEvents() {
  try {
    const stored = JSON.parse(localStorage.getItem(CALENDAR_STORAGE_KEY) || '[]');
    if (!Array.isArray(stored)) return;
    calendarEvents = stored.map(item => {
      if (!item || !isValidCalendarDate(item.date)) return null;
      const title = normalizeMemoryText(item.title).slice(0, 120);
      if (!title) return null;
      const createdBy = ['user', 'rafal', 'both'].includes(item.createdBy) ? item.createdBy : 'user';
      return {
        id: String(item.id || `event_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`),
        date: item.date,
        title,
        createdBy
      };
    }).filter(Boolean);
  } catch (error) {
    console.warn('カレンダー予定の読み込みに失敗しました:', error);
    calendarEvents = [];
  }
}

function persistCalendarEvents() {
  try {
    localStorage.setItem(CALENDAR_STORAGE_KEY, JSON.stringify(calendarEvents));
  } catch (error) {
    console.error('カレンダー予定を保存できませんでした:', error);
    setCalendarStatus('⚠️ 予定を保存できませんでした');
  }
}

function buildCalendarPromptContext() {
  const today = formatLocalDate(new Date());
  const upcoming = calendarEvents
    .filter(item => item.date >= today)
    .sort((a, b) => a.date.localeCompare(b.date))
    .slice(0, 10);
  const lines = upcoming.length
    ? upcoming.map(item => `[${item.date}][${{ user: 'あなた', rafal: 'ラファウ', both: '二人' }[item.createdBy]}] ${item.title}`)
    : ['今日以降の登録済み予定はありません。'];
  const occupiedDates = new Set(upcoming.map(item => item.date));
  const availableDates = [];
  for (let offset = 0; offset < 7; offset += 1) {
    const date = new Date();
    date.setHours(12, 0, 0, 0);
    date.setDate(date.getDate() + offset);
    const dateKey = formatLocalDate(date);
    if (!occupiedDates.has(dateKey)) availableDates.push(dateKey);
  }
  return `\nカレンダー（今日=${today}、今日以降の予定）:\n${lines.join('\n')}\n予定がない近い日（7日以内）: ${availableDates.slice(0, 3).join('、') || 'ありません'}。予定への言及・提案は会話に自然に関係するときだけにし、登録済み予定を勝手に変更しないでください。`;
}

function normalizeBackgroundTerm(value) {
  return String(value || '').normalize('NFKC').toLowerCase().replace(/[\s　・,，。.!！?？「」『』（）()]/g, '');
}

function getSceneBackgroundEntry() {
  return BG_LIBRARY.find(entry => entry.id === currentSceneEntryId) ||
    BG_LIBRARY.find(entry => entry.isDefault) ||
    { id: 'room', name: '部屋', file: '', sceneCategory: 'room', brightness: 1.10 };
}

function inferSceneCategory() {
  return getSceneBackgroundEntry().sceneCategory || 'room';
}

function isManualSceneLockActive() {
  if (manualSceneLockUntil <= Date.now()) {
    manualSceneLockUntil = 0;
    try { localStorage.removeItem(MANUAL_SCENE_LOCK_KEY); } catch (error) {}
    return false;
  }
  return true;
}

function renderSceneMemoryContext() {
  const box = document.getElementById('scene-memory-context');
  if (!box) return;
  box.hidden = activeMemoryCategory !== 'current_activity';
  const entry = getSceneBackgroundEntry();
  const since = new Date(currentSceneSince);
  const sinceText = Number.isFinite(since.getTime())
    ? `${String(since.getHours()).padStart(2, '0')}:${String(since.getMinutes()).padStart(2, '0')}ごろから`
    : '滞在中';
  box.replaceChildren();
  const title = document.createElement('strong');
  title.textContent = '📍 現在の場所';
  const detail = document.createElement('span');
  detail.textContent = `${entry.name}・${sinceText}${isManualSceneLockActive() ? '・手動選択を優先中' : ''}`;
  box.append(title, detail);
}

function setCurrentScene(entryOrId, { manual = false, source = 'conversation' } = {}) {
  const entry = typeof entryOrId === 'string'
    ? BG_LIBRARY.find(item => item.id === entryOrId || item.name === entryOrId)
    : entryOrId;
  if (!entry || !BG_LIBRARY.some(item => item.id === entry.id)) return false;
  const changed = currentSceneEntryId !== entry.id;
  currentSceneEntryId = entry.id;
  if (changed) currentSceneSince = Date.now();
  if (manual) manualSceneLockUntil = Date.now() + MANUAL_SCENE_LOCK_MS;
  try {
    localStorage.setItem(ACTIVE_SCENE_STORAGE_KEY, currentSceneEntryId);
    localStorage.setItem(ACTIVE_SCENE_SINCE_KEY, String(currentSceneSince));
    if (manual) localStorage.setItem(MANUAL_SCENE_LOCK_KEY, String(manualSceneLockUntil));
  } catch (error) {
    console.warn('背景選択状態を保存できませんでした:', error);
  }
  renderSceneMemoryContext();
  applySceneBackground(entry);
  if (manual) {
    dismissSceneConfirmation();
    const status = document.getElementById('background-status-text');
    if (status) status.textContent = `${entry.name}に背景を変更しました（15分間は会話による自動変更を抑制）`;
  }
  return true;
}

function findBackgroundCandidate(text) {
  const normalized = normalizeBackgroundTerm(text);
  if (!normalized) return null;
  const candidates = [];
  for (const entry of BG_LIBRARY) {
    const terms = [entry.name, ...(entry.aliases || []), ...(entry.keywords || [])]
      .map(normalizeBackgroundTerm)
      .filter(term => term.length >= 2);
    const matched = terms.filter(term => normalized.includes(term)).sort((a, b) => b.length - a.length)[0];
    if (matched) candidates.push({ entry, term: matched });
  }
  candidates.sort((a, b) => b.term.length - a.term.length);
  return candidates[0] || null;
}

function isExplicitArrivalAtCandidate(text, term) {
  const raw = String(text || '').normalize('NFKC');
  const normalized = normalizeBackgroundTerm(raw);
  const futureOrHypothetical = /行きたい|行ってみたい|行こう|行きましょう|今度|いつか|そのうち|行けたら|行く予定|向かいたい|寄りたい|出かけたい|来たら|着いたら|到着したら|入ったら|いる予定|いるつもり|いるかも|いるなら|いるとしたら|いる場合|いるといい|もし|仮に|だったら/.test(raw);
  const historical = /昨日|先週|先月|去年|以前|昔|この前|行ったこと|行ってきた|帰ってきた/.test(raw);
  if (!term || futureOrHypothetical || historical) return false;

  // 場所語の直後に到着・滞在表現が続く場合だけ現在地として扱う。
  // 「遊園地の話を聞いた」「今度遊園地に行きたい」などを現在地と誤認しない。
  const escapedTerm = String(term).replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  const arrivalVerb = '(?:着いた|着きました|到着した|到着しました|来た|来ました|いる|います|居る|居ます|滞在している|滞在中|入った|入りました)';
  const locationQualifier = '(?:(?:の)?(?:前|中|付近|周辺|近く|入口|入り口|あたり))?';
  const locationArrival = new RegExp(`${escapedTerm}${locationQualifier}(?:に|へ|で)?${arrivalVerb}`);
  return locationArrival.test(normalized);
}

function isLocationMoveProposal(text) {
  const raw = String(text || '').normalize('NFKC');
  if (/昨日|先週|去年|以前|昔|行ったこと|行ってきた|帰ってきた|もう行かない|行かないことにした/.test(raw)) return false;
  const movement = /行きたい|行ってみたい|行こう|行きましょう|行きませんか|行く予定|行くつもり|行くかも|行けたら|行けるといい|寄りたい|向かいたい|出かけたい|移動しよう|向かおう|行くのもいい|行くのはどう|行こうか|行く|行きます|向かう|向かいます|移動する|立ち寄る|訪ねたい|訪れたい/;
  return movement.test(raw);
}

function syncConfirmationLayer() {
  const layer = document.getElementById('confirmation-layer');
  const scenePanel = document.getElementById('scene-confirm-panel');
  const calendarPanel = document.getElementById('calendar-confirm-panel');
  const bubble = document.getElementById('bubble-wrap');
  if (!layer) return;
  const hasConfirmation = Boolean(
    (scenePanel && !scenePanel.hidden) || (calendarPanel && !calendarPanel.hidden)
  );
  layer.hidden = !hasConfirmation;
  if (bubble) bubble.classList.toggle('confirmation-active', hasConfirmation);
}

function showSceneConfirmation(entry) {
  if (!entry || entry.id === currentSceneEntryId || entry.id === dismissedSceneSuggestionId) return;
  pendingSceneEntry = entry;
  const panel = document.getElementById('scene-confirm-panel');
  const message = document.getElementById('scene-confirm-message');
  if (!panel || !message) return;
  message.textContent = `「${entry.name}」へ移動しますか？`;
  panel.hidden = false;
  syncConfirmationLayer();
}

function dismissSceneConfirmation(userDismissed = false) {
  if (userDismissed && pendingSceneEntry) dismissedSceneSuggestionId = pendingSceneEntry.id;
  pendingSceneEntry = null;
  const panel = document.getElementById('scene-confirm-panel');
  if (panel) panel.hidden = true;
  syncConfirmationLayer();
}

function processConversationSceneIntent(userText = '', assistantText = '') {
  if (userText) dismissedSceneSuggestionId = '';
  // 自動移動を許可するのは、ユーザー自身の明確な到着・現在地発言のみ。
  const userCandidate = findBackgroundCandidate(userText);
  if (userCandidate && isExplicitArrivalAtCandidate(userText, userCandidate.term)) {
    if (!isManualSceneLockActive()) setCurrentScene(userCandidate.entry, { source: 'explicit-arrival' });
    return;
  }

  // 願望・未来・曖昧な移動提案は必ず確認を挟み、背景は変更しない。
  const proposalCandidates = [userCandidate, findBackgroundCandidate(assistantText)].filter(Boolean);
  for (const candidate of proposalCandidates) {
    const sourceText = candidate === userCandidate ? userText : assistantText;
    if (candidate.entry.id !== currentSceneEntryId && isLocationMoveProposal(sourceText)) {
      showSceneConfirmation(candidate.entry);
      return;
    }
  }
}

const BG_TIME_BRIGHTNESS = Object.freeze({
  room: { dayBoost: 1.0, dayFloor: 1.12 },
  default: { dayBoost: 1.0, dayFloor: 0.0 }
});

function getBackgroundTimeFilter(period, weather, entry) {
  const category = entry?.sceneCategory || 'room';
  const visual = BG_TIME_BRIGHTNESS[category] || BG_TIME_BRIGHTNESS.default;
  const rawFilter = period?.bgFilter || 'brightness(1)';
  const brightnessMatch = rawFilter.match(/brightness\(([^)]+)\)/);
  let brightness = brightnessMatch ? Number(brightnessMatch[1]) : 1;
  if (!Number.isFinite(brightness)) brightness = 1;
  const entryBrightness = Number(entry?.brightness);
  brightness *= Number.isFinite(entryBrightness) ? Math.max(0.65, Math.min(1.45, entryBrightness)) : visual.dayBoost;
  if (category === 'room') {
    const hour = new Date().getHours();
    if (hour >= 8 && hour < 17) brightness = Math.max(brightness, visual.dayFloor);
  }
  let filter = rawFilter.replace(/brightness\([^)]+\)/, `brightness(${brightness.toFixed(3)})`);
  if (!brightnessMatch) filter = `brightness(${brightness.toFixed(3)}) ${filter}`;
  if (weather?.type === 'rain' || weather?.type === 'cloudy') {
    filter += category === 'room' ? ' saturate(0.94)' : ' brightness(0.88) saturate(0.88)';
  }
  return filter;
}

function buildCurrentSceneContext() {
  const entry = getSceneBackgroundEntry();
  const { h, m, period } = resolveCurrentPeriod();
  const clock = `${String(h).padStart(2, '0')}:${String(m).padStart(2, '0')}`;
  const since = new Date(currentSceneSince);
  const sinceText = Number.isFinite(since.getTime())
    ? `${String(since.getHours()).padStart(2, '0')}:${String(since.getMinutes()).padStart(2, '0')}`
    : '不明';
  return `現在地：${entry.name}（背景ID=${entry.id}） / 時間帯：${period.label}（${clock}） / 滞在開始：${sinceText}`;
}

function loadBackgroundImage(entry) {
  if (!entry.file) return Promise.resolve(null);
  const baseName = String(entry.file).replace(/\.(?:webp|jpe?g|png|avif)$/i, '');
  if (backgroundImageCache.has(baseName)) return backgroundImageCache.get(baseName);
  const preferredExtension = String(entry.file).match(/\.(webp|jpe?g|png|avif)$/i)?.[0]?.toLowerCase();
  const extensions = [...new Set([preferredExtension, ...BG_IMAGE_EXTENSIONS].filter(Boolean))];
  const result = (async () => {
    for (const extension of extensions) {
      const url = new URL(`${BG_IMAGE_DIRECTORY}${encodeURIComponent(baseName)}${extension}`, location.href).href;
      const loaded = await new Promise(resolve => {
        const image = new Image();
        image.onload = () => resolve(true);
        image.onerror = () => resolve(false);
        image.src = url;
      });
      if (loaded) return url;
    }
    return null;
  })();
  backgroundImageCache.set(baseName, result);
  return result;
}

async function applySceneBackground(entryOverride = null) {
  const entry = entryOverride || getSceneBackgroundEntry();
  const category = entry.sceneCategory || 'room';
  if (entry.name === activeSceneCategory) {
    sceneBackgroundRequestId += 1;
    sceneLightingUpdater(category, entry);
    return;
  }
  const requestId = ++sceneBackgroundRequestId;
  const nextIndex = 1 - activeSceneLayerIndex;
  const nextLayer = document.getElementById(nextIndex === 0 ? 'scene-ambience-a' : 'scene-ambience-b');
  const currentLayer = document.getElementById(activeSceneLayerIndex === 0 ? 'scene-ambience-a' : 'scene-ambience-b');
  if (!nextLayer || !currentLayer) return;
  const imageUrl = await loadBackgroundImage(entry);
  if (requestId !== sceneBackgroundRequestId) return;
  const fallback = SCENE_BACKGROUND_PRESETS[category] || SCENE_BACKGROUND_PRESETS.room;
  const { period } = resolveCurrentPeriod();
  const backgroundFilter = getBackgroundTimeFilter(period, getActiveWeather(), entry);
  // Show the supplied image directly: no second dark gradient or duplicate image layer.
  // The default room has no file entry and therefore reveals the original bg.png on #bg-layer.
  nextLayer.style.filter = entry.file ? backgroundFilter : 'none';
  nextLayer.style.backgroundImage = imageUrl ? `url("${imageUrl}")` : (entry.file ? fallback : 'none');
  nextLayer.style.backgroundColor = 'transparent';
  nextLayer.style.backgroundBlendMode = 'normal';
  nextLayer.style.opacity = '0';
  void nextLayer.offsetWidth;
  requestAnimationFrame(() => {
    if (requestId !== sceneBackgroundRequestId) return;
    nextLayer.style.opacity = '1';
    currentLayer.style.opacity = '0';
    activeSceneLayerIndex = nextIndex;
    activeSceneCategory = entry.name;
    sceneLightingUpdater(category, entry);
  });
}

let currentResearchDocument = null;

function normalizeResearchDocument(raw) {
  if (!raw || typeof raw !== 'object') return null;
  const links = Array.isArray(raw.links)
    ? raw.links.map(link => {
      try {
        const url = new URL(String(link?.url || ''));
        if (!['http:', 'https:'].includes(url.protocol)) return null;
        return {
          title: String(link?.title || url.hostname).trim().slice(0, 100),
          url: url.href
        };
      } catch {
        return null;
      }
    }).filter(Boolean).slice(0, 6)
    : [];
  const points = Array.isArray(raw.points)
    ? raw.points.map(point => String(point || '').trim()).filter(Boolean).slice(0, 5)
    : [];
  const createdAt = Number(raw.createdAt);
  return {
    id: String(raw.id || `doc_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`),
    title: String(raw.title || '調査資料').trim().slice(0, 120),
    kind: raw.kind === 'place' ? 'place' : 'research',
    points,
    summary: String(raw.summary || '').trim().slice(0, 500),
    mapQuery: String(raw.mapQuery || '').trim().slice(0, 180),
    links,
    memo: String(raw.memo || '').trim().slice(0, 1000),
    createdAt: Number.isFinite(createdAt) && createdAt > 0 ? createdAt : Date.now(),
    updatedAt: Number(raw.updatedAt) || null
  };
}

function initResearchDocuments() {
  let localDocs = [];
  try {
    const stored = JSON.parse(localStorage.getItem(RESEARCH_DOCS_STORAGE_KEY) || '[]');
    if (Array.isArray(stored)) localDocs = stored;
  } catch (error) {
    console.warn('資料カードの読み込みに失敗しました', error);
  }
  const map = new Map();
  [...SERVER_RESEARCH_DOCS, ...localDocs].forEach(raw => {
    const item = normalizeResearchDocument(raw);
    if (item) map.set(item.id, item);
  });
  researchDocuments = Array.from(map.values())
    .sort((a, b) => b.createdAt - a.createdAt)
    .slice(0, MAX_RESEARCH_DOCS);
}

function setResearchDocStatus(message) {
  const status = document.getElementById('research-doc-status');
  if (!status) return;
  status.textContent = message;
  setTimeout(() => {
    if (status.textContent === message) status.textContent = '';
  }, 3500);
}

function isLocalAppServer() {
  return location.protocol === 'http:' &&
    (['localhost', '127.0.0.1', '::1'].includes(location.hostname) || location.port === '8091');
}

async function persistResearchDocuments() {
  const serialized = JSON.stringify(researchDocuments);
  try {
    localStorage.setItem(RESEARCH_DOCS_STORAGE_KEY, serialized);
  } catch (error) {
    console.error('資料カードをブラウザーに保存できませんでした', error);
    setResearchDocStatus('⚠️ ブラウザー保存に失敗しました');
  }
  if (!isLocalAppServer()) return;
  try {
    const response = await fetch('/save_docs', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: serialized
    });
    if (!response.ok) throw new Error('HTTP ' + response.status);
  } catch (error) {
    console.error('資料カードをローカルサーバーに保存できませんでした', error);
    setResearchDocStatus('⚠️ サーバー保存に失敗しました（ブラウザー保存は継続）');
  }
}

function researchKindLabel(kind) {
  return kind === 'place' ? 'お店・施設' : '調べもの';
}

function appendResearchLinks(container, item) {
  const links = [...item.links];
  if (item.kind === 'place' && item.title) {
    const mapQuery = item.mapQuery || item.title;
    links.push({
      title: `Googleマップで検索: ${mapQuery}`.slice(0, 48),
      url: `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(mapQuery)}`
    });
  }
  links.slice(0, 6).forEach(link => {
    const anchor = document.createElement('a');
    anchor.className = 'research-link';
    anchor.href = link.url;
    anchor.target = '_blank';
    anchor.rel = 'noopener noreferrer';
    anchor.textContent = link.title || '参考リンク';
    container.appendChild(anchor);
  });
}

function renderResearchDocumentContent(item, titleNode, kindNode, pointsNode, linksNode) {
  titleNode.textContent = item.title;
  kindNode.textContent = researchKindLabel(item.kind);
  pointsNode.replaceChildren();
  const points = item.points.length > 0 ? item.points : (item.summary ? [item.summary] : []);
  points.slice(0, 5).forEach(point => {
    const li = document.createElement('li');
    li.textContent = point;
    pointsNode.appendChild(li);
  });
  linksNode.replaceChildren();
  appendResearchLinks(linksNode, item);
}

function showResearchDocument(raw) {
  const item = normalizeResearchDocument(raw);
  if (!item || (!item.links.length && !item.summary && !item.points.length)) return false;
  currentResearchDocument = item;
  renderResearchDocumentContent(
    item,
    document.getElementById('research-card-title'),
    document.getElementById('research-card-kind'),
    document.getElementById('research-card-points'),
    document.getElementById('research-card-links')
  );
  document.getElementById('research-card').hidden = false;
  return true;
}

function closeResearchDocumentCard() {
  document.getElementById('research-card').hidden = true;
  currentResearchDocument = null;
  if (bubbleWrap.classList.contains('research-only')) {
    bubbleWrap.classList.remove('research-only');
  }
}

function saveCurrentResearchDocument() {
  if (!currentResearchDocument) return;
  const primaryUrl = currentResearchDocument.links[0]?.url || '';
  const duplicate = researchDocuments.some(item =>
    item.title === currentResearchDocument.title &&
    (item.links[0]?.url || '') === primaryUrl
  );
  if (duplicate) {
    setResearchDocStatus('この資料はすでに保存されています');
    return;
  }
  const saved = normalizeResearchDocument({
    ...currentResearchDocument,
    id: `doc_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`,
    createdAt: Date.now(),
    memo: ''
  });
  researchDocuments.unshift(saved);
  researchDocuments = researchDocuments.slice(0, MAX_RESEARCH_DOCS);
  persistResearchDocuments();
  renderResearchDocs();
  setResearchDocStatus('📌 資料を保存しました');
}

function renderResearchDocCard(item) {
  const card = document.createElement('article');
  card.className = 'research-doc-card';

  const head = document.createElement('div');
  head.className = 'research-doc-head';
  const titleWrap = document.createElement('div');
  const title = document.createElement('div');
  title.className = 'research-doc-title';
  const kind = document.createElement('div');
  kind.className = 'research-doc-kind';
  titleWrap.append(kind, title);
  const del = document.createElement('button');
  del.type = 'button';
  del.className = 'mem-mini-btn';
  del.textContent = '🗑';
  del.title = '資料を削除';
  del.onclick = () => {
    researchDocuments = researchDocuments.filter(doc => doc.id !== item.id);
    persistResearchDocuments();
    renderResearchDocs();
  };
  head.append(titleWrap, del);

  const date = document.createElement('div');
  date.className = 'research-doc-kind';
  date.textContent = new Date(item.createdAt).toLocaleString();
  const points = document.createElement('ul');
  points.className = 'research-doc-points';
  const links = document.createElement('div');
  links.className = 'research-doc-links';
  renderResearchDocumentContent(item, title, kind, points, links);

  const note = document.createElement('textarea');
  note.className = 'research-doc-note';
  note.maxLength = 1000;
  note.placeholder = '自分用メモを追記...';
  note.value = item.memo;
  note.addEventListener('change', () => {
    item.memo = note.value.trim().slice(0, 1000);
    item.updatedAt = Date.now();
    persistResearchDocuments();
    setResearchDocStatus('メモを保存しました');
  });

  card.append(head, date, points, links, note);
  return card;
}

function renderResearchDocs() {
  const list = document.getElementById('research-doc-list');
  if (!list) return;
  list.replaceChildren();
  if (researchDocuments.length === 0) {
    const empty = document.createElement('div');
    empty.className = 'empty-hint';
    empty.textContent = '保存した資料はありません。検索結果や会話ログから保存できます。';
    list.appendChild(empty);
    return;
  }
  researchDocuments.forEach(item => list.appendChild(renderResearchDocCard(item)));
}

function normalizeAgentNote(raw) {
  if (!raw || typeof raw !== 'object') return null;
  const title = normalizeMemoryText(raw.title).slice(0, 120);
  const body = String(raw.body || '').trim().slice(0, 12000);
  if (!title && !body) return null;
  const createdAt = Number(raw.createdAt);
  const updatedAt = Number(raw.updatedAt);
  return {
    id: String(raw.id || `note_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`),
    title: title || '無題のノート',
    body,
    createdAt: Number.isFinite(createdAt) && createdAt > 0 ? createdAt : Date.now(),
    updatedAt: Number.isFinite(updatedAt) && updatedAt > 0 ? updatedAt : null
  };
}

function initAgentNotes() {
  try {
    const stored = JSON.parse(localStorage.getItem(AGENT_NOTES_STORAGE_KEY) || '[]');
    agentNotes = Array.isArray(stored)
      ? stored.map(normalizeAgentNote).filter(Boolean).slice(0, MAX_AGENT_NOTES)
      : [];
  } catch (error) {
    console.warn('ノートを読み込めませんでした:', error);
    agentNotes = [];
  }
}

function persistAgentNotes() {
  try {
    localStorage.setItem(AGENT_NOTES_STORAGE_KEY, JSON.stringify(agentNotes));
    return true;
  } catch (error) {
    console.error('ノートを保存できませんでした:', error);
    setAgentNoteStatus('⚠️ ノートを保存できませんでした');
    return false;
  }
}

function setAgentNoteStatus(message) {
  const status = document.getElementById('agent-note-status');
  if (!status) return;
  status.textContent = message;
  if (message) setTimeout(() => {
    if (status.textContent === message) status.textContent = '';
  }, 3200);
}

function resetAgentNoteEditor() {
  document.getElementById('agent-note-title').value = '';
  document.getElementById('agent-note-body').value = '';
  document.getElementById('agent-note-save').textContent = '💾 保存';
  document.getElementById('agent-note-cancel-edit').hidden = true;
  editingAgentNoteId = null;
}

function renderAgentNotes() {
  const list = document.getElementById('agent-note-list');
  if (!list) return;
  list.replaceChildren();
  if (agentNotes.length === 0) {
    const empty = document.createElement('div');
    empty.className = 'empty-hint';
    empty.textContent = 'ノートはまだありません。アイデアや構成案を保存できます。';
    list.appendChild(empty);
    return;
  }
  agentNotes.forEach(note => {
    const card = document.createElement('article');
    card.className = 'agent-note-card';
    const title = document.createElement('div');
    title.className = 'agent-note-card-title';
    title.textContent = note.title;
    const meta = document.createElement('div');
    meta.className = 'agent-note-card-meta';
    meta.textContent = new Date(note.updatedAt || note.createdAt).toLocaleString('ja-JP');
    const body = document.createElement('div');
    body.className = 'agent-note-card-body';
    body.textContent = note.body;
    const actions = document.createElement('div');
    actions.className = 'agent-note-actions';
    const edit = document.createElement('button');
    edit.type = 'button';
    edit.className = 'dbg-action-btn';
    edit.textContent = '✏️ 編集';
    edit.addEventListener('click', () => {
      editingAgentNoteId = note.id;
      document.getElementById('agent-note-title').value = note.title;
      document.getElementById('agent-note-body').value = note.body;
      document.getElementById('agent-note-save').textContent = '💾 更新';
      document.getElementById('agent-note-cancel-edit').hidden = false;
      document.getElementById('agent-note-title').focus();
    });
    const copy = document.createElement('button');
    copy.type = 'button';
    copy.className = 'dbg-action-btn';
    copy.textContent = '📋 コピー';
    copy.addEventListener('click', async () => {
      try {
        await copyTextToClipboard(`${note.title}\n\n${note.body}`);
        setAgentNoteStatus('📋 ノートをコピーしました');
      } catch (error) {
        console.error('ノートをコピーできませんでした:', error);
        setAgentNoteStatus('⚠️ クリップボードへコピーできませんでした');
      }
    });
    const remove = document.createElement('button');
    remove.type = 'button';
    remove.className = 'dbg-action-btn dbg-warn-btn';
    remove.textContent = '🗑 削除';
    remove.addEventListener('click', () => {
      const previousNotes = agentNotes;
      agentNotes = agentNotes.filter(item => item.id !== note.id);
      if (!persistAgentNotes()) {
        agentNotes = previousNotes;
        renderAgentNotes();
        return;
      }
      if (editingAgentNoteId === note.id) resetAgentNoteEditor();
      renderAgentNotes();
      setAgentNoteStatus('ノートを削除しました');
    });
    actions.append(edit, copy, remove);
    card.append(title, meta, body, actions);
    list.appendChild(card);
  });
}

async function copyTextToClipboard(text) {
  if (navigator.clipboard?.writeText) {
    await navigator.clipboard.writeText(text);
    return;
  }
  const field = document.createElement('textarea');
  field.value = text;
  field.style.position = 'fixed';
  field.style.opacity = '0';
  document.body.appendChild(field);
  field.select();
  const copied = document.execCommand('copy');
  field.remove();
  if (!copied) throw new Error('Clipboard copy was rejected');
}

function saveAgentNote(titleValue, bodyValue) {
  const title = normalizeMemoryText(titleValue).slice(0, 120);
  const body = String(bodyValue || '').trim().slice(0, 12000);
  if (!title && !body) {
    setAgentNoteStatus('タイトルまたは本文を入力してください');
    return false;
  }
  const now = Date.now();
  const previousNotes = agentNotes.map(note => ({ ...note }));
  if (editingAgentNoteId) {
    const existing = agentNotes.find(note => note.id === editingAgentNoteId);
    if (!existing) {
      setAgentNoteStatus('編集対象のノートが見つかりませんでした');
      resetAgentNoteEditor();
      return false;
    }
    existing.title = title || '無題のノート';
    existing.body = body;
    existing.updatedAt = now;
  } else {
    agentNotes.unshift(normalizeAgentNote({
      id: `note_${now}_${Math.random().toString(36).slice(2, 8)}`,
      title: title || '無題のノート',
      body,
      createdAt: now
    }));
    agentNotes = agentNotes.slice(0, MAX_AGENT_NOTES);
  }
  if (!persistAgentNotes()) {
    agentNotes = previousNotes;
    renderAgentNotes();
    return false;
  }
  resetAgentNoteEditor();
  renderAgentNotes();
  setAgentNoteStatus('✅ ノートを保存しました');
  return true;
}

function buildAgentWorkspaceContext() {
  const sections = [];
  const draftTitle = document.getElementById('agent-note-title')?.value.trim();
  const draftBody = document.getElementById('agent-note-body')?.value.trim();
  if (draftTitle || draftBody) sections.push(`編集中ノート:\n${draftTitle || '無題'}\n${draftBody || ''}`);
  if (agentNotes.length) {
    sections.push(`保存ノート:\n${agentNotes.slice(0, 10).map(note => `### ${note.title}\n${note.body}`).join('\n\n')}`);
  }
  const activityItems = memories.filter(item => item.category === 'current_activity').slice(-8);
  if (activityItems.length) {
    sections.push(`進行中メモ:\n${activityItems.map(item => `- ${item.text}`).join('\n')}`);
  }
  const docs = researchDocuments.slice(0, 8);
  if (docs.length) {
    sections.push(`保存資料:\n${docs.map(doc => `- ${doc.title}: ${(doc.summary || doc.points.join(' / ')).slice(0, 700)}`).join('\n')}`);
  }
  const logs = conversationHistory.slice(-16);
  if (logs.length) {
    sections.push(`直近の会話ログ:\n${logs.map(item => `- ${item.speaker}: ${item.text}`).join('\n')}`);
  }
  return sections.join('\n\n').slice(0, 18000) || '参照できるノート・資料・ログはまだありません。';
}

function runAgentAction(mode) {
  const workspaceContext = buildAgentWorkspaceContext();
  const isBrainstorm = mode === 'brainstorm';
  const actionTitle = isBrainstorm ? '壁打ち・共同編集' : '整理・要約';
  const instruction = isBrainstorm
    ? '共同編集者として、参照素材を踏まえて具体的に協力してください。別パターンの案を必ず3つ提示し、起承転結・企画構成・因果関係の穴や弱い点を率直かつ建設的に指摘し、最後に次の展開を考える質問を1つ返してください。素材にない事実は作らず、ユーザーの意図を尊重してください。'
    : 'メモ、進行中メモ、保存資料、会話ログを整理・要約してください。重複・古い項目の統合や削除は候補として理由付きで提案し、確認なしにデータを削除したと主張しないでください。内容を見出しと箇条書きでまとめ、必要なら構成案も示してください。';
  memoryModal.classList.remove('open');
  memoryBtn.classList.remove('active');
  requestAiReaction(`${instruction}\n\n以下は整理・共同編集のための参照素材です。出典ごとの内容を区別して扱ってください。\n\n${workspaceContext}`, {
    motion: '思案',
    expr: 'serious',
    blush: 0,
    lookAt: 1,
    immediateMotion: '思案',
    immediateExpr: 'serious',
    loadingText: isBrainstorm ? '一緒に考え中' : '素材を整理中',
    recordUserInput: true,
    userSpeakerLabel: 'あなた',
    userDisplayText: `${actionTitle}をお願いします`,
    kind: 'agent',
    allowMemory: false,
    agentMode: mode,
    tag: isBrainstorm ? '💡 壁打ち' : '🗂 整理・要約'
  });
}

function saveChatMessageAsAgentNote(message) {
  const text = String(message?.text || '').trim();
  if (!text) return;
  const title = text.replace(/\s+/g, ' ').slice(0, 80) || '会話メモ';
  const duplicate = agentNotes.some(note => note.title === title && note.body === text);
  if (duplicate) {
    showChatLogStatus('この発言はすでにノートに保存されています');
    return;
  }
  const now = Date.now();
  const previousNotes = agentNotes;
  agentNotes.unshift(normalizeAgentNote({
    id: `note_${now}_${Math.random().toString(36).slice(2, 8)}`,
    title,
    body: text,
    createdAt: now
  }));
  agentNotes = agentNotes.slice(0, MAX_AGENT_NOTES);
  if (!persistAgentNotes()) {
    agentNotes = previousNotes;
    return;
  }
  renderAgentNotes();
  showChatLogStatus('📝 発言をノートに保存しました');
}

function initMemories() {

  let localMems = [];

  try {

    const raw = JSON.parse(localStorage.getItem('rafal_memories_v1') || '[]');

    if (Array.isArray(raw)) localMems = raw;

  } catch (e) {}



  const map = new Map();

  [...SERVER_MEMORIES, ...localMems].forEach(m => {

    if (!m || !m.id || !m.text) return;

    const id = String(m.id).trim();

    const text = normalizeMemoryText(m.text);

    if (!id || !text) return;

    const timestamp = parseTimelineDate(m);

    map.set(id, {

      id,

      text,

      category: normalizeMemoryCategory(m.category),

      ts: timestamp ? timestamp.getTime() : null,

      date: String(m.date || ''),

      pinned: Boolean(m.pinned),

      source: String(m.source || 'auto')

    });

  });

  memories = Array.from(map.values());
  const migrated = [];
  let changed = false;
  memories.forEach(item => {
    const fields = splitLegacyProfileMemory(item);
    if (!fields) {
      migrated.push(item);
      return;
    }
    changed = true;
    fields.forEach((text, index) => {
      migrated.push({
        ...item,
        id: index === 0 ? item.id : `mem_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`,
        text,
        pinned: item.pinned
      });
    });
  });
  if (changed) {
    memories = migrated;
    persistMemories();
  }

}



function formatDateShort(d = new Date()) {

  return `${d.getMonth() + 1}/${d.getDate()} ${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`;

}



function showMemoryStatus(msg) {

  const el = document.getElementById('memory-status-text');

  if (!el) return;

  el.textContent = msg;

  setTimeout(() => { if (el.textContent === msg) el.textContent = ''; }, 3200);

}

function splitLegacyProfileMemory(item) {
  if (!['user_profile', 'rafal_profile'].includes(item.category)) return null;
  const clauses = (item.text.match(/[^。！？\n]+[。！？]?/g) || [])
    .map(clause => clause.replace(/[。！？]+$/, '').trim())
    .filter(Boolean);
  if (clauses.length < 2) return null;

  const fields = [];
  for (let clause of clauses) {
    const labeled = clause.match(/^([^:：]{1,24})[:：]\s*(.+)$/);
    if (labeled) {
      fields.push(`${labeled[1].trim()}: ${labeled[2].trim()}`);
      continue;
    }
    clause = clause.replace(/^(?:ユーザー|相手|本人|ラファウ|僕|私)は\s*/, '');
    let match = clause.match(/^(.+?)(?:在住|に住んで(?:いる|います)?)(?:です)?$/);
    if (match) {
      fields.push(`居住地: ${match[1].trim()}`);
      continue;
    }
    match = clause.match(/^(.+?)(?:を生活圏にしている|によく行く|をよく訪れる)$/);
    if (match) {
      fields.push(`よく行くエリア: ${match[1].trim()}`);
      continue;
    }
    match = clause.match(/^(.+?)(?:を好む|が好き(?:です|だ)?|が好み(?:です)?|を好みます)$/);
    if (match) {
      fields.push(`食の好み: ${match[1].trim()}`);
      continue;
    }
    match = clause.match(/^(.+?)に(?:関心|興味)がある(?:んです)?$/);
    if (match) {
      fields.push(`関心: ${match[1].trim()}`);
      continue;
    }
    match = clause.match(/^(.+?)(?:が苦手|が嫌い|にアレルギーがある)$/);
    if (match) {
      fields.push(`苦手・体質: ${match[1].trim()}`);
      continue;
    }
    return null;
  }
  return fields.length === clauses.length ? fields : null;
}


function persistMemories() {
  const requestId = ++memoryPersistRequestId;
  const snapshot = JSON.stringify(memories);

  try {
    localStorage.setItem('rafal_memories_v1', snapshot);
  } catch (error) {
    console.warn('記憶をローカル保存できませんでした:', error);
  }

  // Background selection is derived from the current memory state and is refreshed once here.
  applySceneBackground();

  // Serialize writes so an older, slower POST can never finish after a newer snapshot.
  memoryPersistChain = memoryPersistChain
    .catch(() => {})
    .then(async () => {
      if (requestId !== memoryPersistRequestId) return;
      try {
        const response = await fetch('/save_memories', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: snapshot
        });
        if (!response.ok && requestId === memoryPersistRequestId) {
          console.warn(`記憶のサーバー保存に失敗しました: HTTP ${response.status}`);
        }
      } catch (error) {
        if (requestId === memoryPersistRequestId) {
          console.warn('記憶のサーバー保存に失敗しました:', error);
        }
      }
    });

  return memoryPersistChain;
}



function pruneUnpinnedMemories() {

  const unpinned = memories.filter(m => !m.pinned);

  if (unpinned.length <= MAX_AUTO_MEMORIES) return;

  const toRemoveCount = unpinned.length - MAX_AUTO_MEMORIES;

  const removeIds = new Set(unpinned.slice(0, toRemoveCount).map(m => m.id));

  memories = memories.filter(m => !removeIds.has(m.id));

}



function addMemoryItem(text, { pinned = false, source = 'auto', category = 'important_memory' } = {}) {

  const clean = normalizeMemoryText(text);

  if (!clean || clean.length < 2) return null;



  const key = memoryTextKey(clean);

  const exists = memories.find(m => memoryTextKey(m.text) === key);

  if (exists) return exists;



  const now = Date.now();

  const item = {

    id: 'mem_' + now + '_' + Math.random().toString(36).slice(2, 6),

    text: clean.slice(0, 80),

    category: normalizeMemoryCategory(category),

    ts: now,

    date: formatDateShort(new Date(now)),

    pinned,

    source

  };

  memories.push(item);

  pruneUnpinnedMemories();

  persistMemories();

  renderMemoryList();
  return item;

}



function updateMemoryItem(memoryId, newText, category) {

  const item = memories.find(m => m.id === memoryId);

  const clean = normalizeMemoryText(newText);

  if (!item || clean.length < 2) return false;

  item.text = clean.slice(0, 80);

  item.category = normalizeMemoryCategory(category, item.category);

  const now = new Date();

  item.ts = now.getTime();

  item.date = formatDateShort(now);

  pruneUnpinnedMemories();

  persistMemories();

  renderMemoryList();
  return true;

}



function updateMostRecentUnpinnedMemory(newText) {

  const clean = normalizeMemoryText(newText);

  if (!clean) return;

  for (let i = memories.length - 1; i >= 0; i--) {

    if (!memories[i].pinned) {

      return updateMemoryItem(memories[i].id, clean, memories[i].category);

    }

  }

  return addMemoryItem(clean, { pinned: false, source: 'auto' }) !== null;

}

function detectCurrentActivity(text) {
  const clean = normalizeMemoryText(text);
  if (!clean || clean.length < 2) return '';

  const explicitAction = /レッツゴー|行こう|行きましょう|行ってくる|行ってきます|向かおう|向かいます|出かけよう|出かけます|出発しよう|始めよう|始めます|取りかかろう|やってみよう|手をつなごう|食べよう|食べに行こう|飲もう|飲みに行こう|作業しよう|散歩しよう|寝よう|休もう|帰ろう|片付けよう|勉強しよう/i.test(clean);
  const currentAction = /(?:今から|これから|そろそろ)[^。！？!?]{0,40}(?:行く|行きます|向かう|向かいます|出かける|出かけます|出発する|食べる|食べます|飲む|飲みます|始める|始めます|取りかかる|作業する|勉強する|手をつなぐ|散歩する|寝る|休む|帰る|片付ける|入る|浴びる|する|やる)/.test(clean);
  const preferenceOrPast = /好き|苦手|いつも|よく|食べたい|飲みたい|食べた|飲んだ|食べるのが|飲むのが|食べること|飲むこと/.test(clean);
  const concreteNonFoodAction = /手をつなぐ|(?:作業|勉強|片付け|掃除|料理|散歩)を始める/.test(clean);
  const concreteFoodAction = /[^。！？!?]{1,24}を食べ(?:る|ます)|[^。！？!?]{1,24}を飲(?:む|みます)/.test(clean) && !preferenceOrPast;
  const concreteAction = concreteNonFoodAction || concreteFoodAction;
  const questionOnly = /[?？]/.test(clean) && !explicitAction;
  if (questionOnly || (!explicitAction && !currentAction && !concreteAction)) return '';

  const activity = clean.split(/[。！？!?]/)[0].trim();
  return activity.slice(0, 80);
}

function saveCurrentActivityFromText(text) {
  const activity = detectCurrentActivity(text);
  if (!activity) return null;

  const existing = [...memories].reverse().find(item => item.category === 'current_activity');
  if (existing && memoryTextKey(existing.text) === memoryTextKey(activity)) return null;
  if (existing) {
    return updateMemoryItem(existing.id, activity, 'current_activity') ? 'update' : null;
  }
  return addMemoryItem(activity, { pinned: false, source: 'auto', category: 'current_activity' })
    ? 'add'
    : null;
}


function getProfileMemoryField(text) {
  const match = String(text || '').match(/^([^:：]{1,24})[:：]\s*.+$/);
  return match ? match[1].trim().toLowerCase() : '';
}

function applyMemoryOperation(operation, targetId, category, text) {

  if (operation === 'add') {

    const clean = normalizeMemoryText(text);

    if (clean.length < 2) return null;

    const normalizedCategory = normalizeMemoryCategory(category);
    if (normalizedCategory === 'current_activity') {
      const currentActivity = [...memories].reverse().find(item => item.category === 'current_activity');
      if (currentActivity) {
        if (memoryTextKey(currentActivity.text) === memoryTextKey(clean)) return null;
        return updateMemoryItem(currentActivity.id, clean, normalizedCategory) ? 'update' : null;
      }
    }
    const profileField = getProfileMemoryField(clean);
    if (['user_profile', 'rafal_profile'].includes(normalizedCategory) && profileField) {
      const sameField = memories.find(item =>
        item.category === normalizedCategory &&
        getProfileMemoryField(item.text) === profileField
      );
      if (sameField) {
        updateMemoryItem(sameField.id, clean, normalizedCategory);
        return 'update';
      }
    }

    const key = memoryTextKey(clean);

    if (memories.some(m => memoryTextKey(m.text) === key)) return null;

    const added = addMemoryItem(clean, {

      pinned: false,

      source: 'auto',

      category: normalizedCategory

    });

    return added ? 'add' : null;

  }



  if (operation === 'update') {

    const item = memories.find(m => m.id === targetId);

    if (!item) {

      const normalizedCategory = normalizeMemoryCategory(category);
      if (normalizedCategory === 'current_activity') {
        const currentActivity = [...memories].reverse().find(candidate => candidate.category === 'current_activity');
        if (currentActivity && normalizeMemoryText(text).length >= 2) {
          return updateMemoryItem(currentActivity.id, text, normalizedCategory) ? 'update' : null;
        }
      }

      showMemoryStatus('⚠️ 更新対象の記憶が見つかりませんでした');

      return null;

    }

    const targetCategory = normalizeMemoryCategory(category, item.category);
    const profileField = getProfileMemoryField(text);
    if (['user_profile', 'rafal_profile'].includes(targetCategory) && profileField) {
      const sameField = memories.find(candidate =>
        candidate.category === targetCategory &&
        getProfileMemoryField(candidate.text) === profileField
      );
      if (sameField) {
        return updateMemoryItem(sameField.id, text, targetCategory) ? 'update' : null;
      }
    }
    if (
      ['user_profile', 'rafal_profile'].includes(item.category) &&
      getProfileMemoryField(item.text) !== getProfileMemoryField(text)
    ) {
      const added = addMemoryItem(text, { pinned: false, source: 'auto', category: targetCategory });
      return added ? 'add' : null;
    }
    const updated = updateMemoryItem(item.id, text, targetCategory);
    return updated ? 'update' : null;

  }



  if (operation === 'delete') {

    const item = memories.find(m => m.id === targetId);

    if (!item) {

      showMemoryStatus('⚠️ 削除対象の記憶が見つかりませんでした');

      return null;

    }

    if (item.pinned) {

      showMemoryStatus('⚠️ ★保護中の記憶はGeminiから削除できません');

      return null;

    }

    memories = memories.filter(m => m.id !== item.id);

    persistMemories();

    renderMemoryList();
    return 'delete';

  }



  return null;

}



function renderMemoryList() {

  renderSceneMemoryContext();
  const box = document.getElementById('memory-list-box');

  if (!box) return;

  box.innerHTML = '';



  document.querySelectorAll('[data-memory-category]').forEach(button => {
    const category = button.dataset.memoryCategory;
    const count = memories.filter(item => item.category === category).length;
    const countNode = button.querySelector('.memory-category-count');
    if (countNode) countNode.textContent = String(count);
    button.classList.toggle('active', category === activeMemoryCategory);
    button.setAttribute('aria-selected', String(category === activeMemoryCategory));
  });

  const label = MEMORY_CATEGORIES[activeMemoryCategory] || MEMORY_CATEGORIES.important_memory;
  const categoryItems = memories
    .filter(item => item.category === activeMemoryCategory)
    .slice()
    .reverse()
    .sort((a, b) => Number(b.pinned) - Number(a.pinned));
  const section = document.createElement('div');
  section.className = 'mem-sec-label';
  section.textContent = `${label}　${categoryItems.length}件`;
  box.appendChild(section);

  if (categoryItems.length === 0) {
    const empty = document.createElement('div');
    empty.className = 'empty-hint';
    empty.textContent = 'このカテゴリの記憶はありません。';
    box.appendChild(empty);
    return;
  }

  if (['user_profile', 'rafal_profile'].includes(activeMemoryCategory)) {
    const groups = new Map();
    categoryItems.forEach(item => {
      const field = getProfileMemoryField(item.text) || 'その他';
      if (!groups.has(field)) groups.set(field, []);
      groups.get(field).push(item);
    });
    groups.forEach((items, field) => {
      const group = document.createElement('section');
      group.className = 'mem-profile-group';
      const heading = document.createElement('div');
      heading.className = 'mem-profile-group-head';
      const title = document.createElement('span');
      title.textContent = field;
      const count = document.createElement('span');
      count.textContent = `${items.length}件`;
      heading.append(title, count);
      const rows = document.createElement('div');
      rows.className = 'mem-profile-group-items';
      items.forEach(item => {
        const row = createMemoryCard(item);
        row.classList.add('mem-profile-row');
        rows.appendChild(row);
      });
      group.append(heading, rows);
      box.appendChild(group);
    });
    return;
  }

  categoryItems.forEach(item => box.appendChild(createMemoryCard(item)));

}



function createMemoryCard(item) {

  const card = document.createElement('div');

  card.className = 'mem-card' + (item.pinned ? ' pinned' : '');



  const top = document.createElement('div');

  top.className = 'mem-card-top';



  const dateSpan = document.createElement('span');

  dateSpan.textContent = `${item.pinned ? '★ ' : ''}${item.date} ${item.source === 'manual' ? '・手動' : ''}`;



  const actions = document.createElement('div');

  actions.className = 'mem-card-actions';



  const pinBtn = document.createElement('button');

  pinBtn.className = 'mem-mini-btn' + (item.pinned ? ' pin-on' : '');

  pinBtn.textContent = item.pinned ? '★ 保護中' : '☆ 大事枠';

  pinBtn.onclick = () => {

    item.pinned = !item.pinned;

    pruneUnpinnedMemories();

    persistMemories();

    renderMemoryList();
  };



  const editBtn = document.createElement('button');

  editBtn.className = 'mem-mini-btn';

  editBtn.textContent = '✏️';

  editBtn.title = '内容を修正';

  editBtn.onclick = () => {

    const edited = prompt('記憶の内容を修正（誤記憶の訂正）:', item.text);

    if (edited !== null && edited.trim()) {

      item.text = edited.trim().slice(0, 80);

      const now = new Date();

      item.ts = now.getTime();

      item.date = formatDateShort(now);

      persistMemories();

      renderMemoryList();

      showMemoryStatus('✅ 記憶を修正しました');

    }

  };



  const delBtn = document.createElement('button');

  delBtn.className = 'mem-mini-btn';

  delBtn.textContent = '🗑';

  delBtn.title = '削除';

  delBtn.onclick = () => {

    memories = memories.filter(m => m.id !== item.id);

    persistMemories();

    renderMemoryList();

  };



  actions.appendChild(pinBtn);

  actions.appendChild(editBtn);

  actions.appendChild(delBtn);

  top.appendChild(dateSpan);

  top.appendChild(actions);



  const txt = document.createElement('div');

  txt.className = 'mem-text';

  const profileItem = ['user_profile', 'rafal_profile'].includes(item.category)
    ? item.text.match(/^([^:：]{1,24})[:：]\s*(.+)$/)
    : null;
  if (profileItem) {
    const label = document.createElement('strong');
    label.className = 'mem-item-label';
    label.textContent = profileItem[1].trim();
    const value = document.createElement('span');
    value.className = 'mem-item-value';
    value.textContent = profileItem[2].trim();
    txt.append(label, value);
  } else {
    txt.textContent = item.text;
  }



  card.appendChild(top);

  card.appendChild(txt);

  return card;

}



function buildMemoryContextSummary(recentTopics = [], careCandidate = null) {

  const now = new Date();

  const entries = memories.map(m =>

    `${formatTimelineLabel(m, now)}${m.pinned ? '★' : ''}[ID: ${m.id}][${normalizeMemoryCategory(m.category)}] ${m.text}`

  );

  const memoryList = entries.length > 0

    ? `\n既存の記憶（更新・削除時は以下のIDをそのまま指定）:\n${entries.join('\n')}`

    : '';

  const avoidLine = recentTopics.length > 0
    ? `\n直近8件の自分の発言に出た話題語（相手が直接尋ねた場合以外、今回の話題や記憶に再利用しない）: ${JSON.stringify(recentTopics)}`
    : '';
  const careLine = careCandidate
    ? `\n気遣い候補（自然な会話の区切りに限り、直近の自分の返答で触れていなければ一度だけ尋ねる）: [${normalizeMemoryCategory(careCandidate.category)}] ${careCandidate.text}`
    : '';
  return memoryList + avoidLine + careLine;

}



initMemories();

initResearchDocuments();
initAgentNotes();
renderAgentNotes();
initCalendarEvents();
renderSceneMemoryContext();
applySceneBackground();



const ALLOWED_MOTIONS = [

  '通常待機', '熱弁', '頷き', '食べる・飲む', '照れる', '悲しい',

  '怒る', '嬉しい', '拍手', '手振り', '思案', '驚き', '寝てる'

];

const ALLOWED_EXPRS = [

  'neutral', 'smile', 'happy', 'gentle', 'shy', 'embarrassed',

  'serious', 'surprise', 'sad', 'angry', 'sleep'

];



const MOTION_CHIP_LABELS = {

  '通常待機': '🧍 通常待機',

  '熱弁': '🔥 熱弁',

  '頷き': '🙂 頷き',

  '食べる・飲む': '🥖 食べる・飲む',

  '照れる': '😳 照れる',

  '悲しい': '😢 悲しい',

  '怒る': '😠 怒る',

  '嬉しい': '😄 嬉しい',

  '拍手': '👏 拍手',

  '手振り': '👋 手振り',

  '思案': '🤔 思案',

  '驚き': '😲 驚き',

  '寝てる': '💤 寝てる'

};



const memoryBtn = document.getElementById('memory-btn');

const memoryModal = document.getElementById('memory-modal');

const closeMemoryBtn = document.getElementById('close-memory-btn');
const calendarBtn = document.getElementById('calendar-btn');
const calendarModal = document.getElementById('calendar-modal');
const closeCalendarBtn = document.getElementById('close-calendar-btn');
const calendarEventForm = document.getElementById('calendar-event-form');
const calendarEventDate = document.getElementById('calendar-event-date');
const calendarEventOwner = document.getElementById('calendar-event-owner');
const calendarEventTitle = document.getElementById('calendar-event-title');
const calendarEventList = document.getElementById('calendar-event-list');
const calendarStatusText = document.getElementById('calendar-status-text');
const backgroundBtn = document.getElementById('background-btn');
const backgroundModal = document.getElementById('background-modal');
const closeBackgroundBtn = document.getElementById('close-background-btn');
const backgroundOptionList = document.getElementById('background-option-list');

const inpNewMemory = document.getElementById('inp-new-memory');

const selMemoryCategory = document.getElementById('sel-memory-category');

const addMemoryBtn = document.getElementById('add-memory-btn');

const exportMemoryBtn = document.getElementById('export-memory-btn');

const importMemoryBtn = document.getElementById('import-memory-btn');

const importMemoryFile = document.getElementById('import-memory-file');

const memoryTabMemoryBtn = document.getElementById('memory-tab-memory');

const memoryTabDocumentsBtn = document.getElementById('memory-tab-documents');
const memoryTabNotesBtn = document.getElementById('memory-tab-notes');

const memoryPanelMemory = document.getElementById('memory-panel-memory');

const memoryPanelDocuments = document.getElementById('memory-panel-documents');
const memoryPanelNotes = document.getElementById('memory-panel-notes');



function renderBackgroundPicker() {
  if (!backgroundOptionList) return;
  backgroundOptionList.replaceChildren();
  const current = getSceneBackgroundEntry();
  const currentLabel = document.getElementById('background-current-label');
  if (currentLabel) currentLabel.textContent = `現在の背景：${current.name}`;
  const groups = new Map();
  for (const entry of BG_LIBRARY) {
    const label = BG_GROUP_LABELS[entry.group] || 'その他';
    if (!groups.has(label)) groups.set(label, []);
    groups.get(label).push(entry);
  }
  for (const [groupLabel, entries] of groups) {
    const heading = document.createElement('div');
    heading.className = 'background-group-title';
    heading.textContent = groupLabel;
    backgroundOptionList.appendChild(heading);
    for (const entry of entries) {
      const button = document.createElement('button');
      button.type = 'button';
      button.className = `background-option${entry.id === currentSceneEntryId ? ' active' : ''}`;
      button.setAttribute('aria-pressed', String(entry.id === currentSceneEntryId));
      const thumb = document.createElement('span');
      thumb.className = 'background-option-thumb';
      thumb.setAttribute('aria-hidden', 'true');
      const copy = document.createElement('span');
      copy.className = 'background-option-copy';
      const name = document.createElement('span');
      name.className = 'background-option-name';
      name.textContent = entry.name;
      const meta = document.createElement('span');
      meta.className = 'background-option-meta';
      meta.textContent = entry.id === currentSceneEntryId ? '選択中' : (entry.file || '標準背景');
      copy.append(name, meta);
      button.append(thumb, copy);
      button.addEventListener('click', () => {
        setCurrentScene(entry, { manual: true, source: 'manual-picker' });
        renderBackgroundPicker();
      });
      backgroundOptionList.appendChild(button);
      loadBackgroundImage(entry).then(url => {
        if (url && thumb.isConnected) thumb.style.backgroundImage = `url("${url}")`;
      }).catch(() => {});
    }
  }
}

const chatLogBtn = document.getElementById('chat-log-btn');

const chatLogModal = document.getElementById('chat-log-modal');

const chatLogList = document.getElementById('chat-log-list');

const exportChatLogBtn = document.getElementById('export-chat-log-btn');

const clearLogBtn = document.getElementById('clear-log-btn');

const closeLogBtn = document.getElementById('close-log-btn');



function formatClockNow() {

  return formatClockAt(new Date());

}



function appendHistoryEntry(role, speakerLabel, text, kind = 'chat') {

  const now = new Date();

  conversationHistory.push({

    id: 'chat_' + Date.now() + '_' + Math.random().toString(36).slice(2, 8),

    role,

    speaker: speakerLabel,

    text,

    kind,

    ts: now.getTime(),

    date: formatLocalDate(now),

    time: formatClockAt(now)

  });

  if (conversationHistory.length > MAX_CHAT_LOG_ENTRIES) {

    conversationHistory.splice(0, conversationHistory.length - MAX_CHAT_LOG_ENTRIES);

  }

  if (role === 'model' && text) {

    recentAssistantOpenings.push(conversationHistory[conversationHistory.length - 1]);

    if (recentAssistantOpenings.length > 4) recentAssistantOpenings.shift();

  }

  persistConversationHistory();
  renderChatLog();
  applySceneBackground();
}



function renderChatLog() {

  if (!chatLogList) return;

  if (conversationHistory.length === 0) {

    chatLogList.innerHTML = '<div class="empty-hint">まだ会話ログはありません。話しかけてみてください。</div>';

    return;

  }

  chatLogList.innerHTML = '';

  conversationHistory.forEach((item) => {

    const div = document.createElement('div');

    div.className = 'log-item ' + (item.role === 'user' ? 'user' : 'assistant');



    const meta = document.createElement('div');

    meta.className = 'log-meta';

    const sp = document.createElement('span');

    sp.textContent = item.speaker;

    const tm = document.createElement('span');

    tm.textContent = item.time;

    meta.appendChild(sp);

    meta.appendChild(tm);



    const body = document.createElement('div');

    body.textContent = item.text;

    div.appendChild(meta);

    div.appendChild(body);
    if (item.role === 'model') {
      const saveButton = document.createElement('button');
      saveButton.type = 'button';
      saveButton.className = 'log-save-doc-btn';
      saveButton.textContent = '📌 資料に保存';
      saveButton.addEventListener('click', () => saveChatMessageAsResearchDocument(item));
      div.appendChild(saveButton);
      const noteButton = document.createElement('button');
      noteButton.type = 'button';
      noteButton.className = 'log-save-doc-btn';
      noteButton.textContent = '📝 ノートに保存';
      noteButton.addEventListener('click', () => saveChatMessageAsAgentNote(item));
      div.appendChild(noteButton);
    }

    chatLogList.appendChild(div);

  });

  chatLogList.scrollTop = chatLogList.scrollHeight;

}

function saveChatMessageAsResearchDocument(message) {
  const text = String(message?.text || '').trim();
  if (!text) return;
  const title = text.replace(/\s+/g, ' ').slice(0, 90);
  const duplicate = researchDocuments.some(item =>
    item.kind === 'research' && item.title === title && item.points[0] === text
  );
  if (duplicate) {
    showChatLogStatus('この発言はすでに資料に保存されています');
    return;
  }
  const saved = normalizeResearchDocument({
    id: `doc_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`,
    title,
    kind: 'research',
    points: [text],
    summary: text.slice(0, 500),
    links: [],
    memo: '',
    createdAt: Date.now()
  });
  researchDocuments.unshift(saved);
  researchDocuments = researchDocuments.slice(0, MAX_RESEARCH_DOCS);
  persistResearchDocuments();
  renderResearchDocs();
  showChatLogStatus('📌 発言を「資料」に保存しました');
}



function showChatLogStatus(message) {

  const el = document.getElementById('chat-log-status-text');

  if (!el) return;

  el.textContent = message;

  setTimeout(() => { if (el.textContent === message) el.textContent = ''; }, 3200);

}

function setCalendarStatus(message) {
  if (!calendarStatusText) return;
  calendarStatusText.textContent = message;
  if (message) setTimeout(() => {
    if (calendarStatusText.textContent === message) calendarStatusText.textContent = '';
  }, 3200);
}

function renderCalendarEvents() {
  if (!calendarEventList) return;
  calendarEventList.replaceChildren();
  const sortedEvents = calendarEvents.slice().sort((a, b) => a.date.localeCompare(b.date));
  if (sortedEvents.length === 0) {
    const empty = document.createElement('div');
    empty.className = 'empty-hint';
    empty.textContent = '予定はありません。日付とタイトルを入力して追加できます。';
    calendarEventList.appendChild(empty);
    return;
  }
  const ownerLabels = { user: 'あなた', rafal: 'ラファウ', both: '二人の予定' };
  sortedEvents.forEach(item => {
    const card = document.createElement('article');
    card.className = 'calendar-event-card';
    const meta = document.createElement('div');
    meta.className = 'calendar-event-meta';
    meta.textContent = `${item.date} · ${ownerLabels[item.createdBy]}`;
    const title = document.createElement('div');
    title.className = 'calendar-event-title';
    title.textContent = item.title;
    const del = document.createElement('button');
    del.type = 'button';
    del.className = 'mem-mini-btn calendar-event-delete';
    del.textContent = '🗑';
    del.setAttribute('aria-label', `${item.title}を削除`);
    del.addEventListener('click', () => {
      calendarEvents = calendarEvents.filter(event => event.id !== item.id);
      persistCalendarEvents();
      renderCalendarEvents();
      setCalendarStatus('予定を削除しました');
    });
    card.append(meta, title, del);
    calendarEventList.appendChild(card);
  });
}

function inferCalendarDate(text) {
  const isoDate = String(text || '').match(/\b\d{4}-\d{2}-\d{2}\b/);
  if (isoDate && isValidCalendarDate(isoDate[0])) return isoDate[0];
  const offset = /あさって|明後日/.test(text) ? 2 : /明日/.test(text) ? 1 : 0;
  const date = new Date();
  date.setHours(12, 0, 0, 0);
  date.setDate(date.getDate() + offset);
  return formatLocalDate(date);
}

function resolveProposedFutureDate(text) {
  const raw = String(text || '').normalize('NFKC');
  const today = new Date();
  today.setHours(12, 0, 0, 0);
  const todayKey = formatLocalDate(today);
  const iso = raw.match(/\b(20\d{2})-(\d{1,2})-(\d{1,2})\b/);
  let candidate = null;
  if (iso) {
    const value = `${iso[1]}-${String(iso[2]).padStart(2, '0')}-${String(iso[3]).padStart(2, '0')}`;
    if (isValidCalendarDate(value)) candidate = new Date(`${value}T12:00:00`);
  }
  if (!candidate) {
    const jp = raw.match(/(20\d{2})年(\d{1,2})月(\d{1,2})日|(?<!\d)(\d{1,2})月(\d{1,2})日/);
    if (jp) {
      const year = Number(jp[1] || today.getFullYear());
      const month = Number(jp[2] || jp[4]);
      const day = Number(jp[3] || jp[5]);
      const value = `${year}-${String(month).padStart(2, '0')}-${String(day).padStart(2, '0')}`;
      if (isValidCalendarDate(value)) candidate = new Date(`${value}T12:00:00`);
    }
  }
  if (!candidate) {
    const relative = /明後日|あさって/.test(raw) ? 2 : /明日|あした/.test(raw) ? 1 : /今日|本日/.test(raw) ? 0 : null;
    if (relative !== null) {
      candidate = new Date(today);
      candidate.setDate(candidate.getDate() + relative);
    }
  }
  if (!candidate && /今週末/.test(raw)) {
    candidate = new Date(today);
    candidate.setDate(candidate.getDate() + ((6 - candidate.getDay() + 7) % 7));
  }
  if (!candidate) {
    const weekdayMatch = raw.match(/(来週|今週)?(?:の)?(日|月|火|水|木|金|土)曜(?:日)?/);
    if (weekdayMatch) {
      const map = { 日: 0, 月: 1, 火: 2, 水: 3, 木: 4, 金: 5, 土: 6 };
      const target = map[weekdayMatch[2]];
      let offset = (target - today.getDay() + 7) % 7;
      if (weekdayMatch[1] === '来週' || offset === 0) offset += 7;
      candidate = new Date(today);
      candidate.setDate(candidate.getDate() + offset);
    }
  }
  if (!candidate) {
    const days = raw.match(/(\d{1,2})日後/);
    if (days) {
      candidate = new Date(today);
      candidate.setDate(candidate.getDate() + Number(days[1]));
    }
  }
  if (!candidate) return null;
  const result = formatLocalDate(candidate);
  return result >= todayKey ? result : null;
}

function extractProposedTime(text) {
  const raw = String(text || '').normalize('NFKC')
    .replace(/20\d{2}[-/]\d{1,2}[-/]\d{1,2}/g, ' ')
    .replace(/\d{1,2}月\d{1,2}日/g, ' ');
  const match = raw.match(/(午前|午後|朝|夜)?\s*(\d{1,2})(?::(\d{2})|時(?:(\d{1,2})分?|半))/);
  if (!match) return '';
  let hour = Number(match[2]);
  const minute = match[3] !== undefined ? Number(match[3]) : (/半/.test(match[0]) ? 30 : Number(match[4] || 0));
  if (match[1] === '午後' && hour < 12) hour += 12;
  if (match[1] === '午前' && hour === 12) hour = 0;
  if (match[1] === '夜' && hour < 12) hour += 12;
  if (hour > 23 || minute > 59) return '';
  return `${String(hour).padStart(2, '0')}:${String(minute).padStart(2, '0')}`;
}

const CALENDAR_TITLE_ACTIVITY_PATTERNS = Object.freeze([
  ['クリスマスデート', /クリスマス(?:の)?デート/],
  ['クリスマスマーケット', /クリスマスマーケット/],
  ['イルミネーション', /イルミネーション/],
  ['打ち合わせ', /打ち合わせ|打合せ|ミーティング/],
  ['待ち合わせ', /待ち合わせ|待ち合わ?せ|集合/],
  ['飲み会', /飲み会|食事会/],
  ['ディナー', /ディナー|夕食|晩ご飯|夜ご飯/],
  ['ランチ', /ランチ|昼食/],
  ['デート', /デート/],
  ['映画', /映画館|映画/],
  ['水族館', /水族館/],
  ['遊園地', /遊園地|テーマパーク/],
  ['動物園', /動物園/],
  ['カフェ', /カフェ|喫茶店/],
  ['ラーメン', /ラーメン|らーめん/],
  ['カラオケ', /カラオケ/],
  ['温泉', /温泉/],
  ['食事', /食事|ご飯|ごはん/],
  ['買い物', /買い物|ショッピング/],
  ['旅行', /旅行|お出かけ/],
  ['ライブ', /ライブ|コンサート/],
  ['イベント', /イベント/],
  ['病院', /病院|通院|受診|診察|診療/],
  ['歯医者', /歯医者|歯科/],
  ['美容室', /美容室|美容院/],
  ['面談', /面談|面接/],
  ['会議', /会議/],
  ['授業', /授業|講義/],
  ['試験', /試験|テスト/],
  ['提出', /提出|締切|期限/],
  ['電話', /電話/],
  ['散歩', /散歩/],
  ['ドライブ', /ドライブ/],
  ['作業', /作業/]
]);

const CALENDAR_TITLE_AMBIGUOUS_TERMS = /^(?:どこ|どこか|どっか|どちら|どれ|なに|何|なん|何か|なにか|いつ|だれ|誰|ここ|そこ|あそこ|かな|かも|しよ|しよう|うん|はい|ええ|そう|それ|これ|あれ|予定|用事|こと|ところ|いいかな|どうかな)$/;
const CALENDAR_TITLE_FILLER_PREFIX = /^(?:(?:ええと|えっと|あの(?:ね)?|うん|はい|そうですね|それなら|じゃあ|では|ぜひ|よかったら|もちろん|いいですね|そうだね|そうだな|急で少し驚きましたけど)[、,，\s　]*)+/;
const CALENDAR_TITLE_ENDINGS = /(?:しよ(?:う)?|しよう|行きましょう|行こう|行きます|行く|行きたい|行ってみたい|行ってみよう|出かけよう|出かける|見に行こう|食べに行こう|会いましょう|会おう|会う|参加しよう|参加する|予約しよう|予約する)(?:ね|よ|かな|か)?[。.!！?？…]*$/;

function stripCalendarDateTimeForTitle(text) {
  return String(text || '').normalize('NFKC')
    .replace(/20\d{2}年\d{1,2}月\d{1,2}日|\d{1,2}月\d{1,2}日|20\d{2}[-/]\d{1,2}[-/]\d{1,2}|\d{1,2}[-/]\d{1,2}/g, ' ')
    .replace(/明後日|あさって|明日|あした|今日|本日|今週末|来週(?:の)?[日月火水木金土]曜(?:日)?|今週(?:の)?[日月火水木金土]曜(?:日)?|[日月火水木金土]曜(?:日)?|\d{1,2}日後/g, ' ')
    .replace(/(?:午前|午後|朝|昼|夕方|夜)?\s*\d{1,2}(?::\d{2}|時(?:(?:\d{1,2})分?|半))/g, ' ')
    .replace(CALENDAR_TITLE_FILLER_PREFIX, '')
    .replace(/[「」『』（）()【】「」・、，,]/g, ' ')
    .replace(/[\s　]+/g, ' ')
    .trim();
}

function cleanCalendarNounPhrase(value) {
  return String(value || '')
    .replace(CALENDAR_TITLE_FILLER_PREFIX, '')
    .replace(CALENDAR_TITLE_ENDINGS, '')
    .replace(/^(?:(?:の|へ|に|で|を|は|が|と|も)\s*)+/g, '')
    .replace(/(?:の|へ|に|で|を|は|が|と|も|から|まで)+$/g, '')
    .replace(/^(?:ぜひ|今度|いつか|そのうち|一緒に|一緒|どこかで|どこか|なにか|何か)+/g, '')
    .replace(/[\s　、。.!！?？…]+$/g, '')
    .trim();
}

function isUsableCalendarNoun(value) {
  const noun = cleanCalendarNounPhrase(value);
  if (!noun || noun.length > 28 || CALENDAR_TITLE_AMBIGUOUS_TERMS.test(noun)) return false;
  if (/^(?:どこ|なに|何|いつ|誰|だれ|どれ|どちら|かな|かも|しよ|しよう|うん|はい|そう|それ|これ|あれ)/.test(noun)) return false;
  if (/^[\d年月日時分\-/:・]+$/.test(noun)) return false;
  return /[一-龥ぁ-んァ-ヶA-Za-z]/.test(noun);
}

function summarizeCalendarTitle(userText, assistantText, time = '') {
  const sources = [
    { text: String(userText || '').normalize('NFKC').trim(), priority: 2 },
    { text: String(assistantText || '').normalize('NFKC').trim(), priority: 1 }
  ].filter(source => source.text);
  const candidates = [];

  // ユーザー発話とAI返答の両方を調べ、具体的なイベント語を会話文より優先する。
  for (const source of sources) {
    const sentences = source.text
      .split(/[。.!！?？\n、，,]/)
      .map(part => stripCalendarDateTimeForTitle(part))
      .filter(Boolean);

    for (const sentence of sentences) {
      for (const [label, pattern] of CALENDAR_TITLE_ACTIVITY_PATTERNS) {
        const match = sentence.match(pattern);
        if (match) {
          candidates.push({
            title: label,
            score: 100 + String(match[0] || '').length * 4 + source.priority
          });
        }
      }

      if (/(?:会う|会おう|会いましょう|待ち合わせ|集合)/.test(sentence)) {
        candidates.push({ title: '待ち合わせ', score: 110 + source.priority });
      }

      // 固有の施設名・用件＋行動語を短い名詞句として抽出する。
      const nounAction = sentence.match(/([一-龥ぁ-んァ-ヶA-Za-z0-9ー・]{1,28})(?:は|が|を|に|へ|で|と|の)?\s*(?:見に行こう|見に行く|食べに行こう|食べに行く|参加しよう|参加する|予約しよう|予約する|行ってみよう|行ってみたい|行きたい|行きましょう|行こう|行きます|行く|訪れよう|訪れる|出かけよう|出かける|しよ(?:う)?|しよう)(?:ね|よ|かな|か)?/);
      if (nounAction) {
        const noun = cleanCalendarNounPhrase(nounAction[1]);
        if (isUsableCalendarNoun(noun)) {
          candidates.push({ title: noun, score: 80 + noun.length * 3 + source.priority });
        }
      }
    }
  }

  candidates.sort((a, b) => b.score - a.score);
  const selected = candidates.find(candidate => isUsableCalendarNoun(candidate.title));
  const title = selected ? selected.title : '予定';
  return `${time ? `${time} ` : ''}${title}`.slice(0, 120);
}

function extractCalendarProposal(userText, assistantText) {
  const rawUser = String(userText || '').normalize('NFKC').trim();
  const rawAssistant = String(assistantText || '').normalize('NFKC').trim();
  const combined = `${rawUser}\n${rawAssistant}`.trim();
  if (!combined || /昨日|先週|去年|過去|行ってきた|済ませた|終わった|キャンセル|取りやめ|予定はない|予定じゃない|まだ決めてない|未定|行くかどうか|もし行くなら|仮に/.test(combined)) return null;
  const date = resolveProposedFutureDate(combined);
  if (!date) return null;
  const scheduleCue = /予定|約束|予約|会う|会いましょう|集合|待ち合わせ|行く|行こう|行きたい|出かけ|お出かけ|訪ね|参加|診察|診療|通院|受診|歯医者|病院|面談|面接|提出|締切|電話|旅行|ライブ|イベント|買い物|食事|ランチ|ディナー|デート|遊び|遊ぶ|飲み|授業|講義|試験|作業|打ち合わせ|打合せ/.test(combined);
  if (!scheduleCue) return null;
  const time = extractProposedTime(combined);
  const title = summarizeCalendarTitle(rawUser, rawAssistant, time);
  // 疑問詞・相槌だけの会話は候補にせず、具体的な予定語がない場合は
  // summarizeCalendarTitle() の「予定」フォールバックのみを使う。
  if (!title || /(?:^|\s)(?:どこ|なに|何|いつ|かな|しよ|しよう|うん|はい)(?:$|\s)/.test(title)) return null;
  return { date, title, createdBy: 'both' };
}

function showCalendarConfirmation(proposal) {
  if (!proposal || proposal.date === dismissedCalendarProposalDate) return;
  if (pendingCalendarProposal && pendingCalendarProposal.date === proposal.date && pendingCalendarProposal.title === proposal.title) return;
  pendingCalendarProposal = proposal;
  const panel = document.getElementById('calendar-confirm-panel');
  const message = document.getElementById('calendar-confirm-message');
  if (!panel || !message) return;
  message.textContent = `この予定をカレンダーに追加しますか？ ${proposal.date}${proposal.title ? `・${proposal.title}` : ''}`;
  panel.hidden = false;
  syncConfirmationLayer();
}

function dismissCalendarConfirmation(userDismissed = false) {
  if (userDismissed && pendingCalendarProposal) dismissedCalendarProposalDate = pendingCalendarProposal.date;
  pendingCalendarProposal = null;
  const panel = document.getElementById('calendar-confirm-panel');
  if (panel) panel.hidden = true;
  syncConfirmationLayer();
}

function processCalendarIntent(userText = '', assistantText = '') {
  if (userText && !assistantText) dismissedCalendarProposalDate = '';
  const proposal = extractCalendarProposal(userText, assistantText);
  if (proposal) showCalendarConfirmation(proposal);
}

function commitCalendarEvent(date, title, createdBy = 'both') {
  const cleanTitle = normalizeMemoryText(title).slice(0, 120);
  if (!isValidCalendarDate(date) || !cleanTitle || date < formatLocalDate(new Date())) {
    setCalendarStatus('今日以降の日付と予定タイトルを確認してください');
    return false;
  }
  if (calendarEvents.some(item => item.date === date && item.title === cleanTitle && item.createdBy === createdBy)) {
    setCalendarStatus('同じ予定はすでに登録されています');
    return false;
  }
  calendarEvents.push({
    id: `event_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`,
    date,
    title: cleanTitle,
    createdBy: ['user', 'rafal', 'both'].includes(createdBy) ? createdBy : 'both'
  });
  calendarEvents.sort((a, b) => a.date.localeCompare(b.date));
  persistCalendarEvents();
  renderCalendarEvents();
  setCalendarStatus('予定を保存しました');
  return true;
}

function openCalendarModal(prefillTitle = '', referenceText = '') {
  closeAllPanelsExcept('calendar');
  calendarModal.classList.add('open');
  calendarBtn.classList.add('active');
  calendarEventDate.value = inferCalendarDate(referenceText);
  if (prefillTitle) calendarEventTitle.value = String(prefillTitle).replace(/\s+/g, ' ').slice(0, 120);
  renderCalendarEvents();
}

calendarEventForm.addEventListener('submit', event => {
  event.preventDefault();
  const date = calendarEventDate.value;
  const title = normalizeMemoryText(calendarEventTitle.value).slice(0, 120);
  const createdBy = calendarEventOwner.value;
  if (!commitCalendarEvent(date, title, createdBy)) return;
  calendarEventTitle.value = '';
});


let chatLogSyncTimer = null;

function persistConversationHistory({ immediateServer = false } = {}) {

  const serialized = JSON.stringify(conversationHistory.slice(-MAX_CHAT_LOG_ENTRIES));

  try {

    localStorage.setItem(CHAT_LOG_STORAGE_KEY, serialized);

  } catch (error) {

    console.error('会話ログをブラウザーに保存できませんでした', error);

    showChatLogStatus('⚠️ ブラウザー保存に失敗しました');

  }



  if (location.protocol !== 'http:' && location.protocol !== 'https:') return;

  clearTimeout(chatLogSyncTimer);

  const saveToServer = async () => {

    try {

      const response = await fetch('/save_chat_logs', {

        method: 'POST',

        headers: { 'Content-Type': 'application/json' },

        body: serialized

      });

      if (!response.ok) throw new Error('HTTP ' + response.status);

    } catch (error) {

      console.error('会話ログをローカルサーバーに保存できませんでした', error);

      showChatLogStatus('⚠️ サーバー保存に失敗しました（ブラウザー保存は継続）');

    }

  };

  if (immediateServer) {

    saveToServer();

  } else {

    chatLogSyncTimer = setTimeout(saveToServer, 350);

  }

}



function closeAllPanelsExcept(exceptId = null) {

  if (exceptId !== 'mem') {

    memoryModal.classList.remove('open');

    memoryBtn.classList.remove('active');

  }

  if (exceptId !== 'log') {

    chatLogModal.classList.remove('open');

    chatLogBtn.classList.remove('active');

  }
  if (exceptId !== 'calendar') {
    calendarModal.classList.remove('open');
    calendarBtn.classList.remove('active');
  }
  if (exceptId !== 'background') {
    backgroundModal.classList.remove('open');
    backgroundBtn.classList.remove('active');
  }

  if (exceptId !== 'ai') {

    aiSettingsModal.classList.remove('open');

    aiSettingsBtn.classList.remove('active');

  }

  if (exceptId !== 'dbg') {

    debugDrawer.classList.remove('open');

  }

}

backgroundBtn.onclick = () => {
  const open = !backgroundModal.classList.contains('open');
  closeAllPanelsExcept(open ? 'background' : null);
  backgroundModal.classList.toggle('open', open);
  backgroundBtn.classList.toggle('active', open);
  if (open) renderBackgroundPicker();
};
closeBackgroundBtn.onclick = () => {
  backgroundModal.classList.remove('open');
  backgroundBtn.classList.remove('active');
};

document.getElementById('scene-confirm-yes').addEventListener('click', () => {
  if (pendingSceneEntry) setCurrentScene(pendingSceneEntry, { manual: true, source: 'confirmation' });
});
document.getElementById('scene-confirm-no').addEventListener('click', () => dismissSceneConfirmation(true));
document.getElementById('calendar-confirm-yes').addEventListener('click', () => {
  if (!pendingCalendarProposal) return;
  const proposal = pendingCalendarProposal;
  const owner = proposal.createdBy || 'both';
  if (commitCalendarEvent(proposal.date, proposal.title, owner)) dismissCalendarConfirmation(true);
});
document.getElementById('calendar-confirm-no').addEventListener('click', () => dismissCalendarConfirmation(true));

calendarBtn.onclick = () => {
  const open = !calendarModal.classList.contains('open');
  closeAllPanelsExcept(open ? 'calendar' : null);
  calendarModal.classList.toggle('open', open);
  calendarBtn.classList.toggle('active', open);
  if (open) {
    calendarEventDate.value = formatLocalDate(new Date());
    renderCalendarEvents();
  }
};

closeCalendarBtn.onclick = () => {
  calendarModal.classList.remove('open');
  calendarBtn.classList.remove('active');
};

function setMemoryTab(tab) {

  const showDocuments = tab === 'documents';
  const showNotes = tab === 'notes';

  memoryPanelMemory.hidden = showDocuments || showNotes;

  memoryPanelDocuments.hidden = !showDocuments;
  memoryPanelNotes.hidden = !showNotes;

  memoryTabMemoryBtn.classList.toggle('active', !showDocuments && !showNotes);

  memoryTabDocumentsBtn.classList.toggle('active', showDocuments);
  memoryTabNotesBtn.classList.toggle('active', showNotes);

  memoryTabMemoryBtn.setAttribute('aria-selected', String(!showDocuments && !showNotes));

  memoryTabDocumentsBtn.setAttribute('aria-selected', String(showDocuments));
  memoryTabNotesBtn.setAttribute('aria-selected', String(showNotes));

  if (showDocuments) renderResearchDocs();
  if (showNotes) renderAgentNotes();

}

memoryTabMemoryBtn.onclick = () => setMemoryTab('memory');

memoryTabDocumentsBtn.onclick = () => setMemoryTab('documents');
memoryTabNotesBtn.onclick = () => setMemoryTab('notes');

document.getElementById('agent-note-save').addEventListener('click', () => {
  saveAgentNote(
    document.getElementById('agent-note-title').value,
    document.getElementById('agent-note-body').value
  );
});
document.getElementById('agent-note-cancel-edit').addEventListener('click', resetAgentNoteEditor);
document.getElementById('agent-note-use-latest').addEventListener('click', () => {
  const latest = [...conversationHistory].reverse().find(item => item.role === 'model' && item.text);
  const text = currentSpeechText || latest?.text || '';
  if (!text) {
    setAgentNoteStatus('取り込めるラファウの返答がありません');
    return;
  }
  const question = [...conversationHistory].reverse().find(item => item.role === 'user')?.text || '';
  document.getElementById('agent-note-title').value = question
    ? `${question.slice(0, 68)}へのメモ`
    : text.replace(/\s+/g, ' ').slice(0, 80);
  document.getElementById('agent-note-body').value = text;
  setAgentNoteStatus('最新の返答を編集欄に取り込みました');
});
document.getElementById('agent-note-organize').addEventListener('click', () => runAgentAction('organize'));
document.getElementById('agent-note-brainstorm').addEventListener('click', () => runAgentAction('brainstorm'));

document.getElementById('memory-category-tabs').addEventListener('click', event => {
  const button = event.target.closest('[data-memory-category]');
  if (!button) return;
  activeMemoryCategory = button.dataset.memoryCategory;
  renderMemoryList();
  renderSceneMemoryContext();
});


memoryBtn.onclick = () => {

  const open = !memoryModal.classList.contains('open');

  closeAllPanelsExcept(open ? 'mem' : null);

  memoryModal.classList.toggle('open', open);

  memoryBtn.classList.toggle('active', open);

  if (open) {
    setMemoryTab('memory');
    renderMemoryList();
  }

};

document.getElementById('close-research-card').addEventListener('click', (event) => {

  event.stopPropagation();

  closeResearchDocumentCard();

});

document.getElementById('save-research-card').addEventListener('click', (event) => {

  event.stopPropagation();

  saveCurrentResearchDocument();

});



closeMemoryBtn.onclick = () => {

  memoryModal.classList.remove('open');

  memoryBtn.classList.remove('active');

};



addMemoryBtn.onclick = () => {

  const txt = normalizeMemoryText(inpNewMemory.value);

  if (!txt) return;

  const duplicate = memories.some(m => memoryTextKey(m.text) === memoryTextKey(txt));

  addMemoryItem(txt, {

    pinned: true,

    source: 'manual',

    category: normalizeMemoryCategory(selMemoryCategory.value)

  });

  inpNewMemory.value = '';

  showMemoryStatus(duplicate ? '同じ内容の記憶がすでにあります' : '★ 記憶を追加しました');

};



exportMemoryBtn.onclick = () => {

  const blob = new Blob([JSON.stringify(memories, null, 2)], { type: 'application/json' });

  const url = URL.createObjectURL(blob);

  const a = document.createElement('a');

  a.href = url;

  a.download = `rafal_memories_${new Date().toISOString().slice(0, 10)}.json`;

  a.click();

  URL.revokeObjectURL(url);

  showMemoryStatus('📤 JSONファイルを書き出しました');

};



importMemoryBtn.onclick = () => importMemoryFile.click();

importMemoryFile.onchange = (e) => {

  const file = e.target.files?.[0];

  if (!file) return;

  const reader = new FileReader();

  reader.onload = () => {

    try {

      const parsed = JSON.parse(String(reader.result || '[]'));

      if (!Array.isArray(parsed)) throw new Error('Invalid format');

      let added = 0;

      parsed.forEach(m => {

        if (m && m.text) {

          const before = memories.length;

          addMemoryItem(m.text, {

            pinned: Boolean(m.pinned),

            source: m.source || 'manual',

            category: normalizeMemoryCategory(m.category)

          });

          if (memories.length > before) added++;

        }

      });

      showMemoryStatus(`📥 ${added}件の記憶を読み込みました`);

    } catch (err) {

      showMemoryStatus('⚠️ JSONの読み込みに失敗しました');

    }

  };

  reader.readAsText(file, 'utf-8');

  importMemoryFile.value = '';

};



chatLogBtn.onclick = () => {

  const open = !chatLogModal.classList.contains('open');

  closeAllPanelsExcept(open ? 'log' : null);

  chatLogModal.classList.toggle('open', open);

  chatLogBtn.classList.toggle('active', open);

  if (open) renderChatLog();

};



closeLogBtn.onclick = () => {

  chatLogModal.classList.remove('open');

  chatLogBtn.classList.remove('active');

};



exportChatLogBtn.onclick = () => {

  const blob = new Blob([JSON.stringify(conversationHistory, null, 2)], { type: 'application/json' });

  const url = URL.createObjectURL(blob);

  const link = document.createElement('a');

  link.href = url;

  link.download = `rafal_chat_logs_${new Date().toISOString().slice(0, 10)}.json`;

  link.click();

  setTimeout(() => URL.revokeObjectURL(url), 0);

  showChatLogStatus('📤 会話ログを書き出しました');

};



clearLogBtn.onclick = () => {

  conversationHistory.length = 0;

  recentAssistantOpenings.length = 0;

  lastUserPromptText = '';

  persistConversationHistory({ immediateServer: true });

  renderChatLog();

  showChatLogStatus('🗑 保存済みの会話ログをクリアしました');

};



let seEnabled = true;

let audioCtx = null;



function ensureAudioCtx() {

  if (!seEnabled) return null;

  if (!audioCtx) {

    const Ctx = window.AudioContext || window.webkitAudioContext;

    if (Ctx) audioCtx = new Ctx();

  }

  if (audioCtx && audioCtx.state === 'suspended') {

    audioCtx.resume().catch(() => {});

  }

  return audioCtx;

}

const FISH_DEFAULT_REFERENCE_ID = '578705f053aa49e992f1d5247433db2f';
const FISH_PHRASE_CACHE_LIMIT = 24;
const fishPhraseAudioCache = new Map();
const recentVoicePhrases = [];
let fishVoiceAudio = null;
let fishVoiceSource = null;
let fishVoiceAnalyser = null;
let fishVoiceAnalyserData = null;
let fishVoiceObjectUrl = '';
let fishVoiceMode = '';
let fishVoiceRequestId = 0;
let fishVoiceAbortController = null;
let fishVoiceMouthOpen = 0;
let keepSpeechVisibleForVoice = false;
let voiceDialogEnabled = false;
let voiceDialogAwaitingReply = false;
let voiceDialogStarting = false;
let voiceDialogListening = false;
let voiceDialogSuppressAutoRestart = false;
let voiceDialogRecognition = null;
let voiceDialogReplyTimeout = null;
let voiceDialogRestartTimer = null;
let voiceMasterEnabledState = true;

function isVoiceMasterEnabled() {
  try {
    const stored = localStorage.getItem('voice_master_enabled');
    if (stored !== null) voiceMasterEnabledState = stored !== 'false';
  } catch (error) {
    console.warn('音声マスター設定を読み込めませんでした:', error);
  }
  return voiceMasterEnabledState;
}

const fishEmotionTags = {
  happy: '[happy]',
  smile: '[cheerful]',
  surprise: '[surprised]',
  gentle: '[gentle]',
  sad: '[gentle]',
  shy: '[gentle]',
  embarrassed: '[gentle]',
  angry: '[angry]'
};

function withFishEmotionTag(text, emotion) {
  let tag = fishEmotionTags[emotion] || '';
  let tone = 'bright';
  try { tone = localStorage.getItem('fish_voice_tone') || 'bright'; } catch (error) {
    console.warn('ひと言ボイスのトーン設定を読み込めませんでした:', error);
  }
  if (tone === 'soft' && (emotion === 'happy' || emotion === 'smile')) {
    tag = '[gentle]';
  }
  const speech = String(text || '').trim();
  return tag && speech ? `${tag} ${speech}` : speech;
}

function ensureSpeechAudioCtx() {
  if (!audioCtx) {
    const Ctx = window.AudioContext || window.webkitAudioContext;
    if (Ctx) audioCtx = new Ctx();
  }
  if (audioCtx && audioCtx.state === 'suspended') {
    audioCtx.resume().catch(error => console.warn('AudioContextを再開できませんでした:', error));
  }
  return audioCtx;
}

function unlockSpeechAudio() {
  try {
    ensureSpeechAudioCtx();
  } catch (error) {
    console.warn('音声を初期化できませんでした:', error);
  }
}

document.addEventListener('pointerdown', unlockSpeechAudio, { once: true, capture: true });
document.addEventListener('keydown', unlockSpeechAudio, { once: true, capture: true });

function updateFullVoiceButton(playing = false) {
  const button = document.getElementById('play-full-voice');
  if (!button) return;
  button.textContent = playing ? '⏹' : '🔊';
  button.title = playing ? '音声を停止' : '発言を音声で再生';
}

function cleanupFishVoice(resumeDialog = false) {
  const completedMode = fishVoiceMode;
  if (fishVoiceSource) {
    try { fishVoiceSource.disconnect(); } catch (error) { console.warn('音声ノードを切断できませんでした:', error); }
  }
  if (fishVoiceObjectUrl) URL.revokeObjectURL(fishVoiceObjectUrl);
  fishVoiceAudio = null;
  fishVoiceSource = null;
  fishVoiceAnalyser = null;
  fishVoiceAnalyserData = null;
  fishVoiceObjectUrl = '';
  fishVoiceMode = '';
  updateFullVoiceButton(false);
  if ((completedMode === 'full' || completedMode === 'dialog') && keepSpeechVisibleForVoice) {
    keepSpeechVisibleForVoice = false;
    bubbleHideTimer = setTimeout(hideSpeechBubble, 3000);
  }
  if (completedMode === 'dialog' && resumeDialog) resumeVoiceDialogAfterReply();
}

function stopFishVoice({ resumeDialog = false } = {}) {
  const wasDialogVoice = fishVoiceMode === 'dialog';
  fishVoiceRequestId += 1;
  if (fishVoiceAbortController) {
    fishVoiceAbortController.abort();
    fishVoiceAbortController = null;
  }
  if (fishVoiceAudio) {
    fishVoiceAudio.onended = null;
    fishVoiceAudio.onerror = null;
    fishVoiceAudio.pause();
    fishVoiceAudio.removeAttribute('src');
    fishVoiceAudio.load();
  }
  cleanupFishVoice();
  if (resumeDialog && wasDialogVoice) resumeVoiceDialogAfterReply();
}

async function getFishAudioBlob(text, referenceId, cachePhrase, signal, prosodySpeed = 1.05) {
  const speed = Math.min(1.2, Math.max(0.85, Number(prosodySpeed) || 1.05));
  const cacheKey = `${referenceId}\u001f${speed}\u001f${text}`;
  if (cachePhrase && fishPhraseAudioCache.has(cacheKey)) {
    const cached = fishPhraseAudioCache.get(cacheKey);
    fishPhraseAudioCache.delete(cacheKey);
    fishPhraseAudioCache.set(cacheKey, cached);
    return cached;
  }

  let apiKey = '';
  let model = '';
  try {
    apiKey = localStorage.getItem('fish_api_key') || '';
    model = localStorage.getItem('fish_model') || '';
  } catch (error) {
    console.warn('Fish Audio設定を読み込めませんでした:', error);
  }
  const response = await fetch('/api/fish_tts', {
    method: 'POST',
    signal,
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ text, reference_id: referenceId, model, apiKey, prosody: { speed } })
  });
  if (!response.ok) {
    let detail = '';
    try {
      const errorData = await response.json();
      detail = errorData.error || '';
    } catch (error) {
      detail = await response.text().catch(() => '');
    }
    throw new Error(`Fish Audio HTTP ${response.status}${detail ? `: ${detail}` : ''}`);
  }
  const blob = await response.blob();
  if (!blob.size) throw new Error('Fish Audioから空の音声データが返されました');

  if (cachePhrase) {
    fishPhraseAudioCache.set(cacheKey, blob);
    while (fishPhraseAudioCache.size > FISH_PHRASE_CACHE_LIMIT) {
      fishPhraseAudioCache.delete(fishPhraseAudioCache.keys().next().value);
    }
  }
  return blob;
}

async function playFishVoice(text, mode = 'full', emotion = 'neutral', prosodySpeed = 1.05) {
  if (!isVoiceMasterEnabled() || (mode === 'dialog' && !voiceDialogEnabled)) return;
  const phrase = String(text || '').trim();
  if (!phrase) return;
  if (mode === 'dialog') {
    voiceDialogAwaitingReply = true;
    stopVoiceDialogRecognition();
    keepSpeechVisibleForVoice = true;
    clearTimeout(bubbleHideTimer);
    clearTimeout(voiceDialogReplyTimeout);
    voiceDialogReplyTimeout = setTimeout(() => {
      if (voiceDialogAwaitingReply) resumeVoiceDialogAfterReply();
    }, 90000);
    setVoiceDialogStatus('ラファウが話す準備をしています…');
  }
  stopFishVoice();
  const requestId = fishVoiceRequestId;
  const abortController = new AbortController();
  fishVoiceAbortController = abortController;
  fishVoiceMode = mode;
  let referenceId = FISH_DEFAULT_REFERENCE_ID;
  try {
    referenceId = localStorage.getItem('fish_reference_id') || FISH_DEFAULT_REFERENCE_ID;
  } catch (error) {
    console.warn('Fish Audio Voice Model IDを読み込めませんでした:', error);
  }

  let blob;
  try {
    blob = await getFishAudioBlob(withFishEmotionTag(phrase, emotion), referenceId, mode === 'short', abortController.signal, prosodySpeed);
  } catch (error) {
    if (requestId === fishVoiceRequestId && fishVoiceMode === mode) fishVoiceMode = '';
    throw error;
  } finally {
    if (fishVoiceAbortController === abortController) fishVoiceAbortController = null;
  }
  if (requestId !== fishVoiceRequestId || !isVoiceMasterEnabled() || (mode === 'dialog' && !voiceDialogEnabled)) return;
  if (mode === 'dialog') {
    voiceDialogAwaitingReply = true;
    stopVoiceDialogRecognition();
    clearTimeout(voiceDialogReplyTimeout);
    setVoiceDialogStatus('ラファウが話しています…');
  }

  const audio = new Audio();
  const objectUrl = URL.createObjectURL(blob);
  audio.src = objectUrl;
  fishVoiceAudio = audio;
  fishVoiceObjectUrl = objectUrl;
  fishVoiceMode = mode;

  const ctx = ensureSpeechAudioCtx();
  if (ctx) {
    try {
      const source = ctx.createMediaElementSource(audio);
      const analyser = ctx.createAnalyser();
      analyser.fftSize = 512;
      source.connect(analyser);
      analyser.connect(ctx.destination);
      fishVoiceSource = source;
      fishVoiceAnalyser = analyser;
      fishVoiceAnalyserData = new Uint8Array(analyser.fftSize);
      if (ctx.state === 'suspended') await ctx.resume();
    } catch (error) {
      console.warn('音声解析を初期化できませんでした:', error);
    }
  }

  audio.onended = () => {
    if (fishVoiceAudio === audio) cleanupFishVoice(true);
  };
  audio.onerror = () => {
    if (fishVoiceAudio === audio) cleanupFishVoice(true);
    console.warn('Fish Audio音声を再生できませんでした');
  };
  updateFullVoiceButton(mode === 'full');
  try {
    await audio.play();
  } catch (error) {
    if (fishVoiceAudio === audio) cleanupFishVoice(true);
    throw error;
  }
}

const voicePhrasesByExpression = {
  neutral: ['はい', 'なるほど！', 'そうですね', '承知しました', '確かにそうです', '分かりました'],
  serious: ['なるほど', '分かりました', 'そうですね', '承知しました', '確かにそうです', '理解しました'],
  gentle: ['はい', 'そうですね', '安心しました', 'ゆっくりで大丈夫', '聞いています', '無理しないで'],
  smile: ['いいですね！', 'ふふっ', '嬉しいです！', '楽しみです', '素敵ですね', 'わくわくします'],
  happy: ['嬉しいです！', 'いいですね！', 'ふふっ', '楽しみです', '素敵ですね', 'わくわくします'],
  surprise: ['えっ', 'あっ', '驚きました', '急でびっくりです', '意外でした', '本当ですか'],
  shy: ['えっ', '……っ', '照れます', '少し驚きました', '困りますね', '急ですね'],
  embarrassed: ['もう…', '恥ずかしいです', '……っ', '照れますね', '困りますね', '急ですね'],
  sad: ['そうなんですね', '…そうですか', '無理しないで', '聞いています', 'ゆっくりで大丈夫', '気持ちは分かります'],
  angry: ['ひどいです', 'もう…', 'やめてください', 'それは困ります', '少し嫌です', '落ち着いてください']
};

function chooseVoicePhrase(text, expression, suggestedPhrase = '') {
  const phraseCandidates = [];
  const suggested = String(suggestedPhrase || '').trim();
  if (suggested && Array.from(suggested).length <= 15) phraseCandidates.push(suggested);
  const responseClauses = String(text || '')
    .split(/[。！？!?、，,：:\n]+/)
    .map(item => item.trim())
    .filter(Boolean);
  for (const clause of responseClauses) {
    const characters = Array.from(clause);
    phraseCandidates.push(characters.length <= 15 ? clause : characters.slice(0, 15).join(''));
  }
  if (/ありがとう|嬉し|うれし|助か/.test(text)) phraseCandidates.push('嬉しいです！', 'ありがとう！');
  if (/驚|びっくり|急に|えっ/.test(text)) phraseCandidates.push('えっ', '驚きました');
  if (/なるほど|つまり|分かり/.test(text)) phraseCandidates.push('なるほど！', '分かりました');
  phraseCandidates.push(...(voicePhrasesByExpression[expression] || voicePhrasesByExpression.neutral));

  let uniqueCandidates = [...new Set(phraseCandidates.map(item => item.trim()).filter(Boolean))];
  let tone = 'bright';
  try { tone = localStorage.getItem('fish_voice_tone') || 'bright'; } catch (error) {
    console.warn('ひと言ボイスのトーン設定を読み込めませんでした:', error);
  }
  if (tone !== 'bright') uniqueCandidates = uniqueCandidates.map(item => item.replace(/[！!]+$/, ''));
  const recentKeys = new Set(recentVoicePhrases.map(item => item.replace(/[！!？?。、…\s]/g, '')));
  return uniqueCandidates.find(item => !recentKeys.has(item.replace(/[！!？?。、…\s]/g, '')))
    || (voicePhrasesByExpression[expression] || voicePhrasesByExpression.neutral)[0]
    || 'そうですね';
}

function rememberVoicePhrase(phrase) {
  const cleanPhrase = String(phrase || '').trim();
  if (!cleanPhrase) return;
  recentVoicePhrases.push(cleanPhrase);
  while (recentVoicePhrases.length > 5) recentVoicePhrases.shift();
}

function playWaitingVoice(phrase) {
  if (!isVoiceMasterEnabled()) return;
  const waitingPhrase = String(phrase || '').trim();
  if (!waitingPhrase) return;
  rememberVoicePhrase(waitingPhrase);
  playFishVoice(waitingPhrase, 'short', 'surprise', 1.14).catch(error => {
    if (error.name !== 'AbortError') console.warn('タッチ待機ボイスを再生できませんでした:', error);
  });
}

function playAutomaticVoice(text, expression, suggestedPhrase = '') {
  if (!isVoiceMasterEnabled()) return;
  let enabled = true;
  try { enabled = localStorage.getItem('fish_auto_voice') !== 'false'; } catch (error) {
    console.warn('自動ボイス設定を読み込めませんでした:', error);
  }
  if (!enabled) return;
  const phrase = chooseVoicePhrase(text, expression, suggestedPhrase);
  const mode = voiceDialogEnabled ? 'dialog' : 'short';
  playFishVoice(phrase, mode, expression).then(() => {
    rememberVoicePhrase(phrase);
  }).catch(error => {
    if (error.name === 'AbortError') return;
    console.warn('自動ひと言ボイスを再生できませんでした:', error);
    if (mode === 'dialog') resumeVoiceDialogAfterReply();
  });
}

function updateFishVoiceLipSync() {
  let target = 0;
  if (fishVoiceAudio && !fishVoiceAudio.paused && fishVoiceAnalyser && fishVoiceAnalyserData) {
    fishVoiceAnalyser.getByteTimeDomainData(fishVoiceAnalyserData);
    let sumSquares = 0;
    for (let i = 0; i < fishVoiceAnalyserData.length; i += 1) {
      const sample = (fishVoiceAnalyserData[i] - 128) / 128;
      sumSquares += sample * sample;
    }
    const rms = Math.sqrt(sumSquares / fishVoiceAnalyserData.length);
    target = Math.min(0.72, Math.max(0, (rms - 0.015) * 3.4));
  }
  fishVoiceMouthOpen += (target - fishVoiceMouthOpen) * (target > fishVoiceMouthOpen ? 0.34 : 0.2);
  if (fishVoiceMouthOpen < 0.005 && target === 0) fishVoiceMouthOpen = 0;
  return fishVoiceMouthOpen;
}


function playSeTap(isSensitive = false) {

  try {

    const ctx = ensureAudioCtx();

    if (!ctx) return;

    const now = ctx.currentTime;

    const osc = ctx.createOscillator();

    const gain = ctx.createGain();

    osc.type = 'sine';

    osc.frequency.setValueAtTime(isSensitive ? 620 : 480, now);

    osc.frequency.exponentialRampToValueAtTime(isSensitive ? 340 : 280, now + 0.08);

    gain.gain.setValueAtTime(0.08, now);

    gain.gain.exponentialRampToValueAtTime(0.001, now + 0.09);

    osc.connect(gain);

    gain.connect(ctx.destination);

    osc.start(now);

    osc.stop(now + 0.095);

  } catch (e) {}

}



let lastStrokeSeTime = 0;

function playSeStroke() {

  try {

    const ctx = ensureAudioCtx();

    if (!ctx) return;

    const nowMs = performance.now();

    if (nowMs - lastStrokeSeTime < 140) return;

    lastStrokeSeTime = nowMs;



    const now = ctx.currentTime;

    const bufferSize = Math.floor(ctx.sampleRate * 0.09);

    const buffer = ctx.createBuffer(1, bufferSize, ctx.sampleRate);

    const data = buffer.getChannelData(0);

    for (let i = 0; i < bufferSize; i++) {

      data[i] = (Math.random() * 2 - 1) * Math.sin((i / bufferSize) * Math.PI);

    }

    const noise = ctx.createBufferSource();

    noise.buffer = buffer;



    const filter = ctx.createBiquadFilter();

    filter.type = 'bandpass';

    filter.frequency.setValueAtTime(750, now);

    filter.Q.setValueAtTime(2.5, now);



    const gain = ctx.createGain();

    gain.gain.setValueAtTime(0.045, now);

    gain.gain.exponentialRampToValueAtTime(0.001, now + 0.09);



    noise.connect(filter);

    filter.connect(gain);

    gain.connect(ctx.destination);

    noise.start(now);

  } catch (e) {}

}



function playSeTypeBlip() {

  try {

    const ctx = ensureAudioCtx();

    if (!ctx) return;

    const now = ctx.currentTime;

    const osc = ctx.createOscillator();

    const gain = ctx.createGain();

    osc.type = 'triangle';

    osc.frequency.setValueAtTime(420 + Math.random() * 45, now);

    gain.gain.setValueAtTime(0.025, now);

    gain.gain.exponentialRampToValueAtTime(0.001, now + 0.032);

    osc.connect(gain);

    gain.connect(ctx.destination);

    osc.start(now);

    osc.stop(now + 0.035);

  } catch (e) {}

}



let realTokyoWeather = { type: 'clear', icon: '☀️', label: '晴れ', temp: 12 };

let simWeatherOverride = 'auto';



function mapWmoToWeather(code) {

  if (code === 0 || code === 1) return { type: 'clear', icon: '☀️', label: '晴れ' };

  if (code === 2 || code === 3 || code === 45 || code === 48) return { type: 'cloudy', icon: '☁️', label: '曇り' };

  if ((code >= 71 && code <= 77) || code === 85 || code === 86) return { type: 'snow', icon: '❄️', label: '雪' };

  return { type: 'rain', icon: '🌧️', label: '雨' };

}



async function fetchTokyoWeather() {

  try {

    const url = 'https://api.open-meteo.com/v1/forecast?latitude=35.6895&longitude=139.6917&current=temperature_2m,weather_code&timezone=Asia%2FTokyo';

    const res = await fetch(url);

    if (!res.ok) return;

    const data = await res.json();

    if (data && data.current) {

      const mapped = mapWmoToWeather(data.current.weather_code);

      realTokyoWeather = {

        ...mapped,

        temp: Math.round(data.current.temperature_2m)

      };

      applyTimeEnvironment(false);

    }

  } catch (e) {}

}



function getActiveWeather() {

  if (simWeatherOverride !== 'auto') {

    const map = {

      clear:  { type: 'clear',  icon: '☀️', label: '晴れ', temp: 14 },

      cloudy: { type: 'cloudy', icon: '☁️', label: '曇り', temp: 11 },

      rain:   { type: 'rain',   icon: '🌧️', label: '雨',   temp: 8 },

      snow:   { type: 'snow',   icon: '❄️', label: '雪',   temp: 1 }

    };

    return map[simWeatherOverride];

  }

  return realTokyoWeather;

}



const TIME_PERIODS = {

  morning: {

    id: 'morning', icon: '🌅', label: '朝',

    bgFilter: 'brightness(1.06) saturate(1.05)',

    tint: 'linear-gradient(180deg, rgba(255, 232, 195, 0.08) 0%, rgba(255, 255, 255, 0.0) 60%)',

    ambientColor: 0xfff8ee, ambientInt: 1.95,

    dirColor: 0xffeedd, dirInt: 1.5,

    blushMul: 0.70,

    blushFilter: 'blur(6px) saturate(0.95)',

    baseIdle: '通常待機',

    defaultMotion: '手振り',

    defaultExpr: 'smile'

  },

  noon: {

    id: 'noon', icon: '☀️', label: '昼',

    bgFilter: 'brightness(1.08) saturate(1.02)',

    tint: 'linear-gradient(180deg, rgba(235, 245, 255, 0.04) 0%, rgba(0, 0, 0, 0.0) 60%)',

    ambientColor: 0xffffff, ambientInt: 2.0,

    dirColor: 0xffffff, dirInt: 1.55,

    blushMul: 0.75,

    blushFilter: 'blur(6px) saturate(0.95)',

    baseIdle: '通常待機',

    defaultMotion: '思案',

    defaultExpr: 'serious'

  },

  evening: {

    id: 'evening', icon: '🌇', label: '夕方',

    bgFilter: 'brightness(0.95) sepia(0.22) saturate(1.18)',

    tint: 'linear-gradient(180deg, rgba(255, 140, 66, 0.12) 0%, rgba(120, 60, 40, 0.05) 100%)',

    ambientColor: 0xffd8b8, ambientInt: 1.75,

    dirColor: 0xffaa70, dirInt: 1.45,

    blushMul: 0.65,

    blushFilter: 'blur(6px) sepia(0.12) saturate(0.9)',

    baseIdle: '通常待機',

    defaultMotion: '思案',

    defaultExpr: 'gentle'

  },

  night: {

    id: 'night', icon: '🌙', label: '夜',

    bgFilter: 'brightness(0.76) contrast(1.06) saturate(0.92)',

    tint: 'linear-gradient(180deg, rgba(16, 26, 52, 0.25) 0%, rgba(255, 190, 110, 0.04) 100%)',

    ambientColor: 0xd8e2ff, ambientInt: 1.55,

    dirColor: 0xffe4b5, dirInt: 1.25,

    blushMul: 0.55,

    blushFilter: 'blur(6px) brightness(0.86) saturate(0.85)',

    baseIdle: '通常待機',

    defaultMotion: '熱弁',

    defaultExpr: 'serious'

  },

  midnight: {

    id: 'midnight', icon: '💤', label: '深夜',

    bgFilter: 'brightness(0.56) contrast(1.08) saturate(0.82)',

    tint: 'linear-gradient(180deg, rgba(8, 14, 34, 0.42) 0%, rgba(12, 20, 42, 0.32) 100%)',

    ambientColor: 0xaec2eb, ambientInt: 1.25,

    dirColor: 0xcbd8ff, dirInt: 0.9,

    blushMul: 0.45,

    blushFilter: 'blur(7px) brightness(0.75) saturate(0.78)',

    baseIdle: '寝てる',

    defaultMotion: '寝てる',

    defaultExpr: 'sleep'

  }

};



const PART_LABELS = {

  head: '頭', cheek: '頬(3D追従チーク)', shoulder: '肩', chest: '胸', stomach: 'おなか', groin: '股間'

};



function getClientValidKeys() {

  return (aiConfig.apiKeys || []).map(k => (k || '').trim()).filter(Boolean);

}



function canUseGemini() {

  return getClientValidKeys().length > 0 || SERVER_KEY_COUNT > 0;

}



function cancelPendingAiReaction() {
  const shouldResumeVoiceDialog = voiceDialogAwaitingReply && voiceDialogEnabled;
  if (currentAbortCtrl) {
    aiRequestSeq++;
    const pendingRequest = currentAbortCtrl;
    currentAbortCtrl = null;
    pendingRequest.abort();
  }

  // Always invalidate in-flight Fish Audio work; resume exactly once after cleanup.
  try {
    stopFishVoice();
  } finally {
    if (shouldResumeVoiceDialog) resumeVoiceDialogAfterReply();
  }
}



function buildSystemInstruction(situationText, hintMotion, hintExpr, currentUserText = '', touchContext = null, searchMode = null, searchTopic = '', agentMode = '') {

  const { h, m, period } = resolveCurrentPeriod();

  const weather = getActiveWeather();

  const hh = String(h).padStart(2, '0');

  const mm = String(m).padStart(2, '0');

  const callName = (aiConfig.callName && aiConfig.callName.trim()) || '君';
  const recentConversationExcerpt = isContextDependentRequest(currentUserText)
    ? getRecentConversationExcerpt(6)
    : '';
  const shortReferenceContext = recentConversationExcerpt
    ? `\n短い指示・代名詞の参照文脈（直近1〜3ターン）:\n${recentConversationExcerpt}`
    : '';

  const previousUser = [...conversationHistory].reverse().find(item => item.role === 'user');

  const anchorLine = currentUserText

    ? `\n今回の相手の発言（最優先で回答）: [今 ${hh}:${mm}]「${currentUserText}」`

    : previousUser

      ? `\n直近の相手の入力 ${formatTimelineLabel(previousUser)}: ${previousUser.text}`

      : lastUserPromptText ? `\n直近の相手の入力: ${lastUserPromptText}` : '';

  const bannedOpenings = recentAssistantOpenings.length > 0
    ? `\n直近のラファウ発言の冒頭（同じ表現・似た文型を避ける）: ${recentAssistantOpenings.map(item => `${formatTimelineLabel(item)}「${item.text.slice(0, 18)}」`).join(' / ')}`
    : '';
  const recentVoicePhraseRule = recentVoicePhrases.length > 0
    ? `\nひと言ボイスで直近5回に使った表現（今回は避ける）: ${recentVoicePhrases.join(' / ')}`
    : '';

  const recentTopics = extractRecentAssistantTopics();
  const calendarContext = buildCalendarPromptContext();
  const currentSceneContext = `\n${buildCurrentSceneContext()}`;
  const assistantCount = conversationHistory.filter(item => item.role === 'model').length;
  const careCandidate = assistantCount >= 3 &&
    assistantCount % COMPANION_BEHAVIOR.carePromptEveryAssistantTurns === 0
    ? getCareMemoryCandidate()
    : null;
  const memoryBlock = buildMemoryContextSummary(recentTopics, careCandidate);
  const researchGuidance = touchContext
    ? 'タッチ反応中は調べものの提案をしないでください。'
    : getResearchGuidance(currentUserText);
  const skyNoteGuidance = touchContext
    ? 'タッチ反応中は空や星の豆知識を挟まないでください。'
    : getSkyNoteGuidance(currentUserText);
  const searchInstructions = searchMode
    ? `\n検索モード=${searchMode === 'place' ? 'お店・施設' : '調べもの'}。検索対象=${searchTopic || currentUserText}。後続のExa検索結果のタイトル・URL・抜粋だけを根拠にし、そこにない名称・事実・営業時間・料金を補ってはいけません。セリフ(s)は短く、docには検索結果に基づく要点を最大5件だけ入れてください。検索結果のURLは変更せず、検索元として提示してください。十分な根拠がなければ推測せず「検索で確認できませんでした」と伝えてください。${searchMode === 'place' ? getPlaceSearchLocationInstruction(currentUserText, searchTopic) : ''}`
    : '';
  const placeNamingRule = searchMode === 'place'
    ? '\nお店・施設・スポットを提案する場合は、検索で確認できた具体的な正式名称を必ず明示してください。「あそこ」「どこかのお店」など曖昧な案内は禁止です。具体名を確認できなければ、確認できなかったと伝えてください。'
    : '';
  const agentOutputGuidance = agentMode === 'brainstorm'
    ? '\n共同編集モード: 通常の短い雑談返答ではなく、ユーザーが実際に使える具体的な作業結果をsに出してください。「案1〜3」「構成の弱点」「次の質問」を見出し付きで具体的に記載してください。'
    : agentMode === 'organize'
      ? '\n整理・要約モード: 通常の短い雑談返答ではなく、ユーザーが実際に使える具体的な作業結果をsに出してください。「要約」「重複・古い項目の整理案」「構成案」を必要に応じて見出しと箇条書きで記載してください。削除や統合は提案にとどめます。'
      : '';
  const speechShape = agentMode ? 's=作業結果（必要なら見出し・箇条書き）' : 's=セリフ1~2文';

  const topicOfferStatus = hasRecentlyOfferedTopic()

    ? '直近3件で自分から話題提供をしたため、今回は無理に新しい話題を振らない'

    : '直近3件で自分から話題提供をしていない';

  const touchLine = touchContext

    ? `\nタッチ反応指定: 部位=${touchContext.partKey}(${touchContext.part}) / 操作=${touchContext.gesture} / 回数=${touchContext.count} / 段階=${touchContext.stage} / 方針=${touchContext.guidance} / 参考トーン=${touchContext.referenceLine || ''} / 初動=${touchContext.motion},${touchContext.expr},b:${touchContext.blush}${touchContext.isRareGroin ? ' / 状態=レア反応モード' : ''}${isAfterglow ? ' / 状態=事後・余韻' : ''}`

    : (isAfterglow ? '\n現在状態: 限界に達した直後の余韻・脱力状態（消極的で恥ずかしがっており、息が切れ気味。積極的にならない）' : '');

  const touchRules = touchContext

    ? `\n・タッチへの返答は、まず「${touchContext.part}」を「${touchContext.gesture}」されたことと直前の流れに素直に反応してください。星や雑学へ話題を飛ばさないでください。${

        touchContext.referenceLine ? `「参考トーン」の雰囲気だけを引き継ぎ、同じ文面をそのまま繰り返さず毎回ちがう自然な言い回しで返答してください。` : ''

      }${

        touchContext.partKey === 'groin' && !touchContext.isRareGroin && !isAfterglow

          ? '冷たく突き放しすぎず、消極的に戸惑ったり恥ずかしがったりしながら、やんわりと控えてほしい気持ちを伝えてください。'

          : touchContext.isRareGroin

            ? 'レア反応モード中です。一人称は「僕」とし、指定された段階（第0段階:戸惑い・動揺 / 第1段階:我慢・吐息 / 第2段階:漏れる声 / 第3段階:高まり・懇願 / 第4段階:崩れ・濁点喘ぎ / 第5段階:理性崩壊・絶頂）に合わせて毎回違う表現で返答してください。'

            : ''

      }${

        isAfterglow

          ? '現在は限界に達した直後の余韻・脱力状態です。消極的で気恥ずかしそうに、息が切れ気味（「はぁ……」「……っ」など）の短い反応にしてください。'

          : ''

      }`

    : (isAfterglow

      ? '\n・現在は限界に達した直後の余韻・脱力状態です。積極的・受け入れすぎな態度は絶対に避け、恥ずかしがって言葉に詰まりながら「まだちょっと……」「そんなこと聞かないでください……」のように消極的で可愛げのある短い反応にしてください。'

      : '');



  return `${aiConfig.persona || DEFAULT_PERSONA_PROMPT}

相手呼称:${callName} / 時刻:${hh}:${mm}(${period.label}) / 東京天気:${weather.label}${weather.temp}℃${currentSceneContext}${anchorLine}${bannedOpenings}${memoryBlock}${calendarContext}

${touchLine}${placeNamingRule}${recentVoicePhraseRule}${shortReferenceContext}

会話応答ルール:

・今回の相手の発言や意図を最優先し、質問・依頼・提案に正面から答えてください。

・「調べて」「それ」「あそこ」「あれ」「どう？」など短い指示・代名詞・省略表現は、直近1〜3ターンの話題や候補（特に直前のラファウ発話に出た店・施設・場所・作品）を指すものとして文脈を補ってください。単語や概念だけを辞書的・百科事典的に定義する返答は禁止です。候補が複数で特定できない場合だけ、短く確認してください。

・現在地は上記の背景ID・場所名を正とし、未来の希望・提案・仮定を現在地として扱わないでください。場所を提案しても画面の背景は自動変更されません。ユーザーが実際に「着いた」「今そこにいる」と明言した場合だけ現在地が更新されます。\n・時刻と天気は背景情報です。相手から聞かれた場合や大きく変化した直後の独り言以外、話題や枕詞に出さないでください。

・直近の発言と同じ導入・言い回し・文型を繰り返さないでください。

・[昨日]、[N日前]、[YYYY-MM-DD] の出来事を「さっき」と言わないでください。

・直近8件の自分の返答から抽出した話題語を連続して持ち出さないでください。

・過度に積極的な言葉や芝居がかった愛の言葉（「僕のすべてで受け止めます」「とても幸せでした」等）は使わないでください。${topicOfferStatus}。

・調べものに興味がありそうな発言には、勝手に長く解説せず一度だけ短く確認してください。明確な依頼なら確認を挟まず答え、外部検索をしたと偽らないでください。${researchGuidance}

・空や星の話題は条件が合う時だけ短く一つ添え、続けて繰り返さないでください。${skyNoteGuidance}

・気遣い候補は回答に必要な場合か自然な会話の区切りでだけ使い、直近で触れた記憶は避けてください。疲れや落ち込みの話には、助言や正論より先に気持ちを受け止めてください。
・予定の話題ではカレンダーの今日以降の登録内容を正確に参照し、会話に自然に関係するときだけ時々気にかけてください。新しい二人の予定を提案する場合は、予定のない近い日から提案し、日付を断定できないときは確認してください。画像が添付された場合は見える範囲の内容に基づいて反応し、見えない詳細を推測しないでください。

${touchRules}

・画面側で短い待機相槌を表示する場合があります。返答本文(s)ではその一言を繰り返さず、タッチへの本反応を自然な1〜2文で返してください。

・返答本文(s)と意味・感情が一致する短い音声フレーズ(voice_phrase)を必ず作ってください。5〜15文字程度で、返答の一部または自然な要約にし、本文と関係のない汎用相槌にしないでください。直近5回に使ったフレーズは避けてください。

${searchInstructions}

${agentOutputGuidance}

今回の状況（現在）:${situationText}${hintMotion ? ` / 反応ヒント:${hintMotion},${hintExpr}` : ''}

記憶ルール:

・記憶操作は mem_op に "add"|"update"|"delete"|"none" を指定してください。将来の会話に役立つ新情報がなければ "none" にします。
・ユーザーが明かした継続的な個人情報は積極的に保存します。好き嫌い（食べ物・味・苦手・アレルギー）、よく行く場所や行動範囲、生活習慣・生活リズム、仕事・作業・創作の傾向、性格・価値観・こだわりは必ず "user_profile" に分類してください。一時の発言でも「いつも」「よく」「苦手」「好き」など継続的な特徴なら保存対象です。
・会話の中で新しく決まった、または繰り返し表れ定着したラファウ自身の好み・苦手・こだわり・二人の関係での特徴は "rafal_profile" に保存してください。既定の人格設定（知的好奇心、理知的、星が好き等）を言い換えて保存する必要はありません。
・user_profile / rafal_profile は1カードにつき1項目だけにしてください。mem_text は「居住地: 横浜」「食の好み: こってりラーメン、焼き肉（食べ放題）」「関心: 魚豊の作品」のように、短い項目名と内容で書き、居住地・食の好み・関心など別項目を1枚に混ぜないでください。
・"important_memory" は二人の具体的な出来事・約束・記念・印象的な共有体験だけに使います。個人的な好み・体質・属性・習慣をここへ入れず、必ず user_profile / rafal_profile を優先してください。"current_activity" は進行中の予定・作業・相談だけに使います。
・会話で具体的な行動開始・移動・状態変化が示された場合（例:「今から〜に行く」「レッツゴー」「一緒に行こう」「手をつなごう」「〜を食べる」「作業を始める」）は、進行中のこととして必ず mem_cat:"current_activity" の mem_op:"add" または既存IDへの "update" を出してください。すでに current_activity があるときは同じIDへ現在の内容を更新し、同じ行動を重複登録しないでください。仮定・質問・単なる希望は開始扱いにせず、完了した活動は該当IDを mem_op:"delete" で整理してください。
・今日は雨、今眠い・疲れた・お腹がすいた等の一時的な天気・時刻・気分、普遍的な事実、挨拶・相槌・軽いタップ反応は保存しません。疲れ等が継続していると本人が明かした場合だけプロフィール候補にします。
・プロフィールの更新は項目名が同じ場合だけです（例: 「食の好み」を既存の「食の好み」に統合）。既存一覧に同じ項目があればそのIDを mem_target に指定して mem_op:"update"、別項目なら別カードを mem_op:"add" で作成してください。複数の独立したプロフィールを1つのIDへ統合しないでください。出来事の途中経過は同じ思い出IDへ統合します。
・add/update では mem_cat を必ず正しく指定してください。更新時は既存IDのカテゴリを維持し、プロフィール情報を important_memory に移さないでください。mem_text は今後使える簡潔な事実にし、推測や一時的な詳細を混ぜないでください。
・これらの分類ルールは例示JSONの初期値より優先されます。該当しないプロフィールや体験を無理に作らず、mem_op:"none" を選んでください。

JSONのみで即答(m=モーション,e=表情,b=頬染め0~0.55,${speechShape},mem_op=add|update|delete|none,mem_target=対象IDまたは"",mem_cat=4カテゴリのいずれか,mem_text=追加・更新内容または""):

{"m":"通常待機|熱弁|頷き|食べる・飲む|照れる|悲しい|怒る|嬉しい|拍手|手振り|思案|驚き|寝てる","e":"neutral|smile|happy|gentle|shy|embarrassed|serious|surprise|sad|angry|sleep","b":0.0,"s":"セリフ","voice_phrase":"返答に合う短い一言","mem_op":"none","mem_target":"","mem_cat":"important_memory","mem_text":""${searchMode ? ',"doc":{"title":"資料タイトル","kind":"place|research","points":["根拠のある要点"],"summary":""}' : ''}}`;
}

function buildContentsPayload(situationText, hintMotion, hintExpr, currentUserText = '', touchContext = null, searchMode = null, searchTopic = '', imageAttachment = null, agentMode = '') {

  const contents = [];

  const slice = conversationHistory.slice(-16);

  const now = new Date();

  for (const item of slice) {

    if (!item || !item.text) continue;

    contents.push({

      role: item.role === 'model' ? 'model' : 'user',

      parts: [{ text: `${formatTimelineLabel(item, now)} ${item.text}` }]

    });

  }



  if (contents.length > 0 && contents[contents.length - 1].role === 'user') {

    contents.push({

      role: 'model',

      parts: [{ text: '{"m":"頷き","e":"neutral","b":0.0,"s":"うん、続きを聞かせてくれ。","mem_op":"none","mem_target":"","mem_cat":"important_memory","mem_text":""}' }]

    });

  }

  const currentUserParts = [];
  if (currentUserText) currentUserParts.push({ text: currentUserText });
  if (imageAttachment?.data && String(imageAttachment.mimeType || '').startsWith('image/')) {
    currentUserParts.push({
      inlineData: {
        mimeType: imageAttachment.mimeType,
        data: imageAttachment.data
      }
    });
  }
  const systemParts = [{
    text: buildSystemInstruction(situationText, hintMotion, hintExpr, currentUserText, touchContext, searchMode, searchTopic, agentMode)
  }, ...currentUserParts];
  contents.push({ role: 'user', parts: systemParts });

  return contents;

}



async function callGeminiWithKeyRotation(contentsPayload, modelName, signal, searchMode = false, agentMode = '') {

  const clientKeys = getClientValidKeys();



  if (clientKeys.length > 0) {

    const total = clientKeys.length;

    let lastErr = null;

    for (let attempt = 0; attempt < total; attempt++) {

      const idx = (activeKeyCursor + attempt) % total;

      const key = clientKeys[idx];
      const url = `https://generativelanguage.googleapis.com/v1beta/models/${encodeURIComponent(modelName)}:generateContent?key=${encodeURIComponent(key)}`;
      try {
        const requestPayload = {
          contents: contentsPayload,
          generationConfig: {
            temperature: searchMode ? 0.35 : 0.95,
            maxOutputTokens: searchMode ? 1400 : agentMode ? 1200 : 180,
            thinkingConfig: { thinkingBudget: 0 }
          }
        };
        requestPayload.generationConfig.responseMimeType = 'application/json';
        const res = await fetch(url, {
          method: 'POST',
          signal,
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(requestPayload)

        });

        if (!res.ok) {
          const error = await readGeminiHttpError(res, `Key#${idx + 1}`);
          console.error(searchMode ? 'Gemini検索APIエラー' : 'Gemini APIエラー', error.message);
          lastErr = error;
          if ([400, 403, 404, 429].includes(res.status)) continue;
          throw error;
        }

        activeKeyCursor = idx;
        const data = await res.json();
        const candidate = data?.candidates?.[0];
        const parts = candidate?.content?.parts;
        return {
          text: Array.isArray(parts) ? parts.map(part => String(part?.text || '')).filter(Boolean).join('\n') : '',
          groundingMetadata: candidate?.groundingMetadata || data?.groundingMetadata || null
        };

      } catch (err) {

        if (err.name === 'AbortError') throw err;

        console.error(searchMode ? 'Gemini検索API接続失敗' : 'Gemini API接続失敗', err);
        lastErr = err;

      }

    }

    throw lastErr || new Error('All client API keys exhausted');

  }



  const res = await fetch('/api/gemini', {

    method: 'POST',

    signal,

    headers: { 'Content-Type': 'application/json' },

    body: JSON.stringify({ model: modelName, contents: contentsPayload, search: searchMode, agentMode })

  });

  if (!res.ok) {
    const error = await readGeminiHttpError(res, 'Server Gemini');
    console.error(searchMode ? 'Gemini検索サーバーエラー' : 'Geminiサーバーエラー', error.message);
    throw error;
  }

  const data = await res.json();

  return { text: data.text || '', groundingMetadata: data.groundingMetadata || null };
}

async function readGeminiHttpError(response, source) {
  const body = await response.text();
  let detail = body.trim();
  try {
    const parsed = JSON.parse(body);
    const apiError = parsed?.error;
    detail = typeof apiError === 'string'
      ? apiError
      : (apiError?.message || parsed?.message || detail);
  } catch {}
  return new Error(`${source} HTTP ${response.status}${detail ? `: ${detail.slice(0, 400)}` : ''}`);
}

function parseGeminiOutput(rawText, searchMode) {
  const cleaned = String(rawText || '')
    .replace(/^```(?:json)?\s*/i, '')
    .replace(/```$/i, '')
    .trim();
  const candidates = [cleaned];
  const objectMatch = cleaned.match(/\{[\s\S]*\}/);
  if (objectMatch && objectMatch[0] !== cleaned) candidates.push(objectMatch[0]);
  for (const candidate of candidates) {
    try {
      const parsed = JSON.parse(candidate);
      if (parsed && typeof parsed === 'object') return parsed;
    } catch {}
  }
  if (!searchMode) throw new Error('Gemini returned invalid JSON');

  const extractPartialString = key => {
    const match = cleaned.match(new RegExp('"' + key + '"\\s*:\\s*"((?:\\\\.|[^"\\\\])*)'));
    if (!match) return '';
    try { return JSON.parse(`"${match[1]}"`); } catch { return match[1]; }
  };
  const extractPartialStringArray = key => {
    const keyIndex = cleaned.indexOf(`"${key}"`);
    const open = keyIndex >= 0 ? cleaned.indexOf('[', keyIndex) : -1;
    if (open < 0) return [];
    const close = cleaned.indexOf(']', open + 1);
    const nextField = cleaned.slice(open + 1).search(/,\s*"(?:summary|title|kind|s)"\s*:/);
    const ends = [close >= 0 ? close : cleaned.length];
    if (nextField >= 0) ends.push(open + 1 + nextField);
    const content = cleaned.slice(open + 1, Math.min(...ends));
    const values = [];
    const pattern = /"((?:\\.|[^"\\])*)"/g;
    let match;
    while ((match = pattern.exec(content)) && values.length < 5) {
      try { values.push(JSON.parse(`"${match[1]}"`)); } catch {}
    }
    return values;
  };
  const partialTitle = extractPartialString('title');
  const partialSummary = extractPartialString('summary');
  const partialPoints = extractPartialStringArray('points');
  const partialSpeech = extractPartialString('s');

  const plainText = cleaned
    .replace(/cite[^]*/g, '')
    .replace(/```(?:markdown|text)?/gi, '')
    .trim();
  const lines = plainText.split(/\r?\n/).map(line => line.trim()).filter(Boolean);
  const title = partialTitle || plainText.match(/^(?:#{1,3}\s*)?(?:タイトル|TITLE)\s*[:：]\s*(.+)$/im)?.[1]?.trim()
    || plainText.match(/^#\s+(.+)$/m)?.[1]?.trim()
    || '';
  const points = lines
    .map(line => line.match(/^\s*(?:[-*・]|\d+[.)、]|要点[:：]?)\s*(.+)$/)?.[1]?.trim())
    .filter(Boolean)
    .slice(0, 5);
  const speechLine = partialSpeech || plainText.match(/^(?:セリフ|SPEECH|S)\s*[:：]\s*(.+)$/im)?.[1]?.trim();
  const bodyLines = lines.filter(line => !/^(?:#{1,3}\s*)?(?:タイトル|TITLE|セリフ|SPEECH|S)\s*[:：]/i.test(line));
  const paragraphs = bodyLines.flatMap(line => line.match(/[^。！？]+[。！？]?/g) || [line]).map(line => line.trim()).filter(Boolean);
  const bodyPoints = partialPoints.length > 0 ? partialPoints : (points.length > 0 ? points : paragraphs.slice(0, 5));
  const summary = partialSummary || bodyLines.join('\n').slice(0, 500);
  const plainSpeech = paragraphs[0] || bodyLines[0] || '';
  return {
    s: (speechLine || plainSpeech).slice(0, 180),
    doc: plainText ? {
      title: title || lines[0]?.replace(/^#+\s*/, '').slice(0, 120) || '',
      points: bodyPoints,
      summary
    } : null,
    mem_op: 'none'
  };
}

async function requestExaSearch(query, signal) {
  const response = await fetch('/api/exa_search', {
    method: 'POST',
    signal,
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ query, apiKey: localStorage.getItem('exa_api_key') || '' })
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = response.status === 503
      ? 'Exa APIキーが未設定です。設定画面で入力するか、サーバー側で設定してください。'
      : String(data.error || `HTTP ${response.status}`);
    throw new Error(`Exa検索 API ${response.status}: ${detail}`);
  }
  return (Array.isArray(data.results) ? data.results : []).map(result => ({
    title: String(result?.title || '').trim().slice(0, 160),
    url: String(result?.url || '').trim(),
    excerpt: String(result?.excerpt || '').trim().slice(0, 900)
  })).filter(result => /^https?:\/\//i.test(result.url) && (result.title || result.excerpt)).slice(0, 5);
}

function createExaResearchDocument(parsed, results, searchMode, searchTopic) {
  const rawDoc = parsed.doc && typeof parsed.doc === 'object'
    ? parsed.doc
    : (typeof parsed.doc === 'string' ? { summary: parsed.doc } : {});
  const exaPoints = results
    .map(result => result.excerpt)
    .filter(Boolean)
    .slice(0, 5);
  const parsedPoints = Array.isArray(rawDoc.points)
    ? rawDoc.points.map(point => String(point || '').trim()).filter(Boolean).slice(0, 5)
    : [];
  const summary = String(rawDoc.summary || parsed.summary || exaPoints.join('\n')).trim();
  const points = parsedPoints.length > 0
    ? parsedPoints
    : exaPoints;
  if (!results.length) return null;
  return normalizeResearchDocument({
    id: `result_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`,
    title: searchTopic
      ? `${searchMode === 'place' ? '店舗・施設' : '調べもの'}：${searchTopic}`.slice(0, 120)
      : (results[0]?.title || rawDoc.title || parsed.title || '検索資料'),
    kind: rawDoc.kind === 'place' || searchMode === 'place' ? 'place' : 'research',
    points,
    summary,
    mapQuery: searchMode === 'place' ? searchTopic : '',
    links: results.map(result => ({ title: result.title, url: result.url })),
    createdAt: Date.now()
  });
}

function formatExaEvidence(results) {
  return results.map((result, index) =>
    `[検索結果${index + 1}] ${result.title}\nURL: ${result.url}\n抜粋: ${result.excerpt || '本文抜粋なし'}`
  ).join('\n\n');
}


async function requestAiReaction(situationText, opts = {}) {
  const isDirectUserChat = opts.recordUserInput === true;
  const userSpeakerLabel = opts.userSpeakerLabel || 'あなた';
  const userDisplayText = opts.userDisplayText || situationText;
  if (isDirectUserChat && !opts.agentMode) {
    processConversationSceneIntent(userDisplayText, '');
    processCalendarIntent(userDisplayText, '');
  }
  const requestedSearchTopic = String(opts.searchTopic || userDisplayText || '').trim();
  const searchRequestText = isDirectUserChat
    ? buildContextualSearchQuery(requestedSearchTopic)
    : requestedSearchTopic;
  let searchMode = opts.forceSearch
    ? (opts.searchKind || classifySearchRequest(searchRequestText) || 'research')
    : (isDirectUserChat ? classifySearchRequest(searchRequestText) : null);
  let searchFallbackReason = '';
  if (searchMode) {
    const now = Date.now();
    if (
      lastExaSearchTopic === searchRequestText &&
      now - lastExaSearchAt < COMPANION_BEHAVIOR.searchRequestCooldownMs
    ) {
      searchFallbackReason = '同じ話題への検索が続いたため';
      searchMode = null;
    } else {
      lastExaSearchAt = now;
      lastExaSearchTopic = searchRequestText;
    }
  }
  const searchTopic = buildSearchTopic(searchRequestText, searchMode);
  let exaResults = [];



  if (currentAbortCtrl) {

    currentAbortCtrl.abort();

  }

  const abortCtrl = new AbortController();

  currentAbortCtrl = abortCtrl;

  const reqId = ++aiRequestSeq;
  let voiceDialogPlaybackStarted = false;
  let voiceDialogRequestCompleted = false;
  const completeVoiceDialogRequest = () => {
    if (!opts.voiceDialog || voiceDialogRequestCompleted || reqId !== aiRequestSeq) return;
    voiceDialogRequestCompleted = true;
    resumeVoiceDialogAfterReply(reqId);
  };

  if (opts.immediateMotion && clipMap.has(opts.immediateMotion)) {

    highlightActionChip(opts.immediateMotion);

    playMotionSmooth(opts.immediateMotion, {

      fadeSec: 0.35,

      loop: false,

      onFinishToIdle: true,

      lookAt: opts.lookAt ?? 1.0

    });

  }

  if (opts.immediateExpr) {

    setExpression(opts.immediateExpr, opts.blush ?? null);

  }



  if (opts.localOnly) {

    currentAbortCtrl = null;

    const speech = opts.immediateSpeech || 'その場所には触れないでください。';

    if (opts.recordContextLabel) {

      appendHistoryEntry('user', '状況', opts.recordContextLabel, opts.kind || 'event');

    }

    appendHistoryEntry('model', 'ラファウ', speech, opts.kind || 'chat');

    showSpeech(speech, { tag: opts.tag || '', holdAfterTypeMs: opts.holdAfterTypeMs || 8000 });
    completeVoiceDialogRequest();
    return;

  }

  if (searchFallbackReason) {
    currentAbortCtrl = null;
    const message = '同じ内容を続けて検索しないよう、少し間隔を空けています。急ぎでなければ、少ししてからもう一度頼んでください。';
    if (isDirectUserChat) {
      lastUserPromptText = userDisplayText;
      appendHistoryEntry('user', userSpeakerLabel, userDisplayText, opts.kind || 'chat');
    }
    appendHistoryEntry('model', 'ラファウ', message, opts.kind || 'chat');
    showSpeech(message, { tag: '検索クールタイム', holdAfterTypeMs: 8000 });
    completeVoiceDialogRequest();
    return;
  }


  if (!canUseGemini() && !searchMode) {

    currentAbortCtrl = null;

    if (opts.immediateSpeech) {

      if (opts.recordContextLabel) {

        appendHistoryEntry('user', '状況', opts.recordContextLabel, opts.kind || 'event');

      }

      appendHistoryEntry('model', 'ラファウ', opts.immediateSpeech, opts.kind || 'chat');

      showSpeech(opts.immediateSpeech, { tag: opts.tag || '', holdAfterTypeMs: opts.holdAfterTypeMs || 5000 });

    } else {

      setExpression('serious', 0.0);

      showSpeech('（⚙️ 設定からGemini APIキーを登録すると、僕と自由に話せるようになるよ）', {

        tag: 'AI未設定',

        holdAfterTypeMs: 11000

      });

    }

    completeVoiceDialogRequest();
    return;

  }



  if (opts.waitingSpeech) {

    showSpeech(opts.waitingSpeech, {

      tag: opts.loadingText || '',

      holdAfterTypeMs: 30000

    });
    playWaitingVoice(opts.waitingSpeech);

  } else if (opts.immediateSpeech && !opts.preferAiOnly) {

    showSpeech(opts.immediateSpeech, {

      tag: opts.loadingText || '反応中',

      holdAfterTypeMs: 30000

    });

  } else {

    showThinkingBubble(opts.loadingText || '考え中');

  }

  if (searchMode) {
    try {
      exaResults = await requestExaSearch(searchTopic, abortCtrl.signal);
    } catch (error) {
      if (error.name === 'AbortError' || reqId !== aiRequestSeq) return;
      console.error('Exa検索に失敗しました:', error);
      currentAbortCtrl = null;
      const message = '検索で確認できませんでした。検索APIの設定や通信状態を確認して、もう一度お試しください。';
      if (isDirectUserChat) {
        lastUserPromptText = userDisplayText;
        appendHistoryEntry('user', userSpeakerLabel, userDisplayText, opts.kind || 'chat');
      }
      appendHistoryEntry('model', 'ラファウ', message, opts.kind || 'chat');
      showSpeech(message, { tag: '検索できませんでした', holdAfterTypeMs: 9000 });
      completeVoiceDialogRequest();
      return;
    }

    if (reqId !== aiRequestSeq) return;
    if (exaResults.length === 0) {
      currentAbortCtrl = null;
      const message = '検索で確認できませんでした。名前や条件を変えて、もう一度探してみましょう。';
      if (isDirectUserChat) {
        lastUserPromptText = userDisplayText;
        appendHistoryEntry('user', userSpeakerLabel, userDisplayText, opts.kind || 'chat');
      }
      appendHistoryEntry('model', 'ラファウ', message, opts.kind || 'chat');
      showSpeech(message, { tag: '検索結果なし', holdAfterTypeMs: 8000 });
      completeVoiceDialogRequest();
      return;
    }

    if (!canUseGemini()) {
      currentAbortCtrl = null;
      const document = createExaResearchDocument({}, exaResults, searchMode, searchTopic);
      const message = `「${exaResults[0].title || '検索結果'}」などを確認しました。資料カードに出典をまとめました。`;
      if (isDirectUserChat) {
        lastUserPromptText = userDisplayText;
        appendHistoryEntry('user', userSpeakerLabel, userDisplayText, opts.kind || 'chat');
      }
      appendHistoryEntry('model', 'ラファウ', message, opts.kind || 'chat');
      if (document) showResearchDocument(document);
      showSpeech(message, { tag: 'Exa検索', holdAfterTypeMs: 9000 });
      completeVoiceDialogRequest();
      return;
    }
  }

  const modelSituation = searchMode
    ? `${situationText}\n\n以下はExa APIが取得した検索結果です。各タイトル・URL・抜粋の範囲だけで要約してください。新しい名称や詳細を補わないでください。\n${formatExaEvidence(exaResults)}`
    : situationText;
  const contentsPayload = buildContentsPayload(
    modelSituation,
    opts.motion,
    opts.expr,
    isDirectUserChat ? userDisplayText : '',
    opts.touchContext || null,
    searchMode,
    searchTopic,
    opts.imageAttachment || null,
    opts.agentMode || ''
  );

  const modelName = (aiConfig.model && aiConfig.model.trim()) || DEFAULT_MODEL_NAME;



  try {

    const apiResult = await callGeminiWithKeyRotation(contentsPayload, modelName, abortCtrl.signal, Boolean(searchMode), opts.agentMode || '');
    const effectiveSearchMode = Boolean(searchMode);
    if (reqId !== aiRequestSeq) return;

    const parsed = parseGeminiOutput(apiResult.text, effectiveSearchMode);
    const researchDocument = effectiveSearchMode
      ? createExaResearchDocument(parsed, exaResults, searchMode, searchTopic)
      : null;
    let speech = (parsed.s || parsed.speech || '').trim();
    if (effectiveSearchMode && !researchDocument) {
      speech = `${speech || '検索結果を確認できませんでした。'} 検索結果から資料にできる内容を確認できなかったため、検索語を具体的にして再試行してください。`;
    }
    if (!speech) throw new Error('Empty speech');



    const rawM = parsed.m || parsed.motion;

    const rawE = parsed.e || parsed.expr;

    const rawB = parsed.b ?? parsed.blush;

    const memoryOp = String(parsed.mem_op || '').trim().toLowerCase();

    const memoryTarget = String(parsed.mem_target || '').trim();

    const targetMemory = memoryTarget ? memories.find(item => item.id === memoryTarget) : null;

    const memoryCategory = memoryOp === 'update' && targetMemory
      ? normalizeMemoryCategory(targetMemory.category)
      : normalizeMemoryCategory(parsed.mem_cat);

    const memoryText = normalizeMemoryText(parsed.mem_text);

    const newMem = normalizeMemoryText(parsed.mem);

    const fixMem = normalizeMemoryText(parsed.fix_mem);



    const mName = ALLOWED_MOTIONS.includes(rawM) && clipMap.has(rawM)

      ? rawM

      : (opts.motion && clipMap.has(rawM) ? rawM : idleClipName);

    const expr = ALLOWED_EXPRS.includes(rawE) ? rawE : (opts.expr || 'neutral');

    const isShyExpr = expr === 'shy' || expr === 'embarrassed';

    const modelBlush = isShyExpr

      ? THREE.MathUtils.clamp(Number(rawB ?? opts.blush ?? 0.42), 0.15, 0.55)

      : 0.0;

    const touchBlushCap = Number(opts.touchContext?.blush);

    const blush = opts.touchContext && Number.isFinite(touchBlushCap)

      ? Math.min(modelBlush, THREE.MathUtils.clamp(touchBlushCap, 0, 0.55))

      : modelBlush;

    const lookAt = THREE.MathUtils.clamp(Number(opts.lookAt ?? 1.0), 0.0, 1.0);



    if (isDirectUserChat) {

      lastUserPromptText = userDisplayText;

      appendHistoryEntry('user', userSpeakerLabel, userDisplayText, opts.kind || 'chat');

    } else if (opts.recordContextLabel) {

      appendHistoryEntry('user', '状況', opts.recordContextLabel, opts.kind || 'event');

    }

    appendHistoryEntry('model', 'ラファウ', speech, opts.kind || 'chat');



    let badgeTag = opts.tag || '';

    if (opts.allowMemory !== false && !effectiveSearchMode) {

      let memoryAction = null;
      let memoryActionCategory = memoryCategory;

      if (['add', 'update', 'delete'].includes(memoryOp)) {

        memoryAction = applyMemoryOperation(memoryOp, memoryTarget, memoryCategory, memoryText);

      } else if (memoryOp === 'none') {

        memoryAction = null;

      } else if (fixMem) {

        const latestUnpinnedMemory = [...memories].reverse().find(item => !item.pinned);
        if (latestUnpinnedMemory) {
          memoryActionCategory = normalizeMemoryCategory(latestUnpinnedMemory.category);
        }
        memoryAction = updateMostRecentUnpinnedMemory(fixMem) ? 'update' : null;

      } else if (newMem) {

        memoryAction = applyMemoryOperation('add', '', memoryCategory, newMem);

      }

      if (memoryAction) {

        const labels = { add: '記憶した', update: '記憶を統合', delete: '記憶を整理' };
        const categoryLabels = {
          user_profile: 'ユーザー情報',
          rafal_profile: 'ラファウ情報',
          important_memory: '大事な思い出',
          current_activity: '進行中のこと'
        };
        const actionLabel = memoryAction === 'delete'
          ? labels[memoryAction]
          : `${categoryLabels[memoryActionCategory]}・${labels[memoryAction]}`;

        badgeTag = badgeTag ? `${badgeTag}・${actionLabel}` : `🧠 ${actionLabel}`;

      }

    }



    const isLoop = mName === '寝てる' || mName === '通常待機';

    highlightActionChip(mName);

    playMotionSmooth(mName, { fadeSec: 0.45, loop: isLoop, onFinishToIdle: true, lookAt });
    setExpression(expr, blush);
    if (researchDocument) showResearchDocument(researchDocument);
    if (isDirectUserChat && !opts.agentMode && !effectiveSearchMode) {
      processConversationSceneIntent('', speech);
      processCalendarIntent(userDisplayText, speech);
    }

    showSpeech(speech, {

      tag: badgeTag,

      isSleep: expr === 'sleep',

      expression: expr,

      holdAfterTypeMs: opts.holdAfterTypeMs || 11000,
      agentOutput: Boolean(opts.agentMode)

    });
    if (expr !== 'sleep' && opts.voiceDialog) {
      if (voiceDialogEnabled && isVoiceMasterEnabled()) {
        voiceDialogPlaybackStarted = true;
        playFishVoice(speech, 'dialog', expr).catch(error => {
          if (reqId !== aiRequestSeq) return;
          keepSpeechVisibleForVoice = false;
          if (error.name !== 'AbortError') {
            console.error('対話モードの読み上げに失敗しました:', error);
            setVoiceDialogStatus('音声を再生できませんでした。聞き取りを再開します。');
            bubbleHideTimer = setTimeout(hideSpeechBubble, 8000);
          }
          completeVoiceDialogRequest();
        });
      } else {
        completeVoiceDialogRequest();
      }
    } else if (opts.voiceDialog) {
      completeVoiceDialogRequest();
    } else if (expr !== 'sleep' && !opts.agentMode) {
      playAutomaticVoice(speech, expr, parsed.voice_phrase);
    }

  } catch (e) {
    if (e.name === 'AbortError' || reqId !== aiRequestSeq) return;
    console.warn('AI反応エラー:', e);
    if (searchMode) {
      if (exaResults.length > 0) {
        const document = createExaResearchDocument({}, exaResults, searchMode, searchTopic);
        const message = '検索結果は取得できましたが、要約の生成に失敗しました。資料カードに出典と抜粋をまとめました。';
        if (isDirectUserChat) {
          lastUserPromptText = userDisplayText;
          appendHistoryEntry('user', userSpeakerLabel, userDisplayText, opts.kind || 'chat');
        }
        appendHistoryEntry('model', 'ラファウ', message, opts.kind || 'chat');
        if (document) showResearchDocument(document);
        showSpeech(message, { tag: '要約できませんでした', holdAfterTypeMs: 9000 });
        completeVoiceDialogRequest();
      } else {
        showSpeech('検索で確認できませんでした。検索APIの設定や通信状態を確認して、もう一度お試しください。', {
          tag: '検索できませんでした',
          holdAfterTypeMs: 9000
        });
        completeVoiceDialogRequest();
      }
      return;
    }

    if (opts.immediateSpeech) {

      if (opts.recordContextLabel) {

        appendHistoryEntry('user', '状況', opts.recordContextLabel, opts.kind || 'event');

      }

      appendHistoryEntry('model', 'ラファウ', opts.immediateSpeech, opts.kind || 'chat');

      showSpeech(opts.immediateSpeech, { tag: opts.tag || '', holdAfterTypeMs: opts.holdAfterTypeMs || 6000 });
      completeVoiceDialogRequest();

      return;

    }

    setExpression('sad', 0.0);

    showSpeech('（通信がうまくいかなかったみたいだ……もう一度試してみてくれるかい？）', {

      tag: '通信エラー',

      holdAfterTypeMs: 8000

    });
    completeVoiceDialogRequest();

  } finally {
    if (currentAbortCtrl === abortCtrl) currentAbortCtrl = null;
    if (opts.voiceDialog && !voiceDialogPlaybackStarted) completeVoiceDialogRequest();
  }

}



const container = document.getElementById('canvas-container');

const scene = new THREE.Scene();



function getAspect() {

  return container.clientWidth / Math.max(1, container.clientHeight);

}



const camera = new THREE.PerspectiveCamera(35, getAspect(), 0.1, 1000);

const KEYBOARD_CAMERA_Y_SHIFT = 2.5;

const KEYBOARD_CAMERA_Z_SHIFT = 3.5;

let keyboardCameraProgress = 0;

let keyboardOffset = 0;

let keyboardOpen = false;



let localView = {};

try {

  localView = JSON.parse(localStorage.getItem('rafal_view_cfg') || '{}');

} catch (e) {}

const mergedView = { ...SERVER_VIEW_SETTINGS, ...localView };



const rawCamY = Number(mergedView.camY);

const rawCamZ = Number(mergedView.camZ);

const DEFAULT_CAM_Y = (Number.isFinite(rawCamY) && rawCamY >= 0 && rawCamY <= 25) ? rawCamY : 11.1;

const DEFAULT_CAM_Z = (Number.isFinite(rawCamZ) && rawCamZ >= 5 && rawCamZ <= 32) ? rawCamZ : 15.2;

const DEFAULT_BG_X  = Number.isFinite(Number(mergedView.bgX)) ? Number(mergedView.bgX) : 46;

const DEFAULT_BG_Z  = Number.isFinite(Number(mergedView.bgZ)) ? Number(mergedView.bgZ) : 104;

let idleSpeedScale  = Number.isFinite(Number(mergedView.idleSpd)) ? Number(mergedView.idleSpd) : 0.42;



const DEFAULT_PART_CONFIGS = {

  head:     { y: 1.15, x: 0.0,  z: 0.25, r: 1.10 },

  cheek:    { y: 0.35, x: 0.44, z: 0.78, r: 0.58 },

  shoulder: { y: 0.0,  x: 0.25, z: 0.30, r: 0.85 },

  chest:    { y: 0.0,  x: 0.0,  z: 0.50, r: 0.95 },

  stomach:  { y: -0.2, x: 0.0,  z: 0.50, r: 0.90 },

  groin:    { y: -0.45,x: 0.0,  z: 0.50, r: 0.95 }

};



let partConfigs = JSON.parse(JSON.stringify(DEFAULT_PART_CONFIGS));

if (mergedView.parts) {

  for (const k of Object.keys(DEFAULT_PART_CONFIGS)) {

    if (mergedView.parts[k]) {

      partConfigs[k] = { ...DEFAULT_PART_CONFIGS[k], ...mergedView.parts[k] };

    }

  }

}



function applyFixedCamera(camY, camZ) {

  const safeY = (Number.isFinite(camY) && camY >= 0 && camY <= 25) ? camY : 11.1;

  const safeZ = (Number.isFinite(camZ) && camZ >= 5 && camZ <= 32) ? camZ : 15.2;

  const keyboardY = KEYBOARD_CAMERA_Y_SHIFT * keyboardCameraProgress;

  const keyboardZ = KEYBOARD_CAMERA_Z_SHIFT * keyboardCameraProgress;

  camera.position.set(0, safeY + keyboardY + 0.35, safeZ + keyboardZ);

  camera.lookAt(0, safeY + keyboardY, 0);

  camera.updateMatrixWorld(true);

}

applyFixedCamera(DEFAULT_CAM_Y, DEFAULT_CAM_Z);



const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });

renderer.setClearColor(0x000000, 0);

renderer.setSize(container.clientWidth, container.clientHeight);

renderer.setPixelRatio(Math.min(devicePixelRatio, 2));

container.appendChild(renderer.domElement);



// Character lighting remains neutral and is not affected by time, weather, or background category.
const CHARACTER_LIGHTING = Object.freeze({ ambientColor: 0xffffff, ambientIntensity: 1.85, directionalColor: 0xffffff, directionalIntensity: 1.4 });
const ambientLight = new THREE.AmbientLight(CHARACTER_LIGHTING.ambientColor, CHARACTER_LIGHTING.ambientIntensity);
scene.add(ambientLight);
const dl = new THREE.DirectionalLight(CHARACTER_LIGHTING.directionalColor, CHARACTER_LIGHTING.directionalIntensity);
dl.position.set(8, 22, 16);
scene.add(dl);

// Day/night filter and tint are applied only to the visible background layer.
sceneLightingUpdater = (_category, entry = getSceneBackgroundEntry()) => {
  if (!sceneLightingPeriod) return;
  const { h } = resolveCurrentPeriod();
  const backgroundFilter = getBackgroundTimeFilter(sceneLightingPeriod, getActiveWeather(), entry);
  const bgLayer = document.getElementById('bg-layer');
  const activeLayer = document.getElementById(activeSceneLayerIndex === 0 ? 'scene-ambience-a' : 'scene-ambience-b');
  if (bgLayer) bgLayer.style.filter = entry?.file ? 'none' : backgroundFilter;
  if (activeLayer) activeLayer.style.filter = entry?.file ? backgroundFilter : 'none';
  const timeTint = document.getElementById('time-tint');
  if (timeTint) timeTint.style.background = entry?.sceneCategory === 'room' && h >= 8 && h < 17
    ? 'transparent'
    : sceneLightingPeriod.tint;
};


const mmdLoader = new MMDLoader();

const fbxLoader = new FBXLoader();



let mixer = null, curAct = null, meshObj = null;

const clipMap = new Map();

const rawFbxData = new Map();

let mBones = new Map(), mRest = new Map(), mRestPos = new Map();

let mLocalRest = new Map();

let currentMotionName = "通常待機";

let idleClipName = "通常待機";

let revertTimer = null;

let bubbleHideTimer = null;

let autoLifeTimer = null;

let simPeriodOverride = 'auto';

let currentPeriodId = null;



const cheekBlushL = document.getElementById('cheek-blush-l');

const cheekBlushR = document.getElementById('cheek-blush-r');

let targetBlush = 0.0;

let currentBlush = 0.0;

let forcedBlushOverride = -1;

let periodBlushMul = 0.65;



let targetBreathRate = 1.4;

let currentBreathRate = 1.4;

let breathPhase = 0.0;

let currentEmotionMode = 'neutral';

let activeStrokeTiltX = 0.0;

let activeStrokeTiltY = 0.0;



let smoothEyeYaw = 0, smoothEyePitch = 0;

let smoothHeadYaw = 0, smoothHeadPitch = 0, smoothHeadRoll = 0;

let microGlanceYaw = 0, microGlancePitch = 0, microGlanceTimer = 1.5;



const partTouchCounts = { head: 0, cheek: 0, shoulder: 0, chest: 0, stomach: 0, groin: 0 };

let rareGroinMode = false;

let climaxTargetCount = 25;

let climaxBlackoutDone = false;

let isAfterglow = false;

let afterglowTimer = null;

let blackoutDelayTimer = null;

let blackoutFadeTimer = null;

let lastGroinSpeech = '';

const RARE_GROIN_PROBABILITY = 1.0; // 股間タッチは常にレア反応

const AFTERGLOW_DURATION_MS = 14000;

let lastTouchTimestamp = 0;
let lastGroinTouchTimestamp = 0;
const GROIN_REROLL_MS = 5000;



let headBone = null, neckBone = null, leftEyeBone = null, rightEyeBone = null;

let spineBone = null, spine2Bone = null, hipsBone = null;

let leftShoulderBone = null, rightShoulderBone = null, leftArmBone = null, rightArmBone = null;

let targetLookAtWeight = 1.0, currentLookAtWeight = 1.0;



let morphDict = {};

let morphInfluences = null;

const targetMorphs = {};

let isSpeaking = false;



const DEFAULT_VALS = {

  L_shoulderY: 0.0,   R_shoulderY: 0.0,

  L_shoulderFwd: 0.0, R_shoulderFwd: 0.0,

  L_spread: 0.62,     R_spread: 0.62,

  L_forward: 0.04,    R_forward: 0.04,

  L_armTwist: 0.0,    R_armTwist: 0.0,

  L_elbowBend: 0.0,   R_elbowBend: 0.0,

  L_wristBend: 0.0,   R_wristBend: 0.0,

  L_wristTwist: 0.0,  R_wristTwist: 0.0,

  L_fingerCurl: 0.0,  R_fingerCurl: 0.0,

  L_thumbCurl: 0.0,   R_thumbCurl: 0.0,

  spinePitch: 0.0,    neckPitch: 0.0

};



const ALL_SETTINGS = {};

for (const [mName, cfg] of Object.entries(RAW_SETTINGS)) {

  const res = { ...DEFAULT_VALS };

  const baseKeys = ['shoulderY', 'shoulderFwd', 'spread', 'forward', 'armTwist', 'elbowBend', 'wristBend', 'wristTwist', 'fingerCurl', 'thumbCurl'];

  baseKeys.forEach(bk => {

    if (cfg[bk] !== undefined) {

      res['L_' + bk] = cfg[bk];

      res['R_' + bk] = cfg[bk];

    }

    if (cfg['L_' + bk] !== undefined) res['L_' + bk] = cfg['L_' + bk];

    if (cfg['R_' + bk] !== undefined) res['R_' + bk] = cfg['R_' + bk];

  });

  if (cfg.spinePitch !== undefined) res.spinePitch = cfg.spinePitch;

  if (cfg.neckPitch !== undefined) res.neckPitch = cfg.neckPitch;

  ALL_SETTINGS[mName] = res;

}



const SHARED_MOTION_SETTINGS_KEY = 'rafal_motion_settings_v1';

try {

  const savedJson = localStorage.getItem(SHARED_MOTION_SETTINGS_KEY);

  if (savedJson) {

    const savedSettings = JSON.parse(savedJson);

    if (!savedSettings || typeof savedSettings !== 'object' || Array.isArray(savedSettings)) {

      throw new Error('保存データの形式が不正です');

    }

    const settingKeys = Object.keys(DEFAULT_VALS);

    for (const [motionName, values] of Object.entries(savedSettings)) {

      if (!Object.prototype.hasOwnProperty.call(ALL_SETTINGS, motionName)) continue;

      if (!values || typeof values !== 'object' || Array.isArray(values)) continue;

      const merged = { ...ALL_SETTINGS[motionName] };

      settingKeys.forEach(key => {

        if (typeof values[key] === 'number' && Number.isFinite(values[key])) {

          merged[key] = values[key];

        }

      });

      ALL_SETTINGS[motionName] = merged;

    }

  }

} catch (error) {

  console.error('共有関節設定の読み込みに失敗しました。埋め込み設定を使用します。', error);

}



function getSetting(name) {

  if (!ALL_SETTINGS[name]) ALL_SETTINGS[name] = { ...DEFAULT_VALS };

  return ALL_SETTINGS[name];

}



function resetSkeletonToRest() {

  if (!meshObj) return;

  mBones.forEach((bone, k) => {

    const rq = mRest.get(k);

    const rp = mRestPos.get(k);

    if (rq) bone.quaternion.copy(rq);

    if (rp) bone.position.copy(rp);

  });

  meshObj.updateMatrixWorld(true);

}



function buildClip(name) {

  const data = rawFbxData.get(name);

  if (!data) return null;

  const { clip, fRest, fPRest } = data;

  const s = getSetting(name);



  const qShldL = new THREE.Quaternion().setFromEuler(new THREE.Euler(0, s.L_shoulderFwd, s.L_shoulderY));

  const qShldR = new THREE.Quaternion().setFromEuler(new THREE.Euler(0, -s.R_shoulderFwd, -s.R_shoulderY));

  const qArmL  = new THREE.Quaternion().setFromEuler(new THREE.Euler(s.L_armTwist, s.L_forward, s.L_spread));

  const qArmR  = new THREE.Quaternion().setFromEuler(new THREE.Euler(-s.R_armTwist, -s.R_forward, -s.R_spread));

  const qElbL  = new THREE.Quaternion().setFromEuler(new THREE.Euler(0, s.L_elbowBend, 0));

  const qElbR  = new THREE.Quaternion().setFromEuler(new THREE.Euler(0, -s.R_elbowBend, 0));

  const qWstL  = new THREE.Quaternion().setFromEuler(new THREE.Euler(s.L_wristTwist, 0, s.L_wristBend));

  const qWstR  = new THREE.Quaternion().setFromEuler(new THREE.Euler(-s.R_wristTwist, 0, -s.R_wristBend));

  const qFngL  = new THREE.Quaternion().setFromEuler(new THREE.Euler(0, 0, -s.L_fingerCurl));

  const qFngR  = new THREE.Quaternion().setFromEuler(new THREE.Euler(0, 0, s.R_fingerCurl));

  const qThmL  = new THREE.Quaternion().setFromEuler(new THREE.Euler(0, -s.L_thumbCurl, -s.L_thumbCurl * 0.5));

  const qThmR  = new THREE.Quaternion().setFromEuler(new THREE.Euler(0, s.R_thumbCurl, s.R_thumbCurl * 0.5));

  const qSpine = new THREE.Quaternion().setFromEuler(new THREE.Euler(s.spinePitch, 0, 0));

  const qNeck  = new THREE.Quaternion().setFromEuler(new THREE.Euler(s.neckPitch, 0, 0));



  const tracks = [];

  const qA = new THREE.Quaternion(), qD = new THREE.Quaternion(), qT = new THREE.Quaternion(), qP = new THREE.Quaternion(), qPI = new THREE.Quaternion();



  clip.tracks.forEach(t => {

    const isQuat = t.name.endsWith('.quaternion');

    const isPos = t.name.endsWith('.position');

    const k = t.name.substring(0, t.name.lastIndexOf('.')).split('/').pop().replace(/:/g, '').replace(/^mixamorig\d*/i, '').toLowerCase();



    if (k === 'jaw' || k === '顎' || k === 'lefteye' || k === 'righteye') return;



    const tb = mBones.get(k);

    if (!tb) return;



    if (isPos && k === 'hips') {

      const basePos = (mRestPos.get(k) || tb.position).clone();

      const fbxBaseY = t.values[1] || 1;

      const pVals = new Float32Array(t.values.length);

      for (let i = 0; i < t.values.length; i += 3) {

        pVals[i] = basePos.x;

        pVals[i+1] = basePos.y + (t.values[i+1] - fbxBaseY) * 0.06;

        pVals[i+2] = basePos.z;

      }

      tracks.push(new THREE.VectorKeyframeTrack(tb.name + '.position', t.times, pVals));

      return;

    }



    if (!isQuat) return;

    const fr = fRest.get(k), fpr = fPRest.get(k), mr = mRest.get(k);

    if (!fr || !fpr || !mr) return;

    if (tb.parent) tb.parent.getWorldQuaternion(qP); else qP.identity();

    qPI.copy(qP).invert();

    const vals = new Float32Array(t.values.length), frInv = fr.clone().invert();



    const isLeftFinger4 = /^lefthand(index|middle|ring|pinky)[123]$/.test(k);

    const isRightFinger4 = /^righthand(index|middle|ring|pinky)[123]$/.test(k);

    const isLeftThumb = /^lefthandthumb[123]$/.test(k);

    const isRightThumb = /^righthandthumb[123]$/.test(k);



    for (let i = 0; i < t.values.length; i += 4) {

      qA.set(t.values[i], t.values[i+1], t.values[i+2], t.values[i+3]);

      qD.copy(fpr).multiply(qA).multiply(frInv);

      qT.copy(qPI).multiply(qD).multiply(mr);



      if (k === 'leftshoulder') qT.multiply(qShldL);

      else if (k === 'rightshoulder') qT.multiply(qShldR);

      else if (k === 'leftarm') qT.multiply(qArmL);

      else if (k === 'rightarm') qT.multiply(qArmR);

      else if (k === 'leftforearm') qT.multiply(qElbL);

      else if (k === 'rightforearm') qT.multiply(qElbR);

      else if (k === 'lefthand') qT.multiply(qWstL);

      else if (k === 'righthand') qT.multiply(qWstR);

      else if (isLeftFinger4) qT.multiply(qFngL);

      else if (isRightFinger4) qT.multiply(qFngR);

      else if (isLeftThumb) qT.multiply(qThmL);

      else if (isRightThumb) qT.multiply(qThmR);

      else if (k === 'spine' || k === 'spine2') qT.multiply(qSpine);

      else if (k === 'neck') qT.multiply(qNeck);



      vals[i] = qT.x; vals[i+1] = qT.y; vals[i+2] = qT.z; vals[i+3] = qT.w;

    }

    tracks.push(new THREE.QuaternionKeyframeTrack(tb.name + '.quaternion', t.times, vals));

  });

  return new THREE.AnimationClip(name, clip.duration, tracks);

}



function getMotionTimeScale(name) {

  if (name === '通常待機') return idleSpeedScale;

  if (name === '寝てる') return 0.55;

  return 0.85;

}



function rebuildAndHotSwap(name) {

  if (!mixer || !rawFbxData.has(name)) return;

  const prevTime = curAct ? curAct.time : 0;



  mixer.stopAllAction();

  const oldClip = clipMap.get(name);

  if (oldClip) mixer.uncacheClip(oldClip);



  resetSkeletonToRest();

  const newClip = buildClip(name);

  clipMap.set(name, newClip);



  const nextAct = mixer.clipAction(newClip);

  const isLoop = (name === '通常待機' || name === '寝てる');

  nextAct.setLoop(isLoop ? THREE.LoopRepeat : THREE.LoopOnce, isLoop ? Infinity : 1);

  nextAct.clampWhenFinished = !isLoop;

  nextAct.enabled = true;

  nextAct.setEffectiveWeight(1.0);

  nextAct.setEffectiveTimeScale(getMotionTimeScale(name));

  nextAct.reset();

  nextAct.time = Math.min(prevTime, Math.max(0, newClip.duration - 0.001));

  nextAct.play();



  curAct = nextAct;

  mixer.update(0);

  applyProceduralLife(currentLookAtWeight, 0.016);

}



function playMotionSmooth(name, { fadeSec = 0.65, loop = true, onFinishToIdle = true, lookAt = 1.0 } = {}) {

  const clip = clipMap.get(name);

  if (!clip || !mixer) return;

  clearTimeout(revertTimer);



  currentMotionName = name;

  targetLookAtWeight = lookAt;

  document.getElementById('cur-motion-label').textContent = name;

  document.getElementById('joint-target-name').textContent = name;

  syncJointSliders(name);



  const nextAct = mixer.clipAction(clip);

  if (loop) {

    nextAct.setLoop(THREE.LoopRepeat, Infinity);

    nextAct.clampWhenFinished = false;

  } else {

    nextAct.setLoop(THREE.LoopOnce, 1);

    nextAct.clampWhenFinished = true;

  }



  const spd = getMotionTimeScale(name);

  nextAct.enabled = true;

  nextAct.reset();

  nextAct.setEffectiveTimeScale(spd);

  nextAct.setEffectiveWeight(1);

  nextAct.play();



  if (curAct && curAct !== nextAct) {

    curAct.crossFadeTo(nextAct, fadeSec, false);

  }

  curAct = nextAct;



  if (!loop && onFinishToIdle && clipMap.has(idleClipName) && name !== idleClipName) {

    const returnFade = 0.75;

    const effectiveDur = clip.duration / Math.max(0.2, spd);

    const waitMs = Math.max(1200, (effectiveDur - returnFade) * 1000);

    revertTimer = setTimeout(() => {

      const isSleepIdle = idleClipName === '寝てる';

      if (!bubbleWrap.classList.contains('show')) {

        setExpression(isSleepIdle ? 'sleep' : 'neutral', 0.0);

      }

      highlightActionChip(idleClipName);

      playMotionSmooth(idleClipName, { fadeSec: returnFade, loop: true, lookAt: isSleepIdle ? 0.0 : 1.0 });

    }, waitMs);

  }

}



const _headPos = new THREE.Vector3();

const _headForward = new THREE.Vector3();

const _headUp = new THREE.Vector3();

const _headRight = new THREE.Vector3();

const _toCam = new THREE.Vector3();

const _deltaQ = new THREE.Quaternion();

const _breathQ = new THREE.Quaternion();

const _euler = new THREE.Euler();



function sanitizeQuaternion(q) {

  if (!Number.isFinite(q.x) || !Number.isFinite(q.y) || !Number.isFinite(q.z) || !Number.isFinite(q.w)) {

    q.identity();

    return;

  }

  const lenSq = q.x * q.x + q.y * q.y + q.z * q.z + q.w * q.w;

  if (lenSq < 0.0001) {

    q.identity();

  } else {

    q.normalize();

  }

}



function applyProceduralLife(weight, dt) {

  if (!meshObj) return;



  mBones.forEach((bone) => sanitizeQuaternion(bone.quaternion));



  currentBreathRate += (targetBreathRate - currentBreathRate) * 0.06;

  breathPhase += dt * currentBreathRate;

  const breathAmp = currentBreathRate > 2.2 ? 0.015 : 0.009;



  if (spine2Bone) {

    const breathAngle = THREE.MathUtils.clamp(Math.sin(breathPhase) * breathAmp, -0.025, 0.025);

    _euler.set(breathAngle, 0, 0, 'XYZ');

    _breathQ.setFromEuler(_euler);

    spine2Bone.quaternion.multiply(_breathQ);

    sanitizeQuaternion(spine2Bone.quaternion);

  }



  if (!headBone) return;



  microGlanceTimer -= dt;

  if (microGlanceTimer <= 0) {

    if (currentEmotionMode === 'sleep') {

      microGlanceYaw = 0;

      microGlancePitch = 0;

    } else if (Math.random() < 0.35) {

      microGlanceYaw = (Math.random() - 0.5) * 0.04;

      microGlancePitch = (Math.random() - 0.3) * 0.025;

    } else {

      microGlanceYaw = (Math.random() - 0.5) * 0.012;

      microGlancePitch = (Math.random() - 0.5) * 0.008;

    }

    microGlanceTimer = 1.8 + Math.random() * 2.6;

  }



  meshObj.updateMatrixWorld(true);

  headBone.getWorldPosition(_headPos);

  if (!Number.isFinite(_headPos.x) || !Number.isFinite(_headPos.y)) return;



  _headForward.set(0, 0, 1).transformDirection(headBone.matrixWorld).normalize();

  _headUp.set(0, 1, 0).transformDirection(headBone.matrixWorld).normalize();

  _headRight.crossVectors(_headUp, _headForward).normalize();



  _toCam.subVectors(camera.position, _headPos).normalize();



  const forwardDot = THREE.MathUtils.clamp(_headForward.dot(_toCam), -1, 1);

  const safeForward = Math.max(0.45, forwardDot);

  const relYawRaw = THREE.MathUtils.clamp(Math.atan2(_headRight.dot(_toCam), safeForward), -0.35, 0.35);

  const relPitchRaw = THREE.MathUtils.clamp(Math.asin(THREE.MathUtils.clamp(-_headUp.dot(_toCam), -0.6, 0.6)), -0.25, 0.25);



  let biasEyeYaw = microGlanceYaw;

  let biasEyePitch = microGlancePitch;

  let biasHeadYaw = 0;

  let biasHeadPitch = 0;



  if (currentEmotionMode === 'shy' || currentEmotionMode === 'embarrassed') {

    biasEyeYaw = -0.04 + microGlanceYaw * 0.3;

    biasEyePitch = 0.03;

    biasHeadYaw = -0.045;

    biasHeadPitch = 0.04;

  } else if (currentEmotionMode === 'angry') {

    biasEyeYaw = 0.045;

    biasHeadYaw = 0.08;

  } else if (currentEmotionMode === 'sad') {

    biasEyePitch = 0.03;

    biasHeadPitch = 0.045;

  } else if (currentEmotionMode === 'sleep') {

    biasEyeYaw = 0;

    biasEyePitch = 0;

  }



  const headFollowRatio = currentEmotionMode === 'sleep' ? 0.0 : weight * 0.18;

  const targetHeadYaw = THREE.MathUtils.clamp(relYawRaw * headFollowRatio + biasHeadYaw + activeStrokeTiltX * 0.12, -0.16, 0.16);

  const targetHeadPitch = THREE.MathUtils.clamp(relPitchRaw * headFollowRatio + biasHeadPitch + activeStrokeTiltY * 0.08, -0.12, 0.12);

  const targetHeadRoll = THREE.MathUtils.clamp(activeStrokeTiltX * 0.08, -0.10, 0.10);



  smoothHeadYaw += (targetHeadYaw - smoothHeadYaw) * 0.08;

  smoothHeadPitch += (targetHeadPitch - smoothHeadPitch) * 0.08;

  smoothHeadRoll += (targetHeadRoll - smoothHeadRoll) * 0.10;



  if (Math.abs(smoothHeadYaw) > 0.0005 || Math.abs(smoothHeadPitch) > 0.0005 || Math.abs(smoothHeadRoll) > 0.0005) {

    _euler.set(smoothHeadPitch, smoothHeadYaw, smoothHeadRoll, 'YXZ');

    _deltaQ.setFromEuler(_euler);

    headBone.quaternion.multiply(_deltaQ);

    sanitizeQuaternion(headBone.quaternion);

  }



  const eyeFollowRatio = currentEmotionMode === 'sleep' ? 0.0 : Math.max(weight, 0.35) * 0.32;

  const remYaw = relYawRaw - smoothHeadYaw;

  const remPitch = relPitchRaw - smoothHeadPitch;



  const targetEyeYaw = THREE.MathUtils.clamp(remYaw * eyeFollowRatio + biasEyeYaw, -0.06, 0.06);

  const targetEyePitch = THREE.MathUtils.clamp(remPitch * eyeFollowRatio + biasEyePitch, -0.045, 0.045);



  smoothEyeYaw += (targetEyeYaw - smoothEyeYaw) * 0.15;

  smoothEyePitch += (targetEyePitch - smoothEyePitch) * 0.15;



  _euler.set(smoothEyePitch, smoothEyeYaw, 0, 'YXZ');

  _deltaQ.setFromEuler(_euler);



  if (leftEyeBone) {

    const restL = mLocalRest.get('lefteye');

    if (restL) leftEyeBone.quaternion.copy(restL);

    else leftEyeBone.quaternion.identity();

    leftEyeBone.quaternion.multiply(_deltaQ);

    sanitizeQuaternion(leftEyeBone.quaternion);

  }

  if (rightEyeBone) {

    const restR = mLocalRest.get('righteye');

    if (restR) rightEyeBone.quaternion.copy(restR);

    else rightEyeBone.quaternion.identity();

    rightEyeBone.quaternion.multiply(_deltaQ);

    sanitizeQuaternion(rightEyeBone.quaternion);

  }

}



function setExpression(preset, blushLevel = null) {

  currentEmotionMode = preset;



  document.querySelectorAll('#expr-preset-bar .chip-btn').forEach(b => {

    b.classList.toggle('active', b.dataset.expr === preset);

  });



  if (preset === 'shy' || preset === 'embarrassed' || preset === 'surprise' || preset === 'angry') {

    targetBreathRate = 2.6;

  } else if (preset === 'sleep') {

    targetBreathRate = 0.95;

  } else if (!isAfterglow) {

    targetBreathRate = 1.4;

  }



  if (blushLevel !== null) {

    targetBlush = THREE.MathUtils.clamp(blushLevel, 0.0, 0.65);

  } else if (preset === 'embarrassed') {

    targetBlush = 0.52;

  } else if (preset === 'shy') {

    targetBlush = 0.38;

  } else {

    targetBlush = 0.0;

  }



  Object.keys(morphDict).forEach(k => {

    if (k !== 'まばたき') {

      targetMorphs[k] = 0;

    }

  });



  const applyMorphLike = (keywords, weight) => {

    let matched = false;

    for (const kw of keywords) {

      if (morphDict[kw] !== undefined) {

        targetMorphs[kw] = weight;

        matched = true;

        break;

      }

    }

    if (!matched) {

      for (const k of Object.keys(morphDict)) {

        if (keywords.some(kw => k.includes(kw))) {

          targetMorphs[k] = weight;

          matched = true;

          break;

        }

      }

    }

    return matched;

  };



  const effectiveBlush = forcedBlushOverride >= 0 ? forcedBlushOverride : targetBlush;

  if (effectiveBlush > 0.02) {

    applyMorphLike(['照れ', '赤面', '頬染め', 'ほっぺ', 'あからめ', '紅潮', '頬赤'], Math.min(0.65, effectiveBlush * 0.9));

  }



  if (preset === 'neutral') {

    applyMorphLike(['ん', 'むっ', '口角上げ', 'にこり'], 0.14);

  } else if (preset === 'smile') {

    applyMorphLike(['口角上げ', '口角アップ', '微笑口', '口笑い'], 0.30);

    applyMorphLike(['頬上げ', '頬', '喜び'], 0.18);

  } else if (preset === 'happy') {

    applyMorphLike(['口角上げ', '口角アップ', '微笑口', '口笑い'], 0.38);

    applyMorphLike(['頬上げ', '頬', 'わーい', '喜び'], 0.28);

  } else if (preset === 'gentle') {

    applyMorphLike(['口角上げ', '口角アップ', '微笑口', '和み', '口笑い'], 0.28);

    applyMorphLike(['頬上げ', '頬', '和み'], 0.30);

    applyMorphLike(['困る', '困り'], 0.10);

  } else if (preset === 'shy') {

    applyMorphLike(['困る', '困り'], 0.50);

    applyMorphLike(['にっこり', '微笑'], 0.28);

    applyMorphLike(['伏し目', '半目', 'ジト目'], 0.30);

    applyMorphLike(['むっ', '口角下げ', 'へ'], 0.22);

  } else if (preset === 'embarrassed') {

    applyMorphLike(['困る', '困り'], 0.68);

    applyMorphLike(['伏し目', '半目'], 0.40);

    applyMorphLike(['はぅ', '><', '＞＜', '笑い'], 0.30);

    applyMorphLike(['むっ', 'お', 'ω'], 0.22);

  } else if (preset === 'sad') {

    applyMorphLike(['哀しい', '悲しみ', '悲しい'], 0.85);

    applyMorphLike(['困る', '困り'], 0.62);

    applyMorphLike(['伏し目', '下'], 0.42);

    applyMorphLike(['涙', 'うるみ'], 0.65);

  } else if (preset === 'angry') {

    applyMorphLike(['怒り', '怒る', '真面目', 'キリッ'], 0.88);

    applyMorphLike(['ジト目', '睨み'], 0.50);

    applyMorphLike(['瞳小'], 0.28);

    applyMorphLike(['むっ', '口角下げ', 'へ'], 0.45);

  } else if (preset === 'serious') {

    applyMorphLike(['キリッ', '真面目', '怒り'], 0.45);

    applyMorphLike(['ジト目', '半目'], 0.22);

    applyMorphLike(['ん', 'むっ'], 0.15);

  } else if (preset === 'surprise') {

    applyMorphLike(['びっくり', '見開き', '驚き'], 0.85);

    applyMorphLike(['上', '困る'], 0.30);

    applyMorphLike(['お'], 0.35);

  } else if (preset === 'sleep') {

    applyMorphLike(['まばたき', '笑い'], 0.95);

    applyMorphLike(['穏やか', 'にっこり'], 0.25);

  }


  // 微笑み系は口角・頬を主役にし、閉眼/細目系モーフは0.08以下へ制限。
  if (['smile', 'happy', 'gentle'].includes(preset)) {
    const eyeClosurePattern = /まばたき|blink|eye.?close|目閉|閉じ|squint|細目|半目|ジト目|伏し目|笑い目|にっこり|微笑|笑顔/i;
    for (const key of Object.keys(targetMorphs)) {
      if (eyeClosurePattern.test(key)) targetMorphs[key] = Math.min(Number(targetMorphs[key]) || 0, 0.08);
    }
  }

}



const bubbleWrap = document.getElementById('bubble-wrap');

const speechText = document.getElementById('speech-text');

const speechTag = document.getElementById('speech-tag');

const saveCurrentSpeechBtn = document.getElementById('save-current-speech');

const playFullVoiceBtn = document.getElementById('play-full-voice');
const addSpeechToCalendarBtn = document.getElementById('add-speech-to-calendar');

const speechActions = document.getElementById('speech-actions');

let typeInterval = null;

let currentSpeechText = '';

let currentSpeechExpression = 'neutral';

let currentSpeechIsSleep = false;

let pendingResearchTopic = '';

let researchActionTimer = null;

function clearSpeechActions() {

  clearTimeout(researchActionTimer);

  speechActions.hidden = true;

  pendingResearchTopic = '';

}


function hideSpeechBubble() {

  clearInterval(typeInterval);

  clearTimeout(bubbleHideTimer);

  clearSpeechActions();
  keepSpeechVisibleForVoice = false;
  stopFishVoice({ resumeDialog: true });

  const keepResearchCard = !document.getElementById('research-card').hidden;
  bubbleWrap.classList.remove('show');
  bubbleWrap.classList.toggle('research-only', keepResearchCard);
  bubbleWrap.classList.remove('agent-output');

  isSpeaking = false;

  if (currentMotionName === idleClipName) {

    const isSleepIdle = idleClipName === '寝てる';

    setExpression(isSleepIdle ? 'sleep' : 'neutral', 0.0);

  }

}



bubbleWrap.addEventListener('click', (e) => {
  e.stopPropagation();
  if (e.target.closest('#confirmation-layer')) return;
  if (keyboardOpen) return;

  // Long agent output is a reading/selection surface; only its surrounding area dismisses it.
  if (bubbleWrap.classList.contains('agent-output') && e.target.closest('#bubble')) return;
  const selection = window.getSelection?.();
  if (selection && !selection.isCollapsed) return;

  hideSpeechBubble();
});

playFullVoiceBtn.addEventListener('click', (event) => {
  event.stopPropagation();
  if (fishVoiceAudio && (fishVoiceMode === 'full' || fishVoiceMode === 'dialog')) {
    const wasDialogVoice = fishVoiceMode === 'dialog';
    stopFishVoice({ resumeDialog: wasDialogVoice });
    return;
  }
  const text = currentSpeechText;
  if (!text || !isVoiceMasterEnabled()) return;
  keepSpeechVisibleForVoice = true;
  clearTimeout(bubbleHideTimer);
  const mode = voiceDialogEnabled ? 'dialog' : 'full';
  playFishVoice(text, mode, currentSpeechExpression).catch(error => {
    keepSpeechVisibleForVoice = false;
    if (error.name === 'AbortError') return;
    console.error('全文音声を再生できませんでした:', error);
    speechTag.textContent = `音声エラー: ${error.message}`;
    bubbleHideTimer = setTimeout(hideSpeechBubble, 8000);
    if (mode === 'dialog') resumeVoiceDialogAfterReply();
  });
});



function showThinkingBubble(labelText = '考え中') {

  clearInterval(typeInterval);

  clearTimeout(bubbleHideTimer);

  clearSpeechActions();
  keepSpeechVisibleForVoice = false;
  stopFishVoice();
  bubbleWrap.classList.remove('research-only');
  bubbleWrap.classList.remove('agent-output');
  saveCurrentSpeechBtn.hidden = true;
  playFullVoiceBtn.hidden = true;
  addSpeechToCalendarBtn.hidden = true;

  isSpeaking = false;

  speechTag.textContent = '';

  speechText.innerHTML = `<span class="thinking-dots">${labelText}<span class="dot"></span><span class="dot"></span><span class="dot"></span></span>`;

  bubbleWrap.classList.add('show');

}



function showSpeech(text, { tag = '', isSleep = false, expression = 'neutral', holdAfterTypeMs = 11000, agentOutput = false } = {}) {

  clearInterval(typeInterval);

  clearTimeout(bubbleHideTimer);

  clearSpeechActions();
  keepSpeechVisibleForVoice = false;
  stopFishVoice();
  bubbleWrap.classList.remove('research-only');
  bubbleWrap.classList.toggle('agent-output', agentOutput);
  currentSpeechText = String(text || '').trim();
  currentSpeechExpression = expression;
  currentSpeechIsSleep = isSleep;
  saveCurrentSpeechBtn.hidden = !currentSpeechText || isSleep;
  saveCurrentSpeechBtn.textContent = '📌 保存';
  playFullVoiceBtn.hidden = !currentSpeechText || isSleep || !isVoiceMasterEnabled();
  addSpeechToCalendarBtn.hidden = isSleep || !/(?:予定|明日|あさって|明後日|来週|今度|行こう|行きましょう|約束|会いましょう|出かけ)/.test(currentSpeechText);

  const canOfferResearchAction = isResearchOfferSpeech(text);

  if (canOfferResearchAction) {

    const lastUserEntry = [...conversationHistory].reverse().find(item => item.role === 'user');

    pendingResearchTopic = lastUserEntry?.text || lastUserPromptText || '';

  }

  speechTag.textContent = tag;

  bubbleWrap.classList.add('show');

  speechText.textContent = '';

  isSpeaking = !isSleep;



  let i = 0;

  const finishTyping = () => {
    isSpeaking = false;
    if (canOfferResearchAction) {
      speechActions.hidden = false;
      researchActionTimer = setTimeout(clearSpeechActions, COMPANION_BEHAVIOR.researchActionTtlMs);
    }
    if (!keepSpeechVisibleForVoice) {
      bubbleHideTimer = setTimeout(hideSpeechBubble, holdAfterTypeMs);
    }
  };

  if (agentOutput) {
    speechText.textContent = text;
    finishTyping();
    return;
  }

  typeInterval = setInterval(() => {

    const ch = text[i++];

    speechText.textContent += ch;

    if (!isSleep && i % 2 === 1 && ch !== '…' && ch !== '、' && ch !== '。') {

      playSeTypeBlip();

    }

    if (i >= text.length) {

      clearInterval(typeInterval);

      finishTyping();

    }

  }, 28);

}

addSpeechToCalendarBtn.addEventListener('click', event => {
  event.stopPropagation();
  const firstSentence = currentSpeechText.split(/[。！？!?]/)[0].trim();
  openCalendarModal(firstSentence, currentSpeechText);
});

async function saveCurrentSpeechAsDocument() {
  const speech = currentSpeechText.trim();
  if (!speech) return;
  const questionEntry = [...conversationHistory].reverse().find(item => item.role === 'user');
  const question = questionEntry?.text?.trim() || lastUserPromptText || '';
  const title = question
    ? `${question.slice(0, 68)}への回答`
    : speech.slice(0, 80);
  const duplicate = researchDocuments.some(item =>
    item.summary === speech && item.memo === (question ? `直前の質問: ${question}` : '')
  );
  if (duplicate) {
    saveCurrentSpeechBtn.textContent = '✅ 保存済み';
    setTimeout(() => { saveCurrentSpeechBtn.textContent = '📌 保存'; }, 1800);
    return;
  }
  const item = normalizeResearchDocument({
    id: `doc_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`,
    title,
    kind: 'research',
    points: (speech.match(/[^。！？]+[。！？]?/g) || [speech]).map(line => line.trim()).filter(Boolean).slice(0, 5),
    summary: speech,
    memo: question ? `直前の質問: ${question}` : '',
    createdAt: Date.now()
  });
  if (!item) return;
  researchDocuments.unshift(item);
  researchDocuments = researchDocuments.slice(0, MAX_RESEARCH_DOCS);
  await persistResearchDocuments();
  renderResearchDocs();
  saveCurrentSpeechBtn.textContent = '✅ 保存しました';
  setTimeout(() => { saveCurrentSpeechBtn.textContent = '📌 保存'; }, 1800);
}

saveCurrentSpeechBtn.addEventListener('click', event => {
  event.stopPropagation();
  saveCurrentSpeechAsDocument();
});

speechActions.addEventListener('click', (event) => {

  event.stopPropagation();

  const button = event.target.closest('[data-speech-action]');

  if (!button) return;

  const action = button.dataset.speechAction;

  if (action === 'dismiss') {

    clearSpeechActions();

    return;

  }

  if (action !== 'research') return;

  const topic = pendingResearchTopic || lastUserPromptText || '会話中の話題';

  clearSpeechActions();

  requestAiReaction(

    `相手は「${topic}」について調べる提案に同意しました。外部検索は接続されていないため、モデルの知識の範囲で簡潔に要点を説明し、最新情報が必要な場合は確認が必要だと伝えてください。`,

    {

      motion: '思案',

      expr: 'serious',

      immediateMotion: '思案',

      immediateExpr: 'serious',

      immediateSpeech: 'わかりました。僕の知識の範囲で要点をまとめますね。最新情報は確認が必要です。',

      loadingText: '整理中',

      recordUserInput: true,

      userSpeakerLabel: 'あなた',
      userDisplayText: `🔍 ${topic}を調べる提案に同意`,
      forceSearch: true,
      searchKind: classifySearchRequest(topic) || 'research',
      searchTopic: topic,
      kind: 'research',

      allowMemory: false

    }

  );

});


function highlightActionChip(motionName) {

  document.querySelectorAll('#action-bar .chip-btn').forEach(b => {

    b.classList.toggle('active', b.dataset.motion === motionName);

  });

}



function resolveCurrentPeriod() {

  const now = new Date();

  let h = now.getHours();

  let m = now.getMinutes();



  if (simPeriodOverride !== 'auto') {

    const simMap = {

      morning:  { h: 7,  m: 30, pid: 'morning' },

      noon:     { h: 12, m: 30, pid: 'noon' },

      evening:  { h: 17, m: 30, pid: 'evening' },

      night:    { h: 21, m: 0,  pid: 'night' },

      midnight: { h: 2,  m: 0,  pid: 'midnight' }

    };

    const s = simMap[simPeriodOverride];

    return { ...s, period: TIME_PERIODS[s.pid] };

  }



  let pid = 'night';

  if (h >= 5 && h < 10) pid = 'morning';

  else if (h >= 10 && h < 16) pid = 'noon';

  else if (h >= 16 && h < 19) pid = 'evening';

  else if (h >= 19 && h <= 23) pid = 'night';

  else pid = 'midnight';



  return { h, m, pid, period: TIME_PERIODS[pid] };

}



function applyTimeEnvironment(forceTriggerEvent = false) {

  const { h, m, pid, period } = resolveCurrentPeriod();

  const weather = getActiveWeather();

  const hh = String(h).padStart(2, '0');

  const mm = String(m).padStart(2, '0');



  document.getElementById('time-icon').textContent = period.icon;

  document.getElementById('clock-text').textContent = `${hh}:${mm}`;

  document.getElementById('weather-badge').textContent = `東京 ${weather.icon}${weather.temp}°C`;



  const periodChanged = currentPeriodId !== pid;

  currentPeriodId = pid;
  // Keep character cheek color and strength constant across time periods.
  periodBlushMul = 0.65;



  const activeBackground = getSceneBackgroundEntry();
  sceneLightingPeriod = period;
  sceneLightingUpdater(inferSceneCategory(), activeBackground);


  const targetBase = clipMap.has(period.baseIdle) ? period.baseIdle : idleClipName;

  if (targetBase && (periodChanged || forceTriggerEvent)) {

    idleClipName = targetBase;

    if (clipMap.size > 0) {

      const isSleep = idleClipName === '寝てる';

      highlightActionChip(idleClipName);

      playMotionSmooth(idleClipName, { fadeSec: 0.75, loop: true, lookAt: isSleep ? 0.0 : 1.0 });

      setExpression(isSleep ? 'sleep' : 'neutral', 0.0);

    }

  }



  if (forceTriggerEvent && clipMap.size > 0) {

    triggerAutonomousEvent(period);

  }

}



function triggerAutonomousEvent(period) {

  if (!period) return;

  const weather = getActiveWeather();

  const mName = clipMap.has(period.defaultMotion) ? period.defaultMotion : idleClipName;



  requestAiReaction(

    `今ふと浮かんだ独り言や過去の思い出の振り返り（時間帯:${period.label}・東京の天気:${weather.label} ${weather.temp}℃）`,

    {

      motion: mName,

      expr: period.defaultExpr || 'neutral',

      blush: 0.0,

      lookAt: period.id === 'midnight' ? 0.0 : 0.8,

      loadingText: '思索中',

      tag: '独り言',

      kind: 'auto',

      allowMemory: false

    }

  );

}



function scheduleNextAutonomousLife() {

  clearTimeout(autoLifeTimer);

  const tenMinMs = 600000;

  const nextDelayMs = tenMinMs + Math.random() * 60000;

  autoLifeTimer = setTimeout(() => {

    if (!bubbleWrap.classList.contains('show') && !currentAbortCtrl && clipMap.size > 0) {

      const { period } = resolveCurrentPeriod();

      triggerAutonomousEvent(period);

    }

    scheduleNextAutonomousLife();

  }, nextDelayMs);

}



setInterval(() => {
  applyTimeEnvironment(false);
  applySceneBackground();
}, 10000);

setInterval(fetchTokyoWeather, 30 * 60 * 1000);



const chatInput = document.getElementById('chat-input');

const chatSendBtn = document.getElementById('chat-send-btn');

const voiceDialogToggleBtn = document.getElementById('voice-dialog-toggle');

const voiceChatStatus = document.getElementById('voice-chat-status');

const gameFrame = document.getElementById('game-frame');
const companionDock = document.getElementById('companion-dock');

function syncCompanionDockHeight() {
  if (!gameFrame || !companionDock) return;
  const measuredHeight = Math.ceil(companionDock.getBoundingClientRect().height || 0);
  const reservedHeight = Math.max(58, measuredHeight);
  gameFrame.style.setProperty('--companion-dock-height', `${reservedHeight}px`);
}

syncCompanionDockHeight();
if (companionDock && typeof ResizeObserver !== 'undefined') {
  const companionDockResizeObserver = new ResizeObserver(syncCompanionDockHeight);
  companionDockResizeObserver.observe(companionDock);
} else {
  window.addEventListener('resize', syncCompanionDockHeight, { passive: true });
}

const aiSettingsBtn = document.getElementById('ai-settings-btn');

const aiSettingsModal = document.getElementById('ai-settings-modal');
const closeSettingsBtn = document.getElementById('close-settings-btn');

const chatImageInput = document.getElementById('chat-image-input');
const selectChatImageBtn = document.getElementById('select-chat-image');
const chatImagePreview = document.getElementById('chat-image-preview');
const chatImagePreviewImg = document.getElementById('chat-image-preview-img');
const chatImagePreviewName = document.getElementById('chat-image-preview-name');
const chatImageStatus = document.getElementById('chat-image-status');
let pendingChatImage = null;
let chatImageLoadSequence = 0;
let chatImagePreparing = false;

function setChatImageStatus(message) {
  chatImageStatus.textContent = message;
  chatImageStatus.hidden = !message;
}

function clearPendingChatImage(clearFileInput = true) {
  chatImageLoadSequence += 1;
  chatImagePreparing = false;
  const previewUrl = pendingChatImage?.previewUrl || '';
  chatImagePreviewImg.removeAttribute('src');
  if (previewUrl) URL.revokeObjectURL(previewUrl);
  pendingChatImage = null;
  if (clearFileInput) chatImageInput.value = '';
  chatImagePreviewName.textContent = '';
  chatImagePreview.hidden = true;
}

async function optimizeChatImage(file) {
  if (!file || !file.type.startsWith('image/')) throw new Error('画像ファイルを選択してください');
  const sourceUrl = URL.createObjectURL(file);
  try {
    const image = new Image();
    await new Promise((resolve, reject) => {
      image.onload = resolve;
      image.onerror = () => reject(new Error('画像を読み込めませんでした'));
      image.src = sourceUrl;
    });
    const scale = Math.min(1, 1440 / Math.max(image.naturalWidth, image.naturalHeight));
    const canvas = document.createElement('canvas');
    canvas.width = Math.max(1, Math.round(image.naturalWidth * scale));
    canvas.height = Math.max(1, Math.round(image.naturalHeight * scale));
    const context = canvas.getContext('2d', { alpha: false });
    if (!context) throw new Error('画像を圧縮するCanvasを利用できません');
    context.fillStyle = '#fff';
    context.fillRect(0, 0, canvas.width, canvas.height);
    context.drawImage(image, 0, 0, canvas.width, canvas.height);
    const blob = await new Promise((resolve, reject) => {
      canvas.toBlob(result => result ? resolve(result) : reject(new Error('画像を圧縮できませんでした')), 'image/jpeg', 0.78);
    });
    const dataUrl = await new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(String(reader.result || ''));
      reader.onerror = () => reject(new Error('圧縮画像を読み取れませんでした'));
      reader.readAsDataURL(blob);
    });
    const commaIndex = dataUrl.indexOf(',');
    if (commaIndex < 0) throw new Error('圧縮画像の形式を確認できませんでした');
    return {
      name: file.name || 'photo.jpg',
      mimeType: 'image/jpeg',
      data: dataUrl.slice(commaIndex + 1),
      previewUrl: URL.createObjectURL(blob)
    };
  } finally {
    URL.revokeObjectURL(sourceUrl);
  }
}

selectChatImageBtn.addEventListener('click', event => {
  event.stopPropagation();
});

selectChatImageBtn.addEventListener('keydown', event => {
  if (event.key !== 'Enter' && event.key !== ' ') return;
  event.preventDefault();
  chatImageInput.click();
});

document.getElementById('cancel-chat-image').addEventListener('click', event => {
  event.stopPropagation();
  clearPendingChatImage();
  setChatImageStatus('');
});

chatImageInput.addEventListener('change', async () => {
  const file = chatImageInput.files?.[0];
  if (!file) return;
  clearPendingChatImage(false);
  const loadSequence = chatImageLoadSequence;
  chatImagePreparing = true;
  setChatImageStatus('写真を準備しています…');
  try {
    const optimizedImage = await optimizeChatImage(file);
    if (loadSequence !== chatImageLoadSequence) {
      URL.revokeObjectURL(optimizedImage.previewUrl);
      return;
    }
    pendingChatImage = optimizedImage;
    chatImagePreparing = false;
    chatImageInput.value = '';
    chatImagePreviewImg.src = optimizedImage.previewUrl;
    chatImagePreviewName.textContent = `${optimizedImage.name}（送信前に圧縮済み）`;
    chatImagePreview.hidden = false;
    setChatImageStatus('');
  } catch (error) {
    if (loadSequence !== chatImageLoadSequence) return;
    console.error('送信画像を準備できませんでした:', error);
    chatImagePreparing = false;
    setChatImageStatus(`⚠️ ${error.message}`);
    chatImageInput.value = '';
  }
});


function updateKeyboardViewport() {

  const viewport = window.visualViewport;

  const measuredOffset = viewport

    ? Math.max(0, window.innerHeight - viewport.height - viewport.offsetTop)

    : 0;

  keyboardOpen = measuredOffset > 100 && document.activeElement === chatInput;

  keyboardOffset = keyboardOpen ? measuredOffset : 0;

  gameFrame.style.setProperty('--keyboard-offset', `${keyboardOffset}px`);
  syncCompanionDockHeight();

  gameFrame.classList.toggle('keyboard-open', keyboardOpen);

  bubbleWrap.classList.toggle('keyboard-open', keyboardOpen);

}



let keyboardViewportFrame = 0;

function scheduleKeyboardViewportUpdate() {

  if (keyboardViewportFrame) return;

  keyboardViewportFrame = requestAnimationFrame(() => {

    keyboardViewportFrame = 0;

    updateKeyboardViewport();

  });

}



if (window.visualViewport) {

  window.visualViewport.addEventListener('resize', scheduleKeyboardViewportUpdate);

  window.visualViewport.addEventListener('scroll', scheduleKeyboardViewportUpdate);

}

window.addEventListener('resize', scheduleKeyboardViewportUpdate);

window.addEventListener('orientationchange', scheduleKeyboardViewportUpdate);

chatInput.addEventListener('focus', scheduleKeyboardViewportUpdate);

chatInput.addEventListener('blur', scheduleKeyboardViewportUpdate);

updateKeyboardViewport();



function sendUserMessage(rawText) {

  const msg = (rawText || '').trim();
  if (chatImagePreparing) {
    setChatImageStatus('写真の準備中です。完了後にもう一度送信してください。');
    return;
  }
  const imageToSend = pendingChatImage
    ? { mimeType: pendingChatImage.mimeType, data: pendingChatImage.data }
    : null;
  if (!msg && !imageToSend) return;
  const userText = msg || '写真を見せた';
  if (msg) saveCurrentActivityFromText(msg);
  if (imageToSend) clearPendingChatImage();


  const sentFromVoiceDialog = voiceDialogEnabled && isVoiceMasterEnabled();
  if (sentFromVoiceDialog) {
    voiceDialogAwaitingReply = true;
    stopVoiceDialogRecognition();
    clearTimeout(voiceDialogReplyTimeout);
    voiceDialogReplyTimeout = setTimeout(() => {
      if (voiceDialogAwaitingReply) {
        setVoiceDialogStatus('応答待ちが長くなったため、聞き取りを再開します。');
        resumeVoiceDialogAfterReply();
      }
    }, 90000);
    setVoiceDialogStatus('ラファウの返答を待っています…');
  }

  const keepKeyboardOpen = keyboardOpen || document.activeElement === chatInput;

  chatInput.value = '';

  requestAiReaction(

    imageToSend
      ? `相手が写真を見せながら話しかけました:「${userText}」。添付画像の見える内容を踏まえて自然に返答してください。`
      : `相手から話しかけられました:「${msg}」`,

    {

      motion: '頷き',

      expr: 'smile',

      blush: 0.0,

      lookAt: 1.0,

      immediateMotion: '思案',

      immediateExpr: 'serious',

      loadingText: '考え中',

      recordUserInput: true,

      userSpeakerLabel: 'あなた',

      userDisplayText: userText,

      kind: 'chat',

      voiceDialog: sentFromVoiceDialog,

      allowMemory: true,
      imageAttachment: imageToSend

    }

  );

  const refocusInput = () => {

    chatInput.focus({ preventScroll: true });

    scheduleKeyboardViewportUpdate();

  };

  if (keepKeyboardOpen) refocusInput();
  else if (!sentFromVoiceDialog) setTimeout(refocusInput, 50);

}



chatSendBtn.onclick = () => sendUserMessage(chatInput.value);

chatInput.addEventListener('keydown', (e) => {

  if (e.key === 'Enter' && !e.isComposing) {

    e.preventDefault();

    sendUserMessage(chatInput.value);

  }

});

function setVoiceDialogStatus(message) {
  voiceChatStatus.textContent = message;
  voiceChatStatus.hidden = !message;
}

function updateVoiceDialogButton() {
  voiceDialogToggleBtn.classList.toggle('active', voiceDialogEnabled);
  voiceDialogToggleBtn.textContent = voiceDialogEnabled ? '⏹' : '🎙️';
  const label = voiceDialogEnabled ? '対話モード終了' : '対話モード開始';
  voiceDialogToggleBtn.title = label;
  voiceDialogToggleBtn.setAttribute('aria-label', label);
  voiceDialogToggleBtn.setAttribute('aria-pressed', String(voiceDialogEnabled));
}

function stopVoiceDialogRecognition({ suppressAutoRestart = false } = {}) {
  const recognition = voiceDialogRecognition;
  const shouldAbort = Boolean(recognition && (voiceDialogStarting || voiceDialogListening));
  voiceDialogStarting = false;
  voiceDialogListening = false;
  if (!shouldAbort) return;
  if (suppressAutoRestart) voiceDialogSuppressAutoRestart = true;
  try {
    recognition.abort();
  } catch (error) {
    if (error.name === 'InvalidStateError') voiceDialogSuppressAutoRestart = false;
    else console.warn('音声認識を停止できませんでした:', error);
  }
}

function startVoiceDialogRecognition() {
  if (!voiceDialogEnabled || !isVoiceMasterEnabled() || voiceDialogAwaitingReply || !voiceDialogRecognition) return;
  if (voiceDialogStarting || voiceDialogListening) return;
  voiceDialogStarting = true;
  try {
    voiceDialogRecognition.start();
  } catch (error) {
    voiceDialogStarting = false;
    if (error.name === 'InvalidStateError') {
      clearTimeout(voiceDialogRestartTimer);
      voiceDialogRestartTimer = setTimeout(startVoiceDialogRecognition, 500);
      return;
    }
    if (error.name === 'NotAllowedError' || error.name === 'SecurityError') {
      voiceDialogEnabled = false;
      updateVoiceDialogButton();
    }
    setVoiceDialogStatus(`聞き取りを開始できませんでした: ${error.message}`);
  }
}

function resumeVoiceDialogAfterReply(expectedRequestId = null) {
  if (expectedRequestId !== null && expectedRequestId !== aiRequestSeq) return;
  // Every completion/interrupt path may converge here; only the first active waiter resumes.
  if (!voiceDialogAwaitingReply) return;
  clearTimeout(voiceDialogReplyTimeout);
  voiceDialogReplyTimeout = null;
  clearTimeout(voiceDialogRestartTimer);
  voiceDialogRestartTimer = null;
  voiceDialogAwaitingReply = false;
  stopVoiceDialogRecognition({ suppressAutoRestart: true });
  if (!voiceDialogEnabled || !isVoiceMasterEnabled()) return;
  setVoiceDialogStatus('聞き取りを再開します…');
  voiceDialogRestartTimer = setTimeout(() => {
    voiceDialogRestartTimer = null;
    startVoiceDialogRecognition();
  }, 450);
}

function stopVoiceDialogMode() {
  const wasSpeechPinned = keepSpeechVisibleForVoice;
  voiceDialogEnabled = false;
  voiceDialogAwaitingReply = false;
  voiceDialogStarting = false;
  voiceDialogListening = false;
  keepSpeechVisibleForVoice = false;
  clearTimeout(voiceDialogReplyTimeout);
  clearTimeout(voiceDialogRestartTimer);
  voiceDialogReplyTimeout = null;
  voiceDialogRestartTimer = null;
  stopVoiceDialogRecognition();
  stopFishVoice();
  if (wasSpeechPinned) bubbleHideTimer = setTimeout(hideSpeechBubble, 3000);
  updateVoiceDialogButton();
  setVoiceDialogStatus('');
}

function startVoiceDialogMode() {
  if (!isVoiceMasterEnabled()) {
    setVoiceDialogStatus('設定で音声マスターをONにしてください。');
    return;
  }
  const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!Recognition) {
    setVoiceDialogStatus('このブラウザーはWeb Speech APIに対応していません。');
    return;
  }
  if (!voiceDialogRecognition) {
    try {
      voiceDialogRecognition = new Recognition();
      voiceDialogRecognition.lang = 'ja-JP';
      voiceDialogRecognition.interimResults = true;
      voiceDialogRecognition.continuous = false;
      voiceDialogRecognition.onstart = () => {
        if (!voiceDialogEnabled || voiceDialogAwaitingReply || !isVoiceMasterEnabled()) {
          voiceDialogStarting = false;
          voiceDialogListening = false;
          try { voiceDialogRecognition.abort(); } catch (error) {}
          return;
        }
        voiceDialogStarting = false;
        voiceDialogListening = true;
        setVoiceDialogStatus('聞き取り中…');
      };
      voiceDialogRecognition.onresult = event => {
        let finalText = '';
        let interimText = '';
        for (let i = event.resultIndex; i < event.results.length; i += 1) {
          const transcript = event.results[i][0]?.transcript || '';
          if (event.results[i].isFinal) finalText += transcript;
          else interimText += transcript;
        }
        const preview = `${finalText}${interimText}`.trim();
        if (preview) setVoiceDialogStatus(`聞き取り: ${preview}`);
        if (finalText.trim() && !voiceDialogAwaitingReply) sendUserMessage(finalText.trim());
      };
      voiceDialogRecognition.onerror = event => {
        if (event.error === 'not-allowed' || event.error === 'service-not-allowed') {
          voiceDialogEnabled = false;
          voiceDialogAwaitingReply = false;
          voiceDialogStarting = false;
          voiceDialogListening = false;
          clearTimeout(voiceDialogReplyTimeout);
          clearTimeout(voiceDialogRestartTimer);
          updateVoiceDialogButton();
          setVoiceDialogStatus('マイクが許可されていません。ブラウザーの設定をご確認ください。');
        } else if (event.error !== 'aborted' && event.error !== 'no-speech') {
          setVoiceDialogStatus(`音声認識エラー: ${event.error}`);
        }
      };
      voiceDialogRecognition.onend = () => {
        const suppressAutoRestart = voiceDialogSuppressAutoRestart;
        voiceDialogSuppressAutoRestart = false;
        voiceDialogStarting = false;
        voiceDialogListening = false;
        if (!suppressAutoRestart && voiceDialogEnabled && !voiceDialogAwaitingReply && isVoiceMasterEnabled()) {
          clearTimeout(voiceDialogRestartTimer);
          voiceDialogRestartTimer = setTimeout(startVoiceDialogRecognition, 450);
        }
      };
    } catch (error) {
      setVoiceDialogStatus(`音声認識を初期化できませんでした: ${error.message}`);
      return;
    }
  }
  voiceDialogEnabled = true;
  voiceDialogAwaitingReply = false;
  voiceDialogSuppressAutoRestart = false;
  clearTimeout(voiceDialogRestartTimer);
  const wasSpeechPinned = keepSpeechVisibleForVoice;
  keepSpeechVisibleForVoice = false;
  stopFishVoice();
  if (wasSpeechPinned) bubbleHideTimer = setTimeout(hideSpeechBubble, 3000);
  updateVoiceDialogButton();
  startVoiceDialogRecognition();
}

let voiceDialogToggleLocked = false;
voiceDialogToggleBtn.addEventListener('click', event => {
  event.stopPropagation();
  if (voiceDialogToggleLocked) return;
  voiceDialogToggleLocked = true;
  setTimeout(() => { voiceDialogToggleLocked = false; }, 300);
  if (voiceDialogEnabled) stopVoiceDialogMode();
  else startVoiceDialogMode();
});


const inpUserCallname = document.getElementById('inp-user-callname');

const inpGeminiKey1 = document.getElementById('inp-gemini-key-1');

const inpGeminiKey2 = document.getElementById('inp-gemini-key-2');

const inpGeminiKey3 = document.getElementById('inp-gemini-key-3');

const inpExaKey = document.getElementById('inp-exa-key');

const inpFishKey = document.getElementById('inp-fish-key');

const inpFishReferenceId = document.getElementById('inp-fish-reference-id');

const inpFishVoiceTone = document.getElementById('inp-fish-voice-tone');

const inpVoiceMaster = document.getElementById('inp-voice-master');

const inpFishAutoVoice = document.getElementById('inp-fish-auto-voice');

const inpGeminiModel = document.getElementById('inp-gemini-model');

const inpPersonaPrompt = document.getElementById('inp-persona-prompt');



function syncAiSettingsForm() {

  inpUserCallname.value = aiConfig.callName || '君';

  inpGeminiKey1.value = aiConfig.apiKeys?.[0] || '';

  inpGeminiKey2.value = aiConfig.apiKeys?.[1] || '';

  inpGeminiKey3.value = aiConfig.apiKeys?.[2] || '';

  inpExaKey.value = localStorage.getItem('exa_api_key') || '';

  inpFishKey.value = localStorage.getItem('fish_api_key') || '';

  inpFishReferenceId.value = localStorage.getItem('fish_reference_id') || FISH_DEFAULT_REFERENCE_ID;

  inpFishVoiceTone.value = localStorage.getItem('fish_voice_tone') || 'bright';

  inpVoiceMaster.checked = isVoiceMasterEnabled();

  playFullVoiceBtn.hidden = !currentSpeechText || currentSpeechIsSleep || !inpVoiceMaster.checked;

  inpFishAutoVoice.checked = localStorage.getItem('fish_auto_voice') !== 'false';

  inpGeminiModel.value = aiConfig.model || DEFAULT_MODEL_NAME;

  inpPersonaPrompt.value = aiConfig.persona || DEFAULT_PERSONA_PROMPT;

}



aiSettingsBtn.onclick = () => {

  const open = !aiSettingsModal.classList.contains('open');

  closeAllPanelsExcept(open ? 'ai' : null);

  aiSettingsModal.classList.toggle('open', open);

  aiSettingsBtn.classList.toggle('active', open);

  if (open) syncAiSettingsForm();

};

closeSettingsBtn.addEventListener('click', () => {
  aiSettingsModal.classList.remove('open');
  aiSettingsBtn.classList.remove('active');
});



document.getElementById('save-ai-cfg-btn').onclick = () => {

  aiConfig = {

    callName: (inpUserCallname.value || '').trim() || '君',

    apiKeys: [

      (inpGeminiKey1.value || '').trim(),

      (inpGeminiKey2.value || '').trim(),

      (inpGeminiKey3.value || '').trim()

    ],

    model: (inpGeminiModel.value || '').trim() || DEFAULT_MODEL_NAME,

    persona: (inpPersonaPrompt.value || '').trim() || DEFAULT_PERSONA_PROMPT

  };

  activeKeyCursor = 0;

  try {

    localStorage.setItem('rafal_ai_cfg', JSON.stringify(aiConfig));

  } catch (e) {}

  const st = document.getElementById('ai-cfg-status');

  const count = getClientValidKeys().length;

  st.textContent = `✅ 保存しました（登録APIキー: ${count}個 / ${aiConfig.model}）`;

  setTimeout(() => { if (st.textContent.startsWith('✅')) st.textContent = ''; }, 3000);

};

document.getElementById('toggle-exa-key-btn').onclick = () => {
  const isHidden = inpExaKey.type === 'password';
  inpExaKey.type = isHidden ? 'text' : 'password';
  document.getElementById('toggle-exa-key-btn').textContent = isHidden ? '隠す' : '表示';
};

document.getElementById('save-exa-key-btn').onclick = () => {
  const status = document.getElementById('ai-cfg-status');
  try {
    const key = inpExaKey.value.trim();
    if (key) localStorage.setItem('exa_api_key', key);
    else localStorage.removeItem('exa_api_key');
    status.textContent = key ? '✅ Exa APIキーを保存しました' : '✅ Exa APIキーをクリアしました';
  } catch (error) {
    console.error('Exa APIキーを保存できませんでした', error);
    status.textContent = '⚠️ Exa APIキーを保存できませんでした';
  }
  setTimeout(() => { if (status.textContent.includes('Exa APIキー')) status.textContent = ''; }, 3000);
};

document.getElementById('clear-exa-key-btn').onclick = () => {
  const status = document.getElementById('ai-cfg-status');
  try {
    localStorage.removeItem('exa_api_key');
    inpExaKey.value = '';
    status.textContent = '✅ Exa APIキーをクリアしました';
  } catch (error) {
    console.error('Exa APIキーをクリアできませんでした', error);
    status.textContent = '⚠️ Exa APIキーをクリアできませんでした';
  }
  setTimeout(() => { if (status.textContent.includes('Exa APIキー')) status.textContent = ''; }, 3000);
};

document.getElementById('toggle-fish-key-btn').onclick = () => {
  const isHidden = inpFishKey.type === 'password';
  inpFishKey.type = isHidden ? 'text' : 'password';
  document.getElementById('toggle-fish-key-btn').textContent = isHidden ? '隠す' : '表示';
};

function saveFishSettings(showStatus = true) {
  const status = document.getElementById('ai-cfg-status');
  try {
    const key = inpFishKey.value.trim();
    const referenceId = inpFishReferenceId.value.trim() || FISH_DEFAULT_REFERENCE_ID;
    if (key) localStorage.setItem('fish_api_key', key);
    else localStorage.removeItem('fish_api_key');
    localStorage.setItem('fish_reference_id', referenceId);
    localStorage.setItem('fish_voice_tone', inpFishVoiceTone.value || 'bright');
    localStorage.setItem('fish_auto_voice', inpFishAutoVoice.checked ? 'true' : 'false');
    inpFishReferenceId.value = referenceId;
    if (showStatus) status.textContent = '✅ Fish Audio設定を保存しました';
  } catch (error) {
    console.error('Fish Audio設定を保存できませんでした:', error);
    if (showStatus) status.textContent = '⚠️ Fish Audio設定を保存できませんでした';
  }
  if (showStatus) {
    setTimeout(() => {
      if (status.textContent.includes('Fish Audio')) status.textContent = '';
    }, 3000);
  }
}

document.getElementById('save-fish-settings-btn').onclick = () => saveFishSettings();
inpFishAutoVoice.addEventListener('change', () => saveFishSettings(false));
inpVoiceMaster.addEventListener('change', () => {
  voiceMasterEnabledState = inpVoiceMaster.checked;
  try {
    localStorage.setItem('voice_master_enabled', inpVoiceMaster.checked ? 'true' : 'false');
  } catch (error) {
    console.error('音声マスター設定を保存できませんでした:', error);
  }
  if (!inpVoiceMaster.checked) {
    stopVoiceDialogMode();
  }
  playFullVoiceBtn.hidden = !currentSpeechText || currentSpeechIsSleep || !inpVoiceMaster.checked;
});

document.getElementById('clear-fish-key-btn').onclick = () => {
  const status = document.getElementById('ai-cfg-status');
  try {
    localStorage.removeItem('fish_api_key');
    inpFishKey.value = '';
    status.textContent = '✅ Fish Audio APIキーをクリアしました';
  } catch (error) {
    console.error('Fish Audio APIキーをクリアできませんでした:', error);
    status.textContent = '⚠️ Fish Audio APIキーをクリアできませんでした';
  }
  setTimeout(() => {
    if (status.textContent.includes('Fish Audio APIキー')) status.textContent = '';
  }, 3000);
};

document.getElementById('reset-persona-btn').onclick = () => {

  inpPersonaPrompt.value = DEFAULT_PERSONA_PROMPT;

};



const debugDrawer = document.getElementById('debug-drawer');
const openDebugToolsBtn = document.getElementById('open-debug-tools-btn');
const closeDebugToolsBtn = document.getElementById('close-debug-tools-btn');



openDebugToolsBtn.onclick = () => {

  const open = !debugDrawer.classList.contains('open');

  closeAllPanelsExcept(open ? 'dbg' : null);

  debugDrawer.classList.toggle('open', open);

};

closeDebugToolsBtn.onclick = () => {
  debugDrawer.classList.remove('open');
};



document.querySelectorAll('.dbg-tab').forEach(tab => {

  tab.onclick = () => {

    document.querySelectorAll('.dbg-tab').forEach(t => t.classList.remove('active'));

    document.querySelectorAll('.dbg-pane').forEach(p => p.classList.remove('active'));

    tab.classList.add('active');

    document.getElementById(tab.dataset.pane).classList.add('active');

  };

});



document.querySelectorAll('#expr-preset-bar .chip-btn').forEach(btn => {

  btn.onclick = () => {

    setExpression(btn.dataset.expr);

  };

});



const inpBlushTest = document.getElementById('inp-blush-test');

const valBlushTest = document.getElementById('val-blush-test');

inpBlushTest.addEventListener('input', () => {

  const v = parseFloat(inpBlushTest.value);

  if (v < 0) {

    forcedBlushOverride = -1;

    valBlushTest.textContent = '自動';

  } else {

    forcedBlushOverride = v;

    valBlushTest.textContent = Math.round(v * 100) + '%';

  }

  setExpression(currentEmotionMode, forcedBlushOverride >= 0 ? forcedBlushOverride : null);

});



document.querySelectorAll('#time-sim-bar .chip-btn').forEach(btn => {

  btn.onclick = () => {

    document.querySelectorAll('#time-sim-bar .chip-btn').forEach(b => b.classList.remove('active'));

    btn.classList.add('active');

    simPeriodOverride = btn.dataset.sim;

    applyTimeEnvironment(true);

  };

});



document.querySelectorAll('#weather-sim-bar .chip-btn').forEach(btn => {

  btn.onclick = () => {

    document.querySelectorAll('#weather-sim-bar .chip-btn').forEach(b => b.classList.remove('active'));

    btn.classList.add('active');

    simWeatherOverride = btn.dataset.wsim;

    applyTimeEnvironment(true);

  };

});



const ARM_PARAMS = [

  { base: 'shoulderY',   label: '肩 上下',     min: -0.6, max: 0.6, step: 0.01 },

  { base: 'shoulderFwd', label: '肩 前後',     min: -0.6, max: 0.6, step: 0.01 },

  { base: 'spread',      label: '腕 開き',     min: -0.5, max: 1.5, step: 0.01 },

  { base: 'forward',     label: '腕 前後',     min: -1.0, max: 1.0, step: 0.01 },

  { base: 'armTwist',    label: '腕 ひねり',   min: -1.5, max: 1.5, step: 0.01 },

  { base: 'elbowBend',   label: 'ひじ 曲げ',   min: -1.2, max: 1.2, step: 0.01 },

  { base: 'wristBend',   label: '手首 曲げ',   min: -1.0, max: 1.0, step: 0.01 },

  { base: 'wristTwist',  label: '手首 ひねり', min: -1.5, max: 1.5, step: 0.01 },

  { base: 'fingerCurl',  label: '4指 握り',    min: -0.5, max: 1.2, step: 0.01 },

  { base: 'thumbCurl',   label: '親指 曲げ',   min: -0.8, max: 0.8, step: 0.01 }

];

const CENTER_PARAMS = [

  { key: 'spinePitch', label: '背骨 前傾', min: -0.5, max: 0.5, step: 0.01 },

  { key: 'neckPitch',  label: '首 前傾',   min: -0.6, max: 0.6, step: 0.01 }

];



const jointInputs = {}, jointLabels = {};

function addJointSlider(parent, key, label, min, max, step) {

  const row = document.createElement('div');

  row.className = 's-row';

  row.innerHTML = `

    <div class="s-head"><span>${label}</span><span class="s-val">0.00</span></div>

    <input type="range" min="${min}" max="${max}" step="${step}" value="0">

  `;

  parent.appendChild(row);

  const inp = row.querySelector('input');

  const val = row.querySelector('.s-val');

  jointInputs[key] = inp;

  jointLabels[key] = val;



  inp.addEventListener('input', () => {

    const v = parseFloat(inp.value);

    val.textContent = v.toFixed(2);

    const s = getSetting(currentMotionName);

    s[key] = v;

    rebuildAndHotSwap(currentMotionName);

  });

}



ARM_PARAMS.forEach(p => {

  addJointSlider(document.getElementById('joint-col-l'), 'L_' + p.base, p.label, p.min, p.max, p.step);

  addJointSlider(document.getElementById('joint-col-r'), 'R_' + p.base, p.label, p.min, p.max, p.step);

});

CENTER_PARAMS.forEach(p => {

  addJointSlider(document.getElementById('joint-col-c'), p.key, p.label, p.min, p.max, p.step);

});



function syncJointSliders(name) {

  const s = getSetting(name);

  Object.keys(jointInputs).forEach(k => {

    const v = s[k] ?? 0;

    jointInputs[k].value = v;

    jointLabels[k].textContent = v.toFixed(2);

  });

}



document.getElementById('mirror-l2r').onclick = () => {

  const s = getSetting(currentMotionName);

  ARM_PARAMS.forEach(p => { s['R_' + p.base] = s['L_' + p.base]; });

  syncJointSliders(currentMotionName);

  rebuildAndHotSwap(currentMotionName);

};

document.getElementById('mirror-r2l').onclick = () => {

  const s = getSetting(currentMotionName);

  ARM_PARAMS.forEach(p => { s['L_' + p.base] = s['R_' + p.base]; });

  syncJointSliders(currentMotionName);

  rebuildAndHotSwap(currentMotionName);

};



document.getElementById('reset-joint-btn').onclick = () => {

  ALL_SETTINGS[currentMotionName] = { ...DEFAULT_VALS };

  syncJointSliders(currentMotionName);

  rebuildAndHotSwap(currentMotionName);

  showDbgStatus(`🔄 「${currentMotionName}」の関節を初期姿勢に戻しました`);

};



function showDbgStatus(msg) {

  ['dbg-status', 'dbg-view-status'].forEach(id => {

    const el = document.getElementById(id);

    if (el) {

      el.textContent = msg;

      setTimeout(() => { if (el.textContent === msg) el.textContent = ""; }, 3500);

    }

  });

}



async function saveAllConfigsToServer() {

  const viewData = getCurrentViewConfig();

  saveViewConfig();

  try {

    const res = await fetch('/save_all_settings', {

      method: 'POST',

      headers: { 'Content-Type': 'application/json' },

      body: JSON.stringify({

        motions: ALL_SETTINGS,

        view: viewData

      }, null, 2)

    });

    if (res.ok) {

      showDbgStatus("✅ 関節・表示位置・部位判定をファイルに保存しました！");

    } else {

      showDbgStatus("⚠️ ブラウザには保存済（サーバー保存失敗）");

    }

  } catch (e) {

    showDbgStatus("⚠️ ブラウザには自動保存済（ローカルサーバー未接続）");

  }

}



document.getElementById('save-json-btn').onclick = saveAllConfigsToServer;

document.getElementById('save-view-btn').onclick = saveAllConfigsToServer;



document.getElementById('copy-json-btn').onclick = () => {

  navigator.clipboard.writeText(JSON.stringify({

    motions: ALL_SETTINGS,

    view: getCurrentViewConfig()

  }, null, 2));

  showDbgStatus("📋 全設定JSONをクリップボードにコピーしました");

};



const inpCamY = document.getElementById('inp-cam-y');

const inpCamZ = document.getElementById('inp-cam-z');

const bgLayer = document.getElementById('bg-layer');

const inpBgX = document.getElementById('inp-bg-x');

const inpBgZoom = document.getElementById('inp-bg-zoom');

const inpIdleSpd = document.getElementById('inp-idle-spd');

const hitboxOverlay = document.getElementById('hitbox-overlay');

const toggleHitboxBtn = document.getElementById('toggle-hitbox-btn');

const toggleSeBtn = document.getElementById('toggle-se-btn');

const toggleVibrationBtn = document.getElementById('toggle-vibration-btn');

const VIBRATION_STORAGE_KEY = 'rafal_vibration_enabled_v1';

let vibrationEnabled = true;

let vibrationWarningShown = false;

try {

  const savedVibration = localStorage.getItem(VIBRATION_STORAGE_KEY);

  if (savedVibration !== null) vibrationEnabled = savedVibration === 'true';

} catch (error) {

  console.warn('バイブ設定の読み込みに失敗しました', error);

}



function updateVibrationButton() {

  toggleVibrationBtn.classList.toggle('active', vibrationEnabled);

  toggleVibrationBtn.textContent = vibrationEnabled ? '📳 バイブ ON' : '📳 バイブ OFF';

}



toggleVibrationBtn.onclick = () => {

  vibrationEnabled = !vibrationEnabled;

  updateVibrationButton();

  try {

    localStorage.setItem(VIBRATION_STORAGE_KEY, String(vibrationEnabled));

  } catch (error) {

    console.warn('バイブ設定を保存できませんでした', error);

  }

};

updateVibrationButton();



function vibrateOnTouchStart() {

  if (!vibrationEnabled || typeof navigator.vibrate !== 'function') return;

  try {

    navigator.vibrate(15);

  } catch (error) {

    if (!vibrationWarningShown) {

      console.warn('バイブレーションを実行できませんでした', error);

      vibrationWarningShown = true;

    }

  }

}



const inpPartY = document.getElementById('inp-part-y');

const inpPartX = document.getElementById('inp-part-x');

const inpPartZ = document.getElementById('inp-part-z');

const rowPartZ = document.getElementById('row-part-z');

const inpPartR = document.getElementById('inp-part-r');

let selectedEditPart = 'head';



inpCamY.value = DEFAULT_CAM_Y;

inpCamZ.value = DEFAULT_CAM_Z;

inpBgX.value = DEFAULT_BG_X;

inpBgZoom.value = DEFAULT_BG_Z;

inpIdleSpd.value = idleSpeedScale;



let showHitboxes = false;

toggleHitboxBtn.onclick = () => {

  showHitboxes = !showHitboxes;

  toggleHitboxBtn.classList.toggle('active', showHitboxes);

  hitboxOverlay.classList.toggle('show', showHitboxes);

  if (showHitboxes) renderHitboxZones();

};



toggleSeBtn.onclick = () => {

  seEnabled = !seEnabled;

  toggleSeBtn.classList.toggle('active', seEnabled);

  toggleSeBtn.textContent = seEnabled ? '🔊 効果音 ON' : '🔇 効果音 OFF';

};



function selectEditPart(partKey) {

  selectedEditPart = partKey;

  document.querySelectorAll('#part-select-bar .chip-btn').forEach(b => {

    b.classList.toggle('active', b.dataset.part === partKey);

  });

  const cfg = partConfigs[partKey];

  document.getElementById('lbl-part-title').textContent = `【${PART_LABELS[partKey]}】の上下位置 (Y)`;

  inpPartY.value = cfg.y;

  inpPartX.value = cfg.x;

  inpPartR.value = cfg.r;

  document.getElementById('val-part-y').textContent = cfg.y.toFixed(2);

  document.getElementById('val-part-x').textContent = cfg.x.toFixed(2);

  document.getElementById('val-part-r').textContent = cfg.r.toFixed(2);



  if (partKey === 'cheek' || partKey === 'head') {

    rowPartZ.style.display = 'flex';

    const zVal = cfg.z ?? (partKey === 'cheek' ? 0.78 : 0.25);

    inpPartZ.value = zVal;

    document.getElementById('val-part-z').textContent = zVal.toFixed(2);

  } else {

    rowPartZ.style.display = 'none';

  }



  if (showHitboxes) renderHitboxZones();

}



document.querySelectorAll('#part-select-bar .chip-btn').forEach(btn => {

  btn.onclick = () => selectEditPart(btn.dataset.part);

});



inpPartY.addEventListener('input', () => {

  const v = parseFloat(inpPartY.value);

  partConfigs[selectedEditPart].y = v;

  document.getElementById('val-part-y').textContent = v.toFixed(2);

  saveViewConfig();

  if (showHitboxes) renderHitboxZones();

});

inpPartX.addEventListener('input', () => {

  const v = parseFloat(inpPartX.value);

  partConfigs[selectedEditPart].x = v;

  document.getElementById('val-part-x').textContent = v.toFixed(2);

  saveViewConfig();

  if (showHitboxes) renderHitboxZones();

});

inpPartZ.addEventListener('input', () => {

  const v = parseFloat(inpPartZ.value);

  partConfigs[selectedEditPart].z = v;

  document.getElementById('val-part-z').textContent = v.toFixed(2);

  saveViewConfig();

  if (showHitboxes) renderHitboxZones();

});

inpPartR.addEventListener('input', () => {

  const v = parseFloat(inpPartR.value);

  partConfigs[selectedEditPart].r = v;

  document.getElementById('val-part-r').textContent = v.toFixed(2);

  saveViewConfig();

  if (showHitboxes) renderHitboxZones();

});



selectEditPart('head');



function getCurrentViewConfig() {

  return {

    camY: parseFloat(inpCamY.value),

    camZ: parseFloat(inpCamZ.value),

    bgX: parseInt(inpBgX.value, 10),

    bgZ: parseInt(inpBgZoom.value, 10),

    idleSpd: parseFloat(inpIdleSpd.value),

    parts: partConfigs

  };

}



function saveViewConfig() {

  try {

    localStorage.setItem('rafal_view_cfg', JSON.stringify(getCurrentViewConfig()));

  } catch (e) {}

}



function updateCamFromSlider() {

  const y = parseFloat(inpCamY.value);

  const z = parseFloat(inpCamZ.value);

  document.getElementById('val-cam-y').textContent = y.toFixed(1);

  document.getElementById('val-cam-z').textContent = z.toFixed(1);

  applyFixedCamera(y, z);

  saveViewConfig();

  if (showHitboxes) renderHitboxZones();

}

inpCamY.addEventListener('input', updateCamFromSlider);

inpCamZ.addEventListener('input', updateCamFromSlider);



function updateBgStyle() {

  const x = inpBgX.value;

  const z = inpBgZoom.value;

  document.getElementById('val-bg-x').textContent = x + '%';

  document.getElementById('val-bg-zoom').textContent = z + '%';

  bgLayer.style.backgroundPosition = `${x}% center`;

  bgLayer.style.backgroundSize = `auto ${z}%`;

  saveViewConfig();

}

inpBgX.addEventListener('input', updateBgStyle);

inpBgZoom.addEventListener('input', updateBgStyle);



function updateIdleSpeed() {

  idleSpeedScale = parseFloat(inpIdleSpd.value);

  document.getElementById('val-idle-spd').textContent = idleSpeedScale.toFixed(2) + 'x';

  if (curAct && currentMotionName === '通常待機') {

    curAct.setEffectiveTimeScale(idleSpeedScale);

  }

  saveViewConfig();

}

inpIdleSpd.addEventListener('input', updateIdleSpeed);



updateCamFromSlider();

updateBgStyle();

updateIdleSpeed();



document.getElementById('reset-cam-btn').onclick = () => {

  try { localStorage.removeItem('rafal_view_cfg'); } catch (e) {}

  inpCamY.value = 11.4;

  inpCamZ.value = 15.2;

  updateCamFromSlider();

  inpBgX.value = 46;

  inpBgZoom.value = 104;

  updateBgStyle();

  partConfigs = JSON.parse(JSON.stringify(DEFAULT_PART_CONFIGS));

  selectEditPart(selectedEditPart);

  saveViewConfig();

  showDbgStatus("🔄 カメラと判定位置を初期値に戻しました");

};



function setupActionChips() {

  const actionBar = document.getElementById('action-bar');

  MOTION_FILES.forEach(m => {

    const mName = m.name;

    if (!clipMap.has(mName)) return;

    const btn = document.createElement('button');

    btn.className = 'chip-btn';

    btn.dataset.motion = mName;

    btn.textContent = MOTION_CHIP_LABELS[mName] || mName;

    btn.onclick = () => {

      const isLoop = (mName === '通常待機' || mName === '寝てる');

      highlightActionChip(mName);

      playMotionSmooth(mName, { fadeSec: 0.45, loop: isLoop, onFinishToIdle: true, lookAt: mName === '寝てる' ? 0.0 : 1.0 });

      requestAiReaction(

        `モーション「${mName}」の動作を見せたときの反応や一言`,

        { motion: mName, expr: mName === '寝てる' ? 'sleep' : 'neutral', lookAt: mName === '寝てる' ? 0.0 : 1.0, allowMemory: false }

      );

    };

    actionBar.appendChild(btn);

  });

}



function setupMorphChips() {

  const bar = document.getElementById('morph-bar');

  const keys = Object.keys(morphDict);

  if (keys.length === 0) return;



  const list = ['リセット', ...keys];

  list.forEach(name => {

    const chip = document.createElement('button');

    chip.className = 'chip-btn';

    chip.style.fontSize = '10.5px';

    chip.style.padding = '4px 8px';

    chip.textContent = name;

    chip.onclick = () => {

      bar.querySelectorAll('.chip-btn').forEach(c => c.classList.remove('active'));

      chip.classList.add('active');

      Object.keys(morphDict).forEach(k => targetMorphs[k] = 0);

      if (name !== 'リセット' && morphDict[name] !== undefined) {

        targetMorphs[name] = 0.85;

      }

    };

    bar.appendChild(chip);

  });

}



const raycaster = new THREE.Raycaster();

const pointer = new THREE.Vector2();



function headLocalToWorld(lx, ly, lz, fallback) {

  if (headBone) {

    const v = new THREE.Vector3(lx, ly, lz);

    headBone.localToWorld(v);

    if (Number.isFinite(v.x) && Number.isFinite(v.y)) return v;

  }

  return fallback;

}



function getPartAnchors3D() {

  if (!meshObj) return [];

  meshObj.updateMatrixWorld(true);



  const bPos = (b, fallback) => {

    const v = new THREE.Vector3();

    if (b) b.getWorldPosition(v);

    else v.copy(fallback);

    if (!Number.isFinite(v.x) || !Number.isFinite(v.y)) v.copy(fallback);

    return v;

  };



  const pHead    = bPos(headBone, new THREE.Vector3(0, 15.2, 0));

  const pChest   = bPos(spine2Bone, new THREE.Vector3(0, 13.0, 0));

  const pStomach = bPos(spineBone, new THREE.Vector3(0, 11.6, 0));

  const pHips    = bPos(hipsBone, new THREE.Vector3(0, 10.3, 0));

  const pShldL   = bPos(leftShoulderBone || leftArmBone, new THREE.Vector3(1.1, 13.8, 0));

  const pShldR   = bPos(rightShoulderBone || rightArmBone, new THREE.Vector3(-1.1, 13.8, 0));



  const c = partConfigs;

  const headZ  = c.head.z ?? 0.25;

  const cheekZ = c.cheek.z ?? 0.78;



  let visL = 1.0, visR = 1.0;

  if (headBone) {

    const nL = new THREE.Vector3(0.45, 0, 0.89).transformDirection(headBone.matrixWorld).normalize();

    const nR = new THREE.Vector3(-0.45, 0, 0.89).transformDirection(headBone.matrixWorld).normalize();

    const toCam = new THREE.Vector3().subVectors(camera.position, pHead).normalize();

    visL = THREE.MathUtils.smoothstep(nL.dot(toCam), 0.15, 0.55);

    visR = THREE.MathUtils.smoothstep(nR.dot(toCam), 0.15, 0.55);

  }



  const posHead   = headLocalToWorld(c.head.x,  c.head.y,  headZ,  new THREE.Vector3(pHead.x + c.head.x, pHead.y + c.head.y, pHead.z + 0.3));

  const posCheekL = headLocalToWorld(c.cheek.x, c.cheek.y, cheekZ, new THREE.Vector3(pHead.x + c.cheek.x, pHead.y + c.cheek.y, pHead.z + 0.5));

  const posCheekR = headLocalToWorld(-c.cheek.x, c.cheek.y, cheekZ, new THREE.Vector3(pHead.x - c.cheek.x, pHead.y + c.cheek.y, pHead.z + 0.5));



  return [

    { part: 'head',     label: '頭',     side: 0, vis: 1.0,  pos: posHead,   r: c.head.r },

    { part: 'cheek',    label: '頬(L)',  side: 1, vis: visL, pos: posCheekL, r: c.cheek.r },

    { part: 'cheek',    label: '頬(R)',  side:-1, vis: visR, pos: posCheekR, r: c.cheek.r },

    { part: 'shoulder', label: '肩(L)',  side: 1, vis: 1.0,  pos: new THREE.Vector3(pShldL.x + c.shoulder.x, pShldL.y + c.shoulder.y, pShldL.z + 0.3), r: c.shoulder.r },

    { part: 'shoulder', label: '肩(R)',  side:-1, vis: 1.0,  pos: new THREE.Vector3(pShldR.x - c.shoulder.x, pShldR.y + c.shoulder.y, pShldR.z + 0.3), r: c.shoulder.r },

    { part: 'chest',    label: '胸',     side: 0, vis: 1.0,  pos: new THREE.Vector3(pChest.x + c.chest.x, pChest.y + c.chest.y, pChest.z + 0.5), r: c.chest.r },

    { part: 'stomach',  label: 'おなか', side: 0, vis: 1.0,  pos: new THREE.Vector3(pStomach.x + c.stomach.x, pStomach.y + c.stomach.y, pStomach.z + 0.5), r: c.stomach.r },

    { part: 'groin',    label: '股間',   side: 0, vis: 1.0,  pos: new THREE.Vector3(pHips.x + c.groin.x, pHips.y + c.groin.y, pHips.z + 0.5), r: c.groin.r }

  ];

}



function getScreenHitCircles() {

  const anchors = getPartAnchors3D();

  const w = container.clientWidth;

  const h = container.clientHeight;

  const fovRad = THREE.MathUtils.degToRad(camera.fov);



  return anchors.map(a => {

    const proj = a.pos.clone().project(camera);

    const sx = (proj.x * 0.5 + 0.5) * w;

    const sy = (-proj.y * 0.5 + 0.5) * h;

    const dist = Math.max(1.0, camera.position.distanceTo(a.pos));

    const pxRadius = (a.r / (2 * dist * Math.tan(fovRad / 2))) * h;

    return { ...a, sx, sy, pxRadius: Math.max(18, pxRadius) };

  });

}



function updateCheekBlushVisual(circles, blushAmount) {

  if (!cheekBlushL || !cheekBlushR) return;

  const effectiveAmount = blushAmount * periodBlushMul;

  if (effectiveAmount <= 0.01) {

    cheekBlushL.style.opacity = '0';

    cheekBlushR.style.opacity = '0';

    return;

  }



  const cL = circles.find(c => c.part === 'cheek' && c.side === 1);

  const cR = circles.find(c => c.part === 'cheek' && c.side === -1);



  let rollDeg = 0;

  if (cL && cR) {

    rollDeg = Math.atan2(cR.sy - cL.sy, Math.max(1, cL.sx - cR.sx)) * (180 / Math.PI);

  }



  if (cL) {

    const sizeL = cL.pxRadius * 1.35;

    const scaleXL = Math.max(0.45, cL.vis);

    cheekBlushL.style.left = cL.sx + 'px';

    cheekBlushL.style.top = cL.sy + 'px';

    cheekBlushL.style.width = sizeL + 'px';

    cheekBlushL.style.height = sizeL + 'px';

    cheekBlushL.style.transform = `translate(-50%, -50%) rotate(${-rollDeg}deg) scale(${scaleXL}, 0.60)`;

    cheekBlushL.style.opacity = String(THREE.MathUtils.clamp(effectiveAmount * 0.68 * cL.vis, 0, 0.52));

  }

  if (cR) {

    const sizeR = cR.pxRadius * 1.35;

    const scaleXR = Math.max(0.45, cR.vis);

    cheekBlushR.style.left = cR.sx + 'px';

    cheekBlushR.style.top = cR.sy + 'px';

    cheekBlushR.style.width = sizeR + 'px';

    cheekBlushR.style.height = sizeR + 'px';

    cheekBlushR.style.transform = `translate(-50%, -50%) rotate(${-rollDeg}deg) scale(${scaleXR}, 0.60)`;

    cheekBlushR.style.opacity = String(THREE.MathUtils.clamp(effectiveAmount * 0.68 * cR.vis, 0, 0.52));

  }

}



let draggingZone = null;

function renderHitboxZones(precomputedCircles = null) {

  if (!showHitboxes) return;

  const circles = precomputedCircles || getScreenHitCircles();

  hitboxOverlay.innerHTML = '';



  circles.forEach(c => {

    const el = document.createElement('div');

    el.className = 'hb-zone' + (c.part === selectedEditPart ? ' selected' : '');

    el.style.left = c.sx + 'px';

    el.style.top = c.sy + 'px';

    el.style.width = (c.pxRadius * 2) + 'px';

    el.style.height = (c.pxRadius * 2) + 'px';

    el.textContent = c.label;



    el.addEventListener('pointerdown', (e) => {

      e.stopPropagation();

      selectEditPart(c.part);

      const dist = Math.max(1.0, camera.position.distanceTo(c.pos));

      const fovRad = THREE.MathUtils.degToRad(camera.fov);

      const worldPerPx = (2 * dist * Math.tan(fovRad / 2)) / container.clientHeight;



      draggingZone = {

        part: c.part,

        side: c.side,

        startClientX: e.clientX,

        startClientY: e.clientY,

        origX: partConfigs[c.part].x,

        origY: partConfigs[c.part].y,

        worldPerPx

      };

    });



    hitboxOverlay.appendChild(el);

  });

}



window.addEventListener('pointermove', (e) => {

  if (!draggingZone) return;

  const dxPx = e.clientX - draggingZone.startClientX;

  const dyPx = e.clientY - draggingZone.startClientY;

  const cfg = partConfigs[draggingZone.part];



  cfg.y = THREE.MathUtils.clamp(draggingZone.origY - dyPx * draggingZone.worldPerPx, -4.0, 4.0);

  if (draggingZone.side === -1) {

    cfg.x = THREE.MathUtils.clamp(draggingZone.origX - dxPx * draggingZone.worldPerPx, -2.5, 2.5);

  } else {

    cfg.x = THREE.MathUtils.clamp(draggingZone.origX + dxPx * draggingZone.worldPerPx, -2.5, 2.5);

  }



  inpPartY.value = cfg.y;

  inpPartX.value = cfg.x;

  document.getElementById('val-part-y').textContent = cfg.y.toFixed(2);

  document.getElementById('val-part-x').textContent = cfg.x.toFixed(2);

  saveViewConfig();

  renderHitboxZones();

});



window.addEventListener('pointerup', () => {

  draggingZone = null;

});



function detectPartAtClient(clientX, clientY) {

  if (!meshObj) return null;

  const rect = renderer.domElement.getBoundingClientRect();

  const px = clientX - rect.left;

  const py = clientY - rect.top;



  const circles = getScreenHitCircles();

  let bestCircle = null;

  let bestRatio = 1.0;



  for (const c of circles) {

    const d = Math.hypot(px - c.sx, py - c.sy);

    const ratio = d / c.pxRadius;

    if (ratio <= 1.0 && ratio < bestRatio) {

      bestRatio = ratio;

      bestCircle = c.part;

    }

  }

  if (bestCircle) return bestCircle;



  pointer.x = (px / rect.width) * 2 - 1;

  pointer.y = -(py / rect.height) * 2 + 1;

  raycaster.setFromCamera(pointer, camera);

  const hits = raycaster.intersectObject(meshObj, true);

  if (hits.length === 0) return null;



  const hitPt = hits[0].point;

  const anchors = getPartAnchors3D();

  let nearest = null;

  let minD = Infinity;

  for (const a of anchors) {

    const d = hitPt.distanceToSquared(a.pos);

    if (d < minD) {

      minD = d;

      nearest = a.part;

    }

  }

  return nearest;

}



const touchEffectCanvas = document.getElementById('touch-effect-canvas');

const touchEffectContext = touchEffectCanvas.getContext('2d', { alpha: true });

let touchEffectDpr = 1;

let touchEffects = [];

let touchEffectFrame = 0;



function resizeTouchEffectCanvas() {

  if (!touchEffectContext) return;

  const rect = touchEffectCanvas.getBoundingClientRect();

  touchEffectDpr = Math.min(window.devicePixelRatio || 1, 1.5);

  touchEffectCanvas.width = Math.max(1, Math.round(rect.width * touchEffectDpr));

  touchEffectCanvas.height = Math.max(1, Math.round(rect.height * touchEffectDpr));

  touchEffectContext.setTransform(touchEffectDpr, 0, 0, touchEffectDpr, 0, 0);

}



function touchEffectColor(part) {

  if (part === 'cheek' || part === 'stomach') return '#ffafd0';

  if (part === 'shoulder') return '#ffe4a3';

  return '#b9eaff';

}



function drawTouchSpark(context, x, y, radius) {

  context.beginPath();

  context.moveTo(x, y - radius);

  context.lineTo(x + radius * 0.28, y - radius * 0.28);

  context.lineTo(x + radius, y);

  context.lineTo(x + radius * 0.28, y + radius * 0.28);

  context.lineTo(x, y + radius);

  context.lineTo(x - radius * 0.28, y + radius * 0.28);

  context.lineTo(x - radius, y);

  context.lineTo(x - radius * 0.28, y - radius * 0.28);

  context.closePath();

  context.fill();

}



function animateTouchEffects(now) {

  if (!touchEffectContext) {

    touchEffectFrame = 0;

    return;

  }

  const rect = touchEffectCanvas.getBoundingClientRect();

  touchEffectContext.clearRect(0, 0, rect.width, rect.height);

  const remaining = [];



  touchEffects.forEach(effect => {

    const rawProgress = (now - effect.startedAt) / effect.duration;

    if (rawProgress >= 1) return;

    const progress = Math.max(0, Math.min(1, rawProgress));

    const opacity = Math.max(0, 1 - progress);

    touchEffectContext.save();

    touchEffectContext.globalAlpha = opacity;

    touchEffectContext.strokeStyle = effect.color;

    touchEffectContext.fillStyle = effect.color;

    touchEffectContext.shadowColor = effect.color;

    touchEffectContext.shadowBlur = effect.type === 'ripple' ? 8 : 5;



    if (effect.type === 'ripple') {

      const radius = Math.max(0.5, 8 + progress * 42);

      touchEffectContext.lineWidth = Math.max(0.5, 2 - progress);

      touchEffectContext.beginPath();

      touchEffectContext.arc(effect.x, effect.y, radius, 0, Math.PI * 2);

      touchEffectContext.stroke();

    } else {

      const x = effect.x + effect.vx * progress;

      const y = effect.y + effect.vy * progress;

      const sparkSize = Math.max(0.5, effect.size * (1 - progress * 0.45));

      drawTouchSpark(touchEffectContext, x, y, sparkSize);

    }

    touchEffectContext.restore();

    remaining.push(effect);

  });



  touchEffects = remaining;

  if (touchEffects.length > 0) {

    touchEffectFrame = requestAnimationFrame(animateTouchEffects);

  } else {

    touchEffectFrame = 0;

  }

}



function scheduleTouchEffectFrame() {

  if (!touchEffectFrame) touchEffectFrame = requestAnimationFrame(animateTouchEffects);

}



function addTouchSpark(clientX, clientY, part, count = 1) {

  if (!touchEffectContext) return;

  const rect = touchEffectCanvas.getBoundingClientRect();

  const color = touchEffectColor(part);

  const now = performance.now();

  for (let i = 0; i < count && touchEffects.length < 64; i++) {

    touchEffects.push({

      type: 'spark',

      x: clientX - rect.left + (Math.random() - 0.5) * 8,

      y: clientY - rect.top + (Math.random() - 0.5) * 8,

      vx: (Math.random() - 0.5) * 18,

      vy: -12 - Math.random() * 22,

      size: 2 + Math.random() * 2.5,

      color,

      startedAt: now,

      duration: 450 + Math.random() * 220

    });

  }

  scheduleTouchEffectFrame();

}



function addTouchRipple(clientX, clientY, part) {

  if (!touchEffectContext) return;

  const rect = touchEffectCanvas.getBoundingClientRect();

  const now = performance.now();

  const color = touchEffectColor(part);

  touchEffects.push({

    type: 'ripple',

    x: clientX - rect.left,

    y: clientY - rect.top,

    color,

    startedAt: now,

    duration: 560

  });

  addTouchSpark(clientX, clientY, part, 7);

  scheduleTouchEffectFrame();

}



resizeTouchEffectCanvas();

window.addEventListener('resize', resizeTouchEffectCanvas);



let touchState = {

  active: false,

  startX: 0,

  startY: 0,

  totalDist: 0,

  startPart: null,

  isStroking: false,

  lastTrailX: 0,

  lastTrailY: 0,

  lastTrailAt: 0

};



renderer.domElement.addEventListener('pointerdown', (e) => {

  const part = detectPartAtClient(e.clientX, e.clientY);

  if (!part) {

    touchState.active = false;

    return;

  }

  cancelPendingAiReaction();

  vibrateOnTouchStart();

  touchState = {

    active: true,

    startX: e.clientX,

    startY: e.clientY,

    totalDist: 0,

    startPart: part,

    isStroking: false,

    lastTrailX: e.clientX,

    lastTrailY: e.clientY,

    lastTrailAt: performance.now()

  };

  addTouchRipple(e.clientX, e.clientY, part);

});



renderer.domElement.addEventListener('pointermove', (e) => {

  if (!touchState.active) return;

  const dx = e.clientX - touchState.startX;

  const dy = e.clientY - touchState.startY;

  touchState.totalDist = Math.hypot(dx, dy);



  if (touchState.totalDist >= 22) {

    touchState.isStroking = true;

    playSeStroke();



    const now = performance.now();

    const trailDist = Math.hypot(e.clientX - touchState.lastTrailX, e.clientY - touchState.lastTrailY);

    if (trailDist >= 14 && now - touchState.lastTrailAt >= 18) {

      addTouchSpark(e.clientX, e.clientY, touchState.startPart, 2);

      touchState.lastTrailX = e.clientX;

      touchState.lastTrailY = e.clientY;

      touchState.lastTrailAt = now;

    }



    activeStrokeTiltX = THREE.MathUtils.clamp(dx / 90, -0.8, 0.8);

    activeStrokeTiltY = THREE.MathUtils.clamp(dy / 90, -0.8, 0.8);



    const p = touchState.startPart;

    if (p === 'head' || p === 'shoulder') {

      setExpression('gentle', 0.18);

    } else if (p === 'cheek' || p === 'chest') {

      setExpression('shy', 0.38);

    } else if (p === 'stomach' || p === 'groin') {

      setExpression('embarrassed', 0.45);

    }

  }

});



function finishTouchInteraction() {

  if (!touchState.active) return;

  const part = touchState.startPart;

  const wasStroking = touchState.isStroking;



  touchState.active = false;

  activeStrokeTiltX = 0.0;

  activeStrokeTiltY = 0.0;



  if (wasStroking) {

    executeTouchReaction(part, 'stroke');

  } else if (touchState.totalDist < 22) {

    playSeTap(part === 'cheek');

    executeTouchReaction(part, 'tap');

  }

}



renderer.domElement.addEventListener('pointerup', finishTouchInteraction);

renderer.domElement.addEventListener('pointercancel', () => {

  touchState.active = false;

  activeStrokeTiltX = 0.0;

  activeStrokeTiltY = 0.0;

});



const TOUCH_WAITING_INTERJECTIONS = {
  head: ['あっ…！', 'ひゃっ…！', 'わっ…！'],
  cheek: ['ひゃっ…！', 'あっ…！', 'んっ…！'],
  shoulder: ['わっ…！', 'あっ…！', 'はっ…！'],
  chest: ['あっ…！', 'ひゃっ…！', 'んっ…！'],
  stomach: ['ひゃっ…！', 'うっ…！', 'はっ…！'],
  groin: ['あっ…！', 'ひゃっ…！', 'うっ…！']
};



function pickWaitingInterjection(part) {

  const list = TOUCH_WAITING_INTERJECTIONS[part] || ['あっ…！', 'ひゃっ…！', 'わっ…！'];

  return list[Math.floor(Math.random() * list.length)];

}



const TOUCH_REACTION_PROFILES = {

  head: {

    guidance: '穏やかで少し照れや落ち着きが出る。触られたこと自体に素直に反応する',

    tap: [

      ['頷き', 'gentle', 0.05, 'んっ…！'],

      ['照れる', 'shy', 0.15, 'あっ…！'],

      ['通常待機', 'gentle', 0.18, 'ひゃっ…！']

    ],

    stroke: [

      ['頷き', 'gentle', 0.12, 'はっ…！'],

      ['通常待機', 'smile', 0.18, 'んっ…！'],

      ['通常待機', 'gentle', 0.22, 'あっ…！']

    ]

  },

  shoulder: {

    guidance: '親しみやすく少し照れや戸惑いを見せる。冷たく突き放さない',

    tap: [

      ['頷き', 'smile', 0.05, 'わっ…！'],

      ['照れる', 'shy', 0.14, 'あっ…！'],

      ['手振り', 'gentle', 0.18, 'ひゃっ…！']

    ],

    stroke: [

      ['頷き', 'gentle', 0.10, 'はっ…！'],

      ['手振り', 'shy', 0.18, 'んっ…！'],

      ['照れる', 'shy', 0.22, 'わっ…！']

    ]

  },

  chest: {

    guidance: '急な接触にドキッとしたり照れたりする。説教臭くならない',

    tap: [

      ['驚き', 'shy', 0.22, 'あっ…！'],

      ['照れる', 'shy', 0.30, 'ひゃっ…！'],

      ['照れる', 'embarrassed', 0.38, 'んっ…！']

    ],

    stroke: [

      ['驚き', 'shy', 0.24, 'わっ…！'],

      ['照れる', 'embarrassed', 0.34, 'はっ…！'],

      ['照れる', 'embarrassed', 0.42, 'あっ…！']

    ]

  },

  stomach: {

    guidance: 'くすぐったさと照れ・戸惑いを中心に、柔らかめに反応する',

    tap: [

      ['驚き', 'shy', 0.18, 'ひゃっ…！'],

      ['照れる', 'shy', 0.28, 'うっ…！'],

      ['照れる', 'embarrassed', 0.36, 'はっ…！']

    ],

    stroke: [

      ['驚き', 'shy', 0.20, 'あっ…！'],

      ['照れる', 'shy', 0.30, 'んっ…！'],

      ['照れる', 'embarrassed', 0.38, 'ひゃっ…！']

    ]

  },

  cheek: {

    guidance: '頬に触れられて照れたり、少し甘えるような反応になる',

    tap: [

      ['驚き', 'shy', 0.34, 'ひゃっ…！'],

      ['照れる', 'shy', 0.42, 'あっ…！'],

      ['照れる', 'embarrassed', 0.48, 'んっ…！']

    ],

    stroke: [

      ['照れる', 'shy', 0.34, 'はっ…！'],

      ['照れる', 'embarrassed', 0.44, 'ひゃっ…！'],

      ['照れる', 'embarrassed', 0.50, 'んっ…！']

    ]

  },

  groin: {

    guidance: '通常時は消極的な戸惑いと恥ずかしさ中心で、強く拒絶しすぎずやんわり控えてほしいと伝える',

    tap: [

      ['驚き', 'shy', 0.35, 'あっ…！'],

      ['照れる', 'embarrassed', 0.45, 'ひゃっ…！'],

      ['照れる', 'embarrassed', 0.50, 'うっ…！']

    ],

    stroke: [

      ['驚き', 'shy', 0.36, 'はっ…！'],

      ['照れる', 'embarrassed', 0.46, 'あっ…！'],

      ['照れる', 'embarrassed', 0.52, 'ひゃっ…！']

    ]

  }

};



function getTouchReactionProfile(part, gesture, touchCount) {

  const profile = TOUCH_REACTION_PROFILES[part] || TOUCH_REACTION_PROFILES.head;

  const reactions = profile[gesture] || profile.tap;

  const [motion, expr, blush, immediateSpeech] = reactions[Math.min(touchCount - 1, 2)];

  return { motion, expr, blush, immediateSpeech, guidance: profile.guidance };

}



const RARE_GROIN_POOL = {

  stage0: [

    ['驚き', 'shy', 0.30, '……えっ、そこ……？ どうしたんですか……'],

    ['思案', 'shy', 0.32, 'あっ……ちょっと、何してるんですか……'],

    ['照れる', 'shy', 0.32, '……っ、急にそこは、びっくりします……']

  ],

  stage1: [

    ['思案', 'shy', 0.34, 'ん……っ、そこ、擦っちゃ駄目です……'],

    ['驚き', 'surprise', 0.36, 'ふっ、は……根本まで、そんな……'],

    ['照れる', 'shy', 0.38, 'ぅ……んっ、ぎゅってしないでください……']

  ],

  stage2: [

    ['照れる', 'shy', 0.44, 'あっ……んぁ、っ……擦るの、やめて……'],

    ['照れる', 'embarrassed', 0.46, 'はぁっ、ん……っ、先っぽ……っ'],

    ['驚き', 'shy', 0.45, 'ぁ、根本……っ、そこ、変な感じが……']

  ],

  stage3: [

    ['照れる', 'embarrassed', 0.50, 'あぁっ、いやっ！ぎゅって、しないで……！'],

    ['悲しい', 'embarrassed', 0.52, 'や、だめ……っ、先っぽばっかり……っ！'],

    ['照れる', 'embarrassed', 0.52, 'でる、でちゃいます……っ！根本、やめて……！']

  ],

  stage4: [

    ['悲しい', 'embarrassed', 0.55, 'あ゛ぁッ、そこ、らめれしゅ゛ッ♡'],

    ['照れる', 'embarrassed', 0.55, 'んぅっ、ぎゅっ……だめぇ……っ！'],

    ['悲しい', 'embarrassed', 0.55, 'い゛くぅぅ～～ッ♡'],

    ['照れる', 'embarrassed', 0.55, 'で、る…でちゃっ、、あぁぁっ♡']

  ],

  stage5: [

    ['悲しい', 'embarrassed', 0.55, 'っ――！！'],

    ['悲しい', 'sad', 0.55, 'あ゛、あ゛ぁぁああッ！！'],

    ['照れる', 'embarrassed', 0.55, 'んぃッ、あぇ……ッ♡']

  ],

  afterglow: [

    ['悲しい', 'sad', 0.48, '……っ、はぁ……はぁ……'],

    ['照れる', 'embarrassed', 0.50, '……っ、はぁ……もう、動けません……'],

    ['通常待機', 'gentle', 0.46, '少し……そのまま、休ませてください……'],

    ['悲しい', 'gentle', 0.45, '……っ、はぁ……息が、まだ整いません……']

  ]

};



function pickNonRepeatingLine(list) {

  if (!Array.isArray(list) || list.length === 0) {

    return ['照れる', 'embarrassed', 0.45, '……っ、はぁ……'];

  }

  const candidates = list.filter(item => item[3] !== lastGroinSpeech);

  const pool = candidates.length > 0 ? candidates : list;

  const picked = pool[Math.floor(Math.random() * pool.length)];

  lastGroinSpeech = picked[3];

  return picked;

}



function getRareGroinReaction(touchCount, inAfterglow = false) {

  if (inAfterglow) {

    const [motion, expr, blush, immediateSpeech] = pickNonRepeatingLine(RARE_GROIN_POOL.afterglow);

    return { motion, expr, blush, immediateSpeech, stageLabel: '事後・余韻' };

  }

  if (touchCount === 1) {

    const [motion, expr, blush, immediateSpeech] = pickNonRepeatingLine(RARE_GROIN_POOL.stage0);

    return { motion, expr, blush, immediateSpeech, stageLabel: `第0段階：戸惑い・動揺（${touchCount}回目）` };

  }

  const target = Math.max(20, climaxTargetCount || 25);

  if (touchCount >= target) {

    const [motion, expr, blush, immediateSpeech] = pickNonRepeatingLine(RARE_GROIN_POOL.stage5);

    return { motion, expr, blush, immediateSpeech, stageLabel: `第5段階：理性崩壊・絶頂（${touchCount}/${target}回目）` };

  }



  const ratio = touchCount / target;

  if (ratio <= 0.22) {

    const [motion, expr, blush, immediateSpeech] = pickNonRepeatingLine(RARE_GROIN_POOL.stage1);

    return { motion, expr, blush, immediateSpeech, stageLabel: `第1段階：我慢・吐息（${touchCount}/${target}回目）` };

  }

  if (ratio <= 0.45) {

    const [motion, expr, blush, immediateSpeech] = pickNonRepeatingLine(RARE_GROIN_POOL.stage2);

    return { motion, expr, blush, immediateSpeech, stageLabel: `第2段階：漏れる声（${touchCount}/${target}回目）` };

  }

  if (ratio <= 0.74) {

    const [motion, expr, blush, immediateSpeech] = pickNonRepeatingLine(RARE_GROIN_POOL.stage3);

    return { motion, expr, blush, immediateSpeech, stageLabel: `第3段階：高まり・懇願（${touchCount}/${target}回目）` };

  }

  const [motion, expr, blush, immediateSpeech] = pickNonRepeatingLine(RARE_GROIN_POOL.stage4);

  return { motion, expr, blush, immediateSpeech, stageLabel: `第4段階：崩れ・濁点喘ぎ（${touchCount}/${target}回目）` };

}



function clearGroinSequenceTimers() {

  clearTimeout(afterglowTimer);

  clearTimeout(blackoutDelayTimer);

  clearTimeout(blackoutFadeTimer);

}



function resetRareGroinState() {

  clearGroinSequenceTimers();

  rareGroinMode = false;

  climaxBlackoutDone = false;

  isAfterglow = false;

  partTouchCounts.groin = 0;

  targetBreathRate = 1.4;

}



function enterAfterglow() {

  isAfterglow = true;

  clearTimeout(afterglowTimer);



  targetBreathRate = 2.9;

  const [motion, expr, blush, line] = pickNonRepeatingLine(RARE_GROIN_POOL.afterglow);

  highlightActionChip(motion);

  playMotionSmooth(motion, { fadeSec: 0.65, loop: motion === '通常待機', onFinishToIdle: true, lookAt: 0.35 });

  setExpression(expr, blush);

  showSpeech(line, { tag: '余韻', holdAfterTypeMs: 10000 });



  afterglowTimer = setTimeout(() => {

    resetRareGroinState();

    if (currentMotionName === idleClipName && !bubbleWrap.classList.contains('show')) {

      setExpression(idleClipName === '寝てる' ? 'sleep' : 'neutral', 0.0);

    }

  }, AFTERGLOW_DURATION_MS);

}



function scheduleBlackoutAfterSpeech(speechText) {

  const overlay = document.getElementById('climax-blackout');

  const typingMs = Math.max(600, (speechText || '').length * 28);

  const waitBeforeDarkMs = typingMs + 1700;



  clearTimeout(blackoutDelayTimer);

  clearTimeout(blackoutFadeTimer);



  blackoutDelayTimer = setTimeout(() => {

    if (!overlay) {

      enterAfterglow();

      return;

    }

    if (vibrationEnabled && typeof navigator.vibrate === 'function') {

      try { navigator.vibrate([30, 50, 30]); } catch (e) {}

    }

    overlay.style.transition = 'opacity 0.35s ease';

    overlay.style.opacity = '1';



    blackoutFadeTimer = setTimeout(() => {

      enterAfterglow();

      overlay.style.transition = 'opacity 1.3s ease';

      overlay.style.opacity = '0';

    }, 1450);

  }, waitBeforeDarkMs);

}



function executeTouchReaction(part, gesture) {

  if (!part) return;

  const now = performance.now();
  if (now - lastTouchTimestamp > 30000) {
    Object.keys(partTouchCounts).forEach(k => {
      partTouchCounts[k] = 0;
    });
    if (!isAfterglow) {
      resetRareGroinState();
    }
  }
  lastTouchTimestamp = now;

  if (part === 'groin') {
    if (now - lastGroinTouchTimestamp > GROIN_REROLL_MS) {
      partTouchCounts.groin = 0;
      if (!isAfterglow) {
        resetRareGroinState();
      }
    }
    lastGroinTouchTimestamp = now;
  }



  const touchCount = (partTouchCounts[part] || 0) + 1;

  partTouchCounts[part] = touchCount;

  const gestureLabel = gesture === 'stroke' ? 'なでなで' : 'つつく';



  if (part === 'groin' && touchCount === 1 && !isAfterglow) {

    rareGroinMode = true;

    climaxTargetCount = 20 + Math.floor(Math.random() * 11); // 20〜30回

    climaxBlackoutDone = false;

  }



  const isRareGroin = part === 'groin';

  const reachedClimax = isRareGroin && touchCount >= climaxTargetCount && !climaxBlackoutDone;



  if (reachedClimax) {

    climaxBlackoutDone = true;

    const climaxReaction = getRareGroinReaction(touchCount, false);

    highlightActionChip(climaxReaction.motion);

    playMotionSmooth(climaxReaction.motion, { fadeSec: 0.35, loop: false, onFinishToIdle: true, lookAt: 0.6 });

    setExpression(climaxReaction.expr, climaxReaction.blush);

    showSpeech(climaxReaction.immediateSpeech, { tag: '限界', holdAfterTypeMs: 2500 });

    appendHistoryEntry('user', '状況', `${PART_LABELS[part]}を${gestureLabel}（${touchCount}回目・${climaxReaction.stageLabel}）`, 'touch');

    appendHistoryEntry('model', 'ラファウ', climaxReaction.immediateSpeech, 'touch');

    scheduleBlackoutAfterSpeech(climaxReaction.immediateSpeech);

    return;

  }



  let stageLabel = touchCount === 1 ? '1回目' : touchCount === 2 ? '2回目' : '3回目以降';

  let reaction;

  const useLocalOnly = false; // 股間タップもAIで毎回別の反応を生成（API未設定時のみフォールバック）



  if (isAfterglow) {

    reaction = {

      ...getRareGroinReaction(touchCount, true),

      guidance: '限界直後の余韻・脱力状態。消極的で気恥ずかしそうに、息が切れ気味の短い反応'

    };

    stageLabel = reaction.stageLabel;

  } else if (isRareGroin) {

    reaction = {

      ...getRareGroinReaction(touchCount, false),

      guidance: 'レア反応モード。第0段階は戸惑い・動揺。段階が進むほど息や声・乱れが強まる'

    };

    stageLabel = reaction.stageLabel;

  } else {

    reaction = getTouchReactionProfile(part, gesture, touchCount);

  }



  const touchContext = {

    partKey: part,

    part: PART_LABELS[part] || part,

    gesture: `${gesture}（${gestureLabel}）`,

    count: touchCount,

    stage: stageLabel,

    guidance: reaction.guidance,

    referenceLine: reaction.immediateSpeech,

    motion: reaction.motion,

    expr: reaction.expr,

    blush: reaction.blush,

    isRareGroin

  };

  const touchSituation = `タッチ反応: 部位=${touchContext.partKey}（${touchContext.part}）、操作=${touchContext.gesture}、回数=${touchCount}、段階=${stageLabel}。方針=${reaction.guidance}。`;

  const isSpecialTouch = touchCount >= 3 && part !== 'groin';



  requestAiReaction(

    touchSituation,

    {

      motion: reaction.motion,

      expr: reaction.expr,

      blush: reaction.blush,

      lookAt: isAfterglow ? 0.45 : 0.9,

      immediateMotion: reaction.motion,

      immediateExpr: reaction.expr,

      immediateSpeech: reaction.immediateSpeech,

      waitingSpeech: pickWaitingInterjection(part),

      preferAiOnly: part === 'groin',

      loadingText: '',

      recordContextLabel: `${touchContext.part}を${gestureLabel}（${touchCount}回目・${stageLabel}）`,

      kind: 'touch',

      allowMemory: isSpecialTouch,

      localOnly: useLocalOnly,

      tag: isAfterglow ? '余韻' : (isRareGroin ? '反応中' : ''),

      holdAfterTypeMs: (isAfterglow || isRareGroin) ? 8000 : 5000,

      touchContext

    }

  );

}



mmdLoader.load(MODEL_FILE, (mesh) => {

  try {

    setLoadingStatus('モーションを読み込んでいます...');

    meshObj = mesh;

    mesh.position.set(0, 0, 0);

    mesh.rotation.set(0, 0, 0);

    mesh.scale.set(1, 1, 1);

    mesh.visible = true;

    scene.add(mesh);



    if (mesh.geometry?.iks) mesh.geometry.iks = [];



    if (mesh.morphTargetDictionary) {

      morphDict = mesh.morphTargetDictionary;

      morphInfluences = mesh.morphTargetInfluences;

      setupMorphChips();

    }



    mesh.updateMatrixWorld(true);

    mesh.traverse(o => {

      if (o.isBone) {

        o.name = o.name.replace(/:/g, '');

        const k = o.name.replace(/^mixamorig\d*/i, '').toLowerCase();

        mBones.set(k, o);

        const q = new THREE.Quaternion(); o.getWorldQuaternion(q); mRest.set(k, q);

        mRestPos.set(k, o.position.clone());

        mLocalRest.set(k, o.quaternion.clone());



        if (k === 'head' || o.name === '頭') headBone = o;

        if (k === 'neck' || o.name === '首') neckBone = o;

        if (k === 'lefteye' || o.name === '左目') leftEyeBone = o;

        if (k === 'righteye' || o.name === '右目') rightEyeBone = o;

        if (k === 'spine' || o.name === '上半身') spineBone = o;

        if (k === 'spine2' || o.name === '上半身2') spine2Bone = o;

        if (k === 'hips' || o.name === 'センター' || o.name === '下半身') hipsBone = o;

        if (k === 'leftshoulder' || o.name === '左肩') leftShoulderBone = o;

        if (k === 'rightshoulder' || o.name === '右肩') rightShoulderBone = o;

        if (k === 'leftarm' || o.name === '左腕') leftArmBone = o;

        if (k === 'rightarm' || o.name === '右腕') rightArmBone = o;

      }

    });



    mixer = new THREE.AnimationMixer(mesh);



    if (MOTION_FILES.length === 0) {

      showError('FBXモーションファイルが見つかりませんでした。');

      hideLoadingOverlay();

      return;

    }



    let loaded = 0;

    MOTION_FILES.forEach(item => {

      const fbxPath = item.file.startsWith('model/') || !MODEL_FILE.startsWith('model/')

        ? item.file

        : `model/${item.file}`;

      fbxLoader.load(

        fbxPath,

        (fbx) => {

          try {

            const clip = fbx.animations[0];

            fbx.updateMatrixWorld(true);

            const fRest = new Map(), fPRest = new Map();

            fbx.traverse(o => {

              if (o.isBone) {

                const k = o.name.split('/').pop().replace(/:/g, '').replace(/^mixamorig\d*/i, '').toLowerCase();

                const q = new THREE.Quaternion(); o.getWorldQuaternion(q); fRest.set(k, q);

                const pq = new THREE.Quaternion(); if (o.parent) o.parent.getWorldQuaternion(pq); fPRest.set(k, pq);

              }

            });



            rawFbxData.set(item.name, { clip, fRest, fPRest });

            clipMap.set(item.name, buildClip(item.name));

          } catch (fbxErr) {

            showError('FBX解析エラー (' + item.file + '): ' + fbxErr.message);

          }



          loaded++;

          setLoadingStatus(`モーションを読み込んでいます... (${loaded}/${MOTION_FILES.length})`);

          if (loaded === MOTION_FILES.length) {

            setupActionChips();

            fetchTokyoWeather();

            applyTimeEnvironment(true);

            scheduleNextAutonomousLife();

            setTimeout(() => hideLoadingOverlay(), 180);

          }

        },

        undefined,

        (err) => {

          showError('FBX読込失敗 (' + item.file + '): ' + (err?.message || err));

        }

      );

    });

  } catch (e) {

    showError('モデル初期化エラー: ' + e.message);

  }

}, undefined, (err) => {

  showError('PMX読込失敗 (' + MODEL_FILE + '): ' + (err?.message || err));

});



const clock = new THREE.Clock();

let blinkTimer = 2.5, blinkPhase = 0, doubleBlinkQueued = false;



(function anim() {

  requestAnimationFrame(anim);

  const dt = Math.min(clock.getDelta(), 0.05);



  const cameraKeyboardTarget = keyboardOpen ? 1 : 0;

  if (Math.abs(cameraKeyboardTarget - keyboardCameraProgress) > 0.001) {

    const ease = 1 - Math.exp(-dt * 4.5);

    keyboardCameraProgress += (cameraKeyboardTarget - keyboardCameraProgress) * ease;

    if (Math.abs(cameraKeyboardTarget - keyboardCameraProgress) < 0.001) {

      keyboardCameraProgress = cameraKeyboardTarget;

    }

    applyFixedCamera(parseFloat(inpCamY.value), parseFloat(inpCamZ.value));

  }



  if (mixer) {

    mixer.update(dt);

    currentLookAtWeight += (targetLookAtWeight - currentLookAtWeight) * 0.08;

    applyProceduralLife(currentLookAtWeight, dt);

  }



  const goalBlush = forcedBlushOverride >= 0 ? forcedBlushOverride : targetBlush;

  currentBlush += (goalBlush - currentBlush) * 0.12;



  if (meshObj) {

    const circles = getScreenHitCircles();

    updateCheekBlushVisual(circles, currentBlush);

    if (showHitboxes && !draggingZone) renderHitboxZones(circles);

  }



  if (morphInfluences && morphDict) {

    const blinkIdx = morphDict['まばたき'];

    const isSmileOpenEyeExpr = ['smile', 'happy', 'gentle'].includes(currentEmotionMode);
    const isEyeClosedExpr = !isSmileOpenEyeExpr && ((targetMorphs['笑い'] || 0) > 0.6 || (targetMorphs['にっこり'] || 0) > 0.6 || (targetMorphs['まばたき'] || 0) > 0.6);

    if (blinkIdx !== undefined) {

      if (isEyeClosedExpr) {

        morphInfluences[blinkIdx] += (Math.min(targetMorphs['まばたき'] || 0, 0.12) - morphInfluences[blinkIdx]) * 0.2;

      } else {

        blinkTimer -= dt;

        if (blinkTimer <= 0 && blinkPhase === 0) blinkPhase = 0.01;

        if (blinkPhase > 0) {

          blinkPhase += dt * 8.5;

          const val = Math.min(0.92, Math.sin(Math.min(blinkPhase, Math.PI)));

          morphInfluences[blinkIdx] = val;

          if (blinkPhase >= Math.PI) {

            blinkPhase = 0;

            morphInfluences[blinkIdx] = 0;

            if (!doubleBlinkQueued && Math.random() < 0.22) {

              doubleBlinkQueued = true;

              blinkTimer = 0.14;

            } else {

              doubleBlinkQueued = false;

              blinkTimer = 2.4 + Math.random() * 3.8;

            }

          }

        }

      }

    }



    const vowelKeys = ['あ', 'い', 'う', 'え', 'お'];

    const t = performance.now() * 0.016;
    const fishMouthOpen = updateFishVoiceLipSync();
    const fishAudioPlaying = Boolean(fishVoiceAudio && !fishVoiceAudio.paused);

    vowelKeys.forEach(vk => {

      const idx = morphDict[vk];

      if (idx === undefined) return;

      const presetVal = targetMorphs[vk] || 0;

      let goal = presetVal;
      if (fishAudioPlaying) {
        const vowelScale = vk === 'あ' ? 1 : vk === 'い' ? 0.42 : vk === 'う' ? 0.3 : vk === 'え' ? 0.55 : 0.62;
        goal = Math.max(presetVal, fishMouthOpen * vowelScale);
      } else if (isSpeaking) {

        if (vk === 'あ') goal = Math.max(presetVal, Math.max(0, Math.sin(t) * 0.52 + Math.sin(t * 2.3) * 0.22));

        else if (vk === 'お') goal = Math.max(presetVal, Math.max(0, Math.cos(t * 1.4) * 0.30));

        else if (vk === 'う') goal = Math.max(presetVal, Math.max(0, Math.cos(t * 1.4) * 0.16));

      }

      morphInfluences[idx] += (goal - morphInfluences[idx]) * 0.35;

      if (!isSpeaking && presetVal === 0 && morphInfluences[idx] < 0.005) {

        morphInfluences[idx] = 0;

      }

    });



    Object.entries(targetMorphs).forEach(([k, targetVal]) => {

      if (k === 'まばたき' || vowelKeys.includes(k)) return;

      const idx = morphDict[k];

      if (idx !== undefined) {

        morphInfluences[idx] += (targetVal - morphInfluences[idx]) * 0.14;

      }

    });

  }



  renderer.render(scene, camera);

})();



const ro = new ResizeObserver(() => {

  const w = container.clientWidth;

  const h = Math.max(1, container.clientHeight);

  camera.aspect = w / h;

  camera.updateProjectionMatrix();

  renderer.setSize(w, h);

});

ro.observe(container);

</script>

</body>

</html>'''



bg_css = f"url('{bg_path}')" if bg_path else "linear-gradient(180deg, #1b2030 0%, #2b3248 100%)"

html = (

    html.replace("__BG_IMAGE_DIRECTORY__", bg_image_directory)
        .replace("__BG_AVAILABLE_BASES__", json.dumps(bg_available_bases, ensure_ascii=False))
        .replace("__MODEL__", json.dumps(model_file))

        .replace("__MOTIONS__", json.dumps(motions))

        .replace("__SETTINGS__", json.dumps(saved_settings))

        .replace("__VIEW_SETTINGS__", json.dumps(saved_view_settings))

        .replace("__MEMORIES__", json.dumps(saved_memories, ensure_ascii=False))
        .replace("__CHAT_LOGS__", json.dumps(saved_chat_logs[-1000:], ensure_ascii=False))
        .replace("__RESEARCH_DOCS__", json.dumps(saved_research_docs, ensure_ascii=False))
        .replace("__BG_CSS__", bg_css)

        .replace("__SERVER_KEY_COUNT__", str(len(SERVER_API_KEYS)))

)



def sync_root_index(current_html):
    root_index = os.path.join(ROOT_DIR, "index.html")
    if not os.path.exists(root_index):
        return

    backup_path = os.path.join(ROOT_DIR, "index_backup.html")
    if not os.path.exists(backup_path):
        shutil.copy2(root_index, backup_path)

    model_file_path = os.path.join(MODEL_DIR, model_file)
    root_model = os.path.relpath(model_file_path, ROOT_DIR).replace(os.sep, "/")
    root_html = current_html.replace(
        f"const MODEL_FILE = {json.dumps(model_file)};",
        f"const MODEL_FILE = {json.dumps(root_model)};",
        1
    )

    # Rebase the same physical backgrounds folder from ROOT_DIR (index.html).
    root_background_dir = os.path.relpath(background_asset_directory, ROOT_DIR).replace(os.sep, "/")
    root_background_dir = f"./{root_background_dir.strip('./')}/" if root_background_dir != "." else "./backgrounds/"
    root_html = root_html.replace(
        f"const BG_IMAGE_DIRECTORY = {json.dumps(bg_image_directory)};",
        f"const BG_IMAGE_DIRECTORY = {json.dumps(root_background_dir)};",
        1
    )

    # /api/* and save endpoints intentionally remain origin-root absolute paths;
    # they therefore resolve identically from /model/app.html and /index.html.
    selected_bg_path = root_bg_path if os.path.exists(root_bg_path) else model_bg_path
    if os.path.exists(selected_bg_path):
        root_bg_relative = os.path.relpath(selected_bg_path, ROOT_DIR).replace(os.sep, "/")
        root_bg_url = root_bg_relative if root_bg_relative.startswith(("./", "../")) else f"./{root_bg_relative}"
        root_bg_css = f"url('{root_bg_url}')"
        root_html = root_html.replace(
            f"background-image: {bg_css};",
            f"background-image: {root_bg_css};",
            1
        )

    root_html = root_html.replace('href="../joint-tuner.html"', 'href="./joint-tuner.html"')

    with open(root_index, "w", encoding="utf-8") as f:
        f.write(root_html)



with open(os.path.join(MODEL_DIR, "app.html"), "w", encoding="utf-8") as f:

    f.write(html)

sync_root_index(html)



def atomic_write_json(path, data):
    """Write JSON to a sibling temporary file, then atomically replace the target."""
    absolute_path = os.path.abspath(path)
    directory = os.path.dirname(absolute_path)
    os.makedirs(directory, exist_ok=True)
    fd, temporary_path = tempfile.mkstemp(
        prefix=f".{os.path.basename(absolute_path)}.",
        suffix=".tmp",
        dir=directory
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as temporary_file:
            json.dump(data, temporary_file, ensure_ascii=False, indent=2)
            temporary_file.flush()
            os.fsync(temporary_file.fileno())
        os.replace(temporary_path, absolute_path)
    except BaseException:
        try:
            os.unlink(temporary_path)
        except OSError:
            pass
        raise


class RequestBodyError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


class AppHandler(SimpleHTTPRequestHandler):
    def _send_json(self, status, payload):
        encoded = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)

    def _send_ok(self):
        # Keep the existing plain-text success body for endpoint compatibility.
        self.send_response(200)
        self.send_header("Content-Length", "2")
        self.end_headers()
        self.wfile.write(b"OK")

    def _read_json_body(self, max_bytes):
        raw_length = self.headers.get("Content-Length")
        if raw_length is None:
            raise RequestBodyError(411, "Content-Length is required")
        try:
            length = int(raw_length)
        except (TypeError, ValueError):
            raise RequestBodyError(400, "Invalid Content-Length")
        if length <= 0:
            raise RequestBodyError(400, "Request body is empty")
        if length > max_bytes:
            raise RequestBodyError(413, "Request body is too large")
        raw = self.rfile.read(length)
        if len(raw) != length:
            raise RequestBodyError(400, "Incomplete request body")
        try:
            return json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as ex:
            raise RequestBodyError(400, f"Invalid JSON: {ex}")

    def _read_json_or_respond(self, max_bytes):
        try:
            return self._read_json_body(max_bytes)
        except RequestBodyError as ex:
            self._send_json(ex.status, {"error": str(ex), "status": ex.status})
            return ex

    def do_POST(self):
        if self.path in ("/save_settings", "/save_all_settings"):
            body = self._read_json_or_respond(512 * 1024)
            if isinstance(body, RequestBodyError):
                return
            if not isinstance(body, dict):
                self._send_json(400, {"error": "Expected a JSON object", "status": 400})
                return

            if "motions" in body:

                with open(os.path.join(MODEL_DIR, "motion_settings.json"), "w", encoding="utf-8") as f:

                    json.dump(body["motions"], f, ensure_ascii=False, indent=2)

            else:

                with open(os.path.join(MODEL_DIR, "motion_settings.json"), "w", encoding="utf-8") as f:

                    json.dump(body, f, ensure_ascii=False, indent=2)

            if "view" in body:

                with open(os.path.join(MODEL_DIR, "app_settings.json"), "w", encoding="utf-8") as f:

                    json.dump(body["view"], f, ensure_ascii=False, indent=2)

            self._send_ok()

        elif self.path == "/save_chat_logs":
            body = self._read_json_or_respond(8 * 1024 * 1024)
            if isinstance(body, RequestBodyError):
                return

            if not isinstance(body, list):
                self._send_json(400, {"error": "Expected a JSON array", "status": 400})
                return

            try:
                atomic_write_json(CHAT_LOG_PATH, body[-1000:])
            except OSError as ex:
                self._send_json(500, {"error": f"Could not save chat logs: {ex}", "status": 500})
                return

            self._send_ok()

        elif self.path == "/save_memories":
            body = self._read_json_or_respond(2 * 1024 * 1024)
            if isinstance(body, RequestBodyError):
                return
            if not isinstance(body, list):
                self._send_json(400, {"error": "Expected a JSON array", "status": 400})
                return
            try:
                atomic_write_json(os.path.join(MODEL_DIR, "memories.json"), body)
            except OSError as ex:
                self._send_json(500, {"error": f"Could not save memories: {ex}", "status": 500})
                return
            self._send_ok()
        elif self.path == "/save_docs":
            body = self._read_json_or_respond(2 * 1024 * 1024)
            if isinstance(body, RequestBodyError):
                return
            if not isinstance(body, list):
                self._send_json(400, {"error": "Expected a JSON array", "status": 400})
                return
            docs = [
                item for item in body
                if isinstance(item, dict) and item.get("id") and item.get("title")
            ][-200:]
            try:
                atomic_write_json(os.path.join(MODEL_DIR, "docs.json"), docs)
            except OSError as ex:
                self._send_json(500, {"error": f"Could not save documents: {ex}", "status": 500})
                return
            self._send_ok()
        elif self.path == "/api/exa_search":
            try:
                length = int(self.headers.get("Content-Length", 0))
                if length <= 0 or length > 16384:
                    raise ValueError("Invalid request size")
                body = json.loads(self.rfile.read(length).decode("utf-8"))
                query = str(body.get("query", "")).strip() if isinstance(body, dict) else ""
                if not query or len(query) > 500:
                    raise ValueError("Search query must be between 1 and 500 characters")
                provided_api_key = body.get("apiKey", "") if isinstance(body, dict) else ""
                request_api_key = provided_api_key.strip() if isinstance(provided_api_key, str) else ""
                request_api_key = request_api_key or EXA_API_KEY
            except (ValueError, json.JSONDecodeError, UnicodeDecodeError) as ex:
                self.send_response(400)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.end_headers()
                self.wfile.write(json.dumps({"error": str(ex), "status": 400}).encode("utf-8"))
                return

            if not request_api_key:
                self.send_response(503)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.end_headers()
                self.wfile.write(json.dumps({
                    "error": "Exa API key is not configured",
                    "status": 503
                }).encode("utf-8"))
                return

            exa_payload = json.dumps({
                "query": query,
                "type": "lite",
                "numResults": 5,
                "contents": {
                    "text": {"maxCharacters": 1200},
                    "highlights": True
                }
            }).encode("utf-8")
            exa_request = urllib.request.Request(
                "https://api.exa.ai/search",
                data=exa_payload,
                headers={
                    "Content-Type": "application/json",
                    "x-api-key": request_api_key
                },
                method="POST"
            )
            try:
                with urllib.request.urlopen(exa_request, timeout=20) as response:
                    exa_data = json.loads(response.read().decode("utf-8"))
                results = []
                raw_results = exa_data.get("results", []) if isinstance(exa_data, dict) else []
                for result in (raw_results[:5] if isinstance(raw_results, list) else []):
                    if not isinstance(result, dict):
                        continue
                    url = str(result.get("url", "")).strip()
                    if not url.startswith(("https://", "http://")):
                        continue
                    highlights = result.get("highlights")
                    if isinstance(highlights, list):
                        excerpt = " ".join(str(part).strip() for part in highlights if part)
                    else:
                        excerpt = str(result.get("text", "")).strip()
                    if not excerpt:
                        excerpt = str(result.get("text", "")).strip()
                    results.append({
                        "title": str(result.get("title") or url).strip()[:160],
                        "url": url[:2000],
                        "excerpt": " ".join(excerpt.split())[:900]
                    })
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.end_headers()
                self.wfile.write(json.dumps({"results": results}, ensure_ascii=False).encode("utf-8"))
            except Exception as ex:
                error_status = getattr(ex, "code", None)
                detail = str(ex)
                if isinstance(ex, urllib.error.HTTPError):
                    try:
                        error_body = ex.read().decode("utf-8", errors="replace")
                        parsed_error = json.loads(error_body)
                        detail = parsed_error.get("error", {}).get("message", detail)
                    except (OSError, json.JSONDecodeError, AttributeError):
                        pass
                status = error_status if isinstance(error_status, int) else 502
                print(f"Exa search failed HTTP {status}: {detail}", flush=True)
                self.send_response(status)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.end_headers()
                self.wfile.write(json.dumps({
                    "error": detail[:500],
                    "status": status
                }, ensure_ascii=False).encode("utf-8"))
        elif self.path == "/api/fish_tts":
            try:
                length = int(self.headers.get("Content-Length", 0))
                if length <= 0 or length > 65536:
                    raise ValueError("Invalid request size")
                body = json.loads(self.rfile.read(length).decode("utf-8"))
                if not isinstance(body, dict):
                    raise ValueError("Expected a JSON object")
                text = str(body.get("text", "")).strip()
                if not text or len(text) > 5000:
                    raise ValueError("Text must be between 1 and 5000 characters")
                provided_api_key = body.get("apiKey", "")
                request_api_key = provided_api_key.strip() if isinstance(provided_api_key, str) else ""
                request_api_key = request_api_key or FISH_API_KEY
                reference_id = str(body.get("reference_id") or "").strip() or "578705f053aa49e992f1d5247433db2f"
                if len(reference_id) > 256:
                    raise ValueError("reference_id is too long")
                provided_model = body.get("model", "")
                if not isinstance(provided_model, str):
                    raise ValueError("model must be a string")
                model_name = provided_model.strip() or "s2.1-pro-free"
                if len(model_name) > 128 or "\r" in model_name or "\n" in model_name:
                    raise ValueError("model is invalid")
                prosody = body.get("prosody", {})
                if not isinstance(prosody, dict):
                    raise ValueError("prosody must be an object")
                speed = prosody.get("speed", 1.05)
                if isinstance(speed, bool) or not isinstance(speed, (int, float)) or not 0.85 <= speed <= 1.2:
                    raise ValueError("prosody.speed must be between 0.85 and 1.2")
            except (ValueError, json.JSONDecodeError, UnicodeDecodeError) as ex:
                self.send_response(400)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.end_headers()
                self.wfile.write(json.dumps({"error": str(ex), "status": 400}).encode("utf-8"))
                return

            if not request_api_key:
                self.send_response(503)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.end_headers()
                self.wfile.write(json.dumps({
                    "error": "Fish Audio API key is not configured",
                    "status": 503
                }).encode("utf-8"))
                return

            fish_payload = json.dumps({
                "text": text,
                "reference_id": reference_id,
                "format": "mp3",
                "prosody": {"speed": speed}
            }).encode("utf-8")
            fish_request = urllib.request.Request(
                "https://api.fish.audio/v1/tts",
                data=fish_payload,
                headers={
                    "Authorization": f"Bearer {request_api_key}",
                    "Content-Type": "application/json",
                    "model": model_name
                },
                method="POST"
            )
            try:
                with urllib.request.urlopen(fish_request, timeout=45) as response:
                    audio_data = response.read()
                if not audio_data:
                    raise ValueError("Fish Audio returned an empty audio response")
                self.send_response(200)
                self.send_header("Content-Type", "audio/mpeg")
                self.send_header("Content-Length", str(len(audio_data)))
                self.end_headers()
                self.wfile.write(audio_data)
            except Exception as ex:
                error_status = getattr(ex, "code", None)
                detail = str(ex)
                if isinstance(ex, urllib.error.HTTPError):
                    try:
                        error_body = ex.read().decode("utf-8", errors="replace")
                        parsed_error = json.loads(error_body)
                        detail = parsed_error.get("message") or parsed_error.get("error", {}).get("message") or detail
                    except (OSError, json.JSONDecodeError, AttributeError, TypeError):
                        pass
                status = error_status if isinstance(error_status, int) else 502
                print(f"Fish Audio TTS failed HTTP {status}: {detail}", flush=True)
                self.send_response(status)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.end_headers()
                self.wfile.write(json.dumps({
                    "error": str(detail)[:500],
                    "status": status
                }, ensure_ascii=False).encode("utf-8"))
        elif self.path == "/api/gemini":
            body = self._read_json_or_respond(12 * 1024 * 1024)
            if isinstance(body, RequestBodyError):
                return
            if not isinstance(body, dict):
                self._send_json(400, {"error": "Expected a JSON object", "status": 400})
                return
            if not SERVER_API_KEYS:
                self._send_json(503, {"error": "no server api key", "status": 503})
                return

            model_name = body.get("model", "gemini-3.1-flash-lite")
            if not isinstance(model_name, str) or not model_name.strip() or len(model_name) > 128:
                self._send_json(400, {"error": "Invalid model name", "status": 400})
                return

            contents_data = body.get("contents")

            if not contents_data:
                prompt_text = body.get("prompt", "")
                contents_data = [{"role": "user", "parts": [{"text": str(prompt_text)}]}]
            if not isinstance(contents_data, list):
                self._send_json(400, {"error": "contents must be an array", "status": 400})
                return
            search_mode = bool(body.get("search"))
            agent_mode = body.get("agentMode") in ("organize", "brainstorm")
            has_image_attachment = any(
                isinstance(content, dict) and isinstance(content.get("parts"), list) and any(
                    isinstance(part, dict) and isinstance(part.get("inlineData") or part.get("inline_data"), dict)
                    for part in content.get("parts", [])
                )
                for content in contents_data
            )
            upstream_timeout = 25 if search_mode or agent_mode or has_image_attachment else 15
            generation_config = {
                "temperature": 0.35 if search_mode else 0.95,
                "maxOutputTokens": 1400 if search_mode else 1200 if agent_mode else 180,
                "thinkingConfig": {"thinkingBudget": 0},
                "responseMimeType": "application/json"
            }
            payload_data = {
                "contents": contents_data,
                "generationConfig": generation_config
            }
            payload = json.dumps(payload_data).encode("utf-8")

            last_err = None
            last_status = None

            for k in SERVER_API_KEYS:

                api_url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={k}"

                req = urllib.request.Request(api_url, data=payload, headers={"Content-Type": "application/json"}, method="POST")

                try:

                    with urllib.request.urlopen(req, timeout=upstream_timeout) as resp:
                        res_data = json.loads(resp.read().decode("utf-8"))
                        candidates = res_data.get("candidates")
                        candidate = candidates[0] if isinstance(candidates, list) and candidates and isinstance(candidates[0], dict) else {}
                        content = candidate.get("content")
                        parts = content.get("parts", []) if isinstance(content, dict) else []
                        if not isinstance(parts, list):
                            parts = []
                        text_out = "\n".join(
                            str(part.get("text", ""))
                            for part in parts
                            if isinstance(part, dict) and part.get("text")
                        )

                        self.send_response(200)

                        self.send_header("Content-Type", "application/json; charset=utf-8")

                        self.end_headers()

                        self.wfile.write(json.dumps({
                            "text": text_out,
                            "groundingMetadata": candidate.get("groundingMetadata") or res_data.get("groundingMetadata")
                        }, ensure_ascii=False).encode("utf-8"))

                        return

                except Exception as ex:
                    error_status = getattr(ex, "code", None)
                    is_timeout = (
                        isinstance(ex, (TimeoutError, socket.timeout))
                        or isinstance(getattr(ex, "reason", None), (TimeoutError, socket.timeout))
                    )
                    if isinstance(error_status, int) and 400 <= error_status <= 599:
                        last_status = error_status
                    elif is_timeout:
                        last_status = 504
                    else:
                        last_status = 502

                    detail = str(ex) or ex.__class__.__name__
                    if isinstance(ex, urllib.error.HTTPError):
                        try:
                            error_body = ex.read().decode("utf-8", errors="replace")
                            parsed_error = json.loads(error_body)
                            api_error = parsed_error.get("error", {})
                            if isinstance(api_error, dict):
                                detail = str(api_error.get("message") or detail)
                            elif api_error:
                                detail = str(api_error)
                        except (OSError, json.JSONDecodeError, AttributeError, TypeError):
                            pass

                    status_text = f" HTTP {last_status}"
                    print(f"Gemini {'search' if search_mode else 'chat'} request failed{status_text}: {detail}", flush=True)
                    last_err = RuntimeError(f"HTTP {last_status}: {detail}")

            response_status = last_status if isinstance(last_status, int) and 400 <= last_status <= 599 else 502
            error_message = str(last_err) if last_err is not None else "Gemini request failed without an upstream response"
            self._send_json(response_status, {
                "error": error_message,
                "status": response_status
            })

        else:

            self.send_response(404)

            self.end_headers()



APP_HOST = os.environ.get("APP_HOST", "127.0.0.1").strip() or "127.0.0.1"
try:
    APP_PORT = int(os.environ.get("APP_PORT", "8091"))
except ValueError:
    raise SystemExit("APP_PORT は1〜65535の整数で指定してください")
if not 1 <= APP_PORT <= 65535:
    raise SystemExit("APP_PORT は1〜65535の整数で指定してください")

print(f"app.html を生成しました！ http://127.0.0.1:{APP_PORT}/model/app.html")
threading.Timer(
    1.0,
    lambda: webbrowser.open(f"http://127.0.0.1:{APP_PORT}/model/app.html")
).start()

os.chdir(ROOT_DIR)
http_server = HTTPServer((APP_HOST, APP_PORT), AppHandler)
print(f"HTTPサーバー待受中: {APP_HOST}:{APP_PORT}", flush=True)
http_server.serve_forever()
