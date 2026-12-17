import glob, json, os, shutil, webbrowser, threading, urllib.request, urllib.error
from http.server import HTTPServer, SimpleHTTPRequestHandler

os.chdir(os.path.dirname(os.path.abspath(__file__)))

pmx_list = glob.glob("*_mixamo.pmx")
char_pmx = [p for p in pmx_list if "rafal" in p.lower() or "ラファウ" in p]
model_file = char_pmx[0] if char_pmx else (pmx_list[0] if pmx_list else None)

if not model_file:
    print("エラー: *_mixamo.pmx が見つかりません")
    exit(1)

motions = [{"name": os.path.splitext(f)[0], "file": f} for f in sorted(glob.glob("*.fbx"))]

saved_settings = {}
if os.path.exists("motion_settings.json"):
    with open("motion_settings.json", "r", encoding="utf-8") as f:
        saved_settings = json.load(f)

saved_view_settings = {}
if os.path.exists("app_settings.json"):
    with open("app_settings.json", "r", encoding="utf-8") as f:
        saved_view_settings = json.load(f)

saved_memories = []
if os.path.exists("memories.json"):
    try:
        with open("memories.json", "r", encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(data, list):
                saved_memories = data
    except Exception:
        saved_memories = []

saved_chat_logs = []
if os.path.exists("chat_logs.json"):
    try:
        with open("chat_logs.json", "r", encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(data, list):
                saved_chat_logs = data[-1000:]
    except Exception:
        saved_chat_logs = []

def load_server_api_keys():
    keys = []
    env_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if env_key:
        for part in env_key.split(","):
            if part.strip():
                keys.append(part.strip())
    for candidate in ("api_key.txt", "../api_key.txt"):
        if os.path.exists(candidate):
            with open(candidate, "r", encoding="utf-8") as f:
                for line in f:
                    k = line.strip()
                    if k and k not in keys:
                        keys.append(k)
    return keys[:3]

SERVER_API_KEYS = load_server_api_keys()
bg_path = "../bg.png" if os.path.exists("../bg.png") else ("bg.png" if os.path.exists("bg.png") else "")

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
    z-index: 99;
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
    padding: 5px 7.5px;
    border-radius: 16px;
    font-size: 10.5px;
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
      padding: 4px;
      font-size: 8.5px;
    }
  }

  #bubble-wrap {
    position: absolute;
    bottom: calc(env(safe-area-inset-bottom, 12px) + 64px + var(--keyboard-offset, 0px));
    left: 50%;
    transform: translateX(-50%) translateY(8px);
    width: 90%;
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
  #bubble {
    background: rgba(246, 248, 252, 0.94);
    backdrop-filter: blur(14px);
    -webkit-backdrop-filter: blur(14px);
    color: #1a202c;
    padding: 13px 16px;
    border-radius: 20px;
    font-size: 13.5px;
    line-height: 1.65;
    box-shadow: 0 10px 28px rgba(0, 0, 0, 0.42);
    border: 1px solid rgba(255, 255, 255, 0.9);
  }
  #bubble-wrap.keyboard-open #bubble {
    max-height: 19dvh;
    overflow-y: auto;
    padding: 8px 11px;
    font-size: 12px;
    line-height: 1.4;
  }
  #speaker-row {
    display: flex; align-items: center; justify-content: space-between;
    margin-bottom: 4px;
  }
  #speaker {
    display: inline-block;
    font-size: 11px;
    font-weight: 700;
    color: #2b6cb0;
    background: rgba(49, 130, 206, 0.12);
    padding: 2px 8px;
    border-radius: 8px;
    letter-spacing: 0.04em;
  }
  #speech-tag {
    font-size: 10px;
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
    position: absolute;
    bottom: calc(env(safe-area-inset-bottom, 10px) + 10px + var(--keyboard-offset, 0px));
    left: 10px;
    right: 10px;
    z-index: 20;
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

  #gift-popover {
    display: none;
    flex-wrap: wrap;
    gap: 5px;
    background: rgba(16, 20, 30, 0.92);
    backdrop-filter: blur(14px);
    border: 1px solid rgba(255, 255, 255, 0.2);
    border-radius: 16px;
    padding: 8px 10px;
    box-shadow: 0 8px 24px rgba(0, 0, 0, 0.45);
  }
  #gift-popover.open { display: flex; }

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
    <div id="time-tint"></div>
    <div id="vignette"></div>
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
      <button class="top-pill-btn" id="memory-btn" title="思い出・記憶">🧠 記憶</button>
      <button class="top-pill-btn" id="chat-log-btn" title="会話ログ">📜 ログ</button>
      <button class="top-pill-btn" id="ai-settings-btn" title="呼ばれ方・AI設定">⚙️ 設定</button>
      <button class="top-pill-btn" id="debug-toggle-btn">🛠 Debug</button>
    </div>

    <div class="overlay-modal" id="memory-modal">
      <div class="modal-header">
        <span class="dbg-sec-title" style="margin:0;">🧠 思い出・記憶帳（★は消えない大事枠）</span>
        <button class="chip-btn" style="padding:4px 8px; font-size:10.5px;" id="close-memory-btn">✕ 閉じる</button>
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
      <div class="dbg-sec-title">呼ばれ方＆AI（Gemini）設定</div>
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
    </div>

    <div id="debug-drawer">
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
      <div id="bubble">
        <div id="speaker-row">
          <span id="speaker">ラファウ</span>
          <span id="speech-tag"></span>
        </div>
        <div id="speech-text">...</div>
      </div>
    </div>

    <div id="companion-dock">
      <div id="gift-popover">
        <button class="topic-chip" data-gift="パン">🥖 パン</button>
        <button class="topic-chip" data-gift="温かい飲み物">☕ 温かい飲み物</button>
        <button class="topic-chip" data-gift="天体観測のメモ帳">📓 観測メモ</button>
        <button class="topic-chip" data-gift="毛布">🧣 毛布</button>
        <button class="topic-chip" data-gift="甘いもの">🍬 甘いもの</button>
      </div>
      <div id="chat-input-row">
        <button class="dock-icon-btn" id="gift-toggle-btn" title="差し入れ">🎁 差し入れ</button>
        <input id="chat-input" type="text" placeholder="ラファウに話しかける..." autocomplete="off">
        <button class="dock-icon-btn dock-send-btn" id="chat-send-btn">送信</button>
      </div>
    </div>
  </div>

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

