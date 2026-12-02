import os
import socket
import random
import json
from flask import Flask, render_template_string, request
from flask_socketio import SocketIO, emit, join_room

app = Flask(__name__)
app.config['SECRET_KEY'] = 'pokelan_secret_2026'
socketio = SocketIO(app, cors_allowed_origins="*", max_http_buffer_size=10 * 1024 * 1024)

# ==========================================
# מאגר 120 משימות ציור פוקימונים + תמונות רפרנס (PokeAPI Official Artwork)
# ==========================================
POKEMON_ROSTER = [
    {"id": 25, "name": "פיקאצ'ו"}, {"id": 6, "name": "צ'אריזארד"}, {"id": 1, "name": "בלבאזור"},
    {"id": 7, "name": "סקווירטל"}, {"id": 150, "name": "מיוטו"}, {"id": 94, "name": "גנגר"},
    {"id": 143, "name": "סנורלקס"}, {"id": 133, "name": "איבי"}, {"id": 448, "name": "לוקאריו"},
    {"id": 658, "name": "גרנינג'ה"}, {"id": 39, "name": "ג'יגליפאף"}, {"id": 54, "name": "פסיידאק"},
    {"id": 52, "name": "מיאו"}, {"id": 129, "name": "מג'יקארפ"}, {"id": 130, "name": "גיארדוס"},
    {"id": 149, "name": "דרגונייט"}, {"id": 248, "name": "טיירניטאר"}, {"id": 384, "name": "ראיקוזה"},
    {"id": 282, "name": "גארדבויר"}, {"id": 445, "name": "גארצ'ומפ"}, {"id": 197, "name": "אומבריאון"},
    {"id": 196, "name": "אספיאון"}, {"id": 9, "name": "בלסטויז"}, {"id": 3, "name": "וינוזאור"},
    {"id": 59, "name": "ארקניין"}, {"id": 65, "name": "אלקזאם"}, {"id": 68, "name": "מאצ'אמפ"},
    {"id": 131, "name": "לפרס"}, {"id": 132, "name": "דיטו"}, {"id": 151, "name": "מיו"},
    {"id": 249, "name": "לוגיה"}, {"id": 250, "name": "הו-או"}, {"id": 257, "name": "בלייזיקן"},
    {"id": 260, "name": "סוואמפרט"}, {"id": 254, "name": "ספטייל"}, {"id": 302, "name": "סאבלאי"},
    {"id": 306, "name": "אגרון"}, {"id": 359, "name": "אבסול"}, {"id": 373, "name": "סלמנס"},
    {"id": 376, "name": "מטאגרוס"}, {"id": 382, "name": "קיוגר"}, {"id": 383, "name": "גראודון"},
    {"id": 493, "name": "ארכאוס"}, {"id": 778, "name": "מימיקיו"}, {"id": 887, "name": "דרגאפולט"}
]

TWISTS = [
    "רק עם רטייה של פיראט וכובע רב-חובל",
    "יושב לאכול שווארמה בלאפה עם אמא שלו",
    "אחרי שהוא אכל 10 המבורגרים והשמין בטירוף",
    "בגרסת סייברפאנק רובוטית עם עיני לייזר",
    "לבוש בחליפת עסקים בדרך לראיון עבודה",
    "בתור תינוק בעגלה עם מוצץ",
    "בגרסת זקן בן 90 עם מקל הליכה ומשקפיים",
    "מרים משקולות בחדר כושר עם שרירים ענקיים",
    "מתחבא בתוך פח זבל כי רודפים אחריו",
    "על סקייטבורד עושה סלטה באוויר",
    "בגרסת זומבי מפחיד שיוצא מהאדמה",
    "מנגן בגיטרה חשמלית בהופעת רוק",
    "ישן במיטה עם פיג'מה ודובי",
    "בתוך חליפת חלל מרחף על הירח",
    "עובד בתור שליח וולט על אופניים חשמליים",
    "עם תסרוקת אפרו ענקית ומשקפי שמש",
    "בוכה כי נפל לו הגלידה על הרצפה",
    "בתור שף שמכין פיצה באוויר",
    "עם כתם קטשופ על הפרצוף",
    "מנסה לתקן מחשב שהתפוצץ",
    "בתור נינג'ה עם חרב סמוראי",
    "עושה סלפי מול המראה",
    "שוחה בבריכה עם מצופים של ברווז",
    "מחופש לפיקאצ'ו (גם אם הוא לא פיקאצ'ו)",
    "בתור מלך יושב על כס מלכות מזהב",
    "נמס כמו גלידה ביום חם",
    "עם ראש ענק וגוף פצפון",
    "עם גוף ענק וראש פצפון",
    "בתור חייזר ירוק עם מחושים",
    "רוכב על אופנוע כבד",
    "משחק במחשב גיימינג עם אוזניות",
    "בכלא מאחורי סורגים",
    "בתור שוטר שרושם דו\"ח",
    "עף עם בלון הליום אחד ביד",
    "אוכל אבטיח שלם בביס אחד",
    "בתור בלש עם זכוכית מגדלת",
    "עם חבורה של 5 גורים קטנים שלו",
    "עומד על הראש",
    "בתור קוסם ששולף ארנב מכובע",
    "מכוסה כולו בנייר טואלט כמו מומיה",
    "בתור ערפד עם גלימה וניבים",
    "מחזיק שלט 'תנו לי לישון'",
    "בתור מתאגרף בזירה עם כפפות",
    "אוכל ספגטי ומסתבך עם האטריות",
    "בסאונה מזיע בטירוף",
    "בתור דינוזאור פרה-היסטורי",
    "גולש על גל ענק בים",
    "מטפס על הר מושלג",
    "בתור רוח רפאים מרחפת",
    "עם זקן ארוך של מכשף",
    "בתור בובת לגו מרובעת",
    "בסגנון מיינקראפט (הכל קוביות)",
    "שותה קפה בבוקר לפני שהתעורר",
    "בתור ליצן בקרקס",
    "נבהל מעכבר קטן",
    "בתור גיבור-על עם גלימה מתנופפת",
    "מנסה להרים סלע ענק",
    "בתור DJ במסיבה",
    "עם כתר של בורגר קינג",
    "נוהג במכונית מירוץ",
    "בתור קאובוי במערב הפרוע",
    "עושה יוגה בעמידה על רגל אחת",
    "בתור שלד רנטגן",
    "מחזיק מטרייה ברוח חזקה שהתהפכה",
    "בתור דייג שתפס דג ענק",
    "אוכל פלפל חריף ויוצא לו אש מהפה",
    "בתור צייר שמצייר את עצמו",
    "עם אוזניים ענקיות פי 5 מהרגיל",
    "בתור איש שלג בחורף",
    "רוקד ברייקדאנס",
    "בתור רופא עם סטטוסקופ",
    "מתחבא מאחורי עץ דק מדי",
    "בתור ויקינג עם קסדה בעלת קרניים",
    "מנסה לאכול עם מקלות אכילה (צ'ופסטיקס)",
    "בתור מלאך עם הילה וכנפיים",
    "בתור שדון קטן עם קלשון",
    "יושב על אסלה וקורא עיתון",
    "בתור כדורסלן מטביע לסל",
    "בתור שחקן כדורגל בועט מספרת",
    "עטוף בשמיכת פוך בחורף",
    "בתור קקטוס בעציץ",
    "עם עיניים של אנימה נוצצות",
    "בתור פסל משיש במוזיאון",
    "בורח מנחיל דבורים",
    "בתור סוכן חשאי עם חליפה שחורה",
    "מנגן בחליל לנחש",
    "בתור בייביסיטר של 3 פוקימונים אחרים",
    "אוכל סושי ענק",
    "בתור טייס במטוס קרב",
    "עם שרשרת זהב ענקית של ראפר",
    "בתור חתול רחוב",
    "נמס לתוך שלולית",
    "בתור רובוט-שואב אבק",
    "עם 4 ידיים במקום 2",
    "בתור דחליל בשדה",
    "מנסה לעוף עם כנפיים מקרטון",
    "בתור שופט כדורגל שמוציא כרטיס אדום",
    "יושב על ענן בשמיים",
    "בתור תמנון עם זרועות",
    "אחרי מכת ברק עם שיער סומר",
    "בתור מלך הקרח",
    "אוכל המבורגר ענק בגובה שלו",
    "בתור צב עם שריון ענק",
    "עם פלסטרים ותחבושות בכל הגוף",
    "בתור קנגורו עם גור בכיס",
    "מחזיק גביע אליפות ענק",
    "בתור דרקון יורק אש",
    "מתאמן בקראטה ושובר קרש",
    "בתור מדען מטורף עם מבחנות",
    "עם משקפת צלילה ושנורקל"
]

