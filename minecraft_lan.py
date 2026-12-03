import os
import json
import asyncio
import random
from aiohttp import web

PORT = int(os.environ.get("PORT", 8080))

# World constants
WORLD_W = 240
WORLD_H = 120
SPAWN_X = WORLD_W // 2

# Block IDs:
# 0: Air
# 1: Grass
# 2: Dirt
# 3: Stone
# 4: Oak Log
# 5: Oak Leaves
# 6: Oak Planks
# 7: Cobblestone
# 8: Sand
# 9: Water
# 10: Coal Ore
# 11: Iron Ore
# 12: Diamond Ore
# 13: Bedrock
# 14: Glass
# 15: Torch
# 16: Crafting Table
# 17: Furnace

def generate_world():
    random.seed(42)
    world = [[0 for _ in range(WORLD_W)] for _ in range(WORLD_H)]
    heights = []
    h = 48
    for x in range(WORLD_W):
        if x < 10 or x > WORLD_W - 10:
            h = 48
        elif abs(x - SPAWN_X) < 8:
            h = 48
        else:
            h += random.choice([-1, 0, 0, 1])
            h = max(35, min(62, h))
        heights.append(h)

    for x in range(WORLD_W):
        surf = heights[x]
        is_beach = surf >= 54
        for y in range(WORLD_H):
            if y == WORLD_H - 1:
                world[y][x] = 13  # Bedrock
            elif y > surf + 4:
                r = random.random()
                if y > 95 and r < 0.015:
                    world[y][x] = 12  # Diamond
                elif y > 65 and r < 0.03:
                    world[y][x] = 11  # Iron
                elif r < 0.045:
                    world[y][x] = 10  # Coal
                else:
                    world[y][x] = 3   # Stone
            elif y > surf:
                world[y][x] = 8 if is_beach else 2
            elif y == surf:
                if y > 55:
                    world[y][x] = 8
                else:
                    world[y][x] = 8 if is_beach else 1
            else:
                if y > 55:
                    world[y][x] = 9  # Water

    # Carve caves
    for _ in range(35):
        cx = random.randint(15, WORLD_W - 15)
        cy = random.randint(62, WORLD_H - 12)
        length = random.randint(15, 40)
        for _ in range(length):
            for dy in range(-2, 3):
                for dx in range(-2, 3):
                    if dx*dx + dy*dy <= 5:
                        nx, ny = cx + dx, cy + dy
                        if 5 <= nx < WORLD_W - 5 and 55 <= ny < WORLD_H - 3:
                            world[ny][nx] = 0
            cx += random.choice([-1, 0, 1])
            cy += random.choice([-1, 0, 1])

    # Trees
    x = 12
    while x < WORLD_W - 12:
        if abs(x - SPAWN_X) > 6:
            surf = heights[x]
            if world[surf][x] == 1 and random.random() < 0.28:
                th = random.randint(4, 6)
                for ty in range(1, th + 1):
                    if surf - ty >= 0:
                        world[surf - ty][x] = 4
                top = surf - th
                for ly in range(top - 2, top + 2):
                    for lx in range(x - 2, x + 3):
                        if 0 <= ly < WORLD_H and 0 <= lx < WORLD_W:
                            if abs(lx - x) == 2 and ly == top - 2:
                                continue
                            if world[ly][lx] == 0:
                                world[ly][lx] = 5
                x += 5
                continue
        x += 1

    return world, heights[SPAWN_X] - 3

WORLD, SPAWN_Y = generate_world()
PLAYERS = {}
SOCKETS = set()

async def broadcast(msg_dict, exclude=None):
    data = json.dumps(msg_dict)
    dead = []
    for ws in SOCKETS:
        if ws is exclude:
            continue
        try:
            await ws.send_str(data)
        except Exception:
            dead.append(ws)
    for ws in dead:
        SOCKETS.discard(ws)

async def ws_handler(request):
    ws = web.WebSocketResponse()
    await ws.prepare(request)
    SOCKETS.add(ws)
    pid = str(random.randint(100000, 999999))

    try:
        async for msg in ws:
            if msg.type == web.WSMsgType.TEXT:
                data = json.loads(msg.data)
                mtype = data.get("type")

                if mtype == "join":
                    name = str(data.get("name", "Player"))[:16] or "Player"
                    skin = int(data.get("skin", 0))
                    PLAYERS[pid] = {
                        "id": pid,
                        "name": name,
                        "skin": skin,
                        "x": SPAWN_X + 0.5,
                        "y": float(SPAWN_Y),
                        "vx": 0,
                        "vy": 0,
                        "dir": 1,
                        "held": 1,
                        "swing": 0,
                        "hp": 20
                    }
                    await ws.send_str(json.dumps({
                        "type": "init",
                        "id": pid,
                        "world": WORLD,
                        "spawn": {"x": SPAWN_X + 0.5, "y": float(SPAWN_Y)},
                        "players": PLAYERS
                    }))
                    await broadcast({
                        "type": "player_join",
                        "player": PLAYERS[pid]
                    }, exclude=ws)

                elif mtype == "move" and pid in PLAYERS:
                    p = PLAYERS[pid]
                    p["x"] = float(data.get("x", p["x"]))
                    p["y"] = float(data.get("y", p["y"]))
                    p["dir"] = int(data.get("dir", 1))
                    p["held"] = int(data.get("held", 1))
                    p["swing"] = float(data.get("swing", 0))
                    p["hp"] = int(data.get("hp", 20))
                    await broadcast({
                        "type": "player_move",
                        "player": p
                    }, exclude=ws)

                elif mtype == "block":
                    bx = int(data.get("x", -1))
                    by = int(data.get("y", -1))
                    bval = int(data.get("val", 0))
                    if 0 <= bx < WORLD_W and 0 <= by < WORLD_H - 1:
                        WORLD[by][bx] = bval
                        await broadcast({
                            "type": "block_update",
                            "x": bx,
                            "y": by,
                            "val": bval
                        })

                elif mtype == "chat" and pid in PLAYERS:
                    text = str(data.get("text", ""))[:120]
                    if text.strip():
                        await broadcast({
                            "type": "chat",
                            "name": PLAYERS[pid]["name"],
                            "text": text
                        })
    finally:
        SOCKETS.discard(ws)
        if pid in PLAYERS:
            del PLAYERS[pid]
            await broadcast({"type": "player_leave", "id": pid})

    return ws

