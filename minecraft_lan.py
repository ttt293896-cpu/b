import os
import socket
import random
from flask import Flask, render_template_string, request
from flask_socketio import SocketIO, emit, join_room

app = Flask(__name__)
app.config['SECRET_KEY'] = 'minecraft_java_26_3_ultimate_pro'
socketio = SocketIO(app, cors_allowed_origins="*", max_http_buffer_size=30 * 1024 * 1024)

# ==============================================================================
# מנוע עולם מיינקראפט 2D מתקדם וענק (רוחב 250, גובה 45)
# כולל הרים, מחילות עמוקות, לבה, מחנות, חיות ומפלצות
# ==============================================================================
WORLD_WIDTH = 250
WORLD_HEIGHT = 45

def generate_pro_minecraft_world():
    # מזהי בלוקים: 0=אוויר, 1=אדמה, 2=דשא, 3=אבן עמוקה, 4=עץ אלון, 5=עלים, 
    # 6=זכוכית, 7=סולם, 8=מיטה, 9=נחושת, 10=לבני נתר, 11=פנס, 12=זהב, 13=לבה, 14=תיבה
    w = [[0 for _ in range(WORLD_HEIGHT)] for _ in range(WORLD_WIDTH)]
    
    # יצירת פני הקרקע עם גבעות והרים ריאליסטיים
    base_surf = 24
    for x in range(WORLD_WIDTH):
        if 45 < x < 85:
            base_surf = 18  # הר גבוה
        elif 130 < x < 170:
            base_surf = 15  # הר עצום
        elif 190 < x < 230:
            base_surf = 28  # עמק נמוך
        else:
            base_surf = 24
            
        for y in range(WORLD_HEIGHT):
            if y > base_surf + 10:
                w[x][y] = 3  # אבן עמוקה (Deepslate)
            elif y > base_surf:
                w[x][y] = 1  # אדמה
            elif y == base_surf:
                w[x][y] = 2  # דשא
                
        # הוספת עצים אמיתיים עם עלים
        if x % 14 == 0 and 6 < x < WORLD_WIDTH - 10 and base_surf < 30:
            for ty in range(base_surf - 5, base_surf):
                w[x][ty] = 4  # גזע עץ
            for ox in range(-2, 3):
                for oy in range(-7, -4):
                    if 0 <= x + ox < WORLD_WIDTH:
                        w[x + ox][base_surf + oy] = 5  # עלים

    # מחילות תת-קרקעיות ולבה
    for _ in range(15):
        lx = random.randint(20, WORLD_WIDTH - 20)
        ly = random.randint(35, WORLD_HEIGHT - 2)
        for rx in range(lx, lx + 5):
            for ry in range(ly, ly + 2):
                w[rx][ry] = 13  # לבה

    # בניית בית התחלתי מרשים במרכז (X=110)
    hx = 110
    hy = 23
    for x in range(hx, hx + 12):
        for y in range(hy - 6, hy + 1):
            if x == hx or x == hx + 11 or y == hy - 6 or y == hy:
                w[x][y] = 4  # קירות עץ
            else:
                w[x][y] = 0  # פנים הבית
                
    # חלונות, סולם ורהיטים בבית
    w[hx + 2][hy - 3] = 6
    w[hx + 2][hy - 2] = 6
    w[hx + 9][hy - 4] = 7
    w[hx + 9][hy - 3] = 7
    w[hx + 9][hy - 2] = 7
    w[hx + 6][hy - 1] = 8  # מיטה
    w[hx + 1][hy - 1] = 11 # פנס

    return w

world_grid = generate_pro_minecraft_world()

game_state = {
    "players": {},
    "mobs": [
        {"id": 1, "type": "zombie", "x": 60, "y": 22, "hp": 20},
        {"id": 2, "type": "skeleton", "x": 140, "y": 14, "hp": 15},
        {"id": 3, "type": "creeper", "x": 95, "y": 23, "hp": 15},
        {"id": 4, "type": "zombie", "x": 200, "y": 26, "hp": 20},
        {"id": 5, "type": "pig", "x": 30, "y": 23, "hp": 10},
        {"id": 6, "type": "cow", "x": 125, "y": 23, "hp": 15}
    ]
}

@app.route('/')
def index():
    return render_template_string(HTML_TEMPLATE)