# בניית 120+ משימות ייחודיות
MISSIONS_POOL = []
for p in POKEMON_ROSTER:
    for t in random.sample(TWISTS, 3):
        MISSIONS_POOL.append({
            "pokemon_id": p["id"],
            "pokemon_name": p["name"],
            "twist": t,
            "img_url": f"https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/other/official-artwork/{p['id']}.png"
        })

# מצב המשחק בזיכרון
game_state = {
    "players": {},       # sid -> {"name": str, "slot": 1 or 2, "ready": bool, "cards": [], "hand_indices": [], "deck_indices": [], "score": 0}
    "phase": "LOBBY",    # LOBBY, DRAWING, BATTLE, GAMEOVER
    "round_Played": {},  # slot -> card_obj
    "round_num": 1,
    "last_round_result": None
}

def generate_balanced_powers(count=8):
    """
    מייצר מערך כוחות מאוזן לחלוטין עבור 8 קלפים!
    לשני השחקנים יהיה סכום כוח זהה (למשל 500 נקודות סה"כ),
    עם התפלגות הוגנת (קלפים חלשים, בינוניים, וחזקים) כדי שהקרב יהיה אסטרטגי ושווה!
    """
    tiers = [
        random.randint(15, 30),   # חלש 1
        random.randint(25, 40),   # חלש 2
        random.randint(45, 60),   # בינוני 1
        random.randint(55, 70),   # בינוני 2
        random.randint(65, 85),   # חזק 1
        random.randint(80, 95),   # חזק 2
        random.randint(95, 115),  # אגדי 1
        random.randint(110, 130)  # אגדי 2
    ]
    random.shuffle(tiers)
    return tiers

def get_public_state():
    players_summary = {}
    for sid, p in game_state["players"].items():
        players_summary[p["slot"]] = {
            "name": p["name"],
            "slot": p["slot"],
            "drawn_count": len(p["cards"]),
            "ready": p["ready"],
            "score": p["score"],
            "remaining_cards": len(p["hand_indices"]) + len(p["deck_indices"]),
            "hand_count": len(p["hand_indices"]),
            "deck_count": len(p["deck_indices"])
        }
    return {
        "phase": game_state["phase"],
        "players": players_summary,
        "round_num": game_state["round_num"],
        "played_slots": list(game_state["round_Played"].keys()),
        "last_round_result": game_state["last_round_result"]
    }

@app.route('/')
def index():
    return render_template_string(HTML_TEMPLATE)

@socketio.on('join_game')
def handle_join(data):
    sid = request.sid
    name = data.get('name', 'שחקן').strip()[:15] or 'שחקן'
    
    if sid in game_state["players"]:
        return
    
    used_slots = [p["slot"] for p in game_state["players"].values()]
    if 1 not in used_slots:
        slot = 1
    elif 2 not in used_slots:
        slot = 2
    else:
        emit('error_msg', {'msg': 'השולחן מלא! יש כבר 2 שחקנים מחוברים.'})
        return

    missions = random.sample(MISSIONS_POOL, 8)
    game_state["players"][sid] = {
        "name": name,
        "slot": slot,
        "ready": False,
        "missions": missions,
        "cards": [],
        "hand_indices": [],
        "deck_indices": [],
        "score": 0
    }
    
    emit('joined_success', {
        "slot": slot,
        "name": name,
        "missions": missions
    })
    
    if len(game_state["players"]) == 2 and game_state["phase"] == "LOBBY":
        game_state["phase"] = "DRAWING"
        
    socketio.emit('state_update', get_public_state())