HTML_PAGE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Minecraft 2D Multiplayer</title>
<style>
  * { box-sizing: border-box; user-select: none; margin: 0; padding: 0; }
  body { background: #111; overflow: hidden; font-family: 'Courier New', Courier, monospace; color: #fff; }
  canvas { display: block; image-rendering: pixelated; }

  #join-screen {
    position: fixed; inset: 0;
    background: linear-gradient(180deg, #4b79cf 0%, #87b5ff 65%, #3b7a2a 65%, #593d29 72%, #3a2719 100%);
    display: flex; align-items: center; justify-content: center; z-index: 20;
  }
  .mc-panel {
    background: #c6c6c6;
    border: 4px solid #000;
    box-shadow: inset 4px 4px 0 #ffffff, inset -4px -4px 0 #555555, 0 12px 30px rgba(0,0,0,0.65);
    padding: 28px 32px;
    width: 420px;
    text-align: center;
    color: #222;
  }
  .mc-title {
    font-size: 32px; font-weight: 900; color: #fff;
    text-shadow: 3px 3px 0 #3f3f3f, -1px -1px 0 #000;
    letter-spacing: 2px; margin-bottom: 6px;
  }
  .mc-sub { font-size: 13px; color: #333; font-weight: bold; margin-bottom: 18px; }
  .mc-input {
    width: 100%; padding: 10px 12px; font-size: 16px; font-family: inherit; font-weight: bold;
    background: #000; color: #fff; border: 3px solid #555; margin-bottom: 14px; outline: none;
  }
  .skin-row { display: flex; justify-content: center; gap: 10px; margin-bottom: 18px; }
  .skin-btn {
    padding: 8px 12px; background: #8b8b8b; border: 3px solid #373737;
    color: #fff; font-weight: bold; cursor: pointer; font-family: inherit;
  }
  .skin-btn.active { background: #4ea832; border-color: #fff; }
  .mc-btn {
    width: 100%; padding: 12px; font-size: 18px; font-family: inherit; font-weight: bold;
    background: #6f6f6f; color: #fff; text-shadow: 2px 2px 0 #222;
    border: 3px solid #000;
    box-shadow: inset 3px 3px 0 #aaa, inset -3px -3px 0 #444;
    cursor: pointer;
  }
  .mc-btn:hover { background: #7e8f56; box-shadow: inset 3px 3px 0 #b8d17c, inset -3px -3px 0 #4c5930; }

  #hud { position: fixed; inset: 0; pointer-events: none; display: none; }
  #top-bar {
    position: absolute; top: 10px; left: 12px; right: 12px;
    display: flex; justify-content: space-between; align-items: flex-start;
    font-size: 14px; text-shadow: 2px 2px 0 #000;
  }
  .tag-box {
    background: rgba(0,0,0,0.55); border: 2px solid rgba(255,255,255,0.25);
    padding: 6px 10px; line-height: 1.5;
  }

  #bottom-hud {
    position: absolute; bottom: 14px; left: 50%; transform: translateX(-50%);
    display: flex; flex-direction: column; align-items: center; gap: 6px;
  }
  #status-bars {
    width: 468px; display: flex; justify-content: space-between; padding: 0 4px;
  }
  .bar-group { display: flex; gap: 2px; }
  #hotbar {
    display: flex; background: rgba(30,30,30,0.85);
    border: 3px solid #1e1e1e; box-shadow: 0 4px 12px rgba(0,0,0,0.6);
  }
  .slot {
    width: 52px; height: 52px; border: 3px solid #555;
    display: flex; align-items: center; justify-content: center; position: relative;
    background: rgba(139,139,139,0.45);
  }
  .slot.selected {
    border-color: #fff; background: rgba(200,200,200,0.65); transform: scale(1.06); z-index: 2;
  }
  .slot-num {
    position: absolute; top: 2px; left: 4px; font-size: 11px; color: #ddd; text-shadow: 1px 1px 0 #000;
  }
  .slot-count {
    position: absolute; bottom: 2px; right: 4px; font-size: 12px; font-weight: bold; color: #fff; text-shadow: 1px 1px 0 #000;
  }
  #item-label {
    font-size: 14px; font-weight: bold; text-shadow: 2px 2px 0 #000; height: 18px;
  }

  #chat-box {
    position: absolute; bottom: 110px; left: 12px; width: 340px;
    display: flex; flex-direction: column; gap: 4px;
  }
  #chat-log {
    max-height: 140px; overflow: hidden; display: flex; flex-direction: column; gap: 2px;
    font-size: 13px; text-shadow: 1px 1px 0 #000;
  }
  .chat-line { background: rgba(0,0,0,0.45); padding: 3px 6px; }
  #chat-input {
    display: none; pointer-events: auto;
    background: rgba(0,0,0,0.75); border: 2px solid #fff; color: #fff;
    padding: 6px 8px; font-family: inherit; font-size: 13px; outline: none;
  }

  #craft-modal {
    display: none; pointer-events: auto;
    position: fixed; top: 50%; left: 50%; transform: translate(-50%, -50%);
    background: #c6c6c6; border: 4px solid #000;
    box-shadow: inset 4px 4px 0 #fff, inset -4px -4px 0 #555;
    padding: 18px; width: 360px; color: #222; z-index: 15;
  }
  .recipe-item {
    display: flex; justify-content: space-between; align-items: center;
    background: #8b8b8b; border: 2px solid #373737; padding: 8px 10px; margin-top: 8px;
    color: #fff; font-weight: bold;
  }
  .recipe-btn {
    background: #4ea832; border: 2px solid #000; color: #fff; padding: 4px 10px;
    cursor: pointer; font-family: inherit; font-weight: bold;
  }
  .recipe-btn:disabled { background: #555; color: #999; cursor: not-allowed; }
</style>
</head>
<body>

<div id="join-screen">
  <div class="mc-panel">
    <div class="mc-title">MINECRAFT 2D</div>
    <div class="mc-sub">MULTIPLAYER SURVIVAL &amp; SANDBOX</div>
    <input id="player-name" class="mc-input" maxlength="16" placeholder="Enter your username..." value="Steve">
    <div class="skin-row">
      <button class="skin-btn active" data-skin="0">Steve</button>
      <button class="skin-btn" data-skin="1">Alex</button>
      <button class="skin-btn" data-skin="2">Knight</button>
    </div>
    <button id="join-btn" class="mc-btn">JOIN SERVER</button>
  </div>
</div>

<canvas id="game"></canvas>

<div id="hud">
  <div id="top-bar">
    <div class="tag-box" id="info-left">
      <div><b>Online:</b> <span id="online-count">1</span> players</div>
      <div><b>Coords:</b> <span id="coords">0, 0</span> | <b>Time:</b> <span id="time-label">Day</span></div>
      <div style="font-size:12px;color:#ccc;">A/D Move | W/Space Jump | LMB Mine | RMB Place | E Craft | T Chat | R Respawn</div>
    </div>
    <div class="tag-box" id="player-list"></div>
  </div>

  <div id="chat-box">
    <div id="chat-log"></div>
    <input id="chat-input" maxlength="120" placeholder="Type message and press Enter...">
  </div>

  <div id="bottom-hud">
    <div id="item-label">Grass Block</div>
    <div id="status-bars">
      <div class="bar-group" id="hearts-bar"></div>
      <div class="bar-group" id="hunger-bar"></div>
    </div>
    <div id="hotbar"></div>
  </div>
</div>

<div id="craft-modal">
  <div style="display:flex;justify-content:space-between;align-items:center;">
    <b>CRAFTING MENU (Press E to close)</b>
  </div>
  <div id="recipes-list"></div>
</div>

<script>
const TILE = 40;
const WORLD_W = 240;
const WORLD_H = 120;

const BLOCKS = {
  0:  { name: "Air", solid: false },
  1:  { name: "Grass Block", solid: true, hard: 0.45 },
  2:  { name: "Dirt", solid: true, hard: 0.4 },
  3:  { name: "Stone", solid: true, hard: 1.0 },
  4:  { name: "Oak Log", solid: true, hard: 0.75 },
  5:  { name: "Oak Leaves", solid: true, hard: 0.2 },
  6:  { name: "Oak Planks", solid: true, hard: 0.55 },
  7:  { name: "Cobblestone", solid: true, hard: 0.9 },
  8:  { name: "Sand", solid: true, hard: 0.4 },
  9:  { name: "Water", solid: false, liquid: true },
  10: { name: "Coal Ore", solid: true, hard: 1.1 },
  11: { name: "Iron Ore", solid: true, hard: 1.3 },
  12: { name: "Diamond Ore", solid: true, hard: 1.6 },
  13: { name: "Bedrock", solid: true, hard: 9999 },
  14: { name: "Glass", solid: true, hard: 0.25 },
  15: { name: "Torch", solid: false, light: true, hard: 0.1 },
  16: { name: "Crafting Table", solid: true, hard: 0.6 },
  17: { name: "Bricks", solid: true, hard: 1.1 }
};

// Procedural pixel-art textures (16x16 canvases)
const TEX = {};
function makeTex(id, drawFn) {
  const c = document.createElement("canvas");
  c.width = 16; c.height = 16;
  const g = c.getContext("2d");
  drawFn(g);
  TEX[id] = c;
}

function noiseRect(g, colors, count, size=1) {
  for (let i = 0; i < count; i++) {
    g.fillStyle = colors[i % colors.length];
    const x = (i * 7 + 3) % 16;
    const y = (i * 11 + 5) % 16;
    g.fillRect(x, y, size, size);
  }
}

// 1: Grass
makeTex(1, g => {
  g.fillStyle = "#866043"; g.fillRect(0, 0, 16, 16);
  noiseRect(g, ["#6e4d34", "#9a7050", "#593d29"], 48);
  g.fillStyle = "#599834"; g.fillRect(0, 0, 16, 4);
  g.fillStyle = "#467d27";
  [0,2,5,7,10,12,14].forEach((x,i) => g.fillRect(x, 3, 2, (i%2)+1));
  g.fillStyle = "#6db340";
  [1,4,8,11,15].forEach(x => g.fillRect(x, 1, 2, 2));
});
// 2: Dirt
makeTex(2, g => {
  g.fillStyle = "#866043"; g.fillRect(0, 0, 16, 16);
  noiseRect(g, ["#6e4d34", "#9a7050", "#593d29", "#7b583d"], 64);
});
// 3: Stone
makeTex(3, g => {
  g.fillStyle = "#7d7d7d"; g.fillRect(0, 0, 16, 16);
  noiseRect(g, ["#686868", "#8f8f8f", "#5c5c5c"], 55, 2);
});
// 4: Oak Log
makeTex(4, g => {
  g.fillStyle = "#6b5132"; g.fillRect(0, 0, 16, 16);
  g.fillStyle = "#4d3922";
  [2, 6, 10, 14].forEach(x => g.fillRect(x, 0, 1, 16));
  g.fillStyle = "#826440";
  [4, 8, 12].forEach(x => g.fillRect(x, 2, 1, 12));
});
// 5: Oak Leaves
makeTex(5, g => {
  g.fillStyle = "#3a7d22"; g.fillRect(0, 0, 16, 16);
  noiseRect(g, ["#2a5e17", "#4ea12f", "#1e4510"], 52, 2);
});
// 6: Oak Planks
makeTex(6, g => {
  g.fillStyle = "#b8945f"; g.fillRect(0, 0, 16, 16);
  g.fillStyle = "#8c6d41";
  [0, 4, 8, 12].forEach(y => g.fillRect(0, y, 16, 1));
  g.fillRect(7, 0, 1, 4); g.fillRect(14, 4, 1, 4);
  g.fillRect(3, 8, 1, 4); g.fillRect(11, 12, 1, 4);
});
// 7: Cobblestone
makeTex(7, g => {
  g.fillStyle = "#666"; g.fillRect(0, 0, 16, 16);
  g.fillStyle = "#8a8a8a";
  g.fillRect(1,1,6,5); g.fillRect(8,1,7,4);
  g.fillRect(1,7,4,5); g.fillRect(6,6,6,6); g.fillRect(13,6,2,6);
  g.fillRect(1,13,7,2); g.fillRect(9,13,6,2);
});
// 8: Sand
makeTex(8, g => {
  g.fillStyle = "#dfd59b"; g.fillRect(0, 0, 16, 16);
  noiseRect(g, ["#cfc386", "#ece4b4", "#bfb275"], 50);
});
// 9: Water
makeTex(9, g => {
  g.fillStyle = "rgba(42, 109, 219, 0.78)"; g.fillRect(0, 0, 16, 16);
  g.fillStyle = "rgba(115, 173, 255, 0.55)";
  g.fillRect(1, 3, 6, 1); g.fillRect(9, 9, 6, 1); g.fillRect(3, 13, 5, 1);
});
// 10: Coal Ore
makeTex(10, g => {
  g.drawImage(TEX[3], 0, 0);
  g.fillStyle = "#1c1c1c";
  g.fillRect(3,3,3,3); g.fillRect(10,4,3,2); g.fillRect(5,10,4,3); g.fillRect(11,11,2,2);
});
// 11: Iron Ore
makeTex(11, g => {
  g.drawImage(TEX[3], 0, 0);
  g.fillStyle = "#d8af93";
  g.fillRect(3,3,3,2); g.fillRect(10,5,3,3); g.fillRect(4,10,3,3); g.fillRect(11,11,2,2);
});
// 12: Diamond Ore
makeTex(12, g => {
  g.drawImage(TEX[3], 0, 0);
  g.fillStyle = "#4ee8e0";
  g.fillRect(3,4,3,2); g.fillRect(10,3,2,3); g.fillRect(5,11,3,2); g.fillRect(11,10,3,3);
});
// 13: Bedrock
makeTex(13, g => {
  g.fillStyle = "#2b2b2b"; g.fillRect(0, 0, 16, 16);
  noiseRect(g, ["#111", "#4a4a4a", "#000", "#5e5e5e"], 65, 2);
});
// 14: Glass
makeTex(14, g => {
  g.fillStyle = "rgba(200, 240, 255, 0.25)"; g.fillRect(0, 0, 16, 16);
  g.strokeStyle = "#d9f5ff"; g.lineWidth = 1; g.strokeRect(0.5, 0.5, 15, 15);
  g.fillStyle = "#ffffff";
  g.fillRect(3, 3, 2, 1); g.fillRect(4, 4, 1, 2);
  g.fillRect(11, 11, 2, 1);
});
// 15: Torch
makeTex(15, g => {
  g.fillStyle = "#7a5832"; g.fillRect(7, 6, 2, 10);
  g.fillStyle = "#ff9900"; g.fillRect(6, 3, 4, 4);
  g.fillStyle = "#ffee55"; g.fillRect(7, 4, 2, 2);
});
// 16: Crafting Table
makeTex(16, g => {
  g.drawImage(TEX[6], 0, 0);
  g.fillStyle = "#5c3b1e"; g.fillRect(0, 0, 16, 4);
  g.fillStyle = "#a33327"; g.fillRect(3, 1, 10, 2);
  g.fillStyle = "#333"; g.fillRect(3, 6, 2, 5); g.fillRect(11, 6, 2, 5);
});
// 17: Bricks
makeTex(17, g => {
  g.fillStyle = "#9c4738"; g.fillRect(0, 0, 16, 16);
  g.fillStyle = "#c7c2b8";
  [0, 4, 8, 12].forEach(y => g.fillRect(0, y, 16, 1));
  g.fillRect(7, 0, 1, 4); g.fillRect(15, 4, 1, 4);
  g.fillRect(3, 8, 1, 4); g.fillRect(11, 12, 1, 4);
});

// Game state
let ws = null;
let myId = null;
let world = [];
let players = {};
let selectedSkin = 0;
let worldTime = 0;

// Inventory (9 hotbar slots)
const inventory = [
  { id: 1, count: 64 },
  { id: 6, count: 64 },
  { id: 7, count: 64 },
  { id: 4, count: 32 },
  { id: 14, count: 32 },
  { id: 15, count: 32 },
  { id: 17, count: 32 },
  { id: 2, count: 64 },
  { id: 8, count: 64 }
];
let selectedSlot = 0;

const RECIPES = [
  { out: 6, count: 4, needId: 4, needCount: 1, label: "4x Oak Planks (1 Oak Log)" },
  { out: 15, count: 4, needId: 6, needCount: 1, label: "4x Torches (1 Oak Planks)" },
  { out: 16, count: 1, needId: 6, needCount: 4, label: "1x Crafting Table (4 Planks)" },
  { out: 14, count: 4, needId: 8, needCount: 2, label: "4x Glass (2 Sand)" },
  { out: 17, count: 4, needId: 7, needCount: 2, label: "4x Bricks (2 Cobblestone)" }
];

// Local player physics
const me = {
  x: 120, y: 40,
  w: 0.68, h: 1.78,
  vx: 0, vy: 0,
  onGround: false,
  dir: 1,
  swing: 0,
  hp: 20,
  spawnX: 120, spawnY: 40
};

// Skin selection UI
document.querySelectorAll(".skin-btn").forEach(btn => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".skin-btn").forEach(b => b.classList.remove("active"));
    btn.classList.add("active");
    selectedSkin = parseInt(btn.dataset.skin);
  });
});

