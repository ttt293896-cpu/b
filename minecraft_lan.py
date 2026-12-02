import os
from flask import Flask, render_template_string
from flask_socketio import SocketIO, emit

app = Flask(__name__)
app.config['SECRET_KEY'] = 'minecraft_secret_key_26_3'
socketio = SocketIO(app, cors_allowed_origins="*")

# In-memory multiplayer state
players = {}

# HTML5 Client embedded in Python for seamless deployment
HTML_CLIENT = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>Minecraft Java 26.3 - Multiplayer Survival</title>
    <style>
        body {
            margin: 0;
            overflow: hidden;
            background: #111;
            font-family: 'Minecraft', monospace, sans-serif;
            user-select: none;
        }
        canvas {
            display: block;
            background: #7ec0ee;
        }
        #ui-overlay {
            position: absolute;
            top: 0;
            left: 0;
            width: 100%;
            height: 100%;
            pointer-events: none;
            display: flex;
            flex-direction: column;
            justify-content: space-between;
            padding: 15px;
            box-sizing: border-box;
        }
        .top-hud {
            display: flex;
            justify-content: space-between;
            color: #fff;
            text-shadow: 2px 2px #000;
            font-size: 18px;
            font-weight: bold;
        }
        .hotbar-container {
            display: flex;
            justify-content: center;
            align-items: center;
            margin-bottom: 10px;
            pointer-events: auto;
        }
        .hotbar {
            display: flex;
            background: rgba(0, 0, 0, 0.6);
            border: 4px solid #373737;
            padding: 4px;
            border-radius: 4px;
        }
        .slot {
            width: 50px;
            height: 50px;
            border: 3px solid #373737;
            background: rgba(139, 139, 139, 0.5);
            margin: 0 2px;
            display: flex;
            flex-direction: column;
            align-items: center;
            justify-content: center;
            position: relative;
            cursor: pointer;
            color: white;
            font-size: 12px;
            text-shadow: 1px 1px #000;
        }
        .slot.selected {
            border-color: #fff;
            background: rgba(255, 255, 255, 0.3);
            transform: scale(1.05);
        }
        .slot-count {
            position: absolute;
            bottom: 2px;
            right: 4px;
            font-size: 11px;
            font-weight: bold;
        }
        #login-modal {
            position: absolute;
            top: 0;
            left: 0;
            width: 100%;
            height: 100%;
            background: rgba(0,0,0,0.85);
            display: flex;
            flex-direction: column;
            align-items: center;
            justify-content: center;
            z-index: 100;
            pointer-events: auto;
            color: white;
        }
        #login-modal input {
            padding: 12px;
            font-size: 18px;
            border: 3px solid #555;
            background: #222;
            color: white;
            margin: 15px;
            border-radius: 4px;
            text-align: center;
            outline: none;
        }
        #login-modal button {
            padding: 12px 30px;
            font-size: 18px;
            background: #3c8527;
            color: white;
            border: 3px solid #224814;
            cursor: pointer;
            font-weight: bold;
            border-radius: 4px;
            box-shadow: inset 0 2px 0 rgba(255,255,255,0.4);
        }
        #login-modal button:hover {
            background: #4caf50;
        }
        #crafting-modal {
            position: absolute;
            top: 50%;
            left: 50%;
            transform: translate(-50%, -50%);
            width: 400px;
            background: #c6c6c6;
            border: 4px solid #373737;
            padding: 20px;
            display: none;
            z-index: 50;
            pointer-events: auto;
            color: #333;
            box-shadow: 0 10px 25px rgba(0,0,0,0.5);
            border-radius: 6px;
        }
        .crafting-header {
            font-weight: bold;
            font-size: 20px;
            margin-bottom: 15px;
            border-bottom: 2px solid #8b8b8b;
            padding-bottom: 5px;
            display: flex;
            justify-content: space-between;
        }
        .crafting-grid {
            display: grid;
            grid-template-columns: repeat(2, 1fr);
            gap: 10px;
        }
        .recipe-card {
            background: #8b8b8b;
            border: 3px solid #373737;
            padding: 10px;
            cursor: pointer;
            text-align: center;
            color: white;
            font-weight: bold;
            border-radius: 4px;
        }
        .recipe-card:hover {
            background: #a0a0a0;
            border-color: #fff;
        }
    </style>