@socketio.on('submit_card')
def handle_submit_card(data):
    sid = request.sid
    if sid not in game_state["players"]:
        return
    player = game_state["players"][sid]
    
    if len(player["cards"]) >= 8:
        return
        
    idx = len(player["cards"])
    mission = player["missions"][idx]
    
    player["cards"].append({
        "id": idx,
        "pokemon_name": mission["pokemon_name"],
        "twist": mission["twist"],
        "image": data.get("image"),
        "power": 0  # יחושב אוטומטית בשווה כששניהם יסיימו!
    })
    
    if len(player["cards"]) == 8:
        player["ready"] = True
        
    # בדיקה אם שני השחקנים סיימו לצייר 8 קלפים
    all_ready = (
        len(game_state["players"]) == 2 and 
        all(p["ready"] for p in game_state["players"].values())
    )
    
    if all_ready:
        # הבוט מחלק רמות כוח מאוזנות ושוויוניות לשני השחקנים!
        base_powers = generate_balanced_powers(8)
        for p in game_state["players"].values():
            p_powers = list(base_powers)
            random.shuffle(p_powers)
            for i, card in enumerate(p["cards"]):
                card["power"] = p_powers[i]
            # 3 קלפים גלויים בהתחלה, 5 בקופה
            indices = list(range(8))
            random.shuffle(indices)
            p["hand_indices"] = indices[:3]
            p["deck_indices"] = indices[3:]
            
        game_state["phase"] = "BATTLE"
        game_state["round_num"] = 1
        game_state["round_Played"] = {}
        
        # שליחת הקלפים הפרטיים לכל שחקן בנפרד
        for p_sid, p_data in game_state["players"].items():
            socketio.emit('battle_start', {
                "all_cards": p_data["cards"],
                "hand_indices": p_data["hand_indices"],
                "deck_count": len(p_data["deck_indices"])
            }, room=p_sid)
            
    socketio.emit('state_update', get_public_state())

@socketio.on('play_card')
def handle_play_card(data):
    sid = request.sid
    if sid not in game_state["players"] or game_state["phase"] != "BATTLE":
        return
        
    player = game_state["players"][sid]
    slot = player["slot"]
    card_idx = data.get("card_index")
    
    if slot in game_state["round_Played"]:
        return
    if card_idx not in player["hand_indices"]:
        return
        
    # הסרת הקלף מהיד ושליפת קלף חדש מהקופה (כדי שתמיד יהיו 3 פתוחים כל עוד יש בקופה)
    player["hand_indices"].remove(card_idx)
    if len(player["deck_indices"]) > 0:
        next_card = player["deck_indices"].pop(0)
        player["hand_indices"].append(next_card)
        
    card_obj = player["cards"][card_idx]
    game_state["round_Played"][slot] = card_obj
    
    # עדכון היד האישית של השחקן ששיחק
    emit('hand_updated', {
        "hand_indices": player["hand_indices"],
        "deck_count": len(player["deck_indices"])
    })
    
    # אם שני השחקנים הניחו קלף על השולחן - פתרון הסיבוב!
    if len(game_state["round_Played"]) == 2:
        c1 = game_state["round_Played"][1]
        c2 = game_state["round_Played"][2]
        
        p1 = next(p for p in game_state["players"].values() if p["slot"] == 1)
        p2 = next(p for p in game_state["players"].values() if p["slot"] == 2)
        
        winner_slot = 0
        if c1["power"] > c2["power"]:
            winner_slot = 1
            p1["score"] += 1
        elif c2["power"] > c1["power"]:
            winner_slot = 2
            p2["score"] += 1
        else:
            winner_slot = 0 # תיקו
            
        result = {
            "round": game_state["round_num"],
            "card1": c1,
            "card2": c2,
            "winner_slot": winner_slot
        }
        game_state["last_round_result"] = result
        game_state["round_Played"] = {}
        game_state["round_num"] += 1
        
        socketio.emit('round_resolved', result)
        
        # בדיקה אם נגמרו כל 8 הקלפים
        if len(p1["hand_indices"]) == 0 and len(p2["hand_indices"]) == 0:
            game_state["phase"] = "GAMEOVER"
            
    socketio.emit('state_update', get_public_state())

@socketio.on('reset_game')
def handle_reset():
    for sid, p in game_state["players"].items():
        missions = random.sample(MISSIONS_POOL, 8)
        p["ready"] = False
        p["missions"] = missions
        p["cards"] = []
        p["hand_indices"] = []
        p["deck_indices"] = []
        p["score"] = 0
        socketio.emit('joined_success', {
            "slot": p["slot"],
            "name": p["name"],
            "missions": missions
        }, room=sid)
        
    game_state["phase"] = "DRAWING" if len(game_state["players"]) == 2 else "LOBBY"
    game_state["round_Played"] = {}
    game_state["round_num"] = 1
    game_state["last_round_result"] = None
    socketio.emit('state_update', get_public_state())

@socketio.on('disconnect')
def handle_disconnect():
    sid = request.sid
    if sid in game_state["players"]:
        del game_state["players"][sid]
        game_state["phase"] = "LOBBY"
        game_state["round_Played"] = {}
        socketio.emit('state_update', get_public_state())