document.getElementById("join-btn").addEventListener("click", connectServer);
document.getElementById("player-name").addEventListener("keydown", e => {
  if (e.key === "Enter") connectServer();
});

function connectServer() {
  const name = document.getElementById("player-name").value.trim() || "Steve";
  const proto = location.protocol === "https:" ? "wss:" : "ws:";
  ws = new WebSocket(`${proto}//${location.host}/ws`);

  ws.onopen = () => {
    ws.send(JSON.stringify({ type: "join", name, skin: selectedSkin }));
  };

  ws.onmessage = e => {
    const msg = JSON.parse(e.data);
    if (msg.type === "init") {
      myId = msg.id;
      world = msg.world;
      players = msg.players;
      me.x = msg.spawn.x;
      me.y = msg.spawn.y;
      me.spawnX = msg.spawn.x;
      me.spawnY = msg.spawn.y;
      document.getElementById("join-screen").style.display = "none";
      document.getElementById("hud").style.display = "block";
      renderHotbar();
      renderStatusBars();
      updatePlayerList();
    } else if (msg.type === "player_join") {
      players[msg.player.id] = msg.player;
      addChat("Server", `${msg.player.name} joined the game`);
      updatePlayerList();
    } else if (msg.type === "player_move") {
      if (msg.player.id !== myId) {
        players[msg.player.id] = msg.player;
      }
    } else if (msg.type === "player_leave") {
      if (players[msg.id]) {
        addChat("Server", `${players[msg.id].name} left the game`);
        delete players[msg.id];
        updatePlayerList();
      }
    } else if (msg.type === "block_update") {
      if (world[msg.y]) {
        world[msg.y][msg.x] = msg.val;
      }
    } else if (msg.type === "chat") {
      addChat(msg.name, msg.text);
    }
  };
}