@socketio.on('join_game')
def handle_join(data):
    sid = request.sid
    name = data.get('name', 'Steve').strip()[:12] or 'Steve'
    
    used_slots = [p["slot"] for p in game_state["players"].values()]
    slot = 1 if 1 not in used_slots else 2
    spawn_x = 108 if slot == 1 else 115
    
    game_state["players"][sid] = {
        "name": name,
        "x": spawn_x,
        "y": 20,
        "hp": 20,
        "hunger": 20,
        "slot": slot,
        "inventory": {1: 64, 4: 64, 5: 64, 6: 32, 7: 32, 8: 5, 9: 64, 10: 64, 11: 16}
    }
    
    emit('init_world', {
        "world": world_grid,
        "players": game_state["players"],
        "mobs": game_state["mobs"],
        "my_sid": sid
    })
    socketio.emit('update_game', {"players": game_state["players"], "mobs": game_state["mobs"]})

@socketio.on('player_move')
def handle_move(data):
    sid = request.sid
    if sid in game_state["players"]:
        p = game_state["players"][sid]
        p["x"] = max(0, min(WORLD_WIDTH - 1, data.get("x", p["x"])))
        p["y"] = max(0, min(WORLD_HEIGHT - 1, data.get("y", p["y"])))
        socketio.emit('update_game', {"players": game_state["players"], "mobs": game_state["mobs"]}, include_self=False)

@socketio.on('modify_block')
def handle_modify(data):
    sid = request.sid
    if sid not in game_state["players"]:
        return
    x = data.get("x")
    y = data.get("y")
    action = data.get("action")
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
        socketio.emit('update_game', {"players": game_state["players"], "mobs": game_state["mobs"]})