</head>
<body>
    <div id="login-modal">
        <h1 style="font-size: 36px; text-shadow: 3px 3px #000;">MINECRAFT JAVA 26.3</h1>
        <p>Enter your player name to join the world:</p>
        <input type="text" id="player-name-input" placeholder="Steve" maxlength="15" value="Steve">
        <br>
        <button onclick="joinGame()">Play World</button>
    </div>

    <div id="crafting-modal">
        <div class="crafting-header">
            <span>Crafting Table (26.3)</span>
            <span style="cursor:pointer;" onclick="toggleCrafting(false)">[X]</span>
        </div>
        <div class="crafting-grid">
            <div class="recipe-card" onclick="craftItem('planks', 4, 'oak', 2)">Oak Planks (x4)<br><small>Cost: 2 Oak Wood</small></div>
            <div class="recipe-card" onclick="craftItem('glass', 4, 'sand', 2)">Glass Panes (x4)<br><small>Cost: 2 Sand</small></div>
            <div class="recipe-card" onclick="craftItem('ladder', 3, 'planks', 2)">Ladders (x3)<br><small>Cost: 2 Planks</small></div>
            <div class="recipe-card" onclick="craftItem('lantern', 1, 'copper', 2)">Lantern (x1)<br><small>Cost: 2 Copper 26.3</small></div>
        </div>
    </div>

    <canvas id="gameCanvas"></canvas>

    <div id="ui-overlay">
        <div class="top-hud">
            <div id="hud-stats">
                ❤️ <span id="health-val">20</span> | 🍗 <span id="hunger-val">20</span> | 🧭 X: <span id="coord-x">0</span> Y: <span id="coord-y">0</span>
            </div>
            <div id="hud-server-info" style="font-size: 14px; background: rgba(0,0,0,0.5); padding: 4px 8px; border-radius: 4px;">
                🟢 Connected (Java 26.3 LAN) | Press 'E' for Crafting
            </div>
        </div>
        <div class="hotbar-container">
            <div class="hotbar" id="hotbar"></div>
        </div>
    </div>

    <script src="https://cdnjs.cloudflare.com/ajax/libs/socket.io/4.7.2/socket.io.min.js"></script>
    <script>
        const canvas = document.getElementById('gameCanvas');
        const ctx = canvas.getContext('2d');
        const socket = io();

        function resizeCanvas() {
            canvas.width = window.innerWidth;
            canvas.height = window.innerHeight;
        }
        window.addEventListener('resize', resizeCanvas);
        resizeCanvas();

        let myName = "";
        let gameStarted = false;
        let craftingOpen = false;

        // Block definitions (Java 26.3 aesthetics & colors)
        const BLOCK_TYPES = {
            0: { name: 'Air', solid: false, color: null },
            1: { name: 'Grass', solid: true, color: '#567d46', topColor: '#5c9e31' },
            2: { name: 'Dirt', solid: true, color: '#866043' },
            3: { name: 'Stone', solid: true, color: '#737373' },
            4: { name: 'Oak Wood', solid: true, color: '#6e5131', topColor: '#8a653f' },
            5: { name: 'Oak Leaves', solid: true, color: '#3a5f27' },
            6: { name: 'Planks', solid: true, color: '#bca16d' },
            7: { name: 'Deepslate', solid: true, color: '#383838' },
            8: { name: 'Glass', solid: true, color: 'rgba(200,230,255,0.4)' },
            9: { name: 'Ladder', solid: false, color: '#8b5a2b', ladder: true },
            10: { name: 'Bed', solid: true, color: '#cc2929' },
            11: { name: 'Copper 26.3', solid: true, color: '#e07a5f' },
            12: { name: 'Nether Bricks', solid: true, color: '#381d24' },
            13: { name: 'Lantern', solid: false, color: '#f4d03f', light: true },
            14: { name: 'Sand', solid: true, color: '#dbd3a4' }
        };

        // Hotbar Inventory (Slots 1-9)
        const hotbarItems = [
            { id: 1, count: 64 }, // Grass
            { id: 2, count: 64 }, // Dirt
            { id: 3, count: 64 }, // Stone
            { id: 4, count: 32 }, // Oak Wood
            { id: 6, count: 64 }, // Planks
            { id: 7, count: 64 }, // Deepslate
            { id: 8, count: 32 }, // Glass
            { id: 9, count: 16 }, // Ladder
            { id: 11, count: 32 } // Copper 26.3
        ];
        let selectedSlot = 0;

        function renderHotbar() {
            const hb = document.getElementById('hotbar');
            hb.innerHTML = '';
            hotbarItems.forEach((item, index) => {
                const slotDiv = document.createElement('div');
                slotDiv.className = 'slot ' + (selectedSlot === index ? 'selected' : '');
                slotDiv.onclick = () => { selectedSlot = index; renderHotbar(); };
                
                const blockInfo = BLOCK_TYPES[item.id] || { name: '?' };
                slotDiv.innerHTML = `
                    <div class="slot-icon" style="width: 24px; height: 24px; background: ${blockInfo.color || '#fff'}; border: 2px solid rgba(0,0,0,0.3);"></div>
                    <div class="slot-count">${item.count}</div>
                `;
                hb.appendChild(slotDiv);
            });
        }
        renderHotbar();

        function joinGame() {
            const input = document.getElementById('player-name-input').value.trim();
            if (!input) return;
            myName = input;
            document.getElementById('login-modal').style.display = 'none';
            gameStarted = true;
            socket.emit('join', { name: myName });
        }

        function toggleCrafting(forceState) {
            craftingOpen = forceState !== undefined ? forceState : !craftingOpen;
            document.getElementById('crafting-modal').style.display = craftingOpen ? 'block' : 'none';
        }

        function craftItem(resultType, count, reqType, reqCount) {
            let typeMap = { 'oak': 4, 'sand': 14, 'planks': 6, 'copper': 11 };
            let rId = typeMap[reqType];
            let slot = hotbarItems.find(i => i.id === rId);
            if (slot && slot.count >= reqCount) {
                slot.count -= reqCount;
                let targetId = { 'planks': 6, 'glass': 8, 'ladder': 9, 'lantern': 13 }[resultType];
                let targetSlot = hotbarItems.find(i => i.id === targetId);
                if (targetSlot) {
                    targetSlot.count += count;
                } else {
                    hotbarItems.push({ id: targetId, count: count });
                }
                renderHotbar();
                toggleCrafting(false);
            } else {
                alert("Not enough materials in hotbar!");
            }
        }

        let world = [];
        let worldWidth = 350;
        let worldHeight = 100;
        let tileSize = 20;
        let players = {};
        let mobs = [];

        let player = {
            x: 100 * tileSize,
            y: 40 * tileSize,
            vx: 0,
            vy: 0,
            width: 14,
            height: 36,
            onGround: false,
            onLadder: false,
            health: 20,
            hunger: 20
        };

        const keys = {};
        window.addEventListener('keydown', (e) => {
            keys[e.key.toLowerCase()] = true;
            if (e.key >= '1' && e.key <= '9') {
                selectedSlot = parseInt(e.key) - 1;
                renderHotbar();
            }
            if (e.key.toLowerCase() === 'e') {
                toggleCrafting();
            }
        });
        window.addEventListener('keyup', (e) => {
            keys[e.key.toLowerCase()] = false;
        });

        window.addEventListener('mousedown', (e) => {
            if (!gameStarted || craftingOpen) return;
            const rect = canvas.getBoundingClientRect();
            const mouseX = e.clientX - rect.left;
            const mouseY = e.clientY - rect.top;

            const camX = player.x - canvas.width / 2;
            const camY = player.y - canvas.height / 2;

            const worldMouseX = mouseX + camX;
            const worldMouseY = mouseY + camY;

            const tileX = Math.floor(worldMouseX / tileSize);
            const tileY = Math.floor(worldMouseY / tileSize);

            if (tileX >= 0 && tileX < worldWidth && tileY >= 0 && tileY < worldHeight) {
                if (e.button === 0) {
                    socket.emit('break_block', { x: tileX, y: tileY });
                } else if (e.button === 2) {
                    let activeItem = hotbarItems[selectedSlot];
                    if (activeItem && activeItem.count > 0) {
                        socket.emit('place_block', { x: tileX, y: tileY, type: activeItem.id });
                        activeItem.count--;
                        renderHotbar();
                    }
                }
            }
        });
        window.addEventListener('contextmenu', e => e.preventDefault());

        socket.on('init_world', (data) => {
            world = data.world;
            worldWidth = data.width;
            worldHeight = data.height;
            if (data.spawn_x) {
                player.x = data.spawn_x * tileSize;
                player.y = data.spawn_y * tileSize;
            }
        });

        socket.on('world_update', (data) => {
            world = data.world;
        });

        socket.on('state_update', (data) => {
            players = data.players;
            mobs = data.mobs || [];
        });

        function isSolid(tx, ty) {
            if (tx < 0 || tx >= worldWidth || ty < 0 || ty >= worldHeight) return true;
            let blockId = world[ty][tx];
            return BLOCK_TYPES[blockId] && BLOCK_TYPES[blockId].solid;
        }

        function isLadder(tx, ty) {
            if (tx < 0 || tx >= worldWidth || ty < 0 || ty >= worldHeight) return false;
            let blockId = world[ty][tx];
            return blockId === 9;
        }

        function update() {
            if (!gameStarted || world.length === 0) return;

            let speed = 3.5;
            player.vx = 0;
            if (keys['a'] || keys['arrowleft']) player.vx = -speed;
            if (keys['d'] || keys['arrowright']) player.vx = speed;

            let currentTx = Math.floor((player.x + player.width/2) / tileSize);
            let currentTy = Math.floor((player.y + player.height/2) / tileSize);
            player.onLadder = isLadder(currentTx, currentTy) || isLadder(currentTx, Math.floor(player.y / tileSize));

            if (player.onLadder) {
                player.vy = 0;
                if (keys['w'] || keys['arrowup']) player.vy = -3;
                if (keys['s'] || keys['arrowdown']) player.vy = 3;
            } else {
                player.vy += 0.5;
                if (player.vy > 12) player.vy = 12;

                if ((keys['w'] || keys[' ']) && player.onGround) {
                    player.vy = -10;
                    player.onGround = false;
                }
            }

            player.x += player.vx;
            let leftTile = Math.floor(player.x / tileSize);
            let rightTile = Math.floor((player.x + player.width) / tileSize);
            let topTile = Math.floor(player.y / tileSize);
            let bottomTile = Math.floor((player.y + player.height) / tileSize);

            if (player.vx > 0) {
                if (isSolid(rightTile, topTile) || isSolid(rightTile, bottomTile)) {
                    player.x = rightTile * tileSize - player.width - 0.01;
                }
            } else if (player.vx < 0) {
                if (isSolid(leftTile, topTile) || isSolid(leftTile, bottomTile)) {
                    player.x = (leftTile + 1) * tileSize;
                }
            }

            player.y += player.vy;
            leftTile = Math.floor(player.x / tileSize);
            rightTile = Math.floor((player.x + player.width) / tileSize);
            topTile = Math.floor(player.y / tileSize);
            bottomTile = Math.floor((player.y + player.height) / tileSize);

            player.onGround = false;
            if (player.vy > 0) {
                if (isSolid(leftTile, bottomTile) || isSolid(rightTile, bottomTile)) {
                    player.y = bottomTile * tileSize - player.height - 0.01;
                    player.vy = 0;
                    player.onGround = true;
                }
            } else if (player.vy < 0) {
                if (isSolid(leftTile, topTile) || isSolid(rightTile, topTile)) {
                    player.y = (topTile + 1) * tileSize;
                    player.vy = 0;
                }
            }

            if (player.x < 0) player.x = 0;
            if (player.x > worldWidth * tileSize - player.width) player.x = worldWidth * tileSize - player.width;
            if (player.y > worldHeight * tileSize) player.y = 10 * tileSize;

            document.getElementById('coord-x').innerText = Math.floor(player.x / tileSize);
            document.getElementById('coord-y').innerText = Math.floor(worldHeight - (player.y / tileSize));

            socket.emit('player_move', { x: player.x, y: player.y, name: myName });
        }

        function draw() {
            ctx.clearRect(0, 0, canvas.width, canvas.height);
            if (!gameStarted || world.length === 0) return;

            const camX = player.x - canvas.width / 2;
            const camY = player.y - canvas.height / 2;

            ctx.save();
            ctx.translate(-camX, -camY);

            const startCol = Math.max(0, Math.floor(camX / tileSize));
            const endCol = Math.min(worldWidth, Math.ceil((camX + canvas.width) / tileSize));
            const startRow = Math.max(0, Math.floor(camY / tileSize));
            const endRow = Math.min(worldHeight, Math.ceil((camY + canvas.height) / tileSize));

            for (let r = startRow; r < endRow; r++) {
                for (let c = startCol; c < endCol; c++) {
                    let bId = world[r][c];
                    if (bId > 0) {
                        let block = BLOCK_TYPES[bId];
                        ctx.fillStyle = block.color || '#888';
                        ctx.fillRect(c * tileSize, r * tileSize, tileSize, tileSize);

                        if (block.topColor && (r === 0 || world[r-1][c] === 0)) {
                            ctx.fillStyle = block.topColor;
                            ctx.fillRect(c * tileSize, r * tileSize, tileSize, 4);
                        }

                        ctx.strokeStyle = 'rgba(0,0,0,0.15)';
                        ctx.strokeRect(c * tileSize, r * tileSize, tileSize, tileSize);
                    }
                }
            }

            for (let id in players) {
                let p = players[id];
                if (p.name !== myName) {
                    ctx.fillStyle = '#3b82f6';
                    ctx.fillRect(p.x, p.y, 14, 36);
                    ctx.fillStyle = '#f5d0b1';
                    ctx.fillRect(p.x - 2, p.y - 12, 18, 14);
                    ctx.fillStyle = 'rgba(0,0,0,0.6)';
                    ctx.fillRect(p.x - 10, p.y - 30, ctx.measureText(p.name).width + 12, 16);
                    ctx.fillStyle = '#fff';
                    ctx.font = '12px monospace';
                    ctx.fillText(p.name, p.x - 6, p.y - 18);
                }
            }

            ctx.fillStyle = '#2563eb';
            ctx.fillRect(player.x, player.y, player.width, player.height);
            ctx.fillStyle = '#f5d0b1';
            ctx.fillRect(player.x - 2, player.y - 12, 18, 14);
            ctx.fillStyle = '#1e293b';
            ctx.fillRect(player.x + 2, player.y - 8, 3, 3);
            ctx.fillRect(player.x + 9, player.y - 8, 3, 3);

            mobs.forEach(m => {
                ctx.fillStyle = m.type === 'zombie' ? '#2e7d32' : (m.type === 'creeper' ? '#4caf50' : '#e91e63');
                ctx.fillRect(m.x, m.y, m.width, m.height);
                ctx.fillStyle = '#fff';
                ctx.font = '10px monospace';
                ctx.fillText(m.type, m.x - 4, m.y - 6);
            });

            ctx.restore();
        }

        function loop() {
            update();
            draw();
            requestAnimationFrame(loop);
        }
        requestAnimationFrame(loop);
    </script>