function addChat(sender, text) {
  const log = document.getElementById("chat-log");
  const div = document.createElement("div");
  div.className = "chat-line";
  div.textContent = `<${sender}> ${text}`;
  log.appendChild(div);
  while (log.children.length > 7) log.removeChild(log.firstChild);
}

function updatePlayerList() {
  const list = Object.values(players);
  document.getElementById("online-count").textContent = list.length;
  document.getElementById("player-list").innerHTML =
    "<b>Players Online:</b><br>" + list.map(p => "• " + p.name).join("<br>");
}

function renderStatusBars() {
  const hb = document.getElementById("hearts-bar");
  const fb = document.getElementById("hunger-bar");
  hb.innerHTML = ""; fb.innerHTML = "";
  for (let i = 0; i < 10; i++) {
    const h = document.createElement("span");
    h.textContent = (i * 2 < me.hp) ? "❤️" : "🖤";
    h.style.fontSize = "14px";
    hb.appendChild(h);

    const f = document.createElement("span");
    f.textContent = "🍗";
    f.style.fontSize = "14px";
    fb.appendChild(f);
  }
}

function renderHotbar() {
  const hb = document.getElementById("hotbar");
  hb.innerHTML = "";
  inventory.forEach((slot, idx) => {
    const el = document.createElement("div");
    el.className = "slot" + (idx === selectedSlot ? " selected" : "");
    el.innerHTML = `<span class="slot-num">${idx + 1}</span>`;
    if (slot && slot.count > 0 && TEX[slot.id]) {
      const icon = document.createElement("canvas");
      icon.width = 28; icon.height = 28;
      const ig = icon.getContext("2d");
      ig.imageSmoothingEnabled = false;
      ig.drawImage(TEX[slot.id], 0, 0, 28, 28);
      el.appendChild(icon);
      const cnt = document.createElement("span");
      cnt.className = "slot-count";
      cnt.textContent = slot.count;
      el.appendChild(cnt);
    }
    hb.appendChild(el);
  });
  const cur = inventory[selectedSlot];
  document.getElementById("item-label").textContent =
    (cur && cur.count > 0 && BLOCKS[cur.id]) ? BLOCKS[cur.id].name : "";
}

