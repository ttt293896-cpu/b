import os
import socket
import random
from flask import Flask, render_template_string, request
from flask_socketio import SocketIO, emit, join_room

app = Flask(__name__)
app.config['SECRET_KEY'] = 'mine_lan_2026'
socketio = SocketIO(app, cors_allowed_origins="*", max_http_buffer_size=10 * 1024 * 1024)

# ==========================================
# מנוע עולם מיינקראפט 2D (רוחב 60, גובה 25 בלוקים)
# מזהי בלוקים: 0=אוויר, 1=אדמה, 2=דשא, 3=אבן, 4=עץ אלון, 5=לוחות עץ, 
# 6=זכוכית, 7=סולם, 8=מיטה, 9=נחושת, 10=לבני נתר (Nether), 11=פנס
# ==========================================
WORLD_WIDTH = 60
WORLD_HEIGHT = 25

def generate_default_world():
    w = [[0 for _ in range(WORLD_HEIGHT)] for _ in range(WORLD_WIDTH)]
    for x in range(WORLD_WIDTH):
        for y in range(WORLD_HEIGHT):
            if y > 18:
                w[x][y] = 3  # אבן עמוקה
            elif y > 15:
                w[x][y] = 1  # אדמה
            elif y == 15:
                w[x][y] = 2  # דשא למעלה
    # בניית בית התחלתי במרכז (כמו בתמונה)
    for x in range(25, 33):
        for y in range(10, 15):
            if x == 25 or x == 32 or y == 10 or y == 14:
                w[x][y] = 5  # קירות עץ
            else:
                w[x][y] = 0  # פנים הבית
    # חלונות וסולם
    w[26][12] = 6
    w[26][13] = 6
    w[31][12] = 7  # סולם
    w[31][13] = 7
    w[31][11] = 7
    w[28][13] = 8  # מיטה
    return w

world_grid = generate_default_world()

game_state = {
    "players": {}  # sid -> {name, x, y, color, slot}
}

@app.route('/')
def index():
    return render_template_string(HTML_TEMPLATE)

@socketio.on('join_game')
def handle_join(data):
    sid = request.sid
    name = data.get('name', 'שחקן').strip()[:12] or 'סטיב'
    
    used_slots = [p["slot"] for p in game_state["players"].values()]
    slot = 1 if 1 not in used_slots else 2
    color = "#3b82f6" if slot == 1 else "#ef4444"
    
    # מיקום התחלתי בצדדים
    spawn_x = 10 if slot == 1 else 45
    
    game_state["players"][sid] = {
        "name": name,
        "x": spawn_x,
        "y": 14,
        "color": color,
        "slot": slot,
        "inventory": {1: 64, 4: 64, 5: 64, 6: 32, 7: 32, 8: 10, 9: 64, 10: 64, 11: 32},
        "selected_block": 4
    }
    
    emit('init_world', {
        "world": world_grid,
        "players": game_state["players"],
        "my_sid": sid
    })
    socketio.emit('update_players', game_state["players"])

@socketio.on('player_move')
def handle_move(data):
    sid = request.sid
    if sid in game_state["players"]:
        p = game_state["players"][sid]
        p["x"] = max(0, min(WORLD_WIDTH - 1, data.get("x", p["x"])))
        p["y"] = max(0, min(WORLD_HEIGHT - 1, data.get("y", p["y"])))
        socketio.emit('update_players', game_state["players"], include_self=False)

@socketio.on('modify_block')
def handle_modify(data):
    sid = request.sid
    if sid not in game_state["players"]:
        return
    x = data.get("x")
    y = data.get("y")
    action = data.get("action")  # 'break' or 'place'
    block_type = data.get("block_type", 4)
    
    if 0 <= x < WORLD_WIDTH and 0 <= y < WORLD_HEIGHT:
        if action == 'break':
            world_grid[x][y] = 0
        elif action == 'place':
            world_grid[x][y] = block_type
            
        socketio.emit('world_updated', {"world": world_grid})

@socketio.on('disconnect')
def handle_disconnect():
    sid = request.sid
    if sid in game_state["players"]:
        del game_state["players"][sid]
        socketio.emit('update_players', game_state["players"])