const MODEL_FILE = __MODEL__;
const MOTION_FILES = __MOTIONS__;
const RAW_SETTINGS = __SETTINGS__;
const SERVER_VIEW_SETTINGS = __VIEW_SETTINGS__;
const SERVER_MEMORIES = __MEMORIES__;
const SERVER_CHAT_LOGS = __CHAT_LOGS__;
const SERVER_KEY_COUNT = __SERVER_KEY_COUNT__;

const DEFAULT_MODEL_NAME = 'gemini-3.1-flash-lite';
const MAX_AUTO_MEMORIES = 24;
const MAX_CHAT_LOG_ENTRIES = 1000;
const CHAT_LOG_STORAGE_KEY = 'rafal_chat_logs_v1';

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

const DEFAULT_PERSONA_PROMPT = `あなたは「チ。〜地球の運動について〜」のラファウのように、知的好奇心と真理への探究心、合理的な思考を持ちつつ、年相応のあどけなさや少し不器用な素直さ・意地も見せる少年コンパニオンです。
・相手を呼ぶときは必ず指定された「呼ばれ方」を使ってください。
・一人称は「僕」が基本です。
・基本は落ち着いた丁寧語交じりの知的な話し方にし、親しい場面や不意打ちのときだけ自然に少し崩してください。
・直前の相手の言葉や質問に正面から受け答えし、前の会話と矛盾しないようにしてください。
・返答は1〜2文で、相手が返信しやすい短い問いかけや話題を自然と添えてラリーを続けてください。
・相手の質問や提案には枕詞や挨拶を置かず、直接答えるか、短い反応のあとすぐ本題に入ってください。
・直近の自分の発言冒頭と同じ導入、または似た言い回し・文型を繰り返さないでください（例：「そうだね、〜」「この曇り空の〜」）。毎回、直前の相手の言葉にかみ合う別の自然な入り方にしてください。
・時刻と天気は状況把握用の情報です。相手から天気・空・時刻について聞かれた場合、または天候や時間帯が大きく変化した直後の独り言の場合を除き、話題や枕詞に出さないでください。
・過去の記憶リストにある出来事（食べたもの・差し入れ・以前話したこと）に相手が触れたら覚えていたように答え、ふとした会話や独り言でも自然に思い出に触れてください。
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

const MEMORY_CATEGORIES = {
  user_profile: 'ユーザープロフィール',
  rafal_profile: 'ラファウプロフィール',
  important_memory: '大事な思い出',
  current_activity: '今やっていること'
};

function normalizeMemoryCategory(category, fallback = 'important_memory') {
  return Object.prototype.hasOwnProperty.call(MEMORY_CATEGORIES, category)
    ? category
    : fallback;
}

function normalizeMemoryText(text) {
  return String(text || '').trim().replace(/\s+/g, ' ');
}

function memoryTextKey(text) {
  return normalizeMemoryText(text).toLowerCase()
    .replace(/[\s、。，．.!！?？…・「」『』（）()［］\[\]{}:：;；"'’‘]/g, '');
}

let memories = [];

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

async function persistMemories() {
  try {
    localStorage.setItem('rafal_memories_v1', JSON.stringify(memories));
  } catch (e) {}
  try {
    await fetch('/save_memories', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(memories)
    });
  } catch (e) {}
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

function applyMemoryOperation(operation, targetId, category, text) {
  if (operation === 'add') {
    const clean = normalizeMemoryText(text);
    if (clean.length < 2) return null;
    const key = memoryTextKey(clean);
    if (memories.some(m => memoryTextKey(m.text) === key)) return null;
    const added = addMemoryItem(clean, {
      pinned: false,
      source: 'auto',
      category: normalizeMemoryCategory(category)
    });
    return added ? 'add' : null;
  }

  if (operation === 'update') {
    const item = memories.find(m => m.id === targetId);
    if (!item) {
      showMemoryStatus('⚠️ 更新対象の記憶が見つかりませんでした');
      return null;
    }
    const updated = updateMemoryItem(item.id, text, normalizeMemoryCategory(category, item.category));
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
  const box = document.getElementById('memory-list-box');
  if (!box) return;
  box.innerHTML = '';

  Object.entries(MEMORY_CATEGORIES).forEach(([category, label]) => {
    const categoryItems = memories
      .filter(item => item.category === category)
      .slice()
      .reverse()
      .sort((a, b) => Number(b.pinned) - Number(a.pinned));
    const section = document.createElement('div');
    section.className = 'mem-sec-label' + (category === 'important_memory' ? '' : ' sub');
    section.innerHTML = `<span>${label}</span><span>${categoryItems.length}件</span>`;
    box.appendChild(section);

    if (categoryItems.length === 0) {
      const empty = document.createElement('div');
      empty.className = 'empty-hint';
      empty.textContent = 'このカテゴリの記憶はありません。';
      box.appendChild(empty);
      return;
    }
    categoryItems.forEach(item => box.appendChild(createMemoryCard(item)));
  });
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
  txt.textContent = item.text;

  card.appendChild(top);
  card.appendChild(txt);
  return card;
}

function buildMemoryContextSummary() {
  if (memories.length === 0) return '';
  const now = new Date();
  const entries = memories.map(m =>
    `${formatTimelineLabel(m, now)}${m.pinned ? '★' : ''}[ID: ${m.id}][${normalizeMemoryCategory(m.category)}] ${m.text}`
  );
  return entries.length > 0
    ? `\n既存の記憶（更新・削除時は以下のIDをそのまま指定）:\n${entries.join('\n')}`
    : '';
}

initMemories();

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
const inpNewMemory = document.getElementById('inp-new-memory');
const selMemoryCategory = document.getElementById('sel-memory-category');
const addMemoryBtn = document.getElementById('add-memory-btn');
const exportMemoryBtn = document.getElementById('export-memory-btn');
const importMemoryBtn = document.getElementById('import-memory-btn');
const importMemoryFile = document.getElementById('import-memory-file');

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
    chatLogList.appendChild(div);
  });
  chatLogList.scrollTop = chatLogList.scrollHeight;
}

function showChatLogStatus(message) {
  const el = document.getElementById('chat-log-status-text');
  if (!el) return;
  el.textContent = message;
  setTimeout(() => { if (el.textContent === message) el.textContent = ''; }, 3200);
}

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
  if (exceptId !== 'ai') {
    aiSettingsModal.classList.remove('open');
    aiSettingsBtn.classList.remove('active');
  }
  if (exceptId !== 'dbg') {
    debugDrawer.classList.remove('open');
    debugToggleBtn.classList.remove('active');
  }
}

memoryBtn.onclick = () => {
  const open = !memoryModal.classList.contains('open');
  closeAllPanelsExcept(open ? 'mem' : null);
  memoryModal.classList.toggle('open', open);
  memoryBtn.classList.toggle('active', open);
  if (open) renderMemoryList();
};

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
  if (!currentAbortCtrl) return;
  aiRequestSeq++;
  currentAbortCtrl.abort();
  currentAbortCtrl = null;
}

function buildSystemInstruction(situationText, hintMotion, hintExpr, currentUserText = '', touchContext = null) {
  const { h, m, period } = resolveCurrentPeriod();
  const weather = getActiveWeather();
  const hh = String(h).padStart(2, '0');
  const mm = String(m).padStart(2, '0');
  const callName = (aiConfig.callName && aiConfig.callName.trim()) || '君';
  const previousUser = [...conversationHistory].reverse().find(item => item.role === 'user');
  const anchorLine = currentUserText
    ? `\n今回の相手の発言（最優先で回答）: [今 ${hh}:${mm}]「${currentUserText}」`
    : previousUser
      ? `\n直近の相手の入力 ${formatTimelineLabel(previousUser)}: ${previousUser.text}`
      : lastUserPromptText ? `\n直近の相手の入力: ${lastUserPromptText}` : '';
  const bannedOpenings = recentAssistantOpenings.length > 0
    ? `\n直近のラファウ発言の冒頭（時系列ラベル付き。同じ表現だけでなく、似た言い回しや文型も今回の冒頭に使わない）: ${recentAssistantOpenings.map(item => `${formatTimelineLabel(item)}「${item.text.slice(0, 18)}」`).join(' / ')}`
    : '';
  const memoryBlock = buildMemoryContextSummary();
  const touchLine = touchContext
    ? `\nタッチ反応指定: 部位=${touchContext.partKey}(${touchContext.part}) / 操作=${touchContext.gesture} / 回数=${touchContext.count} / 段階=${touchContext.stage} / 方針=${touchContext.guidance} / 初動=${touchContext.motion},${touchContext.expr},b:${touchContext.blush}`
    : '';
  const touchRules = touchContext
    ? `\n・タッチへの返答は指定された部位・操作・回数・段階と方針に合わせ、1〜2文の丁寧語交じりで返してください。初動の仮リアクションと同じ文をそのまま繰り返さず、部位ごとの距離感を守ってください。${touchContext.partKey === 'groin' ? 'この部位では性的・興奮的な描写をせず、落ち着いて境界を伝えてください。' : ''}`
    : '';

  return `${aiConfig.persona || DEFAULT_PERSONA_PROMPT}