function giveItem(id, amount) {
  if (!id || id === 9 || id === 13) return;
  for (let s of inventory) {
    if (s && s.id === id && s.count < 64) {
      const add = Math.min(64 - s.count, amount);
      s.count += add;
      amount -= add;
      if (amount <= 0) { renderHotbar(); return; }
    }
  }
  for (let i = 0; i < inventory.length; i++) {
    if (!inventory[i] || inventory[i].count <= 0) {
      inventory[i] = { id, count: Math.min(64, amount) };
      renderHotbar();
      return;
    }
  }
}

function countItem(id) {
  return inventory.reduce((acc, s) => (s && s.id === id) ? acc + s.count : acc, 0);
}

function consumeItem(id, amount) {
  for (let i = 0; i < inventory.length; i++) {
    const s = inventory[i];
    if (s && s.id === id) {
      const take = Math.min(s.count, amount);
      s.count -= take;
      amount -= take;
      if (s.count <= 0) inventory[i] = null;
      if (amount <= 0) break;
    }
  }
  renderHotbar();
}

function toggleCrafting() {
  const modal = document.getElementById("craft-modal");
  const open = modal.style.display === "block";
  modal.style.display = open ? "none" : "block";
  if (!open) {
    const list = document.getElementById("recipes-list");
    list.innerHTML = "";
    RECIPES.forEach(r => {
      const row = document.createElement("div");
      row.className = "recipe-item";
      const can = countItem(r.needId) >= r.needCount;
      row.innerHTML = `<span>${r.label}</span>`;
      const btn = document.createElement("button");
      btn.className = "recipe-btn";
      btn.textContent = "Craft";
      btn.disabled = !can;
      btn.onclick = () => {
        if (countItem(r.needId) >= r.needCount) {
          consumeItem(r.needId, r.needCount);
          giveItem(r.out, r.count);
          toggleCrafting();
          toggleCrafting();
        }
      };
      row.appendChild(btn);
      list.appendChild(row);
    });
  }
}