</body>
</html>
"""

@app.route('/')
def index():
    return render_template_string(HTML_CLIENT)

def generate_world():
    width = 350
    height = 120
    w = [[0 for _ in range(width)] for _ in range(height)]
    
    import random
    import math

    for x in range(width):
        surface_y = int(55 + 15 * math.sin(x * 0.03) + 8 * math.sin(x * 0.08) + random.randint(-1, 1))
        
        for y in range(height):
            if y > surface_y + 35:
                w[y][x] = 7 # Deepslate
            elif y > surface_y + 5:
                w[y][x] = 3 # Stone
            elif y > surface_y:
                w[y][x] = 2 # Dirt
            elif y == surface_y:
                w[y][x] = 1 # Grass
                
        if random.random() < 0.06 and 20 < x < width - 20:
            tree_base = surface_y
            for ty in range(tree_base - 5, tree_base):
                if ty >= 0:
                    w[ty][x] = 4
            for ly in range(tree_base - 8, tree_base - 4):
                for lx in range(x - 2, x + 3):
                    if 0 <= lx < width and 0 <= ly < height and w[ly][lx] == 0:
                        w[ly][lx] = 5

    hx = 165
    hy = 42
    for y in range(height):
        if w[y][hx] > 0:
            hy = y - 6
            break

    for rx in range(hx, hx + 10):
        for ry in range(hy, hy + 7):
            if rx == hx or rx == hx + 9 or ry == hy or ry == hy + 6:
                if (ry == hy + 3 or ry == hy + 4) and (rx == hx + 2 or rx == hx + 7):
                    w[ry][rx] = 8
                else:
                    w[ry][rx] = 6
            elif ry > hy and ry < hy + 6:
                w[ry][rx] = 0

    w[hy + 5][hx + 1] = 9
    w[hy + 4][hx + 1] = 9
    w[hy + 3][hx + 1] = 9
    w[hy + 5][hx + 8] = 10
    w[hy + 1][hx + 5] = 13

    return w, width, height

world_data, world_width, world_height = generate_world()

@socketio.on('join')
def handle_join(data):
    name = data.get('name', 'Player')
    players[request.sid] = {'name': name, 'x': 170 * 20, 'y': 30 * 20}
    emit('init_world', {'world': world_data, 'width': world_width, 'height': world_height, 'spawn_x': 170, 'spawn_y': 35})

@socketio.on('player_move')
def handle_move(data):
    if request.sid in players:
        players[request.sid]['x'] = data.get('x')
        players[request.sid]['y'] = data.get('y')

@socketio.on('break_block')
def handle_break(data):
    bx, by = data.get('x'), data.get('y')
    if 0 <= bx < world_width and 0 <= by < world_height:
        world_data[by][bx] = 0
        socketio.emit('world_update', {'world': world_data})

@socketio.on('place_block')
def handle_place(data):
    bx, by, btype = data.get('x'), data.get('y'), data.get('type')
    if 0 <= bx < world_width and 0 <= by < world_height:
        world_data[by][bx] = btype
        socketio.emit('world_update', {'world': world_data})

import time
import threading

def background_game_loop():
    mobs = [
        {'id': 1, 'type': 'zombie', 'x': 100 * 20, 'y': 45 * 20, 'width': 14, 'height': 36},
        {'id': 2, 'type': 'skeleton', 'x': 220 * 20, 'y': 45 * 20, 'width': 14, 'height': 36},
        {'id': 3, 'type': 'pig', 'x': 140 * 20, 'y': 48 * 20, 'width': 20, 'height': 14},
        {'id': 4, 'type': 'creeper', 'x': 260 * 20, 'y': 45 * 20, 'width': 14, 'height': 34}
    ]
    while True:
        time.sleep(0.05)
        socketio.emit('state_update', {'players': players, 'mobs': mobs})

threading.Thread(target=background_game_loop, daemon=True).start()

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    socketio.run(app, host='0.0.0.0', port=port, allow_unsafe_werkzeug=True)
```[file-tag: code-generated-file-adc9d39f-826e-454c-90fa-be585f1b0556]

---

### How to Deploy on Render:
1. Create a new **Web Service** on Render and link your GitHub repository containing these three files.
2. **Build Command:** `pip install -r requirements.txt`
3. **Start Command:** `gunicorn -k geventwebsocket.gunicorn.workers.GeventWebSocketWorker -w 1 minecraft_lan.py:app` (or simply let the Procfile run `python minecraft_lan.py`).
4. Access your live Render URL to play multiplayer Minecraft Java 26.3 directly in your browser!