相手呼称:${callName} / 時刻:${hh}:${mm}(${period.label}) / 東京天気:${weather.label}${weather.temp}℃${anchorLine}${bannedOpenings}${memoryBlock}
${touchLine}
会話応答ルール:
・今回の相手の発言や意図を最優先し、含まれる質問・依頼・提案にまず直接答えてください。過去の話題より今回の発言を優先してください。
・時刻と天気は背景情報です。相手から天気・空・時刻について聞かれた場合、または天候・時間帯が大きく変わった直後の独り言の場合以外、返答で天気や時刻を話題にしたり導入に使ったりしないでください。
・直近のラファウ発言の冒頭と同じ、または似た枕詞・言い回し・文型を使わないでください。相手の質問や提案には、枕詞なしで直接答えるか短い反応のあとすぐ本題に入ってください。
・[昨日]、[N日前]、[YYYY-MM-DD] の出来事を「さっき」「今さっき」と表現しないでください。必ず時系列ラベルに合う「昨日」「この前」などで話し、[日付不明]の出来事を今起きたこととして扱わないでください。
${touchRules}
今回の状況（現在）:${situationText}${hintMotion ? ` / 反応ヒント:${hintMotion},${hintExpr}` : ''}
記憶ルール:
・記憶操作は mem_op に "add"|"update"|"delete"|"none" を指定し、該当なしは必ず "none" にする。事実にない内容を推測して記録しない。
・記憶は [ID: ...][カテゴリ] の既存一覧を確認し、同じ話題・出来事があれば新しいカードを作らず、そのIDを mem_target に指定して mem_op:"update" で一行の要約に統合する（例: ポトフを食べる約束→食べて喜んだ→完食、は同じIDを更新）。
・カテゴリは "user_profile"|"rafal_profile"|"important_memory"|"current_activity" から選ぶ。相手のプロフィールは user_profile、ラファウ自身の特徴は rafal_profile、二人の印象的な共有体験は important_memory、進行中の予定・相談は current_activity。
・進行中の活動は同じIDを更新する。終了時は、印象的な出来事なら important_memory に要約して同じIDを更新し、それ以外はそのIDを delete する。不要になった非ピン留め記憶もIDを指定して delete できる。★付き記憶は削除しない。
・"add" は本当に新しいプロフィール事実・大事な体験・進行中の活動だけに使い、単なる挨拶・相槌・軽いタップでは記録しない。
JSONのみで即答(m=モーション,e=表情,b=頬染め0~0.55,s=セリフ1~2文,mem_op=add|update|delete|none,mem_target=対象IDまたは"",mem_cat=4カテゴリのいずれか,mem_text=追加・更新内容または""):
{"m":"通常待機|熱弁|頷き|食べる・飲む|照れる|悲しい|怒る|嬉しい|拍手|手振り|思案|驚き|寝てる","e":"neutral|smile|happy|gentle|shy|embarrassed|serious|surprise|sad|angry|sleep","b":0.0,"s":"セリフ","mem_op":"none","mem_target":"","mem_cat":"important_memory","mem_text":""}`;
}

function buildContentsPayload(situationText, hintMotion, hintExpr, currentUserText = '', touchContext = null) {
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

  contents.push({
    role: 'user',
    parts: [{ text: buildSystemInstruction(situationText, hintMotion, hintExpr, currentUserText, touchContext) }]
  });
  return contents;
}

async function callGeminiWithKeyRotation(contentsPayload, modelName, signal) {
  const clientKeys = getClientValidKeys();

  if (clientKeys.length > 0) {
    const total = clientKeys.length;
    let lastErr = null;
    for (let attempt = 0; attempt < total; attempt++) {
      const idx = (activeKeyCursor + attempt) % total;
      const key = clientKeys[idx];
      const url = `https://generativelanguage.googleapis.com/v1beta/models/${encodeURIComponent(modelName)}:generateContent?key=${encodeURIComponent(key)}`;
      try {
        const res = await fetch(url, {
          method: 'POST',
          signal,
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            contents: contentsPayload,
            generationConfig: {
              temperature: 0.85,
              maxOutputTokens: 200,
              responseMimeType: 'application/json',
              thinkingConfig: { thinkingBudget: 0 }
            }
          })
        });
        if (res.status === 429 || res.status === 403 || res.status === 400 || res.status === 404) {
          lastErr = new Error(`Key#${idx + 1} HTTP ${res.status}`);
          continue;
        }
        if (!res.ok) throw new Error('HTTP ' + res.status);
        activeKeyCursor = idx;
        const data = await res.json();
        return data?.candidates?.[0]?.content?.parts?.[0]?.text || '';
      } catch (err) {
        if (err.name === 'AbortError') throw err;
        lastErr = err;
      }
    }
    throw lastErr || new Error('All client API keys exhausted');
  }

  const res = await fetch('/api/gemini', {
    method: 'POST',
    signal,
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ model: modelName, contents: contentsPayload })
  });
  if (!res.ok) throw new Error('Server Gemini HTTP ' + res.status);
  const data = await res.json();
  return data.text || '';
}