# ==========================================
# ממשק המשתמש המלא (HTML5 + CSS3 + Canvas + WebAudio + Socket.IO)
# ==========================================
HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="he" dir="rtl">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>PokeDraw LAN Arena - קרב קלפים ברשת המקומית</title>
    <script src="https://cdnjs.cloudflare.com/ajax/libs/socket.io/4.7.2/socket.io.min.js"></script>
    <style>
        :root {
            --bg-dark: #0f172a;
            --table-felt: #14532d;
            --table-border: #78350f;
            --card-gold: #fbbf24;
            --accent-blue: #3b82f6;
            --accent-red: #ef4444;
            --text-light: #f8fafc;
        }
        * { box-sizing: border-box; user-select: none; font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; }
        body {
            margin: 0; background: radial-gradient(circle at center, #1e293b 0%, #090d16 100%);
            color: var(--text-light); min-height: 100vh; display: flex; flex-direction: column; overflow-x: hidden;
        }
        header {
            background: rgba(15, 23, 42, 0.9); border-bottom: 2px solid #334155;
            padding: 10px 25px; display: flex; justify-content: space-between; align-items: center;
            box-shadow: 0 4px 15px rgba(0,0,0,0.5);
        }
        .logo { font-size: 1.5rem; font-weight: 900; color: var(--card-gold); text-shadow: 0 2px 4px rgba(0,0,0,0.8); }
        .status-bar { display: flex; gap: 20px; align-items: center; font-weight: bold; }
        .badge { background: #334155; padding: 5px 12px; border-radius: 20px; font-size: 0.9rem; }
        
        /* מסכים */
        .screen { display: none; flex: 1; padding: 20px; flex-direction: column; align-items: center; justify-content: center; }
        .screen.active { display: flex; }

        /* לובי */
        .lobby-box {
            background: rgba(30, 41, 59, 0.95); border: 2px solid var(--card-gold);
            border-radius: 20px; padding: 40px; text-align: center; max-width: 450px; width: 100%;
            box-shadow: 0 20px 50px rgba(0,0,0,0.7);
        }
        input[type="text"] {
            width: 100%; padding: 14px; border-radius: 10px; border: 2px solid #475569;
            background: #0f172a; color: white; font-size: 1.1rem; margin: 15px 0; text-align: center;
        }
        .btn {
            background: linear-gradient(135deg, #f59e0b, #d97706); color: #000; font-weight: 900;
            border: none; padding: 14px 28px; border-radius: 12px; font-size: 1.1rem; cursor: pointer;
            transition: transform 0.15s, box-shadow 0.15s; box-shadow: 0 4px 15px rgba(245, 158, 11, 0.4);
        }
        .btn:hover { transform: translateY(-2px); box-shadow: 0 6px 20px rgba(245, 158, 11, 0.6); }
        .btn:disabled { opacity: 0.5; cursor: not-allowed; transform: none; }
        .btn-blue { background: linear-gradient(135deg, #3b82f6, #1d4ed8); color: white; box-shadow: 0 4px 15px rgba(59, 130, 246, 0.4); }
        .btn-green { background: linear-gradient(135deg, #10b981, #059669); color: white; box-shadow: 0 4px 15px rgba(16, 185, 129, 0.4); }

        /* שלב הציור */
        .draw-container {
            display: flex; gap: 30px; align-items: flex-start; justify-content: center; flex-wrap: wrap;
            max-width: 1100px; width: 100%;
        }
        .mission-panel {
            background: #1e293b; border: 3px solid var(--card-gold); border-radius: 18px;
            padding: 20px; width: 320px; text-align: center; box-shadow: 0 10px 30px rgba(0,0,0,0.5);
        }
        .mission-panel img {
            width: 180px; height: 180px; object-fit: contain; background: radial-gradient(circle, #334155, #0f172a);
            border-radius: 15px; padding: 10px; border: 2px solid #475569;
        }
        .twist-box {
            background: #fef3c7; color: #78350f; font-weight: 800; padding: 14px;
            border-radius: 12px; margin-top: 15px; font-size: 1.15rem; border: 2px dashed #d97706;
        }
        .canvas-area {
            background: #1e293b; padding: 20px; border-radius: 18px; border: 2px solid #334155;
            display: flex; flex-direction: column; align-items: center;
        }
        canvas#drawCanvas {
            background: #ffffff; border-radius: 12px; cursor: crosshair;
            border: 6px solid var(--card-gold); box-shadow: 0 10px 25px rgba(0,0,0,0.6);
            touch-action: none;
        }
        .toolbar {
            display: flex; gap: 10px; flex-wrap: wrap; justify-content: center; margin-top: 15px; width: 100%;
        }
        .color-swatch {
            width: 32px; height: 32px; border-radius: 50%; cursor: pointer; border: 3px solid transparent;
            transition: transform 0.1s;
        }
        .color-swatch.active { border-color: white; transform: scale(1.2); }
        .tool-btn {
            background: #334155; color: white; border: 1px solid #475569; padding: 6px 12px;
            border-radius: 8px; cursor: pointer; font-weight: bold;
        }
        .tool-btn.active { background: var(--accent-blue); border-color: white; }

        /* שולחן הקרב הדו-צדדי */
        .arena-table {
            width: 100%; max-width: 1050px; min-height: 78vh;
            background: radial-gradient(ellipse at center, #166534 0%, #052e16 100%);
            border: 14px solid #451a03; border-radius: 40px;
            box-shadow: inset 0 0 60px rgba(0,0,0,0.8), 0 20px 50px rgba(0,0,0,0.9);
            display: flex; flex-direction: column; justify-content: space-between;
            padding: 20px; position: relative;
        }
        .player-zone {
            display: flex; flex-direction: column; align-items: center; gap: 10px;
        }
        .zone-header {
            background: rgba(0,0,0,0.6); padding: 6px 20px; border-radius: 20px;
            display: flex; gap: 15px; align-items: center; border: 1px solid rgba(255,255,255,0.2);
        }
        .cards-row {
            display: flex; gap: 18px; justify-content: center; align-items: center; min-height: 210px;
        }
        /* עיצוב קלף פוקימון */
        .poke-card {
            width: 150px; height: 215px; background: linear-gradient(145deg, #fef08a, #eab308);
            border-radius: 14px; padding: 8px; color: #0f172a; position: relative;
            box-shadow: 0 8px 20px rgba(0,0,0,0.6); display: flex; flex-direction: column;
            transition: transform 0.25s, box-shadow 0.25s; border: 3px solid #ca8a04;
        }
        .poke-card.playable:hover {
            transform: translateY(-18px) scale(1.06); cursor: pointer;
            box-shadow: 0 18px 30px rgba(250, 204, 21, 0.6); z-index: 10;
        }
        .card-top {
            display: flex; justify-content: space-between; align-items: center;
            font-weight: 900; font-size: 0.85rem; padding: 0 4px 4px 4px;
        }
        .card-power {
            background: #dc2626; color: white; padding: 2px 8px; border-radius: 10px;
            font-size: 0.95rem; box-shadow: 0 2px 4px rgba(0,0,0,0.4);
        }
        .card-art {
            background: white; width: 100%; height: 120px; border-radius: 8px;
            border: 2px solid #a16207; overflow: hidden; display: flex; align-items: center; justify-content: center;
        }
        .card-art img { width: 100%; height: 100%; object-fit: contain; }
        .card-desc {
            font-size: 0.72rem; font-weight: 700; text-align: center; margin-top: 6px;
            background: rgba(255,255,255,0.7); padding: 4px; border-radius: 6px;
            flex: 1; display: flex; align-items: center; justify-content: center; line-height: 1.15;
        }
        /* גב קלף (ליריב ולקופה) */
        .card-back {
            width: 130px; height: 185px;
            background: radial-gradient(circle, #1d4ed8 0%, #1e3a8a 100%);
            border: 5px solid #93c5fd; border-radius: 14px;
            display: flex; align-items: center; justify-content: center;
            box-shadow: 0 6px 15px rgba(0,0,0,0.5); position: relative;
        }
        .card-back::after {
            content: "⚡"; font-size: 2.5rem; background: #fbbf24; width: 55px; height: 55px;
            border-radius: 50%; display: flex; align-items: center; justify-content: center;
            border: 3px solid white;
        }
        .deck-pile {
            width: 90px; height: 125px; background: #1e3a8a; border: 3px solid #60a5fa;
            border-radius: 10px; display: flex; flex-direction: column; align-items: center;
            justify-content: center; font-weight: bold; font-size: 0.85rem; text-align: center;
            box-shadow: 4px 4px 0 #0f172a, 8px 8px 0 #1e40af;
        }

        /* מרכז השולחן - זירת הקרב */
        .center-clash {
            display: flex; align-items: center; justify-content: center; gap: 40px;
            min-height: 230px; background: rgba(0,0,0,0.25); border-radius: 25px;
            padding: 15px; border: 2px dashed rgba(255,255,255,0.2);
        }
        .clash-slot {
            width: 160px; height: 225px; border: 2px dashed rgba(255,255,255,0.3);
            border-radius: 16px; display: flex; align-items: center; justify-content: center;
            color: rgba(255,255,255,0.5); font-weight: bold; text-align: center;
        }
        .vs-badge {
            font-size: 2.2rem; font-weight: 900; color: var(--card-gold);
            text-shadow: 0 0 15px rgba(251, 191, 36, 0.8);
        }
        .round-banner {
            position: absolute; top: 50%; left: 50%; transform: translate(-50%, -50%);
            background: rgba(15, 23, 42, 0.95); border: 3px solid var(--card-gold);
            padding: 20px 40px; border-radius: 20px; font-size: 1.6rem; font-weight: 900;
            z-index: 50; text-align: center; box-shadow: 0 0 40px rgba(0,0,0,0.9);
            display: none;
        }
    </style>
</head>
<body>

<header>
    <div class="logo">⚡ PokeDraw LAN Arena</div>
    <div class="status-bar">
        <span class="badge" id="connStatus">מתחבר לשרת...</span>
        <span class="badge" id="playersStatus">שחקנים: 0/2</span>
    </div>
</header>

<!-- מסך 1: לובי -->
<div id="lobbyScreen" class="screen active">
    <div class="lobby-box">
        <h1 style="color: var(--card-gold); margin-top:0;">הצטרפות לשולחן הקרב</h1>
        <p style="color: #cbd5e1;">הזן את השם שלך כדי לתפוס צד בשולחן מול חבר שלך ב-Wi-Fi:</p>
        <input type="text" id="playerNameInput" placeholder="השם שלך..." maxlength="15">
        <button class="btn" onclick="joinGame()">שב בשולחן 🎮</button>
        <p id="lobbyWaitMsg" style="color: #38bdf8; font-weight: bold; margin-top: 15px;"></p>
    </div>
</div>

<!-- מסך 2: ציור 8 הקלפים -->
<div id="drawScreen" class="screen">
    <div style="margin-bottom: 12px; font-size: 1.2rem; font-weight: bold;">
        קלף <span id="cardProgress" style="color: var(--card-gold);">1</span> מתוך 8 | 
        סטטוס יריב: <span id="opponentDrawStatus" style="color: #38bdf8;">מצייר...</span>
    </div>
    
    <div class="draw-container" id="drawingWorkspace">
        <!-- תמונת רפרנס ומשימה בצד -->
        <div class="mission-panel">
            <h3 style="margin: 0 0 10px 0; color: var(--card-gold);" id="pokemonName">פיקאצ'ו</h3>
            <img id="pokemonRefImg" src="" alt="Pokemon Reference">
            <div class="twist-box" id="pokemonTwist">תצייר את הפוקימון הזה רק עם רטייה!</div>
        </div>

        <!-- קנבס ציור -->
        <div class="canvas-area">
            <canvas id="drawCanvas" width="380" height="300"></canvas>
            <div class="toolbar" id="colorPalette"></div>
            <div class="toolbar">
                <button class="tool-btn active" id="toolBrush" onclick="setTool('brush')">🖌️ מכחול</button>
                <button class="tool-btn" id="toolFill" onclick="setTool('fill')">🪣 דלי צבע</button>
                <button class="tool-btn" id="toolEraser" onclick="setTool('eraser')">🧽 מחק</button>
                <input type="range" id="brushSize" min="2" max="28" value="6" title="עובי מכחול">
                <button class="tool-btn" onclick="undoCanvas()">↩️ בטל</button>
                <button class="tool-btn" onclick="clearCanvas()" style="background:#991b1b;">🗑️ נקה</button>
            </div>
            <button class="btn btn-green" style="margin-top: 18px; width: 100%;" onclick="submitDrawing()">
                סיימתי לצייר קלף זה! ✅
            </button>
        </div>
    </div>

    <div id="waitingOpponentBox" style="display:none; text-align:center; background:#1e293b; padding:40px; border-radius:20px; border:2px solid var(--card-gold);">
        <h2>סיימת לצייר את כל 8 הקלפים! 🎨</h2>
        <p style="font-size:1.2rem;">ממתין שחבר שלך יסיים לצייר... מיד לאחר מכן הבוט יחלק רמות כוח מאוזנות והקרב יתחיל!</p>
    </div>
</div>

<!-- מסך 3: שולחן הקרב הדו-צדדי -->
<div id="battleScreen" class="screen">
    <div class="arena-table">
        <div class="round-banner" id="roundBanner"></div>

        <!-- צד עליון: היריב -->
        <div class="player-zone">
            <div class="zone-header">
                <span id="oppNameDisplay" style="color:#f87171; font-weight:900;">יריב</span>
                <span>נקודות ניצחון: <strong id="oppScore" style="color:var(--card-gold); font-size:1.2rem;">0</strong></span>
                <span>קופה: <strong id="oppDeckCount">5</strong></span>
            </div>
            <div class="cards-row" id="oppHandRow">
                <div class="card-back"></div>
                <div class="card-back"></div>
                <div class="card-back"></div>
            </div>
        </div>

        <!-- מרכז השולחן: זירת ההתנגשות -->
        <div class="center-clash">
            <div class="clash-slot" id="oppClashSlot">קלף היריב</div>
            <div class="vs-badge">VS</div>
            <div class="clash-slot" id="myClashSlot">הקלף שלך</div>
        </div>

        <!-- צד תחתון: אתה -->
        <div class="player-zone">
            <div style="display:flex; gap:25px; align-items:center;">
                <div class="deck-pile">
                    <span>קופה</span>
                    <span id="myDeckCount" style="font-size:1.4rem; color:var(--card-gold);">5</span>
                </div>
                <div class="cards-row" id="myHandRow"></div>
            </div>
            <div class="zone-header">
                <span id="myNameDisplay" style="color:#60a5fa; font-weight:900;">אתה</span>
                <span>נקודות ניצחון: <strong id="myScore" style="color:var(--card-gold); font-size:1.2rem;">0</strong></span>
                <span id="turnInstruction" style="color:#4ade80;">בחר קלף מתוך ה-3 הגלויים!</span>
            </div>
        </div>
    </div>
</div>

<!-- מסך 4: סיום משחק -->
<div id="gameOverScreen" class="screen">
    <div class="lobby-box">
        <h1 id="finalWinnerTitle" style="color: var(--card-gold);">ניצחון!</h1>
        <p id="finalScoreText" style="font-size: 1.3rem; margin: 20px 0;"></p>
        <button class="btn" onclick="requestReset()">משחק חוזר עם קלפים חדשים! 🔄</button>
    </div>
</div>

<script>
    const socket = io();
    let mySlot = 0;
    let myName = "";
    let missions = [];
    let currentMissionIdx = 0;
    let myAllCards = [];
    let myHandIndices = [];
    let hasPlayedThisRound = false;

    // מנוע סאונד מסונתז (ללא צורך בקבצים חיצוניים)
    const audioCtx = new (window.AudioContext || window.webkitAudioContext)();
    function playTone(freq, type, duration) {
        if (audioCtx.state === 'suspended') audioCtx.resume();
        const osc = audioCtx.createOscillator();
        const gain = audioCtx.createGain();
        osc.type = type;
        osc.frequency.setValueAtTime(freq, audioCtx.currentTime);
        gain.gain.setValueAtTime(0.15, audioCtx.currentTime);
        gain.gain.exponentialRampToValueAtTime(0.001, audioCtx.currentTime + duration);
        osc.connect(gain);
        gain.connect(audioCtx.destination);
        osc.start();
        osc.stop(audioCtx.currentTime + duration);
    }

    // ניהול מסכים
    function showScreen(id) {
        document.querySelectorAll('.screen').forEach(s => s.classList.remove('active'));
        document.getElementById(id).classList.add('active');
    }

    socket.on('connect', () => {
        document.getElementById('connStatus').innerText = 'מחובר ל-LAN 🟢';
    });

    socket.on('error_msg', (data) => alert(data.msg));

    function joinGame() {
        const name = document.getElementById('playerNameInput').value.trim();
        if (!name) return alert("נא להזין שם!");
        socket.emit('join_game', { name });
    }

    socket.on('joined_success', (data) => {
        mySlot = data.slot;
        myName = data.name;
        missions = data.missions;
        currentMissionIdx = 0;
        document.getElementById('myNameDisplay').innerText = myName + " (אתה)";
        document.getElementById('lobbyWaitMsg').innerText = "נכנסת בהצלחה! ממתין לחבר שלך שיצטרף...";
        document.getElementById('waitingOpponentBox').style.display = 'none';
        document.getElementById('drawingWorkspace').style.display = 'flex';
        loadMission(0);
    });

    socket.on('state_update', (state) => {
        const count = Object.keys(state.players).length;
        document.getElementById('playersStatus').innerText = `שחקנים: ${count}/2`;

        if (state.phase === 'DRAWING' && mySlot !== 0) {
            if (currentMissionIdx < 8) showScreen('drawScreen');
            const oppSlot = mySlot === 1 ? 2 : 1;
            if (state.players[oppSlot]) {
                const opp = state.players[oppSlot];
                document.getElementById('oppNameDisplay').innerText = opp.name + " (יריב)";
                document.getElementById('opponentDrawStatus').innerText = opp.ready ? "סיים! ✅" : `צייר ${opp.drawn_count}/8`;
            }
        }

        if (state.phase === 'BATTLE' || state.phase === 'GAMEOVER') {
            const oppSlot = mySlot === 1 ? 2 : 1;
            const me = state.players[mySlot];
            const opp = state.players[oppSlot];
            if (me && opp) {
                document.getElementById('myScore').innerText = me.score;
                document.getElementById('oppScore').innerText = opp.score;
                document.getElementById('oppDeckCount').innerText = opp.deck_count;
                renderOpponentHand(opp.hand_count);

                // עדכון סטטוס אם היריב כבר הניח קלף
                if (state.played_slots.includes(oppSlot) && !hasPlayedThisRound) {
                    document.getElementById('oppClashSlot').innerHTML = '<div class="card-back" style="transform:scale(0.85);"></div>';
                }
            }
        }

        if (state.phase === 'GAMEOVER') {
            setTimeout(() => {
                const me = state.players[mySlot];
                const opp = state.players[mySlot === 1 ? 2 : 1];
                showScreen('gameOverScreen');
                if (me.score > opp.score) {
                    document.getElementById('finalWinnerTitle').innerText = "🏆 ניצחת בקרב! 🏆";
                    playTone(523, 'triangle', 0.5);
                } else if (me.score < opp.score) {
                    document.getElementById('finalWinnerTitle').innerText = "💀 הפסדת הפעם! 💀";
                    playTone(180, 'sawtooth', 0.5);
                } else {
                    document.getElementById('finalWinnerTitle').innerText = "🤝 תיקו צמוד! 🤝";
                }
                document.getElementById('finalScoreText').innerText = `תוצאה סופית: ${me.name} (${me.score}) - ${opp.name} (${opp.score})`;
            }, 2600);
        }
    });

    // ==========================================
    // מנוע הציור (Canvas + Flood Fill + Undo)
    // ==========================================
    const canvas = document.getElementById('drawCanvas');
    const ctx = canvas.getContext('2d', { willReadFrequently: true });
    let painting = false;
    let currentTool = 'brush';
    let currentColor = '#000000';
    let undoStack = [];

    const PALETTE = [
        '#000000', '#ffffff', '#ef4444', '#f97316', '#facc15', '#22c55e',
        '#06b6d4', '#3b82f6', '#8b5cf6', '#ec4899', '#78350f', '#94a3b8'
    ];

    const paletteDiv = document.getElementById('colorPalette');
    PALETTE.forEach((col, i) => {
        const swatch = document.createElement('div');
        swatch.className = 'color-swatch' + (i === 0 ? ' active' : '');
        swatch.style.backgroundColor = col;
        swatch.onclick = () => {
            document.querySelectorAll('.color-swatch').forEach(s => s.classList.remove('active'));
            swatch.classList.add('active');
            currentColor = col;
            if (currentTool === 'eraser') setTool('brush');
        };
        paletteDiv.appendChild(swatch);
    });

    function setTool(tool) {
        currentTool = tool;
        document.querySelectorAll('.tool-btn').forEach(b => b.classList.remove('active'));
        if (tool === 'brush') document.getElementById('toolBrush').classList.add('active');
        if (tool === 'fill') document.getElementById('toolFill').classList.add('active');
        if (tool === 'eraser') document.getElementById('toolEraser').classList.add('active');
    }

    function saveUndoState() {
        if (undoStack.length > 15) undoStack.shift();
        undoStack.push(ctx.getImageData(0, 0, canvas.width, canvas.height));
    }

    function undoCanvas() {
        if (undoStack.length > 0) {
            ctx.putImageData(undoStack.pop(), 0, 0);
        }
    }

    function clearCanvas() {
        saveUndoState();
        ctx.fillStyle = '#ffffff';
        ctx.fillRect(0, 0, canvas.width, canvas.height);
    }

    function getCoords(e) {
        const rect = canvas.getBoundingClientRect();
        const clientX = e.touches ? e.touches[0].clientX : e.clientX;
        const clientY = e.touches ? e.touches[0].clientY : e.clientY;
        return {
            x: Math.floor((clientX - rect.left) * (canvas.width / rect.width)),
            y: Math.floor((clientY - rect.top) * (canvas.height / rect.height))
        };
    }

    function startDraw(e) {
        e.preventDefault();
        const pos = getCoords(e);
        saveUndoState();
        if (currentTool === 'fill') {
            floodFill(pos.x, pos.y, currentColor);
            return;
        }
        painting = true;
        ctx.beginPath();
        ctx.moveTo(pos.x, pos.y);
        drawMove(e);
    }

    function drawMove(e) {
        if (!painting) return;
        e.preventDefault();
        const pos = getCoords(e);
        ctx.lineWidth = document.getElementById('brushSize').value;
        ctx.lineCap = 'round';
        ctx.lineJoin = 'round';
        ctx.strokeStyle = currentTool === 'eraser' ? '#ffffff' : currentColor;
        ctx.lineTo(pos.x, pos.y);
        ctx.stroke();
    }

    function endDraw() { painting = false; }

    canvas.addEventListener('mousedown', startDraw);
    canvas.addEventListener('mousemove', drawMove);
    window.addEventListener('mouseup', endDraw);
    canvas.addEventListener('touchstart', startDraw);
    canvas.addEventListener('touchmove', drawMove);
    window.addEventListener('touchend', endDraw);

    // אלגוריתם מילוי שטח (Flood Fill)
    function floodFill(startX, startY, hexColor) {
        const imgData = ctx.getImageData(0, 0, canvas.width, canvas.height);
        const data = imgData.data;
        const rFill = parseInt(hexColor.slice(1, 3), 16);
        const gFill = parseInt(hexColor.slice(3, 5), 16);
        const bFill = parseInt(hexColor.slice(5, 7), 16);

        const startIdx = (startY * canvas.width + startX) * 4;
        const rStart = data[startIdx], gStart = data[startIdx+1], bStart = data[startIdx+2];
        if (rStart === rFill && gStart === gFill && bStart === bFill) return;

        const stack = [[startX, startY]];
        while (stack.length) {
            const [x, y] = stack.pop();
            if (x < 0 || x >= canvas.width || y < 0 || y >= canvas.height) continue;
            const idx = (y * canvas.width + x) * 4;
            if (Math.abs(data[idx] - rStart) < 30 && Math.abs(data[idx+1] - gStart) < 30 && Math.abs(data[idx+2] - bStart) < 30) {
                data[idx] = rFill; data[idx+1] = gFill; data[idx+2] = bFill; data[idx+3] = 255;
                stack.push([x+1, y], [x-1, y], [x, y+1], [x, y-1]);
            }
        }
        ctx.putImageData(imgData, 0, 0);
    }

    function loadMission(idx) {
        clearCanvas();
        undoStack = [];
        const m = missions[idx];
        document.getElementById('cardProgress').innerText = idx + 1;
        document.getElementById('pokemonName').innerText = m.pokemon_name;
        document.getElementById('pokemonRefImg').src = m.img_url;
        document.getElementById('pokemonTwist').innerText = "תצייר את הפוקימון הזה " + m.twist;
    }

    function submitDrawing() {
        playTone(440, 'sine', 0.15);
        const dataURL = canvas.toDataURL('image/png');
        socket.emit('submit_card', { image: dataURL });
        currentMissionIdx++;
        if (currentMissionIdx < 8) {
            loadMission(currentMissionIdx);
        } else {
            document.getElementById('drawingWorkspace').style.display = 'none';
            document.getElementById('waitingOpponentBox').style.display = 'block';
        }
    }

    // ==========================================
    // מנוע הקרב בשולחן הדו-צדדי
    // ==========================================
    function buildCardHTML(card, isPlayable, cardIndex) {
        return `
            <div class="poke-card ${isPlayable ? 'playable' : ''}" ${isPlayable ? `onclick="playCard(${cardIndex})"` : ''}>
                <div class="card-top">
                    <span>${card.pokemon_name}</span>
                    <span class="card-power">⚡ ${card.power}</span>
                </div>
                <div class="card-art">
                    <img src="${card.image}" alt="Drawing">
                </div>
                <div class="card-desc">${card.twist}</div>
            </div>
        `;
    }

    socket.on('battle_start', (data) => {
        myAllCards = data.all_cards;
        myHandIndices = data.hand_indices;
        document.getElementById('myDeckCount').innerText = data.deck_count;
        hasPlayedThisRound = false;
        resetClashSlots();
        renderMyHand();
        showScreen('battleScreen');
        playTone(600, 'triangle', 0.3);
    });

    function renderMyHand() {
        const row = document.getElementById('myHandRow');
        row.innerHTML = '';
        myHandIndices.forEach(idx => {
            const card = myAllCards[idx];
            row.innerHTML += buildCardHTML(card, !hasPlayedThisRound, idx);
        });
    }

    function renderOpponentHand(count) {
        const row = document.getElementById('oppHandRow');
        row.innerHTML = '';
        for (let i = 0; i < count; i++) {
            row.innerHTML += '<div class="card-back"></div>';
        }
    }

    function playCard(cardIndex) {
        if (hasPlayedThisRound) return;
        hasPlayedThisRound = true;
        playTone(500, 'sine', 0.15);
        
        const card = myAllCards[cardIndex];
        document.getElementById('myClashSlot').innerHTML = buildCardHTML(card, false, -1);
        document.getElementById('turnInstruction').innerText = "ממתין ליריב שיבחר קלף...";
        
        socket.emit('play_card', { card_index: cardIndex });
    }

    socket.on('hand_updated', (data) => {
        myHandIndices = data.hand_indices;
        document.getElementById('myDeckCount').innerText = data.deck_count;
        renderMyHand();
    });

    socket.on('round_resolved', (res) => {
        const myCard = mySlot === 1 ? res.card1 : res.card2;
        const oppCard = mySlot === 1 ? res.card2 : res.card1;

        document.getElementById('myClashSlot').innerHTML = buildCardHTML(myCard, false, -1);
        document.getElementById('oppClashSlot').innerHTML = buildCardHTML(oppCard, false, -1);

        const banner = document.getElementById('roundBanner');
        if (res.winner_slot === mySlot) {
            banner.innerText = `🔥 לקחת את הסיבוב! (${myCard.power} מול ${oppCard.power})`;
            banner.style.color = '#4ade80';
            playTone(660, 'triangle', 0.35);
        } else if (res.winner_slot === 0) {
            banner.innerText = `⚖️ תיקו! (${myCard.power} מול ${oppCard.power})`;
            banner.style.color = '#facc15';
            playTone(350, 'sine', 0.3);
        } else {
            banner.innerText = `💥 היריב לקח את הקלף! (${oppCard.power} מול ${myCard.power})`;
            banner.style.color = '#f87171';
            playTone(220, 'sawtooth', 0.35);
        }
        banner.style.display = 'block';

        setTimeout(() => {
            banner.style.display = 'none';
            resetClashSlots();
            hasPlayedThisRound = false;
            document.getElementById('turnInstruction').innerText = "בחר קלף מתוך ה-3 הגלויים!";
            renderMyHand();
        }, 2500);
    });

    function resetClashSlots() {
        document.getElementById('myClashSlot').innerHTML = 'הקלף שלך';
        document.getElementById('oppClashSlot').innerHTML = 'קלף היריב';
    }

    function requestReset() {
        socket.emit('reset_game');
    }
</script>
</body>
</html>
"""

def get_local_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(('8.8.8.8', 80))
        ip = s.getsockname()[0]
    except Exception:
        ip = '127.0.0.1'
    finally:
        s.close()
    return ip

if __name__ == '__main__':
    local_ip = get_local_ip()
    print("\n" + "="*55)
    print("⚡ שרת משחק PokeDraw LAN עלה בהצלחה! ⚡")
    print(f"👉 שלח לחבר שלך ב-Wi-Fi את הכתובת: http://{local_ip}:5000")
    print(f"👉 אצלך במחשב היכנס ל:             http://localhost:5000")
    print("="*55 + "\n")
    socketio.run(app, host='0.0.0.0', port=5000, debug=False, allow_unsafe_werkzeug=True)