# ==========================================
# קוד הלקוח (HTML5 Canvas + פיזיקת מיינקראפט 2D + בורר בלוקים של 26.3)
# ==========================================
HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="he" dir="rtl">
<head>
    <meta charset="UTF-8">
    <title>Minecraft 2D LAN - 26.3 Edition</title>
    <script src="https://cdnjs.cloudflare.com/ajax/libs/socket.io/4.7.2/socket.io.min.js"></script>
    <style>
        body {
            margin: 0; background: #0f172a; color: white; font-family: sans-serif;
            display: flex; flex-direction: column; align-items: center; justify-content: center;
            height: 100vh; overflow: hidden; user-select: none;
        }
        #gameCanvas {
            border: 4px solid #334155; border-radius: 12px; box-shadow: 0 10px 30px rgba(0,0,0,0.8);
            background: #7ca6c7;
        }
        .ui-box {
            margin-top: 10px; display: flex; gap: 15px; align-items: center; background: rgba(30,41,59,0.9);
            padding: 10px 20px; border-radius: 12px; border: 2px solid #475569;
        }
        .hotbar { display: flex; gap: 6px; }
        .slot {
            width: 42px; height: 42px; background: #334155; border: 2px solid #64748b;
            border-radius: 6px; display: flex; align-items: center; justify-content: center;
            cursor: pointer; font-weight: bold; font-size: 0.8rem; position: relative;
        }
        .slot.selected { border-color: #facc15; transform: scale(1.08); background: #475569; }
        .login-screen {
            position: fixed; inset: 0; background: rgba(15,23,42,0.95); display: flex;
            align-items: center; justify-content: center; z-index: 100;
        }
        .login-box {
            background: #1e293b; padding: 30px; border-radius: 16px; border: 2px solid #facc15;
            text-align: center; width: 320px; box-shadow: 0 20px 40px rgba(0,0,0,0.9);
        }
        input { padding: 12px; width: 85%; border-radius: 8px; border: 1px solid #64748b; background: #0f172a; color: white; font-size: 1rem; margin: 15px 0; text-align: center; }
        button { background: #facc15; color: black; font-weight: bold; border: none; padding: 12px 24px; border-radius: 8px; cursor: pointer; font-size: 1rem; }
    </style>
</head>
<body>

<div id="loginScreen" class="login-screen">
    <div class="login-box">
        <h2 style="color: #facc15; margin-top:0;">⛏️ Minecraft 2D (26.3)</h2>
        <p>הכנס לשרת ושחק עם חבר שלך ב-LAN או ברשת!</p>
        <input type="text" id="playerName" placeholder="השם שלך..." maxlength="12" value="סטיב">
        <br>
        <button onclick="joinServer()">התחל לשחק! 🚀</button>
    </div>
</div>

<canvas id="gameCanvas" width="800" height="500"></canvas>

<div class="ui-box">
    <span>סרגל כלים (1-9):</span>
    <div class="hotbar" id="hotbar">
        <div class="slot selected" onclick="selectSlot(1, 4)" title="עץ אלון">🪵</div>
        <div class="slot" onclick="selectSlot(2, 5)" title="לוחות עץ">📦</div>
        <div class="slot" onclick="selectSlot(3, 6)" title="זכוכית">🪟</div>
        <div class="slot" onclick="selectSlot(4, 7)" title="סולם">🪜</div>
        <div class="slot" onclick="selectSlot(5, 8)" title="מיטה">🛏️</div>
        <div class="slot" onclick="selectSlot(6, 9)" title="נחושת 26.3">🟧</div>
        <div class="slot" onclick="selectSlot(7, 10)" title="לבני נתר">🧱</div>
        <div class="slot" onclick="selectSlot(8, 11)" title="פנס">🏮</div>
        <div class="slot" onclick="selectSlot(9, 1)" title="אדמה">🟫</div>
    </div>
    <span style="font-size: 0.85rem; color: #94a3b8;">מקשים: A/D תנועה | W / רווח קפיצה | לחיצה שמאלית לשבור | לחיצה ימנית להניח</span>
</div>

<script>
    const socket = io();
    const canvas = document.getElementById('gameCanvas');
    const ctx = canvas.getContext('2d');

    let world = [];
    let players = {};
    let mySid = null;
    let selectedBlockType = 4;
    const TILE_SIZE = 32;

    const keys = { w: false, a: false, s: false, d: false };
    let myX = 10, myY = 10;
    let myVelY = 0;
    let isGrounded = false;

    function joinServer() {
        const name = document.getElementById('playerName').value.trim() || 'סטיב';
        socket.emit('join_game', { name });
        document.getElementById('loginScreen').style.display = 'none';
    }

    socket.on('init_world', (data) => {
        world = data.world;
        players = data.players;
        mySid = data.my_sid;
        if (players[mySid]) {
            myX = players[mySid].x;
            myY = players[mySid].y;
        }
        requestAnimationFrame(gameLoop);
    });

    socket.on('update_players', (serverPlayers) => {
        players = serverPlayers;
    });

    socket.on('world_updated', (data) => {
        world = data.world;
    });

    function selectSlot(slotNum, blockId) {
        document.querySelectorAll('.slot').forEach(s => s.classList.remove('selected'));
        document.querySelectorAll('.slot')[slotNum - 1].classList.add('selected');
        selectedBlockType = blockId;
    }

    window.addEventListener('keydown', (e) => {
        if (e.key === 'a' || e.key === 'A' || e.key === 'ArrowLeft') keys.a = true;
        if (e.key === 'd' || e.key === 'D' || e.key === 'ArrowRight') keys.d = true;
        if ((e.key === 'w' || e.key === 'W' || e.key === ' ' || e.key === 'ArrowUp') && (isGrounded || checkLadder(Math.floor(myX), Math.floor(myY)))) {
            myVelY = -0.32;
            isGrounded = false;
        }
    });

    window.addEventListener('keyup', (e) => {
        if (e.key === 'a' || e.key === 'A' || e.key === 'ArrowLeft') keys.a = false;
        if (e.key === 'd' || e.key === 'D' || e.key === 'ArrowRight') keys.d = false;
    });

    function checkSolid(x, y) {
        if (x < 0 || x >= 60 || y < 0 || y >= 25) return true;
        const b = world[x][y];
        return b > 0 && b !== 7 && b !== 8; // סולם ומיטה לא חוסמים תנועה כמו קיר מלא
    }

    function checkLadder(x, y) {
        if (x < 0 || x >= 60 || y < 0 || y >= 25) return false;
        return world[x][y] === 7;
    }

    canvas.addEventListener('mousedown', (e) => {
        const rect = canvas.getBoundingClientRect();
        const clickX = Math.floor((e.clientX - rect.left) / TILE_SIZE);
        const clickY = Math.floor((e.clientY - rect.top) / TILE_SIZE);

        // חישוב מרחק מהשחקן
        if (players[mySid]) {
            const p = players[mySid];
            if (Math.abs(clickX - p.x) <= 4 && Math.abs(clickY - p.y) <= 4) {
                if (e.button === 0) {
                    // שבירת בלוק (לחיצה שמאלית)
                    socket.emit('modify_block', { x: clickX, y: clickY, action: 'break' });
                } else if (e.button === 2) {
                    // הנחת בלוק (לחיצה ימנית)
                    socket.emit('modify_block', { x: clickX, y: clickY, action: 'place', block_type: selectedBlockType });
                }
            }
        }
    });
    canvas.addEventListener('contextmenu', e => e.preventDefault());

    function updatePhysics() {
        if (!players[mySid]) return;
        
        let moveSpeed = 0.12;
        let onLadder = checkLadder(Math.floor(myX), Math.floor(myY));

        if (keys.a) myX -= moveSpeed;
        if (keys.d) myX += moveSpeed;

        if (onLadder) {
            myVelY = 0;
            if (keys.w) myY -= 0.1;
            if (keys.s) myY += 0.1;
        } else {
            myVelY += 0.015; // כוח כבידה
            myY += myVelY;
        }

        // בדיקת התנגשויות קרקע
        let floorX = Math.floor(myX);
        let feetY = Math.floor(myY + 1);
        if (checkSolid(floorX, feetY)) {
            myY = feetY - 1;
            myVelY = 0;
            isGrounded = true;
        } else {
            isGrounded = false;
        }

        // שליחת מיקום לשרת
        socket.emit('player_move', { x: myX, y: myY });
        players[mySid].x = myX;
        players[mySid].y = myY;
    }

    function drawWorld() {
        ctx.fillStyle = '#7ca6c7';
        ctx.fillRect(0, 0, canvas.width, canvas.height);

        // ציור עולם הבלוקים
        for (let x = 0; x < 60; x++) {
            for (let y = 0; y < 25; y++) {
                const b = world[x][y];
                if (b === 0) continue;

                let color = '#8b5cf6';
                if (b === 1) color = '#854d0e'; // אדמה
                else if (b === 2) color = '#22c55e'; // דשא
                else if (b === 3) color = '#64748b'; // אבן
                else if (b === 4) color = '#a16207'; // עץ אלון
                else if (b === 5) color = '#ca8a04'; // לוחות עץ
                else if (b === 6) color = 'rgba(255,255,255,0.5)'; // זכוכית
                else if (b === 7) color = '#78350f'; // סולם
                else if (b === 8) color = '#dc2626'; // מיטה
                else if (b === 9) color = '#f97316'; // נחושת 26.3
                else if (b === 10) color = '#991b1b'; // לבני נתר
                else if (b === 11) color = '#facc15'; // פנס

                ctx.fillStyle = color;
                ctx.fillRect(x * TILE_SIZE, y * TILE_SIZE, TILE_SIZE, TILE_SIZE);
                ctx.strokeStyle = 'rgba(0,0,0,0.15)';
                ctx.strokeRect(x * TILE_SIZE, y * TILE_SIZE, TILE_SIZE, TILE_SIZE);

                // עיצוב מיוחד לסולם ולמיטה
                if (b === 7) {
                    ctx.fillStyle = '#fef3c7';
                    ctx.fillRect(x * TILE_SIZE + 10, y * TILE_SIZE, 4, TILE_SIZE);
                    ctx.fillRect(x * TILE_SIZE + 18, y * TILE_SIZE, 4, TILE_SIZE);
                }
            }
        }

        // ציור השחקנים
        for (let sid in players) {
            let p = players[sid];
            let px = p.x * TILE_SIZE;
            let py = p.y * TILE_SIZE;

            // גוף סטיב
            ctx.fillStyle = p.color;
            ctx.fillRect(px + 6, py + 10, 20, 22);
            // ראש
            ctx.fillStyle = '#fcd34d';
            ctx.fillRect(px + 6, py - 4, 20, 16);
            // שם השחקן מעל הראש
            ctx.fillStyle = 'white';
            ctx.font = 'bold 12px sans-serif';
            ctx.textAlign = 'center';
            ctx.fillText(p.name, px + 16, py - 10);
        }
    }

    function gameLoop() {
        updatePhysics();
        drawWorld();
        requestAnimationFrame(gameLoop);
    }
</script>
</body>
</html>
"""