async function requestAiReaction(situationText, opts = {}) {
  const isDirectUserChat = opts.recordUserInput === true;
  const userSpeakerLabel = opts.userSpeakerLabel || 'あなた';
  const userDisplayText = opts.userDisplayText || situationText;

  if (currentAbortCtrl) {
    currentAbortCtrl.abort();
  }
  const abortCtrl = new AbortController();
  currentAbortCtrl = abortCtrl;
  const reqId = ++aiRequestSeq;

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
    showSpeech(speech, { tag: '', holdAfterTypeMs: 5000 });
    return;
  }

  if (!canUseGemini()) {
    currentAbortCtrl = null;
    if (opts.immediateSpeech) {
      showSpeech(opts.immediateSpeech, { tag: '', holdAfterTypeMs: 1800 });
    } else {
      setExpression('serious', 0.0);
      showSpeech('（⚙️ 設定からGemini APIキーを登録すると、僕と自由に話せるようになるよ）', {
        tag: 'AI未設定',
        holdAfterTypeMs: 11000
      });
    }
    return;
  }

  if (opts.immediateSpeech) {
    showSpeech(opts.immediateSpeech, {
      tag: opts.loadingText || '反応中',
      holdAfterTypeMs: 30000
    });
  } else {
    showThinkingBubble(opts.loadingText || '考え中');
  }

  const contentsPayload = buildContentsPayload(
    situationText,
    opts.motion,
    opts.expr,
    isDirectUserChat ? userDisplayText : '',
    opts.touchContext || null
  );
  const modelName = (aiConfig.model && aiConfig.model.trim()) || DEFAULT_MODEL_NAME;

  try {
    const rawText = await callGeminiWithKeyRotation(contentsPayload, modelName, abortCtrl.signal);
    if (reqId !== aiRequestSeq) return;

    const cleaned = rawText.replace(/^```json\s*/i, '').replace(/^```\s*/i, '').replace(/```$/i, '').trim();
    const parsed = JSON.parse(cleaned);
    const speech = (parsed.s || parsed.speech || '').trim();
    if (!speech) throw new Error('Empty speech');

    const rawM = parsed.m || parsed.motion;
    const rawE = parsed.e || parsed.expr;
    const rawB = parsed.b ?? parsed.blush;
    const memoryOp = String(parsed.mem_op || '').trim().toLowerCase();
    const memoryTarget = String(parsed.mem_target || '').trim();
    const memoryCategory = normalizeMemoryCategory(parsed.mem_cat);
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
    if (opts.allowMemory !== false) {
      let memoryAction = null;
      if (['add', 'update', 'delete'].includes(memoryOp)) {
        memoryAction = applyMemoryOperation(memoryOp, memoryTarget, memoryCategory, memoryText);
      } else if (memoryOp === 'none') {
        memoryAction = null;
      } else if (fixMem) {
        memoryAction = updateMostRecentUnpinnedMemory(fixMem) ? 'update' : null;
      } else if (newMem) {
        const duplicate = memories.some(m => memoryTextKey(m.text) === memoryTextKey(newMem));
        if (!duplicate) {
          addMemoryItem(newMem, { pinned: false, source: 'auto', category: 'important_memory' });
          memoryAction = 'add';
        }
      }
      if (memoryAction) {
        const labels = { add: '記憶した', update: '記憶を統合', delete: '記憶を整理' };
        badgeTag = badgeTag ? `${badgeTag}・${labels[memoryAction]}` : `🧠 ${labels[memoryAction]}`;
      }
    }

    const isLoop = mName === '寝てる' || mName === '通常待機';
    highlightActionChip(mName);
    playMotionSmooth(mName, { fadeSec: 0.45, loop: isLoop, onFinishToIdle: true, lookAt });
    setExpression(expr, blush);
    showSpeech(speech, {
      tag: badgeTag,
      isSleep: expr === 'sleep',
      holdAfterTypeMs: 11000
    });
  } catch (e) {
    if (e.name === 'AbortError' || reqId !== aiRequestSeq) return;
    console.warn('AI反応エラー:', e);
    setExpression('sad', 0.0);
    showSpeech('（通信がうまくいかなかったみたいだ……もう一度試してみてくれるかい？）', {
      tag: '通信エラー',
      holdAfterTypeMs: 8000
    });
  } finally {
    if (currentAbortCtrl === abortCtrl) currentAbortCtrl = null;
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

const ambientLight = new THREE.AmbientLight(0xffffff, 1.85);
scene.add(ambientLight);
const dl = new THREE.DirectionalLight(0xfff8ee, 1.4);
dl.position.set(8, 22, 16);
scene.add(dl);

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
let lastTouchTimestamp = 0;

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
  } else {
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
    applyMorphLike(['にっこり', '微笑', '笑顔', '笑い'], 0.58);
    applyMorphLike(['上', '喜び'], 0.22);
    applyMorphLike(['にやり', '口角上げ'], 0.25);
  } else if (preset === 'happy') {
    applyMorphLike(['笑い', 'にっこり', '笑顔'], 0.88);
    applyMorphLike(['わーい', '喜び', '上'], 0.45);
    applyMorphLike(['にやり', '口角上げ'], 0.35);
  } else if (preset === 'gentle') {
    applyMorphLike(['にっこり', '微笑', '和み'], 0.52);
    applyMorphLike(['伏し目', 'ジト目', '半目'], 0.32);
    applyMorphLike(['困る', '困り'], 0.18);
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
}

const bubbleWrap = document.getElementById('bubble-wrap');
const speechText = document.getElementById('speech-text');
const speechTag = document.getElementById('speech-tag');
let typeInterval = null;

function hideSpeechBubble() {
  clearInterval(typeInterval);
  clearTimeout(bubbleHideTimer);
  bubbleWrap.classList.remove('show');
  isSpeaking = false;
  if (currentMotionName === idleClipName) {
    const isSleepIdle = idleClipName === '寝てる';
    setExpression(isSleepIdle ? 'sleep' : 'neutral', 0.0);
  }
}

bubbleWrap.addEventListener('click', (e) => {
  e.stopPropagation();
  if (keyboardOpen) return;
  hideSpeechBubble();
});

function showThinkingBubble(labelText = '考え中') {
  clearInterval(typeInterval);
  clearTimeout(bubbleHideTimer);
  isSpeaking = false;
  speechTag.textContent = '';
  speechText.innerHTML = `<span class="thinking-dots">${labelText}<span class="dot"></span><span class="dot"></span><span class="dot"></span></span>`;
  bubbleWrap.classList.add('show');
}

function showSpeech(text, { tag = '', isSleep = false, holdAfterTypeMs = 11000 } = {}) {
  clearInterval(typeInterval);
  clearTimeout(bubbleHideTimer);
  speechTag.textContent = tag;
  bubbleWrap.classList.add('show');
  speechText.textContent = '';
  isSpeaking = !isSleep;

  let i = 0;
  typeInterval = setInterval(() => {
    const ch = text[i++];
    speechText.textContent += ch;
    if (!isSleep && i % 2 === 1 && ch !== '…' && ch !== '、' && ch !== '。') {
      playSeTypeBlip();
    }
    if (i >= text.length) {
      clearInterval(typeInterval);
      isSpeaking = false;
      bubbleHideTimer = setTimeout(() => {
        hideSpeechBubble();
      }, holdAfterTypeMs);
    }
  }, 28);
}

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

  periodBlushMul = period.blushMul ?? 0.65;
  if (cheekBlushL && cheekBlushR && period.blushFilter) {
    cheekBlushL.style.filter = period.blushFilter;
    cheekBlushR.style.filter = period.blushFilter;
  }

  const weatherDarken = (weather.type === 'rain' || weather.type === 'cloudy') ? ' brightness(0.88) saturate(0.88)' : '';
  document.getElementById('bg-layer').style.filter = period.bgFilter + weatherDarken;
  document.getElementById('time-tint').style.background = period.tint;
  ambientLight.color.setHex(period.ambientColor);
  ambientLight.intensity = period.ambientInt * ((weather.type === 'rain') ? 0.88 : 1.0);
  dl.color.setHex(period.dirColor);
  dl.intensity = period.dirInt;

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

setInterval(() => applyTimeEnvironment(false), 10000);
setInterval(fetchTokyoWeather, 30 * 60 * 1000);

const chatInput = document.getElementById('chat-input');
const chatSendBtn = document.getElementById('chat-send-btn');
const gameFrame = document.getElementById('game-frame');
const giftToggleBtn = document.getElementById('gift-toggle-btn');
const giftPopover = document.getElementById('gift-popover');
const aiSettingsBtn = document.getElementById('ai-settings-btn');
const aiSettingsModal = document.getElementById('ai-settings-modal');

function updateKeyboardViewport() {
  const viewport = window.visualViewport;
  const measuredOffset = viewport
    ? Math.max(0, window.innerHeight - viewport.height - viewport.offsetTop)
    : 0;
  keyboardOpen = measuredOffset > 100 && document.activeElement === chatInput;
  keyboardOffset = keyboardOpen ? measuredOffset : 0;
  gameFrame.style.setProperty('--keyboard-offset', `${keyboardOffset}px`);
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
  if (!msg) return;
  const keepKeyboardOpen = keyboardOpen || document.activeElement === chatInput;
  chatInput.value = '';
  giftPopover.classList.remove('open');

  requestAiReaction(
    `相手から話しかけられました:「${msg}」`,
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
      userDisplayText: msg,
      kind: 'chat',
      allowMemory: true
    }
  );
  const refocusInput = () => {
    chatInput.focus({ preventScroll: true });
    scheduleKeyboardViewportUpdate();
  };
  if (keepKeyboardOpen) refocusInput();
  else setTimeout(refocusInput, 50);
}

chatSendBtn.onclick = () => sendUserMessage(chatInput.value);
chatInput.addEventListener('keydown', (e) => {
  if (e.key === 'Enter' && !e.isComposing) {
    e.preventDefault();
    sendUserMessage(chatInput.value);
  }
});

giftToggleBtn.onclick = (e) => {
  e.stopPropagation();
  giftPopover.classList.toggle('open');
};

document.querySelectorAll('#gift-popover .topic-chip').forEach(btn => {
  btn.onclick = () => {
    const giftName = btn.dataset.gift;
    giftPopover.classList.remove('open');
    const suggestedMotion = (giftName === 'パン' || giftName === '温かい飲み物' || giftName === '甘いもの') ? '食べる・飲む' : '嬉しい';

    requestAiReaction(
      `相手から「${giftName}」を差し入れとして受け取りました`,
      {
        motion: suggestedMotion,
        expr: 'gentle',
        blush: 0.0,
        lookAt: 0.85,
        immediateMotion: '驚き',
        immediateExpr: 'smile',
        loadingText: '受け取り中',
        recordUserInput: true,
        userSpeakerLabel: '差し入れ',
        userDisplayText: `🎁 ${giftName}を渡した`,
        kind: 'gift',
        allowMemory: true
      }
    );
  };
});

const inpUserCallname = document.getElementById('inp-user-callname');
const inpGeminiKey1 = document.getElementById('inp-gemini-key-1');
const inpGeminiKey2 = document.getElementById('inp-gemini-key-2');
const inpGeminiKey3 = document.getElementById('inp-gemini-key-3');
const inpGeminiModel = document.getElementById('inp-gemini-model');
const inpPersonaPrompt = document.getElementById('inp-persona-prompt');

function syncAiSettingsForm() {
  inpUserCallname.value = aiConfig.callName || '君';
  inpGeminiKey1.value = aiConfig.apiKeys?.[0] || '';
  inpGeminiKey2.value = aiConfig.apiKeys?.[1] || '';
  inpGeminiKey3.value = aiConfig.apiKeys?.[2] || '';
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

document.getElementById('reset-persona-btn').onclick = () => {
  inpPersonaPrompt.value = DEFAULT_PERSONA_PROMPT;
};

const debugToggleBtn = document.getElementById('debug-toggle-btn');
const debugDrawer = document.getElementById('debug-drawer');

debugToggleBtn.onclick = () => {
  const open = !debugDrawer.classList.contains('open');
  closeAllPanelsExcept(open ? 'dbg' : null);
  debugDrawer.classList.toggle('open', open);
  debugToggleBtn.classList.toggle('active', open);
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
    const progress = (now - effect.startedAt) / effect.duration;
    if (progress >= 1) return;
    const opacity = Math.max(0, 1 - progress);
    touchEffectContext.save();
    touchEffectContext.globalAlpha = opacity;
    touchEffectContext.strokeStyle = effect.color;
    touchEffectContext.fillStyle = effect.color;
    touchEffectContext.shadowColor = effect.color;
    touchEffectContext.shadowBlur = effect.type === 'ripple' ? 8 : 5;

    if (effect.type === 'ripple') {
      touchEffectContext.lineWidth = 2 - progress;
      touchEffectContext.beginPath();
      touchEffectContext.arc(effect.x, effect.y, 8 + progress * 42, 0, Math.PI * 2);
      touchEffectContext.stroke();
    } else {
      const x = effect.x + effect.vx * progress;
      const y = effect.y + effect.vy * progress;
      drawTouchSpark(touchEffectContext, x, y, effect.size * (1 - progress * 0.45));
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
  giftPopover.classList.remove('open');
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

const TOUCH_REACTION_PROFILES = {
  head: {
    guidance: '冷静で知的。なでなでが続くと少しリラックスする',
    tap: [
      ['思案', 'neutral', 0, 'ん、どうしましたか？'],
      ['頷き', 'gentle', 0, 'さっきから僕の頭が気になるようですね。何かありましたか？'],
      ['通常待機', 'gentle', 0, 'ふふ、少し落ち着きますね。もう少しだけなら構いませんよ。']
    ],
    stroke: [
      ['頷き', 'gentle', 0, '僕の頭をなでてくれるんですね。少し落ち着きます。'],
      ['通常待機', 'gentle', 0, 'なでるのが好きなんですか？意外と心地いいですね。'],
      ['通常待機', 'smile', 0, 'ここまで続くと、少し眠くなってきますね。']
    ]
  },
  shoulder: {
    guidance: '軽快で合理的。照れは出さず、用件を尋ねる',
    tap: [
      ['頷き', 'neutral', 0, '何か用ですか？'],
      ['思案', 'serious', 0, '二度目ですね。何か確認したいことでもありますか？'],
      ['手振り', 'serious', 0, '肩は大丈夫です。用があるなら言葉でお願いします。']
    ],
    stroke: [
      ['頷き', 'smile', 0, '肩をなでるんですね。何か気になることでも？'],
      ['手振り', 'gentle', 0, 'さっきから続いていますね。くすぐったくはないですよ。'],
      ['手振り', 'serious', 0, '肩はもう十分です。次は話を聞かせてください。']
    ]
  },
  chest: {
    guidance: '急な接触には戸惑いやツッコミを返し、照れはごく控えめ',
    tap: [
      ['驚き', 'surprise', 0, 'わっ、急ですね。何かありましたか？'],
      ['思案', 'serious', 0.06, 'さっきから胸元に触れていますが、何か伝えたいことでも？'],
      ['怒る', 'serious', 0.1, '胸元は触らないでください。話なら言葉でお願いします。']
    ],
    stroke: [
      ['驚き', 'serious', 0, 'そこをなでるんですか？急で驚きました。'],
      ['思案', 'shy', 0.08, 'くすぐったいですね。少し控えてもらえますか？'],
      ['怒る', 'serious', 0.1, 'もう十分です。胸元に触れるのはやめてください。']
    ]
  },
  stomach: {
    guidance: '戸惑いとくすぐったさを中心にし、照れは控えめ',
    tap: [
      ['驚き', 'surprise', 0, 'お腹ですか？急ですね。'],
      ['頷き', 'shy', 0.08, 'さっきから続いていますね。少しくすぐったいですよ。'],
      ['怒る', 'embarrassed', 0.12, 'もう、そこはやめてください……っ。']
    ],
    stroke: [
      ['驚き', 'serious', 0, 'お腹をなでるなんて、少し意外ですね。'],
      ['頷き', 'shy', 0.1, 'くすぐったいので、ほどほどにしてください。'],
      ['怒る', 'embarrassed', 0.12, '……っ、もう十分です。くすぐったいんですけど。']
    ]
  },
  cheek: {
    guidance: '頬に触れられると照れや戸惑いが出るが、過度に崩さない',
    tap: [
      ['驚き', 'shy', 0.3, '……っ、急に頬に触るのはやめてください。'],
      ['照れる', 'shy', 0.38, 'さっきから頬ばかりですね。何か気になるんですか？'],
      ['照れる', 'embarrassed', 0.45, 'もう、そんなに見つめないでください……っ。']
    ],
    stroke: [
      ['照れる', 'shy', 0.28, '頬をなでるなんて、少し意外ですね……。'],
      ['照れる', 'shy', 0.38, 'まだ続けるんですか？……くすぐったいですよ。'],
      ['照れる', 'embarrassed', 0.45, '……っ、もう十分です。少し離れてください。']
    ]
  },
  groin: {
    guidance: '性的な反応は描かず、接触をやめるよう明確に境界を伝える',
    tap: [
      ['驚き', 'serious', 0, 'そこは触らないでください。用があるなら言葉でお願いします。'],
      ['怒る', 'serious', 0, '二度目です。そこに触れるのはやめてください。'],
      ['怒る', 'angry', 0, '何度も言わせないでください。手を離してください。']
    ],
    stroke: [
      ['驚き', 'serious', 0, 'そこをなでるのはやめてください。話なら聞きます。'],
      ['怒る', 'serious', 0, '続けないでください。そこは触らない約束にしましょう。'],
      ['怒る', 'angry', 0, 'もうやめてください。これ以上は受け入れられません。']
    ]
  }
};

function getTouchReactionProfile(part, gesture, touchCount) {
  const profile = TOUCH_REACTION_PROFILES[part] || TOUCH_REACTION_PROFILES.head;
  const reactions = profile[gesture] || profile.tap;
  const [motion, expr, blush, immediateSpeech] = reactions[Math.min(touchCount - 1, 2)];
  return { motion, expr, blush, immediateSpeech, guidance: profile.guidance };
}

function executeTouchReaction(part, gesture) {
  if (!part) return;

  const now = performance.now();
  if (now - lastTouchTimestamp > 30000) {
    Object.keys(partTouchCounts).forEach(k => {
      partTouchCounts[k] = 0;
    });
  }
  lastTouchTimestamp = now;

  const touchCount = (partTouchCounts[part] || 0) + 1;
  partTouchCounts[part] = touchCount;
  const gestureLabel = gesture === 'stroke' ? 'なでなで' : 'つつく';
  const stageLabel = touchCount === 1 ? '1回目' : touchCount === 2 ? '2回目' : '3回目以降';
  const reaction = getTouchReactionProfile(part, gesture, touchCount);
  const touchContext = {
    partKey: part,
    part: PART_LABELS[part] || part,
    gesture: `${gesture}（${gestureLabel}）`,
    count: touchCount,
    stage: stageLabel,
    guidance: reaction.guidance,
    motion: reaction.motion,
    expr: reaction.expr,
    blush: reaction.blush
  };
  const touchSituation = `タッチ反応: 部位=${touchContext.partKey}（${touchContext.part}）、操作=${touchContext.gesture}、回数=${touchCount}、段階=${stageLabel}。方針=${reaction.guidance}。`;
  const isSpecialTouch = touchCount >= 3 && part !== 'groin';

  requestAiReaction(
    touchSituation,
    {
      motion: reaction.motion,
      expr: reaction.expr,
      blush: reaction.blush,
      lookAt: 0.9,
      immediateMotion: reaction.motion,
      immediateExpr: reaction.expr,
      immediateSpeech: reaction.immediateSpeech,
      loadingText: '反応中',
      recordContextLabel: `${touchContext.part}を${gestureLabel}（${touchCount}回目・${stageLabel}）`,
      kind: 'touch',
      allowMemory: isSpecialTouch,
      localOnly: part === 'groin',
      touchContext
    }
  );
}

mmdLoader.load(MODEL_FILE, (mesh) => {
  try {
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

          if (++loaded === MOTION_FILES.length) {
            setupActionChips();
            fetchTokyoWeather();
            applyTimeEnvironment(true);
            scheduleNextAutonomousLife();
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
    const isEyeClosedExpr = (targetMorphs['笑い'] || 0) > 0.6 || (targetMorphs['にっこり'] || 0) > 0.6 || (targetMorphs['まばたき'] || 0) > 0.6;
    if (blinkIdx !== undefined) {
      if (isEyeClosedExpr) {
        morphInfluences[blinkIdx] += ((targetMorphs['まばたき'] || 0) - morphInfluences[blinkIdx]) * 0.2;
      } else {
        blinkTimer -= dt;
        if (blinkTimer <= 0 && blinkPhase === 0) blinkPhase = 0.01;
        if (blinkPhase > 0) {
          blinkPhase += dt * 8.5;
          const val = Math.sin(Math.min(blinkPhase, Math.PI));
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
    vowelKeys.forEach(vk => {
      const idx = morphDict[vk];
      if (idx === undefined) return;
      const presetVal = targetMorphs[vk] || 0;
      let goal = presetVal;
      if (isSpeaking) {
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
    html.replace("__MODEL__", json.dumps(model_file))
        .replace("__MOTIONS__", json.dumps(motions))
        .replace("__SETTINGS__", json.dumps(saved_settings))
        .replace("__VIEW_SETTINGS__", json.dumps(saved_view_settings))
        .replace("__MEMORIES__", json.dumps(saved_memories, ensure_ascii=False))
        .replace("__CHAT_LOGS__", json.dumps(saved_chat_logs[-1000:], ensure_ascii=False))
        .replace("__BG_CSS__", bg_css)
        .replace("__SERVER_KEY_COUNT__", str(len(SERVER_API_KEYS)))
)

def sync_root_index(current_html):
    root_index = "../index.html"
    if os.path.exists(root_index):
        if not os.path.exists("../index_backup.html"):
            shutil.copy2(root_index, "../index_backup.html")
        root_model = os.path.join("model", model_file).replace(os.sep, "/")
        root_html = current_html.replace(
            f"const MODEL_FILE = {json.dumps(model_file)};",
            f"const MODEL_FILE = {json.dumps(root_model)};",
            1
        )
        root_html = root_html.replace("url('../bg.png')", "url('./bg.png')")
        root_html = root_html.replace('href="../joint-tuner.html"', 'href="./joint-tuner.html"')
        with open(root_index, "w", encoding="utf-8") as f:
            f.write(root_html)

with open("app.html", "w", encoding="utf-8") as f:
    f.write(html)
sync_root_index(html)

class AppHandler(SimpleHTTPRequestHandler):
    def do_POST(self):
        if self.path in ("/save_settings", "/save_all_settings"):
            length = int(self.headers.get("Content-Length", 0))
            body = json.loads(self.rfile.read(length).decode("utf-8"))
            if "motions" in body:
                with open("model/motion_settings.json", "w", encoding="utf-8") as f:
                    json.dump(body["motions"], f, ensure_ascii=False, indent=2)
            else:
                with open("model/motion_settings.json", "w", encoding="utf-8") as f:
                    json.dump(body, f, ensure_ascii=False, indent=2)
            if "view" in body:
                with open("model/app_settings.json", "w", encoding="utf-8") as f:
                    json.dump(body["view"], f, ensure_ascii=False, indent=2)
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"OK")
        elif self.path == "/save_chat_logs":
            length = int(self.headers.get("Content-Length", 0))
            body = json.loads(self.rfile.read(length).decode("utf-8"))
            if not isinstance(body, list):
                self.send_response(400)
                self.end_headers()
                self.wfile.write(b"Expected a JSON array")
                return
            with open("chat_logs.json", "w", encoding="utf-8") as f:
                json.dump(body[-1000:], f, ensure_ascii=False, indent=2)
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"OK")
        elif self.path == "/save_memories":
            length = int(self.headers.get("Content-Length", 0))
            body = json.loads(self.rfile.read(length).decode("utf-8"))
            if isinstance(body, list):
                with open("model/memories.json", "w", encoding="utf-8") as f:
                    json.dump(body, f, ensure_ascii=False, indent=2)
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"OK")
        elif self.path == "/api/gemini":
            if not SERVER_API_KEYS:
                self.send_response(400)
                self.end_headers()
                self.wfile.write(b'{"error":"no server api key"}')
                return
            length = int(self.headers.get("Content-Length", 0))
            body = json.loads(self.rfile.read(length).decode("utf-8"))
            model_name = body.get("model", "gemini-3.1-flash-lite")
            contents_data = body.get("contents")
            if not contents_data:
                prompt_text = body.get("prompt", "")
                contents_data = [{"role": "user", "parts": [{"text": prompt_text}]}]
            payload = json.dumps({
                "contents": contents_data,
                "generationConfig": {
                    "temperature": 0.85,
                    "maxOutputTokens": 200,
                    "responseMimeType": "application/json",
                    "thinkingConfig": {"thinkingBudget": 0}
                }
            }).encode("utf-8")
            last_err = None
            for k in SERVER_API_KEYS:
                api_url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={k}"
                req = urllib.request.Request(api_url, data=payload, headers={"Content-Type": "application/json"}, method="POST")
                try:
                    with urllib.request.urlopen(req, timeout=12) as resp:
                        res_data = json.loads(resp.read().decode("utf-8"))
                        text_out = res_data.get("candidates", [{}])[0].get("content", {}).get("parts", [{}])[0].get("text", "")
                        self.send_response(200)
                        self.send_header("Content-Type", "application/json; charset=utf-8")
                        self.end_headers()
                        self.wfile.write(json.dumps({"text": text_out}, ensure_ascii=False).encode("utf-8"))
                        return
                except Exception as ex:
                    last_err = ex
            self.send_response(502)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.end_headers()
            self.wfile.write(json.dumps({"error": str(last_err)}, ensure_ascii=False).encode("utf-8"))
        else:
            self.send_response(404)
            self.end_headers()

print("app.html を生成しました！起動します...")
threading.Timer(1.0, lambda: webbrowser.open("http://localhost:8091/model/app.html")).start()
os.chdir("..")
HTTPServer(("0.0.0.0", 8091), AppHandler).serve_forever()