// Controls
const keys = {};
let mouse = { x: 0, y: 0, left: false, right: false };
let mining = { bx: -1, by: -1, progress: 0 };

window.addEventListener("keydown", e => {
  const chatInput = document.getElementById("chat-input");
  if (document.activeElement === chatInput) {
    if (e.key === "Enter") {
      const txt = chatInput.value.trim();
      if (txt && ws && ws.readyState === 1) {
        ws.send(JSON.stringify({ type: "chat", text: txt }));
      }
      chatInput.value = "";
      chatInput.style.display = "none";
      chatInput.blur();
    } else if (e.key === "Escape") {
      chatInput.style.display = "none";
      chatInput.blur();
    }
    return;
  }

  if (e.key === "t" || e.key === "T") {
    e.preventDefault();
    chatInput.style.display = "block";
    chatInput.focus();
    return;
  }
  if (e.key === "e" || e.key === "E") {
    toggleCrafting();
    return;
  }
  if (e.key === "r" || e.key === "R") {
    me.x = me.spawnX;
    me.y = me.spawnY;
    me.vx = 0; me.vy = 0;
    return;
  }
  if (e.key >= "1" && e.key <= "9") {
    selectedSlot = parseInt(e.key) - 1;
    renderHotbar();
  }
  keys[e.code] = true;
});

window.addEventListener("keyup", e => { keys[e.code] = false; });

window.addEventListener("wheel", e => {
  selectedSlot = (selectedSlot + (e.deltaY > 0 ? 1 : 8)) % 9;
  renderHotbar();
});

const canvas = document.getElementById("game");
const ctx = canvas.getContext("2d");

function resize() {
  canvas.width = window.innerWidth;
  canvas.height = window.innerHeight;
}
window.addEventListener("resize", resize);
resize();

canvas.addEventListener("mousemove", e => {
  mouse.x = e.clientX;
  mouse.y = e.clientY;
});
canvas.addEventListener("mousedown", e => {
  if (!myId) return;
  if (e.button === 0) mouse.left = true;
  if (e.button === 2) {
    mouse.right = true;
    tryPlaceBlock();
  }
});
window.addEventListener("mouseup", e => {
  if (e.button === 0) { mouse.left = false; mining.progress = 0; }
  if (e.button === 2) mouse.right = false;
});
canvas.addEventListener("contextmenu", e => e.preventDefault());

function isSolid(bx, by) {
  if (bx < 0 || bx >= WORLD_W || by < 0 || by >= WORLD_H) return true;
  const id = world[by]?.[bx] || 0;
  return BLOCKS[id]?.solid || false;
}

function getTargetBlock() {
  const camX = me.x * TILE - canvas.width / 2;
  const camY = me.y * TILE - canvas.height / 2;
  const wx = (mouse.x + camX) / TILE;
  const wy = (mouse.y + camY) / TILE;
  const bx = Math.floor(wx);
  const by = Math.floor(wy);
  const dist = Math.hypot(bx + 0.5 - me.x, by + 0.5 - (me.y - 0.9));
  return { bx, by, inRange: dist <= 5.5 };
}

function tryPlaceBlock() {
  const cur = inventory[selectedSlot];
  if (!cur || cur.count <= 0) return;
  const { bx, by, inRange } = getTargetBlock();
  if (!inRange || bx < 0 || bx >= WORLD_W || by < 0 || by >= WORLD_H - 1) return;
  const existing = world[by][bx];
  if (existing !== 0 && existing !== 9) return;

  // Prevent placing inside player hitbox
  if (BLOCKS[cur.id].solid) {
    const px1 = me.x - me.w / 2, px2 = me.x + me.w / 2;
    const py1 = me.y - me.h, py2 = me.y;
    if (bx + 1 > px1 && bx < px2 && by + 1 > py1 && by < py2) return;
  }

  world[by][bx] = cur.id;
  me.swing = 1.0;
  if (ws && ws.readyState === 1) {
    ws.send(JSON.stringify({ type: "block", x: bx, y: by, val: cur.id }));
  }
  consumeItem(cur.id, 1);
}