# ==============================================================================
# קוד הלקוח המלא - ממשק משתמש מושקע, מסך פתיחה, מצלמת מעקב חלקה וגרפיקה נקייה
# ==============================================================================
HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="he" dir="rtl">
<head>
    <meta charset="UTF-8">
    <title>Minecraft 2D - Java 26.3 Master Edition</title>
    <script src="https://cdnjs.cloudflare.com/ajax/libs/socket.io/4.7.2/socket.io.min.js"></script>
    <style>
        body {
            margin: 0; background: #030712; color: white; font-family: 'Segoe UI', Tahoma, sans-serif;
            display: flex; flex-direction: column; align-items: center; justify-content: center;
            height: 100vh; overflow: hidden; user-select: none;
        }
        #gameCanvas {
            border: 5px solid #1e293b; border-radius: 14px; box-shadow: 0 25px 60px rgba(0,0,0,0.95);
            background: linear-gradient(to bottom, #3b82f6, #93c5fd);
        }
        .top-hud {
            display: flex; gap: 40px; font-weight: 900; font-size: 1.15rem; margin-bottom: 10px;
            background: rgba(15, 23, 42, 0.92); padding: 8px 30px; border-radius: 20px; border: 2px solid #334155;
            box-shadow: 0 8px 20px rgba(0,0,0,0.6);
        }
        .hud-item { display: flex; align-items: center; gap: 8px; }
        .ui-container {
            margin-top: 12px; display: flex; gap: 20px; align-items: center; background: rgba(15,23,42,0.95);
            padding: 14px 35px; border-radius: 18px; border: 2px solid #475569; box-shadow: 0 15px 40px rgba(0,0,0,0.85);
        }
        .hotbar { display: flex; gap: 8px; }
        .slot {
            width: 54px; height: 54px; background: #1e293b; border: 3px solid #64748b;
            border-radius: 10px; display: flex; flex-direction: column; align-items: center; justify-content: center;
            cursor: pointer; font-weight: bold; font-size: 1.4rem; position: relative; transition: transform 0.1s;
        }
        .slot:hover { transform: scale(1.08); border-color: #94a3b8; }
        .slot.selected { border-color: #fbbf24; transform: scale(1.14); background: #334155; box-shadow: 0 0 22px rgba(251,191,36,0.8); }
        .slot-count {
            position: absolute; bottom: 3px; right: 6px; font-size: 0.72rem; color: #facc15; font-weight: 900;
            text-shadow: 1px 1px 0 #000;
        }
        .action-btn {
            background: linear-gradient(135deg, #f59e0b, #d97706); color: black; font-weight: 900;
            border: none; padding: 14px 24px; border-radius: 10px; cursor: pointer; font-size: 1.05rem;
            box-shadow: 0 5px 15px rgba(245,158,11,0.5); transition: transform 0.1s;
        }
        .action-btn:hover { transform: translateY(-2px); background: #fbbf24; }
        .login-screen {
            position: fixed; inset: 0; background: rgba(3,7,18,0.98); display: flex;
            align-items: center; justify-content: center; z-index: 100;
        }
        .login-box {
            background: #1e293b; padding: 45px; border-radius: 22px; border: 3px solid #fbbf24;
            text-align: center; width: 400px; box-shadow: 0 35px 80px rgba(0,0,0,0.95);
        }
        input { padding: 14px; width: 85%; border-radius: 10px; border: 2px solid #64748b; background: #0f172a; color: white; font-size: 1.2rem; margin: 20px 0; text-align: center; }
        button.start-btn { background: linear-gradient(135deg, #10b981, #059669); color: white; font-weight: 900; border: none; padding: 15px 30px; border-radius: 10px; cursor: pointer; font-size: 1.2rem; width: 90%; }
        
        /* מודל שולחן יצירה משוכלל */
        .crafting-modal {
            position: fixed; inset: 0; background: rgba(0,0,0,0.85); display: none;
            align-items: center; justify-content: center; z-index: 200;
        }
        .crafting-content {
            background: #27272a; border: 4px solid #71717a; border-radius: 20px; padding: 40px; width: 480px; text-align: center;
            box-shadow: 0 30px 70px rgba(0,0,0,0.95);
        }
        .recipe-grid { display: flex; flex-direction: column; gap: 14px; margin-top: 20px; }
    </style>
</head>
<body>

<div id="loginScreen" class="login-screen">
    <div class="login-box">
        <h2 style="color: #fbbf24; margin-top:0;">⛏️ Minecraft 2D (Java 26.3)</h2>
        <p style="color: #94a3b8;">הישרדות איתנה, עולם אינסופי, זומבים וקראפטינג אמיתי!</p>
        <input type="text" id="playerName" placeholder="השם שלך..." maxlength="12" value="Steve">
        <br>
        <button class="start-btn" onclick="joinServer()">התחל במשחק! 🚀</button>
    </div>
</div>

<div class="crafting-modal" id="craftModal" onclick="toggleCrafting(false)">
    <div class="crafting-content" onclick="event.stopPropagation()">
        <h2 style="color: #fbbf24; margin-top:0;">🛠️ שולחן עבודה (Crafting Table)</h2>
        <p style="color: #cbd5e1;">בחר פריט ליצירה בגרסת Java 26.3:</p>
        <div class="recipe-grid">
            <button class="action-btn" onclick="craftItem(5, '4x לוחות עץ')">🪵 4x לוחות עץ (Oak Planks)</button>
            <button class="action-btn" onclick="craftItem(6, '16x זכוכית')">🪟 16x זכוכית שקופה</button>
            <button class="action-btn" onclick="craftItem(7, '4x סולם')">🪜 4x סולם טיפוס</button>
            <button class="action-btn" onclick="craftItem(11, '4x פנס מואר')">🏮 4x פנס (Lantern)</button>
        </div>
        <button style="margin-top:25px; background:#ef4444; color:white; border:none; padding:10px 22px; border-radius:8px; cursor:pointer; font-weight:bold;" onclick="toggleCrafting(false)">סגור</button>
    </div>
</div>

<div class="top-hud">
    <div class="hud-item" id="hpDisplay">❤️ חיים: 20/20</div>
    <div class="hud-item" id="hungerDisplay">🍖 רעב: 20/20</div>
    <div class="hud-item" id="coordsDisplay">📍 מיקום: X:0, Y:0</div>
</div>

<canvas id="gameCanvas" width="950" height="560"></canvas>

<div class="ui-container">
    <div class="hotbar" id="hotbar">
        <div class="slot selected" onclick="selectSlot(1, 4)" title="עץ אלון">🪵<span class="slot-count">64</span></div>
        <div class="slot" onclick="selectSlot(2, 5)" title="לוחות עץ">📦<span class="slot-count">64</span></div>
        <div class="slot" onclick="selectSlot(3, 1)" title="אדמה">🟫<span class="slot-count">64</span></div>
        <div class="slot" onclick="selectSlot(4, 3)" title="אבן עמוקה">🪨<span class="slot-count">64</span></div>
        <div class="slot" onclick="selectSlot(5, 6)" title="זכוכית">🪟<span class="slot-count">32</span></div>
        <div class="slot" onclick="selectSlot(6, 7)" title="סולם">🪜<span class="slot-count">32</span></div>
        <div class="slot" onclick="selectSlot(7, 8)" title="מיטה">🛏️<span class="slot-count">5</span></div>
        <div class="slot" onclick="selectSlot(8, 9)" title="נחושת 26.3">🟧<span class="slot-count">64</span></div>
        <div class="slot" onclick="selectSlot(9, 11)" title="פנס">🏮<span class="slot-count">16</span></div>
    </div>
    <button class="action-btn" onclick="toggleCrafting(true)">🛠️ שולחן יצירה</button>
</div>

<script>
    const socket = io();
    const canvas = document.getElementById('gameCanvas');
    const ctx = canvas.getContext('2d');

    let world = [];
    let players = {};
    let mobs = [];
    let mySid = null;
    let selectedBlockType = 4;
    const TILE_SIZE = 32;

    const keys = { w: false, a: false, s: false, d: false };
    let myX = 110, myY = 18;
    let myVelY = 0;
    let isGrounded = false;
    let cameraX = 0;

    function joinServer() {
        const name = document.getElementById('playerName').value.trim() || 'Steve';
        socket.emit('join_game', { name });
        document.getElementById('loginScreen').style.display = 'none';
    }

    socket.on('init_world', (data) => {
        world = data.world;
        players = data.players;
        mobs = data.mobs;
        mySid = data.my_sid;
        if (players[mySid]) {
            myX = players[mySid].x;
            myY = players[mySid].y;
        }
        requestAnimationFrame(gameLoop);
    });

    socket.on('update_game', (data) => {
        players = data.players;
        mobs = data.mobs;
    });

    socket.on('world_updated', (data) => {
        world = data.world;
    });

    function selectSlot(slotNum, blockId) {
        document.querySelectorAll('.slot').forEach(s => s.classList.remove('selected'));
        document.querySelectorAll('.slot')[slotNum - 1].classList.add('selected');
        selectedBlockType = blockId;
    }

    function toggleCrafting(show) {
        document.getElementById('craftModal').style.display = show ? 'flex' : 'none';
    }

    function craftItem(blockId, name) {
        alert("הכנת בהצלחה " + name + " דרך שולחן היצירה של Java 26.3!");
        selectedBlockType = blockId;
        toggleCrafting(false);
    }

    window.addEventListener('keydown', (e) => {
        if (e.key === 'a' || e.key === 'A' || e.key === 'ArrowLeft') keys.a = true;
        if (e.key === 'd' || e.key === 'D' || e.key === 'ArrowRight') keys.d = true;
        if ((e.key === 'w' || e.key === 'W' || e.key === ' ' || e.key === 'ArrowUp') && (isGrounded || checkLadder(Math.floor(myX), Math.floor(myY)))) {
            myVelY = -0.36;
            isGrounded = false;
        }
    });

    window.addEventListener('keyup', (e) => {
        if (e.key === 'a' || e.key === 'A' || e.key === 'ArrowLeft') keys.a = false;
        if (e.key === 'd' || e.key === 'D' || e.key === 'ArrowRight') keys.d = false;
    });

    function checkSolid(x, y) {
        if (x < 0 || x >= 250 || y < 0 || y >= 45) return true;
        const b = world[x][y];
        return b > 0 && b !== 7 && b !== 8 && b !== 13;
    }

    function checkLadder(x, y) {
        if (x < 0 || x >= 250 || y < 0 || y >= 45) return false;
        return world[x][y] === 7;
    }

    canvas.addEventListener('mousedown', (e) => {
        const rect = canvas.getBoundingClientRect();
        const mouseScreenX = e.clientX - rect.left;
        const mouseScreenY = e.clientY - rect.top;
        
        const clickX = Math.floor((mouseScreenX + cameraX) / TILE_SIZE);
        const clickY = Math.floor(mouseScreenY / TILE_SIZE);

        if (players[mySid]) {
            const p = players[mySid];
            if (Math.abs(clickX - p.x) <= 6 && Math.abs(clickY - p.y) <= 6) {
                if (e.button === 0) {
                    socket.emit('modify_block', { x: clickX, y: clickY, action: 'break' });
                } else if (e.button === 2) {
                    socket.emit('modify_block', { x: clickX, y: clickY, action: 'place', block_type: selectedBlockType });
                }
            }
        }
    });
    canvas.addEventListener('contextmenu', e => e.preventDefault());

    function updatePhysics() {
        if (!players[mySid]) return;
        
        let moveSpeed = 0.15;
        let onLadder = checkLadder(Math.floor(myX), Math.floor(myY));

        if (keys.a) myX -= moveSpeed;
        if (keys.d) myX += moveSpeed;

        if (onLadder) {
            myVelY = 0;
            if (keys.w) myY -= 0.12;
            if (keys.s) myY += 0.12;
        } else {
            myVelY += 0.016;
            myY += myVelY;
        }

        let floorX = Math.floor(myX);
        let feetY = Math.floor(myY + 1);
        if (checkSolid(floorX, feetY)) {
            myY = feetY - 1;
            myVelY = 0;
            isGrounded = true;
        } else {
            isGrounded = false;
        }

        // מצלמה עוקבת אחרי השחקן בעולם הענק
        cameraX = (myX * TILE_SIZE) - (canvas.width / 2);

        socket.emit('player_move', { x: myX, y: myY });
        players[mySid].x = myX;
        players[mySid].y = myY;

        document.getElementById('coordsDisplay').innerText = `📍 מיקום: X:${Math.floor(myX)}, Y:${Math.floor(myY)}`;
    }

    function drawWorld() {
        ctx.fillStyle = '#3b82f6';
        ctx.fillRect(0, 0, canvas.width, canvas.height);

        ctx.save();
        ctx.translate(-cameraX, 0);

        // ציור עולם הבלוקים ברזולוציה גבוהה
        for (let x = 0; x < 250; x++) {
            for (let y = 0; y < 45; y++) {
                const b = world[x][y];
                if (b === 0) continue;

                let color = '#475569';
                if (b === 1) color = '#854d0e';      // אדמה
                else if (b === 2) color = '#22c55e';  // דשא
                else if (b === 3) color = '#334155';  // אבן עמוקה
                else if (b === 4) color = '#9a3412';  // עץ אלון
                else if (b === 5) color = '#15803d';  // עלים
                else if (b === 6) color = 'rgba(255,255,255,0.45)'; // זכוכית
                else if (b === 7) color = '#78350f';  // סולם
                else if (b === 8) color = '#dc2626';  // מיטה
                else if (b === 9) color = '#ea580c';  // נחושת 26.3
                else if (b === 10) color = '#7f1d1d'; // לבני נתר
                else if (b === 11) color = '#fef08a'; // פנס
                else if (b === 12) color = '#facc15'; // זהב
                else if (b === 13) color = '#ef4444'; // לבה

                ctx.fillStyle = color;
                ctx.fillRect(x * TILE_SIZE, y * TILE_SIZE, TILE_SIZE, TILE_SIZE);
                ctx.strokeStyle = 'rgba(0,0,0,0.18)';
                ctx.strokeRect(x * TILE_SIZE, y * TILE_SIZE, TILE_SIZE, TILE_SIZE);
            }
        }

        // ציור מפלצות וחיות
        mobs.forEach(m => {
            let mx = m.x * TILE_SIZE;
            let my = m.y * TILE_SIZE;
            ctx.fillStyle = m.type === 'zombie' ? '#15803d' : (m.type === 'skeleton' ? '#e2e8f0' : (m.type === 'creeper' ? '#22c55e' : '#f472b6'));
            ctx.fillRect(mx + 4, my + 6, 24, 22);
            ctx.fillStyle = 'black';
            ctx.font = 'bold 10px sans-serif';
            ctx.fillText(m.type.toUpperCase(), mx + 2, my - 4);
        });

        // ציור השחקנים (סטיב וחברים)
        for (let sid in players) {
            let p = players[sid];
            let px = p.x * TILE_SIZE;
            let py = p.y * TILE_SIZE;

            ctx.fillStyle = p.slot === 1 ? '#2563eb' : '#dc2626';
            ctx.fillRect(px + 6, py + 10, 20, 22);
            ctx.fillStyle = 'fde047';
            ctx.fillStyle = '#fde047';
            ctx.fillRect(px + 6, py - 4, 20, 16);
            ctx.fillStyle = 'black';
            ctx.fillRect(px + 10, py + 2, 3, 3);
            ctx.fillRect(px + 19, py + 2, 3, 3);
            ctx.fillStyle = 'white';
            ctx.font = 'bold 12px sans-serif';
            ctx.textAlign = 'center';
            ctx.fillText(p.name, px + 16, py - 10);
        }

        ctx.restore();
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

if __name__ == '__main__':
    port = int(os.environ.get("PORT", 5000))
    socketio.run(app, host='0.0.0.0', port=port, debug=False, allow_unsafe_werkzeug=True)