// Physics & update loop
let lastNetSend = 0;
function update(dt) {
  if (!myId || !world.length) return;
  worldTime = (worldTime + dt * 0.015) % 1;

  // Horizontal movement
  const speed = 6.2;
  let move = 0;
  if (keys["KeyA"] || keys["ArrowLeft"]) move -= 1;
  if (keys["KeyD"] || keys["ArrowRight"]) move += 1;
  me.vx = move * speed;
  if (move !== 0) me.dir = move;

  // Check if in water
  const feetBlock = world[Math.floor(me.y - 0.2)]?.[Math.floor(me.x)] || 0;
  const inWater = feetBlock === 9;

  // Jump / Swim
  if ((keys["KeyW"] || keys["ArrowUp"] || keys["Space"])) {
    if (inWater) {
      me.vy = -4.5;
    } else if (me.onGround) {
      me.vy = -10.8;
      me.onGround = false;
    }
  }

  // Gravity
  me.vy += (inWater ? 12 : 28) * dt;
  if (inWater && me.vy > 3.5) me.vy = 3.5;
  if (me.vy > 22) me.vy = 22;

  // Move X + collision
  me.x += me.vx * dt;
  resolveCollisionX();

  // Move Y + collision
  me.y += me.vy * dt;
  me.onGround = false;
  resolveCollisionY();

  // Mining
  if (mouse.left) {
    me.swing = Math.max(me.swing, 0.8);
    const { bx, by, inRange } = getTargetBlock();
    const id = world[by]?.[bx] || 0;
    if (inRange && id !== 0 && id !== 9 && id !== 13) {
      if (mining.bx !== bx || mining.by !== by) {
        mining.bx = bx; mining.by = by; mining.progress = 0;
      }
      mining.progress += dt / (BLOCKS[id].hard || 0.6);
      if (mining.progress >= 1) {
        world[by][bx] = 0;
        giveItem(id, 1);
        if (ws && ws.readyState === 1) {
          ws.send(JSON.stringify({ type: "block", x: bx, y: by, val: 0 }));
        }
        mining.progress = 0;
      }
    } else {
      mining.progress = 0;
    }
  }

  if (me.swing > 0) me.swing = Math.max(0, me.swing - dt * 4);

  // HUD coordinates & time
  document.getElementById("coords").textContent = `${Math.floor(me.x)}, ${WORLD_H - Math.floor(me.y)}`;
  document.getElementById("time-label").textContent = worldTime < 0.55 ? "Day" : "Night";

  // Network sync
  const now = performance.now();
  if (ws && ws.readyState === 1 && now - lastNetSend > 45) {
    lastNetSend = now;
    const heldId = inventory[selectedSlot]?.id || 0;
    ws.send(JSON.stringify({
      type: "move",
      x: me.x, y: me.y,
      dir: me.dir,
      held: heldId,
      swing: me.swing,
      hp: me.hp
    }));
  }
}

function resolveCollisionX() {
  const hw = me.w / 2;
  const top = Math.floor(me.y - me.h + 0.05);
  const bot = Math.floor(me.y - 0.05);
  if (me.vx > 0) {
    const right = Math.floor(me.x + hw);
    for (let y = top; y <= bot; y++) {
      if (isSolid(right, y)) {
        me.x = right - hw;
        me.vx = 0;
        break;
      }
    }
  } else if (me.vx < 0) {
    const left = Math.floor(me.x - hw);
    for (let y = top; y <= bot; y++) {
      if (isSolid(left, y)) {
        me.x = left + 1 + hw;
        me.vx = 0;
        break;
      }
    }
  }
}

function resolveCollisionY() {
  const hw = me.w / 2 - 0.04;
  const left = Math.floor(me.x - hw);
  const right = Math.floor(me.x + hw);
  if (me.vy > 0) {
    const bot = Math.floor(me.y);
    for (let x = left; x <= right; x++) {
      if (isSolid(x, bot)) {
        me.y = bot;
        me.vy = 0;
        me.onGround = true;
        break;
      }
    }
  } else if (me.vy < 0) {
    const top = Math.floor(me.y - me.h);
    for (let x = left; x <= right; x++) {
      if (isSolid(x, top)) {
        me.y = top + 1 + me.h;
        me.vy = 0;
        break;
      }
    }
  }
}

// Draw Minecraft character
function drawCharacter(p, isMe, walkPhase) {
  const px = p.x * TILE;
  const py = p.y * TILE;
  const dir = p.dir || 1;
  const skin = p.skin || 0;

  const palettes = [
    { hair: "#3b2716", skin: "#e0aa84", shirt: "#00a8a8", pants: "#3b449b" }, // Steve
    { hair: "#d4792a", skin: "#f2c19d", shirt: "#5da632", pants: "#5c422c" }, // Alex
    { hair: "#555555", skin: "#d9a37c", shirt: "#8c969e", pants: "#464d54" }  // Knight
  ];
  const pal = palettes[skin % palettes.length];

  ctx.save();
  ctx.translate(px, py);

  // Name tag
  ctx.font = "bold 13px 'Courier New', monospace";
  ctx.textAlign = "center";
  const tagW = ctx.measureText(p.name).width + 10;
  ctx.fillStyle = "rgba(0,0,0,0.45)";
  ctx.fillRect(-tagW / 2, -88, tagW, 18);
  ctx.fillStyle = "#fff";
  ctx.fillText(p.name, 0, -75);

  ctx.scale(dir, 1);

  const legSwing = Math.sin(walkPhase) * 0.45;
  const armSwing = -legSwing + (p.swing ? Math.sin(p.swing * Math.PI) * 1.3 : 0);

  // Back leg
  ctx.save();
  ctx.translate(0, -26);
  ctx.rotate(-legSwing);
  ctx.fillStyle = "#2b3275";
  ctx.fillRect(-5, 0, 10, 26);
  ctx.restore();

  // Front leg
  ctx.save();
  ctx.translate(0, -26);
  ctx.rotate(legSwing);
  ctx.fillStyle = pal.pants;
  ctx.fillRect(-5, 0, 10, 26);
  ctx.restore();

  // Torso
  ctx.fillStyle = pal.shirt;
  ctx.fillRect(-6, -50, 12, 24);

  // Head
  ctx.fillStyle = pal.skin;
  ctx.fillRect(-9, -68, 18, 18);
  // Hair
  ctx.fillStyle = pal.hair;
  ctx.fillRect(-9, -68, 18, 5);
  ctx.fillRect(-9, -63, 4, 5);
  // Eye
  ctx.fillStyle = "#fff";
  ctx.fillRect(3, -61, 4, 3);
  ctx.fillStyle = "#3f2a75";
  ctx.fillRect(5, -61, 2, 3);

  // Front Arm + held item
  ctx.save();
  ctx.translate(0, -47);
  ctx.rotate(armSwing);
  ctx.fillStyle = pal.shirt;
  ctx.fillRect(-4, 0, 8, 8);
  ctx.fillStyle = pal.skin;
  ctx.fillRect(-4, 8, 8, 14);
  if (p.held && TEX[p.held]) {
    ctx.drawImage(TEX[p.held], 2, 14, 14, 14);
  }
  ctx.restore();

  ctx.restore();
}

function render() {
  if (!myId || !world.length) {
    requestAnimationFrame(render);
    return;
  }

  ctx.imageSmoothingEnabled = false;

  // Sky color based on day/night
  const isNight = worldTime >= 0.55;
  ctx.fillStyle = isNight ? "#0d1426" : "#78a7ff";
  ctx.fillRect(0, 0, canvas.width, canvas.height);

  // Sun / Moon
  const celestialX = canvas.width * (0.15 + ((worldTime % 0.5) * 1.4));
  const celestialY = 90 + Math.abs(0.25 - (worldTime % 0.5)) * 180;
  ctx.fillStyle = isNight ? "#e6eeff" : "#fff48f";
  ctx.fillRect(celestialX, celestialY, 44, 44);

  const camX = Math.floor(me.x * TILE - canvas.width / 2);
  const camY = Math.floor(me.y * TILE - canvas.height / 2);

  ctx.save();
  ctx.translate(-camX, -camY);

  const startX = Math.max(0, Math.floor(camX / TILE) - 1);
  const endX = Math.min(WORLD_W - 1, Math.ceil((camX + canvas.width) / TILE) + 1);
  const startY = Math.max(0, Math.floor(camY / TILE) - 1);
  const endY = Math.min(WORLD_H - 1, Math.ceil((camY + canvas.height) / TILE) + 1);

  for (let y = startY; y <= endY; y++) {
    for (let x = startX; x <= endX; x++) {
      const id = world[y][x];
      if (id !== 0 && TEX[id]) {
        ctx.drawImage(TEX[id], x * TILE, y * TILE, TILE, TILE);
      } else if (y > 52) {
        // Underground cave background wall
        ctx.fillStyle = "#2b2420";
        ctx.fillRect(x * TILE, y * TILE, TILE, TILE);
      }

      // Depth / Night darkness overlay
      if (id !== 15) {
        let dark = 0;
        if (isNight) dark = 0.42;
        if (y > 56) dark = Math.max(dark, Math.min(0.75, (y - 56) * 0.02));
        if (dark > 0) {
          ctx.fillStyle = `rgba(0,0,0,${dark})`;
          ctx.fillRect(x * TILE, y * TILE, TILE, TILE);
        }
      }
    }
  }

  // Draw other players
  const t = performance.now() * 0.012;
  for (const id in players) {
    if (id !== myId) {
      drawCharacter(players[id], false, t);
    }
  }

  // Draw local player
  const moving = Math.abs(me.vx) > 0.1;
  drawCharacter({
    name: document.getElementById("player-name").value || "Steve",
    x: me.x, y: me.y, dir: me.dir,
    skin: selectedSkin,
    held: inventory[selectedSlot]?.id || 0,
    swing: me.swing
  }, true, moving ? t : 0);

  // Target block highlight + mining cracks
  const { bx, by, inRange } = getTargetBlock();
  if (inRange && bx >= 0 && bx < WORLD_W && by >= 0 && by < WORLD_H) {
    ctx.strokeStyle = "rgba(0,0,0,0.75)";
    ctx.lineWidth = 2;
    ctx.strokeRect(bx * TILE + 1, by * TILE + 1, TILE - 2, TILE - 2);

    if (mining.progress > 0 && mining.bx === bx && mining.by === by) {
      ctx.fillStyle = `rgba(0,0,0,${mining.progress * 0.55})`;
      ctx.fillRect(bx * TILE, by * TILE, TILE, TILE);
    }
  }

  ctx.restore();
}

let lastTime = performance.now();
function loop(now) {
  const dt = Math.min(0.05, (now - lastTime) / 1000);
  lastTime = now;
  update(dt);
  render();
  requestAnimationFrame(loop);
}
requestAnimationFrame(loop);
</script>
</body>
</html>
"""

async def index(request):
    return web.Response(text=HTML_PAGE, content_type="text/html")

app = web.Application()
app.router.add_get("/", index)
app.router.add_get("/ws", ws_handler)

if __name__ == "__main__":
    print(f"Starting Minecraft 2D Multiplayer Server on port {PORT}...")
    web.run_app(app, host="0.0.0.0", port=PORT)
