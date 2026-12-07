import os
import json
import asyncio
import random
import math
from aiohttp import web

PORT = int(os.environ.get("PORT", 8080))
USERS_FILE = "world_users.json"

WORLD_W = 340
WORLD_H = 130
SPAWN_X = WORLD_W // 2

def load_user_database():
    if os.path.exists(USERS_FILE):
        try:
            with open(USERS_FILE, "r") as f:
                return json.load(f)
        except Exception:
            pass
    return {}

def save_user_database():
    try:
        with open(USERS_FILE, "w") as f:
            json.dump(SAVED_USERS, f)
    except Exception:
            pass

SAVED_USERS = load_user_database()

def generate_world():
    random.seed(1337)
    world = [[0 for _ in range(WORLD_W)] for _ in range(WORLD_H)]
    biomes = ["" for _ in range(WORLD_W)]
    heights = []
    h = 46
    
    curr_biome = "forest"
    biome_len = random.randint(40, 70)
    for x in range(WORLD_W):
        if x % biome_len == 0:
            curr_biome = random.choice(["forest", "desert", "jungle", "snow"])
            biome_len = random.randint(40, 70)
        biomes[x] = curr_biome

        if x < 10 or x > WORLD_W - 10 or abs(x - SPAWN_X) < 15:
            h = 46
            biomes[x] = "forest"
        else:
            h += random.choice([-1, 0, 0, 1])
            if curr_biome == "desert":
                h = max(38, min(56, h))
            elif curr_biome == "snow":
                h = max(42, min(62, h))
            else:
                h = max(34, min(60, h))
        heights.append(h)

    for x in range(WORLD_W):
        surf = heights[x]
        btype = biomes[x]
        is_beach = (surf >= 52 and btype != "snow")
        for y in range(WORLD_H):
            if y == WORLD_H - 1:
                world[y][x] = 14  # Bedrock
            elif y > surf + 4:
                r = random.random()
                if y > 100 and r < 0.022:
                    world[y][x] = 13  # Diamond Ore
                elif y > 80 and r < 0.026:
                    world[y][x] = 30  # Emerald Ore
                elif y > 62 and r < 0.058:
                    world[y][x] = 12  # Iron Ore (boosted!)
                elif y > 54 and r < 0.052:
                    world[y][x] = 11  # Copper Ore
                elif y > 48 and r < 0.068:
                    world[y][x] = 10  # Coal Ore
                elif y > 54 and r < 0.075:
                    world[y][x] = 37  # Gravel
                elif y > 92 and r < 0.090:
                    world[y][x] = 38  # Obsidian
                else:
                    world[y][x] = 3   # Stone
            elif y > surf:
                if btype == "desert":
                    world[y][x] = 8
                elif btype == "snow":
                    world[y][x] = 2
                else:
                    world[y][x] = 8 if is_beach else 2
            elif y == surf:
                if btype == "desert":
                    world[y][x] = 8
                elif btype == "snow":
                    world[y][x] = 31 # Snow Block
                elif y > 53:
                    world[y][x] = 8
                else:
                    world[y][x] = 8 if is_beach else 1
            else:
                if y > 53:
                    world[y][x] = 9  # Water

    # Caves generation with water pools, lava lakes, exposed ores & abandoned mineshafts
    CAVE_MONSTER_SPAWNS = []
    for c_idx in range(48):
        cx = random.randint(15, WORLD_W - 15)
        cy = random.randint(62, WORLD_H - 12)
        length = random.randint(20, 50)
        has_liquid = random.choice(["none", "water", "lava", "lava" if cy > 92 else "water"])
        for step_i in range(length):
            for dy in range(-2, 3):
                for dx in range(-2, 3):
                    if dx * dx + dy * dy <= 5:
                        nx, ny = cx + dx, cy + dy
                        if 5 <= nx < WORLD_W - 5 and 58 <= ny < WORLD_H - 3:
                            if dy == 2 and has_liquid == "lava" and ny > 86:
                                world[ny][nx] = 42  # Lava pool in deep caves
                            elif dy == 2 and has_liquid == "water" and ny <= 92:
                                world[ny][nx] = 9   # Water pool in upper/mid caves
                            else:
                                world[ny][nx] = 0
            if step_i == length // 2 and 64 <= cy < WORLD_H - 5:
                CAVE_MONSTER_SPAWNS.append((cx, cy))
            cx += random.choice([-1, 0, 1])
            cy += random.choice([-1, 0, 1])

    # Abandoned Mineshafts in Caves (Oak bridges, Log pillars, Chains, Cobwebs, Torches, Ores)
    for mx_center in [75, 165, 255]:
        my_base = random.randint(76, 94)
        for dy in range(-5, 4):
            for dx in range(-14, 15):
                nx, ny = mx_center + dx, my_base + dy
                if 6 <= nx < WORLD_W - 6 and 60 <= ny < WORLD_H - 4:
                    world[ny][nx] = 0
        # Wooden walkway & support pillars & chains
        for dx in range(-13, 14):
            nx = mx_center + dx
            world[my_base + 2][nx] = 6  # Oak Planks bridge
            if dx % 6 == 0:
                for py in range(my_base - 4, my_base + 2):
                    world[py][nx] = 4  # Oak Log pillar
                world[my_base - 2][nx + 1] = 16  # Torch on pillar
            elif dx % 4 == 0:
                for cy_chain in range(my_base - 5, my_base - 1):
                    if world[cy_chain][nx] == 0:
                        world[cy_chain][nx] = 148  # Chain
            if random.random() < 0.22 and world[my_base - 4][nx] == 0:
                world[my_base - 4][nx] = 149  # Cobweb
        # Lava & exposed iron/diamond near mineshaft floor
        world[my_base + 3][mx_center - 2] = 42
        world[my_base + 3][mx_center - 1] = 42
        world[my_base + 3][mx_center] = 12
        world[my_base + 3][mx_center + 1] = 13

    # Trees & foliage per biome
    x = 12
    while x < WORLD_W - 12:
        surf = heights[x]
        btype = biomes[x]
        if world[surf][x] in (1, 31, 8):
            if abs(x - SPAWN_X) > 4 and random.random() < (0.35 if btype in ("forest", "jungle") else 0.26):
                th = 6 if btype == "jungle" else random.randint(4, 6)
                log_id = 4 if btype != "jungle" else 32
                leaf_id = 5 if btype != "jungle" else 33
                for ty in range(1, th + 1):
                    if surf - ty >= 0:
                        world[surf - ty][x] = log_id
                top = surf - th
                for ly in range(top - 2, top + 2):
                    for lx in range(x - 2, x + 3):
                        if 0 <= ly < WORLD_H and 0 <= lx < WORLD_W:
                            if abs(lx - x) == 2 and ly == top - 2:
                                continue
                            if world[ly][lx] == 0:
                                world[ly][lx] = leaf_id
                x += 5
                continue
            elif world[surf - 1][x] == 0 and random.random() < 0.42 and btype != "desert":
                world[surf - 1][x] = 21
        x += 1

    # Villages, Villagers & Golems generation
    VILLAGERS = []
    GOLEMS = []
    VILLAGE_HOUSES = []
    village_centers = [45, 138, 230, 300]
    for vx in village_centers:
        if vx < 26 or vx >= WORLD_W - 26:
            continue
        base_y = min(51, heights[vx])

        # Flatten village terrain & fill solid foundation so nothing floats
        for rx in range(vx - 23, vx + 24):
            if 0 <= rx < WORLD_W:
                heights[rx] = base_y
                for ry in range(max(0, base_y - 16), base_y):
                    world[ry][rx] = 0
                world[base_y][rx] = 1  # Grass ground
                for fy in range(base_y + 1, min(WORLD_H - 1, base_y + 16)):
                    if world[fy][rx] in (0, 9, 4, 5, 32, 33, 21):
                        world[fy][rx] = 2 if fy <= base_y + 3 else 3

        # Blend terrain edges smoothly
        for side in (-1, 1):
            for step in range(1, 5):
                ex = vx + side * (23 + step)
                if 0 <= ex < WORLD_W:
                    target_h = int(round(base_y + (heights[ex] - base_y) * (step / 5.0)))
                    heights[ex] = target_h
                    for ry in range(max(0, target_h - 12), target_h):
                        if world[ry][ex] in (1, 2, 3, 4, 5, 8, 9, 21, 31, 32, 33):
                            world[ry][ex] = 0
                    world[target_h][ex] = 1
                    for fy in range(target_h + 1, min(WORLD_H - 1, target_h + 6)):
                        if world[fy][ex] in (0, 9):
                            world[fy][ex] = 2

        # Village path between houses
        for px in range(vx - 20, vx + 21):
            if 0 <= px < WORLD_W:
                world[base_y][px] = 6

        # 3 well-spaced houses (not touching/attached!)
        for h_idx, h_off in enumerate([-15, 0, 15]):
            hx = vx + h_off
            hs = base_y
            VILLAGE_HOUSES.append({"x": hx, "y": hs})

            # Clear interior & build floor + solid foundation
            for hxx in range(hx - 4, hx + 5):
                world[hs][hxx] = 6  # Oak plank floor
                world[hs + 1][hxx] = 7  # Cobblestone foundation
                for hy in range(hs - 4, hs):
                    world[hy][hxx] = 0

            # Left wall (Oak Planks + Cobblestone base)
            world[hs - 1][hx - 4] = 7
            world[hs - 2][hx - 4] = 6
            world[hs - 3][hx - 4] = 6
            world[hs - 4][hx - 4] = 6

            # Right wall with 2-block-tall Oak Door
            world[hs - 1][hx + 4] = 19
            world[hs - 2][hx + 4] = 19
            world[hs - 3][hx + 4] = 6
            world[hs - 4][hx + 4] = 6

            # Pitched Cobblestone Roof (matching reference house)
            for rx in range(hx - 5, hx + 6):
                world[hs - 5][rx] = 7
            for rx in range(hx - 4, hx + 5):
                world[hs - 6][rx] = 7
            for rx in range(hx - 3, hx + 4):
                world[hs - 7][rx] = 7
            for rx in range(hx - 1, hx + 2):
                world[hs - 8][rx] = 7

            # Interior furniture
            world[hs - 1][hx - 3] = 34  # Bed
            world[hs - 1][hx + 2] = 17 if h_idx % 2 == 0 else 27  # Crafting Table or Chest
            world[hs - 3][hx] = 16      # Torch

        for v_i, v_off in enumerate([-15, 0, 15]):
            VILLAGERS.append({
                "id": f"villager_{random.randint(1000,9999)}",
                "x": float(vx + v_off) + 0.5,
                "y": float(base_y),
                "vx": 0.0, "vy": 0.0,
                "dir": 1,
                "profession": ["farmer", "weaponsmith", "butcher"][v_i % 3],
                "hp": 20, "timer": random.uniform(1, 3)
            })

        GOLEMS.append({
            "id": f"golem_{random.randint(1000,9999)}",
            "x": float(vx + 7) + 0.5,
            "y": float(base_y),
            "vx": 0.0, "vy": 0.0,
            "hp": 100, "max_hp": 100,
            "target_pid": None,
            "attack_cd": 0.0,
            "dir": 1,
            "hostile": False
        })

    # Nether Portal is NOT pre-built at spawn: players must pour Water onto Lava to create Obsidian!

    # Stronghold & End Portal Frame underground at x=270, y=86
    sh_x, sh_y = 270, 86
    for sy in range(sh_y - 5, sh_y + 3):
        for sx in range(sh_x - 8, sh_x + 9):
            if sy == sh_y - 5 or sy == sh_y + 2 or sx == sh_x - 8 or sx == sh_x + 8:
                world[sy][sx] = 45  # Stone Bricks
            else:
                world[sy][sx] = 0
    world[sh_y + 1][sh_x - 2] = 46  # End Portal Frame
    world[sh_y + 1][sh_x + 2] = 46  # End Portal Frame
    world[sh_y + 1][sh_x - 6] = 16  # Torch
    world[sh_y + 1][sh_x + 6] = 16  # Torch

    return world, heights, heights[SPAWN_X], VILLAGERS, GOLEMS, VILLAGE_HOUSES, CAVE_MONSTER_SPAWNS

def generate_nether():
    random.seed(666)
    nw = [[0 for _ in range(WORLD_W)] for _ in range(WORLD_H)]
    nh = [76 for _ in range(WORLD_W)]
    h = 76
    for x in range(WORLD_W):
        if abs(x - SPAWN_X) < 14:
            h = 74
        else:
            h += random.choice([-1, 0, 0, 1])
            h = max(62, min(88, h))
        nh[x] = h
        ceil_h = 16 + (x * 7) % 7
        for y in range(WORLD_H):
            if y == 0 or y == WORLD_H - 1:
                nw[y][x] = 14
            elif y <= ceil_h:
                nw[y][x] = 40  # Netherrack ceiling
            elif y >= h:
                if h >= 82 and y <= 86:
                    nw[y][x] = 41  # Soul Sand shore
                else:
                    nw[y][x] = 40  # Netherrack
            elif y >= 84:
                nw[y][x] = 42  # Lava ocean
        if nw[h][x] == 41 and random.random() < 0.14:
            nw[h - 1][x] = 43  # Soul Fire

    # Nether Fortress (Nether Bricks 44) around x=115..165
    for fx in range(115, 166):
        nw[62][fx] = 44
        nw[63][fx] = 44
        if fx % 10 == 0:
            for py in range(64, 92):
                nw[py][fx] = 44
                nw[py][fx + 1] = 44
        if fx in (122, 140, 158):
            nw[61][fx] = 43
    return nw, nh

def generate_end():
    ew = [[0 for _ in range(WORLD_W)] for _ in range(WORLD_H)]
    eh = [76 for _ in range(WORLD_W)]
    # Floating End Stone Island (x=115..225)
    for x in range(115, 226):
        depth = 10 - abs(x - 170) // 7
        for y in range(74, 74 + max(3, depth)):
            ew[y][x] = 49  # End Stone
        eh[x] = 74

    # Obsidian Pillars + End Crystals
    crystals = []
    pillar_xs = [126, 144, 158, 182, 196, 214]
    pillar_hs = [56, 50, 46, 48, 52, 58]
    for i, (px, py) in enumerate(zip(pillar_xs, pillar_hs)):
        for y in range(py, 74):
            ew[y][px] = 38
            ew[y][px + 1] = 38
        crystals.append({
            "id": f"crystal_{i}",
            "x": float(px) + 1.0,
            "y": float(py) - 0.5,
            "alive": True
        })

    dragon = {
        "x": 170.0,
        "y": 42.0,
        "vx": 2.6,
        "vy": 0.4,
        "dir": 1,
        "hp": 200.0,
        "max_hp": 200.0,
        "alive": True,
        "hurt_cd": 0.0
    }
    return ew, eh, crystals, dragon

WORLD, HEIGHTS, SPAWN_Y, VILLAGERS, GOLEMS, VILLAGE_HOUSES, CAVE_MONSTER_SPAWNS = generate_world()
NETHER_WORLD, NETHER_HEIGHTS = generate_nether()
END_WORLD, END_HEIGHTS, END_CRYSTALS, ENDER_DRAGON = generate_end()
WORLDS = {"overworld": WORLD, "nether": NETHER_WORLD, "end": END_WORLD}
HEIGHTS_MAP = {"overworld": HEIGHTS, "nether": NETHER_HEIGHTS, "end": END_HEIGHTS}
STRONGHOLD_X, STRONGHOLD_Y = 270, 86
CHESTS = {}
# Populate village chests with lootable items
VILLAGE_LOOT_POOL = [
    {"id": 109, "count": 4},   # Bread
    {"id": 108, "count": 3},   # Apple
    {"id": 112, "count": 3},   # Iron Ingot
    {"id": 140, "count": 2},   # Emerald
    {"id": 204, "count": 1, "durability": 250},  # Iron Pickaxe
    {"id": 244, "count": 1, "durability": 250},  # Iron Sword
    {"id": 122, "count": 1},   # Empty Bucket
    {"id": 120, "count": 5},   # Wheat Seeds
    {"id": 105, "count": 3},   # White Wool
    {"id": 51,  "count": 8},   # Ladder
    {"id": 150, "count": 2},   # Flint
    {"id": 311, "count": 1, "durability": 165},  # Iron Helmet
]
for vh in VILLAGE_HOUSES:
    cx_chest = vh["x"] + 2
    cy_chest = vh["y"] - 1
    if WORLD[cy_chest][cx_chest] == 27:
        slots = [None] * 27
        chosen_idxs = random.sample(range(27), 5)
        for s_idx in chosen_idxs:
            loot = dict(random.choice(VILLAGE_LOOT_POOL))
            slots[s_idx] = loot
        CHESTS[f"overworld:{cx_chest},{cy_chest}"] = slots
        CHESTS[f"{cx_chest},{cy_chest}"] = slots
PLAYERS = {}
WORLD_TIME = 0.0
VILLAGE_CENTERS = [45, 138, 230, 300]

def is_near_village(x):
    return any(abs(x - vx) < 26 for vx in VILLAGE_CENTERS)
SOCKETS = set()
SIM_TASK = None

def is_solid_srv(bx, by, dim="overworld"):
    w = WORLDS.get(dim, WORLD)
    if bx < 0 or bx >= WORLD_W or by < 0 or by >= WORLD_H:
        return True
    b = w[by][bx]
    return b not in (0, 9, 16, 20, 21, 24, 25, 26, 34, 39, 42, 43, 48, 51, 96, 97, 98, 99, 148, 149)

def find_safe_ground_y(x_int, start_y=25):
    for y in range(max(1, start_y), WORLD_H - 1):
        if is_solid_srv(x_int, y):
            return float(y)
    return float(HEIGHTS[x_int])

ENTITIES = []
ANIMAL_TYPES = ["sheep", "cow", "horse", "chicken", "pig"]
for i in range(24):
    ax = random.randint(18, WORLD_W - 18)
    while WORLD[HEIGHTS[ax]][ax] == 9:
        ax = random.randint(18, WORLD_W - 18)
    ay = find_safe_ground_y(ax, HEIGHTS[ax] - 2)
    atype = ANIMAL_TYPES[i % len(ANIMAL_TYPES)]
    ENTITIES.append({
        "id": f"mob_{i}",
        "dim": "overworld",
        "type": atype,
        "hostile": False,
        "x": float(ax) + 0.5,
        "y": ay,
        "vx": 0.0,
        "vy": 0.0,
        "dir": random.choice([-1, 1]),
        "hp": 10 if atype != "chicken" else 4,
        "max_hp": 10 if atype != "chicken" else 4,
        "hurt_cd": 0.0,
        "timer": random.uniform(0.4, 2.5)
    })

# Hostile Overworld Monsters (Zombie, Spider, Skeleton, Enderman)
MONSTER_TYPES = ["zombie", "spider", "skeleton", "enderman"]
for i in range(16):
    mx = random.randint(20, WORLD_W - 20)
    while abs(mx - SPAWN_X) < 16 or is_near_village(mx) or WORLD[HEIGHTS[mx]][mx] == 9:
        mx = random.randint(20, WORLD_W - 20)
    my = find_safe_ground_y(mx, HEIGHTS[mx] - 2)
    mtype = MONSTER_TYPES[i % len(MONSTER_TYPES)]
    hp = 40 if mtype == "enderman" else 20
    ENTITIES.append({
        "id": f"hostile_{i}",
        "dim": "overworld",
        "type": mtype,
        "hostile": True,
        "x": float(mx) + 0.5,
        "y": my,
        "vx": 0.0,
        "vy": 0.0,
        "dir": random.choice([-1, 1]),
        "hp": hp,
        "max_hp": hp,
        "hurt_cd": 0.0,
        "attack_cd": 0.0,
        "timer": random.uniform(0.4, 2.5)
    })

# Nether Mobs (Blazes + Striders)
for i in range(10):
    bx = random.randint(115, 165) if i < 7 else random.randint(40, WORLD_W - 40)
    by = 59.0 if i < 7 else float(NETHER_HEIGHTS[bx])
    mtype = "blaze" if i < 7 else "strider"
    ENTITIES.append({
        "id": f"nether_mob_{i}",
        "dim": "nether",
        "type": mtype,
        "hostile": (mtype == "blaze"),
        "x": float(bx) + 0.5,
        "y": by,
        "vx": 0.0,
        "vy": 0.0,
        "dir": random.choice([-1, 1]),
        "hp": 20,
        "max_hp": 20,
        "hurt_cd": 0.0,
        "attack_cd": 0.0,
        "timer": random.uniform(0.5, 2.0)
    })

# Cave Monsters underground (always active in dark caves!)
for i, (cmx, cmy) in enumerate(CAVE_MONSTER_SPAWNS[:14]):
    mtype = ["zombie", "skeleton", "spider"][i % 3]
    ENTITIES.append({
        "id": f"cave_mob_{i}",
        "dim": "overworld",
        "in_cave": True,
        "type": mtype,
        "hostile": True,
        "x": float(cmx) + 0.5,
        "y": float(cmy),
        "vx": 0.0,
        "vy": 0.0,
        "dir": random.choice([-1, 1]),
        "hp": 20,
        "max_hp": 20,
        "hurt_cd": 0.0,
        "attack_cd": 0.0,
        "timer": random.uniform(0.4, 2.5)
    })

# Endermen in The End
for i in range(6):
    ex = random.randint(122, 218)
    ENTITIES.append({
        "id": f"end_mob_{i}",
        "dim": "end",
        "type": "enderman",
        "hostile": True,
        "x": float(ex) + 0.5,
        "y": 74.0,
        "vx": 0.0,
        "vy": 0.0,
        "dir": random.choice([-1, 1]),
        "hp": 40,
        "max_hp": 40,
        "hurt_cd": 0.0,
        "attack_cd": 0.0,
        "timer": random.uniform(0.5, 2.0)
    })

async def broadcast(msg_dict, exclude=None):
    data = json.dumps(msg_dict)
    dead = []
    for ws in list(SOCKETS):
        if ws is exclude:
            continue
        try:
            await ws.send_str(data)
        except Exception:
            dead.append(ws)
    for ws in dead:
        SOCKETS.discard(ws)

async def apply_sand_gravity_around(bx, by):
    for x in range(max(1, bx - 1), min(WORLD_W - 1, bx + 2)):
        for y in range(min(WORLD_H - 3, by + 1), 1, -1):
            if WORLD[y][x] == 8:
                dest_y = y
                while dest_y + 1 < WORLD_H - 1 and WORLD[dest_y + 1][x] in (0, 9, 21):
                    dest_y += 1
                if dest_y != y:
                    WORLD[y][x] = 0
                    WORLD[dest_y][x] = 8
                    await broadcast({"type": "block_update", "x": x, "y": y, "val": 0})
                    await broadcast({"type": "block_update", "x": x, "y": dest_y, "val": 8})

async def world_simulation_loop():
    global WORLD_TIME
    tick = 0
    while True:
        await asyncio.sleep(0.05)
        tick += 1
        WORLD_TIME = (WORLD_TIME + 0.05 * 0.0017) % 1.0
        is_night = (WORLD_TIME >= 0.65)

        for ent in ENTITIES:
            edim = ent.get("dim", "overworld")
            if edim == "overworld" and ent.get("hostile") and not ent.get("in_cave") and not is_night:
                continue
            if ent["hurt_cd"] > 0:
                ent["hurt_cd"] = max(0.0, ent["hurt_cd"] - 0.05)
            if ent.get("sheared"):
                ent["shear_timer"] = ent.get("shear_timer", 0) - 0.05
                if ent["shear_timer"] <= 0:
                    ent["sheared"] = False
            if ent.get("attack_cd", 0) > 0:
                ent["attack_cd"] = max(0.0, ent["attack_cd"] - 0.05)

            target_p = None
            target_pid = None
            min_d = 999
            for pid, p in PLAYERS.items():
                if p.get("dim", "overworld") == edim:
                    d = math.hypot(p["x"] - ent["x"], p["y"] - ent["y"])
                    if d < min_d:
                        min_d = d
                        target_p = p
                        target_pid = pid

            if ent.get("hostile") and target_p and min_d < 12.0:
                ent["dir"] = 1 if target_p["x"] > ent["x"] else -1
                if ent["type"] == "blaze":
                    ent["vx"] = ent["dir"] * 1.1 if min_d > 5.0 else 0.0
                    if min_d < 10.0 and ent.get("attack_cd", 0) <= 0:
                        ent["attack_cd"] = 2.0
                        await broadcast({"type": "mob_hit_player", "target_id": target_pid, "dmg": 3})
                else:
                    spd = 2.1 if ent["type"] == "spider" else (2.4 if ent["type"] == "enderman" else 1.5)
                    ent["vx"] = ent["dir"] * spd
                    if min_d < 1.3 and ent.get("attack_cd", 0) <= 0:
                        ent["attack_cd"] = 1.2
                        dmg = 4 if ent["type"] == "enderman" else 2
                        await broadcast({"type": "mob_hit_player", "target_id": target_pid, "dmg": dmg})
            else:
                ent["timer"] -= 0.05
                if ent["timer"] <= 0:
                    ent["timer"] = random.uniform(1.2, 4.0)
                    choice = random.choice(["idle", "walk", "walk", "walk"])
                    if choice == "idle":
                        ent["vx"] = 0.0
                    else:
                        ent["dir"] = random.choice([-1, 1])
                        speed = 1.8 if ent["type"] == "horse" else 1.0
                        ent["vx"] = ent["dir"] * speed

            if ent["type"] == "blaze":
                ent["vy"] = math.sin(tick * 0.15) * 0.8
            else:
                ent["vy"] = min(16.0, ent["vy"] + 2.0)

            nx = ent["x"] + ent["vx"] * 0.05
            bx = int(math.floor(nx + (0.35 if ent["vx"] > 0 else -0.35)))
            by_feet = int(math.floor(ent["y"] - 0.1))
            by_head = int(math.floor(ent["y"] - 1.1))

            if 4 <= bx < WORLD_W - 4:
                if is_solid_srv(bx, by_feet, edim):
                    if not is_solid_srv(bx, by_feet - 1, edim) and not is_solid_srv(bx, by_head - 1, edim):
                        ent["vy"] = -7.8
                    else:
                        ent["vx"] = -ent["vx"]
                        ent["dir"] = -ent["dir"]
                else:
                    ent["x"] = nx

            ny = ent["y"] + ent["vy"] * 0.05
            by_ground = int(math.floor(ny))
            bx_cur = int(math.floor(ent["x"]))
            if ent["type"] != "blaze" and ent["vy"] > 0 and is_solid_srv(bx_cur, by_ground, edim):
                ent["y"] = float(by_ground)
                ent["vy"] = 0.0
            else:
                ent["y"] = max(5.0, min(float(WORLD_H - 3), ny))

        # Ender Dragon simulation & End Crystal healing
        if ENDER_DRAGON["alive"]:
            if ENDER_DRAGON["hurt_cd"] > 0:
                ENDER_DRAGON["hurt_cd"] = max(0.0, ENDER_DRAGON["hurt_cd"] - 0.05)
            ENDER_DRAGON["x"] += ENDER_DRAGON["vx"] * 0.05
            ENDER_DRAGON["y"] = 44.0 + math.sin(tick * 0.05) * 10.0
            if ENDER_DRAGON["x"] < 122:
                ENDER_DRAGON["vx"] = abs(ENDER_DRAGON["vx"])
                ENDER_DRAGON["dir"] = 1
            elif ENDER_DRAGON["x"] > 218:
                ENDER_DRAGON["vx"] = -abs(ENDER_DRAGON["vx"])
                ENDER_DRAGON["dir"] = -1

            # Heal from nearest alive End Crystal
            alive_crystals = [c for c in END_CRYSTALS if c["alive"]]
            if alive_crystals and ENDER_DRAGON["hp"] < ENDER_DRAGON["max_hp"]:
                ENDER_DRAGON["hp"] = min(ENDER_DRAGON["max_hp"], ENDER_DRAGON["hp"] + 0.18)

        for v in VILLAGERS:
            v["timer"] -= 0.05
            if v["timer"] <= 0:
                v["timer"] = random.uniform(2, 5)
                v["vx"] = random.choice([-0.7, 0.0, 0.0, 0.7])
                if v["vx"] != 0:
                    v["dir"] = 1 if v["vx"] > 0 else -1

            v["vy"] = min(16.0, v.get("vy", 0.0) + 2.0)
            nx = v["x"] + v["vx"] * 0.05
            bx_v = int(math.floor(nx + (0.35 if v["vx"] > 0 else -0.35)))
            by_feet = int(math.floor(v["y"] - 0.1))
            by_head = int(math.floor(v["y"] - 1.1))
            if 4 <= bx_v < WORLD_W - 4:
                if is_solid_srv(bx_v, by_feet):
                    if not is_solid_srv(bx_v, by_feet - 1) and not is_solid_srv(bx_v, by_head - 1):
                        v["vy"] = -7.2
                    else:
                        v["vx"] = -v["vx"]
                        v["dir"] = -v.get("dir", 1)
                else:
                    v["x"] = nx

            ny = v["y"] + v["vy"] * 0.05
            by_ground = int(math.floor(ny))
            bx_cur = int(math.floor(v["x"]))
            if v["vy"] > 0 and is_solid_srv(bx_cur, by_ground):
                v["y"] = float(by_ground)
                v["vy"] = 0.0
            else:
                v["y"] = ny

        for g in GOLEMS:
            if g.get("hurt_cd", 0) > 0:
                g["hurt_cd"] = max(0.0, g["hurt_cd"] - 0.05)
            if not g.get("alive", True):
                g["respawn_timer"] = g.get("respawn_timer", 0) - 0.05
                if g["respawn_timer"] <= 0:
                    g["alive"] = True
                    g["hp"] = 100
                    g["hostile"] = False
                continue
            if g["attack_cd"] > 0:
                g["attack_cd"] = max(0.0, g["attack_cd"] - 0.05)

            # Iron Golem targets nearest hostile monster (or player if hostile to players)
            target_mob = None
            min_md = 999
            for ent in ENTITIES:
                if ent.get("dim", "overworld") == "overworld" and ent.get("hostile"):
                    dist = math.hypot(ent["x"] - g["x"], ent["y"] - g["y"])
                    if dist < min_md:
                        min_md = dist
                        target_mob = ent

            if target_mob and min_md < 14.0:
                g["dir"] = 1 if target_mob["x"] > g["x"] else -1
                g["vx"] = g["dir"] * 1.6
                if min_md < 2.0 and g["attack_cd"] <= 0:
                    g["attack_cd"] = 1.2
                    target_mob["hp"] -= 40  # Instant kill most monsters
                    target_mob["hurt_cd"] = 0.5
                    target_mob["vy"] = -12.5  # Knock up high in the air!
            else:
                target_p = None
                min_d = 999
                for pid, p in PLAYERS.items():
                    dist = math.hypot(p["x"] - g["x"], p["y"] - g["y"])
                    if dist < min_d:
                        min_d = dist
                        target_p = p

                if target_p and g.get("hostile", False) and min_d < 12.0:
                    is_on_3_pillar = (g["y"] - target_p["y"] >= 2.8) and (abs(target_p["x"] - g["x"]) < 1.2)
                    if is_on_3_pillar:
                        g["vx"] = 0.0
                    else:
                        g["dir"] = 1 if target_p["x"] > g["x"] else -1
                        g["vx"] = g["dir"] * 1.4
                        if min_d < 1.6 and g["attack_cd"] <= 0:
                            g["attack_cd"] = 1.4
                            for t_pid, tp in PLAYERS.items():
                                if tp is target_p:
                                    await broadcast({"type": "mob_hit_player", "target_id": t_pid, "dmg": 6})
                                    break
                else:
                    g["vx"] = 0.0

            g["vy"] = min(16.0, g["vy"] + 2.0)
            nx_g = g["x"] + g["vx"] * 0.05
            bx_next = int(math.floor(nx_g + (0.45 if g["vx"] > 0 else -0.45)))
            if 4 <= bx_next < WORLD_W - 4 and not is_solid_srv(bx_next, int(math.floor(g["y"] - 0.2))):
                g["x"] = nx_g

            ny_g = g["y"] + g["vy"] * 0.05
            by_g = int(math.floor(ny_g))
            bx_g = int(math.floor(g["x"]))
            if g["vy"] > 0 and is_solid_srv(bx_g, by_g):
                g["y"] = float(by_g)
                g["vy"] = 0.0
            else:
                g["y"] = ny_g

        if SOCKETS and (tick % 2 == 0):
            await broadcast({
                "type": "world_sync",
                "entities": ENTITIES,
                "villagers": VILLAGERS,
                "golems": GOLEMS,
                "crystals": END_CRYSTALS,
                "dragon": ENDER_DRAGON,
                "world_time": WORLD_TIME
            })

        if tick % 20 == 0:
            changed = []
            for _ in range(50):
                rx = random.randint(2, WORLD_W - 3)
                ry = random.randint(15, 70)
                b = WORLD[ry][rx]
                if b in (22, 23):
                    has_water = False
                    for dx in range(-4, 5):
                        for dy in (-1, 0, 1):
                            if 0 <= rx + dx < WORLD_W and 0 <= ry + dy < WORLD_H:
                                if WORLD[ry + dy][rx + dx] == 9:
                                    has_water = True
                                    break
                        if has_water:
                            break
                    new_b = 23 if has_water else 22
                    if new_b != b:
                        WORLD[ry][rx] = new_b
                        changed.append((rx, ry, new_b))
                elif b in (24, 25):
                    below = WORLD[ry + 1][rx] if ry + 1 < WORLD_H else 0
                    chance = 0.35 if below == 23 else 0.10
                    if random.random() < chance:
                        WORLD[ry][rx] = b + 1
                        changed.append((rx, ry, b + 1))
            for cx, cy, cval in changed:
                await broadcast({"type": "block_update", "x": cx, "y": cy, "val": cval})

async def start_background_tasks(app):
    global SIM_TASK
    SIM_TASK = asyncio.create_task(world_simulation_loop())

async def cleanup_background_tasks(app):
    if SIM_TASK:
        SIM_TASK.cancel()

async def ws_handler(request):
    ws = web.WebSocketResponse()
    await ws.prepare(request)
    SOCKETS.add(ws)
    pid = str(random.randint(100000, 999999))
    current_username = None

    try:
        async for msg in ws:
            if msg.type == web.WSMsgType.TEXT:
                data = json.loads(msg.data)
                mtype = data.get("type")

                if mtype == "auth":
                    uname = str(data.get("name", "Player"))[:16].strip() or "Player"
                    pwd = str(data.get("password", ""))
                    
                    if uname in SAVED_USERS:
                        if SAVED_USERS[uname]["password"] == pwd:
                            current_username = uname
                            await ws.send_str(json.dumps({"type": "auth_ok", "exists": True}))
                        else:
                            await ws.send_str(json.dumps({"type": "auth_error", "msg": "סיסמה שגויה עבור שם משתמש קיים!"}))
                            continue
                    else:
                        SAVED_USERS[uname] = {
                            "password": pwd,
                            "skin": int(data.get("skin", 0)),
                            "inv": [None] * 36,
                            "armor": [None, None, None, None],
                            "x": SPAWN_X + 0.5,
                            "y": float(SPAWN_Y)
                        }
                        save_user_database()
                        current_username = uname
                        await ws.send_str(json.dumps({"type": "auth_ok", "exists": False}))

                elif mtype == "join" and current_username:
                    u_data = SAVED_USERS[current_username]
                    skin = u_data.get("skin", 0)
                    PLAYERS[pid] = {
                        "id": pid,
                        "name": current_username,
                        "skin": skin,
                        "x": u_data.get("x", SPAWN_X + 0.5),
                        "y": u_data.get("y", float(SPAWN_Y)),
                        "dir": 1,
                        "held": 0,
                        "swing": 0,
                        "hp": 20,
                        "dim": "overworld",
                        "armor": [a["id"] if a else 0 for a in u_data.get("armor", [0,0,0,0])]
                    }
                    await ws.send_str(json.dumps({
                        "type": "init",
                        "id": pid,
                        "world": WORLD,
                        "heights": HEIGHTS,
                        "spawn": {"x": PLAYERS[pid]["x"], "y": PLAYERS[pid]["y"]},
                        "players": PLAYERS,
                        "entities": ENTITIES,
                        "villagers": VILLAGERS,
                        "golems": GOLEMS,
                        "village_houses": VILLAGE_HOUSES,
                        "saved_inv": u_data.get("inv", [None]*36),
                        "saved_armor": u_data.get("armor", [None,None,None,None])
                    }))
                    await broadcast({"type": "player_join", "player": PLAYERS[pid]}, exclude=ws)

                elif mtype == "save_state" and current_username:
                    if current_username in SAVED_USERS:
                        SAVED_USERS[current_username]["inv"] = data.get("inv", [])
                        SAVED_USERS[current_username]["armor"] = data.get("armor", [])
                        SAVED_USERS[current_username]["x"] = data.get("x", SPAWN_X + 0.5)
                        SAVED_USERS[current_username]["y"] = data.get("y", float(SPAWN_Y))
                        save_user_database()

                elif mtype == "move" and pid in PLAYERS:
                    p = PLAYERS[pid]
                    p["x"] = float(data.get("x", p["x"]))
                    p["y"] = float(data.get("y", p["y"]))
                    p["dir"] = int(data.get("dir", 1))
                    p["held"] = int(data.get("held", 0))
                    p["swing"] = float(data.get("swing", 0))
                    p["hp"] = int(data.get("hp", 20))
                    p["armor"] = data.get("armor", [0, 0, 0, 0])
                    if current_username and current_username in SAVED_USERS:
                        SAVED_USERS[current_username]["x"] = p["x"]
                        SAVED_USERS[current_username]["y"] = p["y"]
                    await broadcast({"type": "player_move", "player": p}, exclude=ws)

                elif mtype == "block":
                    bx = int(data.get("x", -1))
                    by = int(data.get("y", -1))
                    bval = int(data.get("val", 0))
                    pdim = PLAYERS.get(pid, {}).get("dim", "overworld")
                    w = WORLDS.get(pdim, WORLD)
                    if 0 <= bx < WORLD_W and 0 <= by < WORLD_H - 1:
                        if w[by][bx] == 27 and bval == 0:
                            CHESTS.pop(f"{pdim}:{bx},{by}", None)
                        w[by][bx] = bval
                        await broadcast({"type": "block_update", "dim": pdim, "x": bx, "y": by, "val": bval})
                        if pdim == "overworld":
                            await apply_sand_gravity_around(bx, by)

                elif mtype == "open_chest":
                    bx = int(data.get("x", -1))
                    by = int(data.get("y", -1))
                    key = f"{bx},{by}"
                    if key not in CHESTS:
                        CHESTS[key] = [None] * 27
                    await ws.send_str(json.dumps({"type": "chest_data", "x": bx, "y": by, "slots": CHESTS[key]}))

                elif mtype == "update_chest":
                    bx = int(data.get("x", -1))
                    by = int(data.get("y", -1))
                    key = f"{bx},{by}"
                    slots = data.get("slots", [None] * 27)
                    if isinstance(slots, list) and len(slots) == 27:
                        CHESTS[key] = slots
                        await broadcast({"type": "chest_sync", "x": bx, "y": by, "slots": slots}, exclude=ws)

                elif mtype == "hit_entity":
                    eid = data.get("eid")
                    dmg = int(data.get("dmg", 2))
                    for ent in ENTITIES:
                        if ent["id"] == eid:
                            if ent["hurt_cd"] > 0:
                                break
                            ent["hp"] -= dmg
                            ent["hurt_cd"] = 0.45
                            ent["vy"] = -5.5
                            if ent["hp"] <= 0:
                                drops = {
                                    "sheep": [(103, 1), (105, 1)],
                                    "cow": [(101, 2), (106, 1)],
                                    "pig": [(102, 2)],
                                    "chicken": [(104, 1), (107, 1)],
                                    "horse": [(106, 2)],
                                    "spider": [(151, 2)],
                                    "skeleton": [(152, 3)],
                                    "zombie": [(112, 1)],
                                    "enderman": [(156, 1)],
                                    "blaze": [(154, 1)],
                                    "strider": [(151, 1)]
                                }.get(ent["type"], [])
                                await ws.send_str(json.dumps({"type": "mob_drops", "drops": drops}))
                                edim = ent.get("dim", "overworld")
                                if edim == "overworld":
                                    nx = random.randint(18, WORLD_W - 18)
                                    while abs(nx - ent["x"]) < 30 or (ent.get("hostile") and is_near_village(nx)) or WORLD[HEIGHTS[nx]][nx] == 9:
                                        nx = random.randint(18, WORLD_W - 18)
                                    ent["x"] = float(nx) + 0.5
                                    ent["y"] = find_safe_ground_y(nx, HEIGHTS[nx] - 2)
                                elif edim == "nether":
                                    nx = random.randint(115, 165) if ent["type"] == "blaze" else random.randint(40, WORLD_W - 40)
                                    ent["x"] = float(nx) + 0.5
                                    ent["y"] = 59.0 if ent["type"] == "blaze" else float(NETHER_HEIGHTS[nx])
                                else:
                                    ent["x"] = float(random.randint(122, 218)) + 0.5
                                    ent["y"] = 74.0
                                ent["hp"] = ent["max_hp"]
                                ent["hurt_cd"] = 0.5
                                await broadcast({"type": "entities", "entities": ENTITIES})
                            break

                elif mtype == "hit_golem":
                    gid = data.get("gid")
                    dmg = int(data.get("dmg", 2))
                    for g in GOLEMS:
                        if g["id"] == gid and g.get("alive", True):
                            if g.get("hurt_cd", 0) > 0:
                                break
                            g["hp"] -= dmg
                            g["hurt_cd"] = 0.45
                            g["vy"] = -4.5
                            g["hostile"] = True
                            g["target_pid"] = pid
                            if g["hp"] <= 0:
                                g["alive"] = False
                                g["hp"] = 0
                                g["hostile"] = False
                                g["respawn_timer"] = 120.0
                                await ws.send_str(json.dumps({"type": "mob_drops", "drops": [(112, random.randint(3, 5))]}))
                                await broadcast({"type": "chat", "name": "כפר", "text": "איירון גולם הובס!"})
                            break

                elif mtype == "hit_crystal":
                    cid = data.get("cid")
                    for c in END_CRYSTALS:
                        if c["id"] == cid and c["alive"]:
                            c["alive"] = False
                            await broadcast({"type": "chat", "name": "הסוף", "text": "קריסטל סוף הושמד!"})
                            break

                elif mtype == "hit_dragon":
                    dmg = float(data.get("dmg", 6))
                    if ENDER_DRAGON["alive"] and ENDER_DRAGON["hurt_cd"] <= 0:
                        ENDER_DRAGON["hp"] = max(0.0, ENDER_DRAGON["hp"] - dmg)
                        ENDER_DRAGON["hurt_cd"] = 0.25
                        if ENDER_DRAGON["hp"] <= 0:
                            ENDER_DRAGON["alive"] = False
                            END_WORLD[73][170] = 50  # Dragon Egg
                            END_WORLD[73][168] = 48  # Exit End Portal
                            END_WORLD[73][169] = 48
                            await broadcast({"type": "block_update", "dim": "end", "x": 170, "y": 73, "val": 50})
                            await broadcast({"type": "block_update", "dim": "end", "x": 168, "y": 73, "val": 48})
                            await broadcast({"type": "block_update", "dim": "end", "x": 169, "y": 73, "val": 48})
                            await broadcast({"type": "chat", "name": "ניצחון!", "text": "הדרקון הובס!! ביצת הדרקון ושער היציאה הופיעו במרכז האי!"})

                elif mtype == "enter_portal" and pid in PLAYERS:
                    ptype = data.get("portal")  # "nether" or "end"
                    cur_dim = PLAYERS[pid].get("dim", "overworld")
                    if ptype == "nether":
                        new_dim = "nether" if cur_dim == "overworld" else "overworld"
                        sx = int(PLAYERS[pid]["x"])
                        sx = max(20, min(WORLD_W - 20, sx))
                        if new_dim == "nether":
                            sy = float(min(74, NETHER_HEIGHTS[sx]))
                            # Ensure return portal platform in Nether
                            px = sx
                            py = int(sy)
                            for ox in range(px - 2, px + 3):
                                NETHER_WORLD[py][ox] = 38
                            for oy in range(py - 4, py):
                                NETHER_WORLD[oy][px - 2] = 38
                                NETHER_WORLD[oy][px + 2] = 38
                                for ix in range(px - 1, px + 2):
                                    NETHER_WORLD[oy][ix] = 39
                            for ox in range(px - 2, px + 3):
                                NETHER_WORLD[py - 4][ox] = 38
                            sx_out, sy_out = float(px), float(py)
                        else:
                            sx_out = float(sx) + 0.5
                            sy_out = float(HEIGHTS[sx])
                    else:
                        if cur_dim != "end":
                            new_dim = "end"
                            sx_out, sy_out = 170.5, 73.0
                        else:
                            new_dim = "overworld"
                            sx_out, sy_out = float(SPAWN_X) + 0.5, float(SPAWN_Y)

                    PLAYERS[pid]["dim"] = new_dim
                    PLAYERS[pid]["x"] = sx_out
                    PLAYERS[pid]["y"] = sy_out
                    await ws.send_str(json.dumps({
                        "type": "dimension_change",
                        "dim": new_dim,
                        "world": WORLDS[new_dim],
                        "heights": HEIGHTS_MAP[new_dim],
                        "spawn": {"x": sx_out, "y": sy_out},
                        "crystals": END_CRYSTALS,
                        "dragon": ENDER_DRAGON
                    }))

                elif mtype == "sleep_request" and pid in PLAYERS:
                    PLAYERS[pid]["sleeping"] = bool(data.get("sleeping", True))
                    overworld_players = [p for p in PLAYERS.values() if p.get("dim", "overworld") == "overworld"]
                    sleeping_players = [p for p in overworld_players if p.get("sleeping")]
                    if WORLD_TIME >= 0.65 and overworld_players:
                        if len(sleeping_players) >= len(overworld_players):
                            WORLD_TIME = 0.02
                            for p in PLAYERS.values():
                                p["sleeping"] = False
                            await broadcast({"type": "wake_up", "world_time": WORLD_TIME})
                            await broadcast({"type": "chat", "name": "שינה", "text": "בוקר טוב! כל השחקנים ישנו והלילה הפך ליום!"})
                        else:
                            await broadcast({
                                "type": "chat",
                                "name": "שינה",
                                "text": f"{PLAYERS[pid]['name']} נכנס למיטה ({len(sleeping_players)}/{len(overworld_players)} ישנים). לחצו E ליד מיטה כדי להעביר ליום!"
                            })

                elif mtype == "shear_sheep":
                    eid = data.get("eid")
                    for ent in ENTITIES:
                        if ent["id"] == eid and ent["type"] == "sheep" and not ent.get("sheared", False):
                            ent["sheared"] = True
                            ent["shear_timer"] = 45.0
                            await ws.send_str(json.dumps({"type": "mob_drops", "drops": [(105, random.randint(1, 3))]}))
                            break

                elif mtype == "trade_villager":
                    await ws.send_str(json.dumps({"type": "trade_success"}))

                elif mtype == "hit_player":
                    tid = str(data.get("target_id", ""))
                    dmg = int(data.get("dmg", 2))
                    if tid in PLAYERS:
                        await broadcast({"type": "pvp_hit", "target_id": tid, "dmg": dmg})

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
<html lang="he" dir="rtl">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Minecraft 2D Survival Multiplayer</title>
<style>
  * { box-sizing: border-box; user-select: none; margin: 0; padding: 0; }
  body { background: #111; overflow: hidden; font-family: 'Courier New', Courier, monospace; color: #fff; }
  canvas { display: block; image-rendering: pixelated; }

  #join-screen {
    position: fixed; inset: 0;
    background: linear-gradient(180deg, #4b79cf 0%, #87b5ff 65%, #3b7a2a 65%, #593d29 72%, #3a2719 100%);
    display: flex; align-items: center; justify-content: center; z-index: 30;
  }
  .mc-panel {
    background: #c6c6c6; border: 4px solid #000;
    box-shadow: inset 4px 4px 0 #ffffff, inset -4px -4px 0 #555555, 0 12px 30px rgba(0,0,0,0.65);
    padding: 28px 32px; width: 420px; text-align: center; color: #222;
  }
  .mc-title {
    font-size: 30px; font-weight: 900; color: #fff;
    text-shadow: 3px 3px 0 #3f3f3f, -1px -1px 0 #000;
    letter-spacing: 2px; margin-bottom: 6px;
  }
  .mc-sub { font-size: 13px; color: #333; font-weight: bold; margin-bottom: 18px; }
  .mc-input {
    width: 100%; padding: 10px 12px; font-size: 16px; font-family: inherit; font-weight: bold;
    background: #000; color: #fff; border: 3px solid #555; margin-bottom: 14px; outline: none; text-align: right;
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
    border: 3px solid #000; box-shadow: inset 3px 3px 0 #aaa, inset -3px -3px 0 #444; cursor: pointer;
  }
  .mc-btn:hover { background: #7e8f56; box-shadow: inset 3px 3px 0 #b8d17c, inset -3px -3px 0 #4c5930; }

  #hud { position: fixed; inset: 0; pointer-events: none; display: none; }
  #top-bar {
    position: absolute; top: 10px; left: 12px; right: 12px;
    display: flex; justify-content: space-between; align-items: flex-start;
    font-size: 13px; text-shadow: 2px 2px 0 #000;
  }
  .tag-box {
    background: rgba(0,0,0,0.58); border: 2px solid rgba(255,255,255,0.25);
    padding: 6px 10px; line-height: 1.5; text-align: right;
  }

  #bottom-hud {
    position: absolute; bottom: 12px; left: 50%; transform: translateX(-50%);
    display: flex; flex-direction: column; align-items: center; gap: 5px;
  }
  #status-bars { width: 468px; display: flex; justify-content: space-between; padding: 0 2px; }
  .bar-group { display: flex; gap: 1px; }
  #armor-bar { width: 468px; display: flex; gap: 2px; padding: 0 2px; height: 16px; }
  #hotbar {
    display: flex; background: rgba(30,30,30,0.88);
    border: 3px solid #1e1e1e; box-shadow: 0 4px 12px rgba(0,0,0,0.6);
  }
  .inv-slot {
    width: 48px; height: 48px;
    background: #8b8b8b;
    border-top: 3px solid #373737; border-right: 3px solid #373737;
    border-left: 3px solid #ffffff; border-bottom: 3px solid #ffffff;
    display: flex; align-items: center; justify-content: center; position: relative;
    cursor: pointer;
  }
  .inv-slot:hover { background: #9e9e9e; }
  .hotbar-slot {
    width: 52px; height: 52px; border: 3px solid #555;
    display: flex; align-items: center; justify-content: center; position: relative;
    background: rgba(139,139,139,0.5);
  }
  .hotbar-slot.selected {
    border-color: #fff; background: rgba(210,210,210,0.7); transform: scale(1.06); z-index: 2;
  }
  .slot-num { position: absolute; top: 2px; right: 4px; font-size: 11px; color: #ddd; text-shadow: 1px 1px 0 #000; }
  .slot-count { position: absolute; bottom: 1px; left: 3px; font-size: 12px; font-weight: bold; color: #fff; text-shadow: 1px 1px 0 #000; }
  .slot-durability { position: absolute; bottom: 0; right: 2px; left: 2px; height: 3px; background: #333; }
  .slot-durability-fill { height: 100%; background: #55ff55; }
  #item-label { font-size: 14px; font-weight: bold; text-shadow: 2px 2px 0 #000; height: 18px; }

  #chat-box { position: absolute; bottom: 118px; right: 12px; width: 340px; display: flex; flex-direction: column; gap: 4px; }
  #chat-log { max-height: 140px; overflow: hidden; display: flex; flex-direction: column; gap: 2px; font-size: 13px; text-shadow: 1px 1px 0 #000; text-align: right; }
  .chat-line { background: rgba(0,0,0,0.48); padding: 3px 6px; }
  #chat-input {
    display: none; pointer-events: auto; background: rgba(0,0,0,0.8); border: 2px solid #fff; color: #fff;
    padding: 6px 8px; font-family: inherit; font-size: 13px; outline: none; text-align: right;
  }

  #inv-overlay {
    display: none; pointer-events: auto; position: fixed; inset: 0;
    background: rgba(0,0,0,0.62); z-index: 25;
    align-items: center; justify-content: center; gap: 12px;
  }
  .mc-window {
    background: #c6c6c6; border: 4px solid #000;
    box-shadow: inset 4px 4px 0 #ffffff, inset -4px -4px 0 #555555, 0 12px 32px rgba(0,0,0,0.8);
    padding: 14px; color: #3f3f3f; text-align: right;
  }
  #recipe-book-panel {
    width: 310px; height: 432px; display: none; flex-direction: column;
  }
  .rb-header {
    display: flex; justify-content: space-between; align-items: center;
    margin-bottom: 8px; font-weight: bold; font-size: 14px;
  }
  .rb-tabs { display: flex; gap: 4px; margin-bottom: 8px; }
  .rb-tab {
    flex: 1; padding: 5px; font-size: 11px; font-weight: bold; font-family: inherit;
    background: #8b8b8b; border: 2px solid #373737; color: #fff; cursor: pointer;
  }
  .rb-tab.active { background: #5a8c32; border-color: #fff; }
  #rb-grid {
    flex: 1; overflow-y: auto; display: grid; grid-template-columns: repeat(5, 1fr);
    gap: 5px; align-content: start; padding: 6px;
    background: #8b8b8b; border: 3px solid #373737;
  }
  .rb-item {
    width: 46px; height: 46px; display: flex; align-items: center; justify-content: center;
    border: 3px solid #555; background: #6b6b6b; cursor: pointer; position: relative;
  }
  .rb-item.craftable {
    background: #f5d142;
    border-color: #fff275;
    box-shadow: inset 0 0 6px #d49b00;
  }
  .rb-item.craftable:hover { background: #ffe46b; transform: scale(1.05); }
  #rb-tooltip {
    margin-top: 8px; min-height: 44px; background: #1c1026; border: 2px solid #5c2d91;
    color: #fff; padding: 6px 8px; font-size: 12px; line-height: 1.35;
  }

  #main-inv-panel { width: 476px; }
  .inv-top-area { display: flex; gap: 12px; align-items: flex-start; margin-bottom: 14px; }
  .armor-col { display: flex; flex-direction: column; gap: 4px; }
  #char-preview {
    width: 112px; height: 204px; background: #000;
    border: 3px solid #373737; display: flex; align-items: center; justify-content: center;
  }
  .craft-area { flex: 1; display: flex; flex-direction: column; align-items: center; }
  .craft-row { display: flex; align-items: center; gap: 10px; margin-top: 10px; }
  .craft-grid-2x2 { display: grid; grid-template-columns: repeat(2, 48px); gap: 3px; }
  .craft-grid-3x3 { display: grid; grid-template-columns: repeat(3, 48px); gap: 3px; }
  .book-btn {
    margin-top: 14px; padding: 6px 12px; background: #8b8b8b;
    border-top: 3px solid #fff; border-right: 3px solid #fff;
    border-left: 3px solid #373737; border-bottom: 3px solid #373737;
    cursor: pointer; display: flex; align-items: center; gap: 6px;
    font-family: inherit; font-weight: bold; font-size: 12px; color: #222;
  }
  .book-btn:hover { background: #a0a0a0; }
  .inv-grid-9 { display: grid; grid-template-columns: repeat(9, 48px); gap: 2px; margin-bottom: 10px; }
  .hotbar-grid-9 { display: grid; grid-template-columns: repeat(9, 48px); gap: 2px; }

  #trade-overlay {
    position: fixed; inset: 0; background: rgba(0,0,0,0.6); z-index: 40; display: none;
    align-items: center; justify-content: center;
  }
</style>
</head>
<body>

<div id="join-screen">
  <div class="mc-panel">
    <div class="mc-title">MINECRAFT 2D</div>
    <div class="mc-sub">כניסה / הרשמה למשחק מרובה משתתפים</div>
    <input id="player-name" class="mc-input" maxlength="16" placeholder="הכנס שם משתמש (למשל daniel123)..." value="">
    <input id="player-password" type="password" class="mc-input" placeholder="הכנס סיסמה..." value="">
    <div class="skin-row">
      <button class="skin-btn active" data-skin="0">סטיב</button>
      <button class="skin-btn" data-skin="1">אלכס</button>
      <button class="skin-btn" data-skin="2">אביר</button>
    </div>
    <button id="join-btn" class="mc-btn">התחל לשחק / היכנס</button>
    <div id="auth-msg" style="margin-top:10px; color:red; font-weight:bold; font-size:13px;"></div>
  </div>
</div>

<canvas id="game"></canvas>
<canvas id="cursor-float" width="36" height="36" style="display:none; position:fixed; pointer-events:none; z-index:60; image-rendering:pixelated;"></canvas>

<div id="hud">
  <div id="dragon-bar-wrap" style="display:none; position:absolute; top:12px; left:50%; transform:translateX(-50%); width:380px; text-align:center; z-index:10;">
    <div style="font-weight:bold; font-size:14px; color:#f0a8ff; text-shadow:2px 2px 0 #000; margin-bottom:4px;">Ender Dragon</div>
    <div style="width:100%; height:14px; background:#222; border:2px solid #000;">
      <div id="dragon-bar-fill" style="width:100%; height:100%; background:linear-gradient(90deg, #b829ff, #ff4df0);"></div>
    </div>
  </div>
  <div id="top-bar">
    <div class="tag-box" id="player-list"></div>
    <div class="tag-box">
      <div><b>שחקנים מחוברים:</b> <span id="online-count">1</span> | <b>זמן:</b> <span id="time-label">יום</span></div>
      <div><b>קואורדינטות:</b> <span id="coords">0, 0</span></div>
      <div style="font-size:11px;color:#ddd;">A/D תנועה | רווח קפיצה | לחיצה שמאלית כריה/תקיפה | ימנית הנחה/פעולה | E תיק | T צ'אט | R חזרה לספאון</div>
    </div>
  </div>

  <div id="chat-box">
    <div id="chat-log"></div>
    <input id="chat-input" maxlength="120" placeholder="הקש Enter לשליחת הודעה...">
  </div>

  <div id="bottom-hud">
    <div id="item-label"></div>
    <div id="armor-bar"></div>
    <div id="status-bars">
      <div class="bar-group" id="hunger-bar"></div>
      <div class="bar-group" id="hearts-bar"></div>
    </div>
    <div id="hotbar"></div>
  </div>
</div>

<div id="inv-overlay">
  <div id="recipe-book-panel" class="mc-window">
    <div class="rb-header">
      <span>📖 ספר מתכונים</span>
      <span style="font-size:11px;color:#554400;">צהוב = מוכן ליצירה!</span>
    </div>
    <div class="rb-tabs">
      <button class="rb-tab active" data-cat="all">הכל</button>
      <button class="rb-tab" data-cat="tools">כלים</button>
      <button class="rb-tab" data-cat="armor">שריון</button>
      <button class="rb-tab" data-cat="blocks">בלוקים</button>
    </div>
    <div id="rb-grid"></div>
    <div id="rb-tooltip">לחץ על מתכון כדי ליצור אותו!</div>
  </div>

  <div id="main-inv-panel" class="mc-window">
    <div class="inv-top-area">
      <div class="armor-col" id="armor-slots"></div>
      <canvas id="char-preview" width="112" height="204"></canvas>
      <div class="craft-area">
        <div style="font-weight:bold;font-size:15px;" id="craft-title">יצירה (2x2)</div>
        <div class="craft-row">
          <div id="craft-output" class="inv-slot"></div>
          <div style="font-size:26px;font-weight:bold;color:#555;">➔</div>
          <div id="craft-grid" class="craft-grid-2x2"></div>
        </div>
        <button id="toggle-book-btn" class="book-btn">📗 ספר מתכונים</button>
      </div>
    </div>
    <div style="font-size:12px;font-weight:bold;margin-bottom:4px;">תיק חפצים (קליק להזזה / ימני לחצי)</div>
    <div id="main-inv-grid" class="inv-grid-9"></div>
    <div id="hotbar-inv-grid" class="hotbar-grid-9"></div>
  </div>
</div>

<!-- Chest Overlay -->
<div id="chest-overlay" style="display:none; pointer-events:auto; position:fixed; inset:0; background:rgba(0,0,0,0.62); z-index:26; align-items:center; justify-content:center;">
  <div class="mc-window" style="width: 476px;">
    <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:10px; font-weight:bold; font-size:15px;">
      <span>תיבה (Chest) - לחיצה להעברה / Shift+לחיצה להעברה מהירה</span>
      <span id="close-chest-x" style="cursor:pointer; font-size:18px;">✖</span>
    </div>
    <div id="chest-slots-grid" class="inv-grid-9" style="margin-bottom:14px;"></div>
    <div style="font-size:12px; font-weight:bold; margin-bottom:4px;">תיק חפצים</div>
    <div id="chest-main-inv-grid" class="inv-grid-9"></div>
    <div id="chest-hotbar-grid" class="hotbar-grid-9"></div>
  </div>
</div>

<!-- Minecraft UI Trade Overlay -->
<div id="trade-overlay">
  <div class="mc-window" style="width: 420px;">
    <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px; font-weight: bold; font-size: 16px;">
      <span>Librarian - Trader</span>
      <span id="close-trade-x" style="cursor: pointer; font-size: 18px;">✖</span>
    </div>
    <div style="display: flex; gap: 15px; align-items: center; background: #8b8b8b; border: 3px solid #373737; padding: 15px; margin-bottom: 12px;">
      <div style="display: flex; flex-direction: column; gap: 8px; flex: 1;">
        <div style="font-size: 12px; font-weight: bold; color: #222;">רשימת עסקאות:</div>
        <div id="trade-offer-row" style="display: flex; align-items: center; gap: 10px; background: #c6c6c6; border: 2px solid #555; padding: 8px; cursor: pointer;">
          <span style="font-size: 13px; font-weight: bold;">3x חיטה ➔ 1x אמרלד</span>
        </div>
      </div>
      <div style="display: flex; align-items: center; gap: 8px;">
        <div class="inv-slot" style="background:#6b6b6b;"></div>
        <div class="inv-slot" style="background:#6b6b6b;"></div>
        <span style="font-size: 20px; font-weight: bold;">➡</span>
        <div id="trade-result-slot" class="inv-slot" style="background:#f5d142; cursor: pointer;"></div>
      </div>
    </div>
    <div style="font-size: 11px; color: #222; text-align: center;">לחץ על חלון התוצאה הצהוב כדי להשלים את העסקה!</div>
  </div>
</div>

<script>
const TILE = 40;
const WORLD_W = 340;
const WORLD_H = 130;

const ITEMS = {
  1:  { name: "Grass Block", block: true, solid: true, hard: 0.5, tool: "shovel" },
  2:  { name: "Dirt", block: true, solid: true, hard: 0.45, tool: "shovel" },
  3:  { name: "Stone", block: true, solid: true, hard: 1.4, tool: "pickaxe", minTier: 1, drop: 7, cookResult: 52 },
  4:  { name: "Oak Log", block: true, solid: true, hard: 0.9, tool: "axe" },
  5:  { name: "Oak Leaves", block: true, solid: true, hard: 0.25, tool: "hoe", chanceDrop: { id: 108, chance: 0.22 } },
  6:  { name: "Oak Planks", block: true, solid: true, hard: 0.65, tool: "axe" },
  7:  { name: "Cobblestone", block: true, solid: true, hard: 1.3, tool: "pickaxe", minTier: 1, cookResult: 3 },
  8:  { name: "Sand", block: true, solid: true, hard: 0.45, tool: "shovel", cookResult: 15 },
  9:  { name: "Water", block: true, solid: false, liquid: true },
  10: { name: "Coal Ore", block: true, solid: true, hard: 1.6, tool: "pickaxe", minTier: 1, drop: 110 },
  11: { name: "Copper Ore", block: true, solid: true, hard: 1.8, tool: "pickaxe", minTier: 2, drop: 111 },
  12: { name: "Iron Ore", block: true, solid: true, hard: 2.1, tool: "pickaxe", minTier: 2, drop: 112 },
  13: { name: "Diamond Ore", block: true, solid: true, hard: 2.6, tool: "pickaxe", minTier: 4, drop: 113 },
  14: { name: "Bedrock", block: true, solid: true, hard: 9999 },
  15: { name: "Glass", block: true, solid: true, hard: 0.3 },
  16: { name: "Torch", block: true, solid: false, light: true, hard: 0.1 },
  17: { name: "Crafting Table", block: true, solid: true, hard: 0.7, tool: "axe" },
  18: { name: "Furnace", block: true, solid: true, hard: 1.3, tool: "pickaxe", minTier: 1 },
  19: { name: "Oak Door", block: true, solid: true, hard: 0.8, tool: "axe" },
  20: { name: "Oak Door (Open)", block: true, solid: false, hard: 0.8, drop: 19 },
  21: { name: "Tall Grass", block: true, solid: false, hard: 0.08, chanceDrop: { id: 120, chance: 0.45 } },
  22: { name: "Farmland", block: true, solid: true, hard: 0.45, drop: 2 },
  23: { name: "Wet Farmland", block: true, solid: true, hard: 0.45, drop: 2 },
  24: { name: "Wheat Crops", block: true, solid: false, hard: 0.1, drop: 120 },
  25: { name: "Wheat Crops", block: true, solid: false, hard: 0.1, drop: 120 },
  26: { name: "Ripe Wheat", block: true, solid: false, hard: 0.1, drop: 121, bonusSeed: true },
  27: { name: "Chest", block: true, solid: true, hard: 0.8, tool: "axe" },
  28: { name: "TNT", block: true, solid: true, hard: 0.2 },
  29: { name: "Bricks", block: true, solid: true, hard: 1.4, tool: "pickaxe", minTier: 1 },
  30: { name: "Emerald Ore", block: true, solid: true, hard: 3.0, tool: "pickaxe", minTier: 4, drop: 140 },
  31: { name: "Snow Block", block: true, solid: true, hard: 0.4 },
  32: { name: "Jungle Log", block: true, solid: true, hard: 0.9, tool: "axe" },
  33: { name: "Jungle Leaves", block: true, solid: true, hard: 0.25, tool: "hoe" },
  34: { name: "Bed", block: true, solid: false, hard: 0.5 },
  37: { name: "Gravel", block: true, solid: true, hard: 0.55, tool: "shovel", chanceDrop: { id: 150, chance: 0.45 } },
  38: { name: "Obsidian", block: true, solid: true, hard: 4.0, tool: "pickaxe", minTier: 5 },
  39: { name: "Nether Portal", block: true, solid: false, light: true, hard: 9999 },
  40: { name: "Netherrack", block: true, solid: true, hard: 0.4, tool: "pickaxe", minTier: 1 },
  41: { name: "Soul Sand", block: true, solid: true, hard: 0.5, tool: "shovel" },
  42: { name: "Lava", block: true, solid: false, liquid: true, light: true },
  43: { name: "Soul Fire", block: true, solid: false, light: true, hard: 0.1 },
  44: { name: "Nether Bricks", block: true, solid: true, hard: 1.5, tool: "pickaxe", minTier: 1 },
  45: { name: "Stone Bricks", block: true, solid: true, hard: 1.4, tool: "pickaxe", minTier: 1 },
  46: { name: "End Portal Frame", block: true, solid: true, hard: 9999 },
  47: { name: "Filled End Frame", block: true, solid: true, light: true, hard: 9999 },
  48: { name: "End Portal", block: true, solid: false, light: true, hard: 9999 },
  49: { name: "End Stone", block: true, solid: true, hard: 1.5, tool: "pickaxe", minTier: 1 },
  50: { name: "Dragon Egg", block: true, solid: true, light: true, hard: 1.0 },
  51: { name: "Ladder", block: true, solid: false, climbable: true, hard: 0.3, tool: "axe" },
  52: { name: "Smooth Stone", block: true, solid: true, hard: 1.5, tool: "pickaxe", minTier: 1 },
  53: { name: "Chiseled Stone Bricks", block: true, solid: true, hard: 1.4, tool: "pickaxe", minTier: 1 },
  54: { name: "Mossy Stone Bricks", block: true, solid: true, hard: 1.4, tool: "pickaxe", minTier: 1 },
  55: { name: "Sandstone", block: true, solid: true, hard: 0.8, tool: "pickaxe", minTier: 1 },
  56: { name: "Smooth Sandstone", block: true, solid: true, hard: 0.9, tool: "pickaxe", minTier: 1 },
  57: { name: "Cut Sandstone", block: true, solid: true, hard: 0.9, tool: "pickaxe", minTier: 1 },
  58: { name: "Granite", block: true, solid: true, hard: 1.4, tool: "pickaxe", minTier: 1 },
  59: { name: "Polished Granite", block: true, solid: true, hard: 1.5, tool: "pickaxe", minTier: 1 },
  60: { name: "Diorite", block: true, solid: true, hard: 1.4, tool: "pickaxe", minTier: 1 },
  61: { name: "Polished Diorite", block: true, solid: true, hard: 1.5, tool: "pickaxe", minTier: 1 },
  62: { name: "Andesite", block: true, solid: true, hard: 1.4, tool: "pickaxe", minTier: 1 },
  63: { name: "Polished Andesite", block: true, solid: true, hard: 1.5, tool: "pickaxe", minTier: 1 },
  64: { name: "Birch Log", block: true, solid: true, hard: 0.9, tool: "axe" },
  65: { name: "Birch Planks", block: true, solid: true, hard: 0.65, tool: "axe" },
  66: { name: "Spruce Log", block: true, solid: true, hard: 0.9, tool: "axe" },
  67: { name: "Spruce Planks", block: true, solid: true, hard: 0.65, tool: "axe" },
  68: { name: "Jungle Planks", block: true, solid: true, hard: 0.65, tool: "axe" },
  69: { name: "Dark Oak Planks", block: true, solid: true, hard: 0.65, tool: "axe" },
  70: { name: "Bookshelf", block: true, solid: true, hard: 0.8, tool: "axe" },

  // Stairs (71-80)
  71: { name: "Oak Stairs", block: true, solid: true, shape: "stair", hard: 0.65, tool: "axe" },
  72: { name: "Birch Stairs", block: true, solid: true, shape: "stair", hard: 0.65, tool: "axe" },
  73: { name: "Spruce Stairs", block: true, solid: true, shape: "stair", hard: 0.65, tool: "axe" },
  74: { name: "Jungle Stairs", block: true, solid: true, shape: "stair", hard: 0.65, tool: "axe" },
  75: { name: "Cobblestone Stairs", block: true, solid: true, shape: "stair", hard: 1.3, tool: "pickaxe", minTier: 1 },
  76: { name: "Stone Stairs", block: true, solid: true, shape: "stair", hard: 1.4, tool: "pickaxe", minTier: 1 },
  77: { name: "Smooth Stone Stairs", block: true, solid: true, shape: "stair", hard: 1.5, tool: "pickaxe", minTier: 1 },
  78: { name: "Stone Brick Stairs", block: true, solid: true, shape: "stair", hard: 1.4, tool: "pickaxe", minTier: 1 },
  79: { name: "Brick Stairs", block: true, solid: true, shape: "stair", hard: 1.4, tool: "pickaxe", minTier: 1 },
  80: { name: "Sandstone Stairs", block: true, solid: true, shape: "stair", hard: 0.9, tool: "pickaxe", minTier: 1 },

  // Slabs (81-90)
  81: { name: "Oak Slab", block: true, solid: true, shape: "slab", hard: 0.65, tool: "axe" },
  82: { name: "Birch Slab", block: true, solid: true, shape: "slab", hard: 0.65, tool: "axe" },
  83: { name: "Spruce Slab", block: true, solid: true, shape: "slab", hard: 0.65, tool: "axe" },
  84: { name: "Jungle Slab", block: true, solid: true, shape: "slab", hard: 0.65, tool: "axe" },
  85: { name: "Cobblestone Slab", block: true, solid: true, shape: "slab", hard: 1.3, tool: "pickaxe", minTier: 1 },
  86: { name: "Stone Slab", block: true, solid: true, shape: "slab", hard: 1.4, tool: "pickaxe", minTier: 1 },
  87: { name: "Smooth Stone Slab", block: true, solid: true, shape: "slab", hard: 1.5, tool: "pickaxe", minTier: 1 },
  88: { name: "Stone Brick Slab", block: true, solid: true, shape: "slab", hard: 1.4, tool: "pickaxe", minTier: 1 },
  89: { name: "Brick Slab", block: true, solid: true, shape: "slab", hard: 1.4, tool: "pickaxe", minTier: 1 },
  90: { name: "Sandstone Slab", block: true, solid: true, shape: "slab", hard: 0.9, tool: "pickaxe", minTier: 1 },

  // Fences & Stone Walls (91-95) & Fence Gates (96-100: closed=96/98, open=97/99)
  91: { name: "Oak Fence", block: true, solid: true, shape: "fence", hard: 0.7, tool: "axe" },
  92: { name: "Birch Fence", block: true, solid: true, shape: "fence", hard: 0.7, tool: "axe" },
  93: { name: "Spruce Fence", block: true, solid: true, shape: "fence", hard: 0.7, tool: "axe" },
  94: { name: "Cobblestone Wall", block: true, solid: true, shape: "fence", hard: 1.3, tool: "pickaxe", minTier: 1 },
  95: { name: "Stone Brick Wall", block: true, solid: true, shape: "fence", hard: 1.4, tool: "pickaxe", minTier: 1 },
  96: { name: "Oak Fence Gate", block: true, solid: true, shape: "gate", hard: 0.7, tool: "axe" },
  97: { name: "Oak Fence Gate (Open)", block: true, solid: false, shape: "gate_open", hard: 0.7, drop: 96, tool: "axe" },
  98: { name: "Stone Gate", block: true, solid: true, shape: "gate", hard: 1.3, tool: "pickaxe", minTier: 1 },
  99: { name: "Stone Gate (Open)", block: true, solid: false, shape: "gate_open", hard: 1.3, drop: 98, tool: "pickaxe", minTier: 1 },

  // Extra Decorative & Building Blocks (141-149) -> Total 100+ blocks!
  141: { name: "Iron Block", block: true, solid: true, hard: 2.2, tool: "pickaxe", minTier: 2 },
  142: { name: "Diamond Block", block: true, solid: true, hard: 2.6, tool: "pickaxe", minTier: 4 },
  143: { name: "Emerald Block", block: true, solid: true, hard: 2.6, tool: "pickaxe", minTier: 4 },
  144: { name: "Copper Block", block: true, solid: true, hard: 2.0, tool: "pickaxe", minTier: 2 },
  145: { name: "Coal Block", block: true, solid: true, hard: 1.6, tool: "pickaxe", minTier: 1 },
  146: { name: "Mossy Cobblestone", block: true, solid: true, hard: 1.3, tool: "pickaxe", minTier: 1 },
  147: { name: "Lantern", block: true, solid: false, light: true, hard: 0.4 },
  148: { name: "Chain", block: true, solid: false, hard: 0.5 },
  149: { name: "Cobweb", block: true, solid: false, hard: 0.4 },
  160: { name: "Red Wool Block", block: true, solid: true, hard: 0.4 },
  161: { name: "Blue Wool Block", block: true, solid: true, hard: 0.4 },
  162: { name: "Green Wool Block", block: true, solid: true, hard: 0.4 },
  163: { name: "Yellow Wool Block", block: true, solid: true, hard: 0.4 },
  164: { name: "Black Wool Block", block: true, solid: true, hard: 0.4 },
  165: { name: "White Concrete", block: true, solid: true, hard: 1.2, tool: "pickaxe", minTier: 1 },
  166: { name: "Red Concrete", block: true, solid: true, hard: 1.2, tool: "pickaxe", minTier: 1 },
  167: { name: "Blue Concrete", block: true, solid: true, hard: 1.2, tool: "pickaxe", minTier: 1 },
  168: { name: "Yellow Concrete", block: true, solid: true, hard: 1.2, tool: "pickaxe", minTier: 1 },
  169: { name: "Black Concrete", block: true, solid: true, hard: 1.2, tool: "pickaxe", minTier: 1 },
  170: { name: "Terracotta", block: true, solid: true, hard: 1.1, tool: "pickaxe", minTier: 1 },
  171: { name: "Polished Blackstone", block: true, solid: true, hard: 1.6, tool: "pickaxe", minTier: 1 },
  172: { name: "Quartz Block", block: true, solid: true, hard: 1.0, tool: "pickaxe", minTier: 1 },
  173: { name: "Packed Ice", block: true, solid: true, hard: 0.6, tool: "pickaxe" },
  174: { name: "Hay Bale", block: true, solid: true, hard: 0.4, tool: "hoe" },
  175: { name: "Glowstone", block: true, solid: true, light: true, hard: 0.4 },

  100: { name: "Stick", stack: 64 },
  101: { name: "Raw Beef", stack: 64, food: 3, cookResult: 130 },
  102: { name: "Raw Porkchop", stack: 64, food: 3, cookResult: 131 },
  103: { name: "Raw Mutton", stack: 64, food: 2, cookResult: 132 },
  104: { name: "Raw Chicken", stack: 64, food: 2, cookResult: 133 },
  105: { name: "White Wool", stack: 64 },
  106: { name: "Leather", stack: 64 },
  107: { name: "Feather", stack: 64 },
  108: { name: "Apple", stack: 64, food: 4 },
  109: { name: "Bread", stack: 64, food: 6 },
  110: { name: "Coal", stack: 64 },
  111: { name: "Copper Ingot", stack: 64 },
  112: { name: "Iron Ingot", stack: 64 },
  113: { name: "Diamond", stack: 64 },
  120: { name: "Wheat Seeds", stack: 64 },
  121: { name: "Wheat", stack: 64 },
  122: { name: "Empty Bucket", stack: 16 },
  123: { name: "Water Bucket", stack: 1 },
  124: { name: "Lava Bucket", stack: 1 },
  140: { name: "Emerald", stack: 64 },
  150: { name: "Flint", stack: 64 },
  151: { name: "String", stack: 64 },
  152: { name: "Arrow", stack: 64 },
  153: { name: "Flint and Steel", stack: 1, durability: 64 },
  154: { name: "Blaze Rod", stack: 64 },
  155: { name: "Blaze Powder", stack: 64 },
  156: { name: "Ender Pearl", stack: 16 },
  157: { name: "Eye of Ender", stack: 64 },
  158: { name: "Shears", toolType: "shears", stack: 1, durability: 238 },
  250: { name: "Bow", toolType: "bow", stack: 1, durability: 384 },

  130: { name: "Steak", stack: 64, food: 8 },
  131: { name: "Cooked Porkchop", stack: 64, food: 8 },
  132: { name: "Cooked Mutton", stack: 64, food: 6 },
  133: { name: "Cooked Chicken", stack: 64, food: 6 },

  201: { name: "Wooden Pickaxe", toolType: "pickaxe", tier: 1, speed: 2.2, dmg: 3, durability: 60, stack: 1 },
  202: { name: "Stone Pickaxe", toolType: "pickaxe", tier: 2, speed: 3.4, dmg: 4, durability: 130, stack: 1 },
  203: { name: "Copper Pickaxe", toolType: "pickaxe", tier: 3, speed: 4.5, dmg: 4, durability: 180, stack: 1 },
  204: { name: "Iron Pickaxe", toolType: "pickaxe", tier: 4, speed: 5.8, dmg: 5, durability: 250, stack: 1 },
  205: { name: "Diamond Pickaxe", toolType: "pickaxe", tier: 5, speed: 8.0, dmg: 6, durability: 1500, stack: 1 },

  211: { name: "Wooden Axe", toolType: "axe", tier: 1, speed: 2.2, dmg: 4, durability: 60, stack: 1 },
  212: { name: "Stone Axe", toolType: "axe", tier: 2, speed: 3.4, dmg: 5, durability: 130, stack: 1 },
  213: { name: "Copper Axe", toolType: "axe", tier: 3, speed: 4.5, dmg: 6, durability: 180, stack: 1 },
  214: { name: "Iron Axe", toolType: "axe", tier: 4, speed: 5.8, dmg: 7, durability: 250, stack: 1 },
  215: { name: "Diamond Axe", toolType: "axe", tier: 5, speed: 8.0, dmg: 8, durability: 1500, stack: 1 },

  221: { name: "Wooden Shovel", toolType: "shovel", tier: 1, speed: 2.2, dmg: 2, durability: 60, stack: 1 },
  222: { name: "Stone Shovel", toolType: "shovel", tier: 2, speed: 3.4, dmg: 3, durability: 130, stack: 1 },
  223: { name: "Copper Shovel", toolType: "shovel", tier: 3, speed: 4.5, dmg: 3, durability: 180, stack: 1 },
  224: { name: "Iron Shovel", toolType: "shovel", tier: 4, speed: 5.8, dmg: 4, durability: 250, stack: 1 },
  225: { name: "Diamond Shovel", toolType: "shovel", tier: 5, speed: 8.0, dmg: 5, durability: 1500, stack: 1 },

  231: { name: "Wooden Hoe", toolType: "hoe", tier: 1, speed: 2.0, dmg: 2, durability: 60, stack: 1 },
  232: { name: "Stone Hoe", toolType: "hoe", tier: 2, speed: 3.0, dmg: 2, durability: 130, stack: 1 },
  233: { name: "Copper Hoe", toolType: "hoe", tier: 3, speed: 4.0, dmg: 3, durability: 180, stack: 1 },
  234: { name: "Iron Hoe", toolType: "hoe", tier: 4, speed: 5.0, dmg: 3, durability: 250, stack: 1 },
  235: { name: "Diamond Hoe", toolType: "hoe", tier: 5, speed: 6.5, dmg: 4, durability: 1500, stack: 1 },

  241: { name: "Wooden Sword", toolType: "sword", tier: 1, speed: 1.5, dmg: 5, durability: 60, stack: 1 },
  242: { name: "Stone Sword", toolType: "sword", tier: 2, speed: 1.5, dmg: 6, durability: 130, stack: 1 },
  243: { name: "Copper Sword", toolType: "sword", tier: 3, speed: 1.5, dmg: 7, durability: 180, stack: 1 },
  244: { name: "Iron Sword", toolType: "sword", tier: 4, speed: 1.5, dmg: 8, durability: 250, stack: 1 },
  245: { name: "Diamond Sword", toolType: "sword", tier: 5, speed: 1.5, dmg: 10, durability: 1500, stack: 1 },

  301: { name: "Copper Helmet", armorSlot: 0, def: 2, mat: "copper", durability: 120, stack: 1 },
  302: { name: "Copper Chestplate", armorSlot: 1, def: 4, mat: "copper", durability: 150, stack: 1 },
  303: { name: "Copper Leggings", armorSlot: 2, def: 3, mat: "copper", durability: 140, stack: 1 },
  304: { name: "Copper Boots", armorSlot: 3, def: 1, mat: "copper", durability: 100, stack: 1 },

  311: { name: "Iron Helmet", armorSlot: 0, def: 2, mat: "iron", durability: 165, stack: 1 },
  312: { name: "Iron Chestplate", armorSlot: 1, def: 6, mat: "iron", durability: 240, stack: 1 },
  313: { name: "Iron Leggings", armorSlot: 2, def: 5, mat: "iron", durability: 225, stack: 1 },
  314: { name: "Iron Boots", armorSlot: 3, def: 2, mat: "iron", durability: 195, stack: 1 },

  321: { name: "Diamond Helmet", armorSlot: 0, def: 3, mat: "diamond", durability: 363, stack: 1 },
  322: { name: "Diamond Chestplate", armorSlot: 1, def: 8, mat: "diamond", durability: 528, stack: 1 },
  323: { name: "Diamond Leggings", armorSlot: 2, def: 6, mat: "diamond", durability: 495, stack: 1 },
  324: { name: "Diamond Boots", armorSlot: 3, def: 3, mat: "diamond", durability: 429, stack: 1 }
};

const TEX = {};
function makeTex(id, fn) {
  const c = document.createElement("canvas");
  c.width = 16; c.height = 16;
  const g = c.getContext("2d");
  fn(g);
  TEX[id] = c;
}
function noise(g, cols, cnt, s=1) {
  for (let i = 0; i < cnt; i++) {
    g.fillStyle = cols[i % cols.length];
    g.fillRect((i * 7 + 3) % 16, (i * 11 + 5) % 16, s, s);
  }
}

makeTex(1, g => { g.fillStyle = "#866043"; g.fillRect(0,0,16,16); noise(g, ["#6e4d34","#9a7050","#593d29"], 48); g.fillStyle = "#599834"; g.fillRect(0,0,16,4); g.fillStyle = "#467d27"; [0,2,5,7,10,12,14].forEach((x,i)=>g.fillRect(x,3,2,(i%2)+1)); });
makeTex(2, g => { g.fillStyle = "#866043"; g.fillRect(0,0,16,16); noise(g, ["#6e4d34","#9a7050","#593d29"], 60); });
makeTex(3, g => { g.fillStyle = "#7d7d7d"; g.fillRect(0,0,16,16); noise(g, ["#686868","#8f8f8f","#5c5c5c"], 55, 2); });
makeTex(4, g => { g.fillStyle = "#6b5132"; g.fillRect(0,0,16,16); g.fillStyle = "#4d3922"; [2,6,10,14].forEach(x=>g.fillRect(x,0,1,16)); g.fillStyle = "#826440"; [4,8,12].forEach(x=>g.fillRect(x,2,1,12)); });
makeTex(5, g => { g.fillStyle = "#3a7d22"; g.fillRect(0,0,16,16); noise(g, ["#2a5e17","#4ea12f","#1e4510"], 52, 2); });
makeTex(6, g => { g.fillStyle = "#b8945f"; g.fillRect(0,0,16,16); g.fillStyle = "#8c6d41"; [0,4,8,12].forEach(y=>g.fillRect(0,y,16,1)); g.fillRect(7,0,1,4); g.fillRect(14,4,1,4); g.fillRect(3,8,1,4); g.fillRect(11,12,1,4); });
makeTex(7, g => { g.fillStyle = "#666"; g.fillRect(0,0,16,16); g.fillStyle = "#8a8a8a"; g.fillRect(1,1,6,5); g.fillRect(8,1,7,4); g.fillRect(1,7,4,5); g.fillRect(6,6,6,6); g.fillRect(13,6,2,6); g.fillRect(1,13,7,2); g.fillRect(9,13,6,2); });
makeTex(8, g => { g.fillStyle = "#dfd59b"; g.fillRect(0,0,16,16); noise(g, ["#cfc386","#ece4b4","#bfb275"], 50); });
makeTex(9, g => {
  g.fillStyle = "#2b7fff"; g.fillRect(0,0,16,16);
  g.fillStyle = "#5ca0ff"; g.fillRect(0,0,16,3);
  g.fillStyle = "#8cc0ff"; g.fillRect(1,4,6,1); g.fillRect(9,9,6,1); g.fillRect(3,13,5,1);
});
makeTex(10, g => { g.drawImage(TEX[3],0,0); g.fillStyle="#1c1c1c"; g.fillRect(3,3,3,3); g.fillRect(10,4,3,2); g.fillRect(5,10,4,3); g.fillRect(11,11,2,2); });
makeTex(11, g => { g.drawImage(TEX[3],0,0); g.fillStyle="#d46b38"; g.fillRect(3,3,3,3); g.fillRect(10,4,3,2); g.fillStyle="#46a882"; g.fillRect(5,10,3,2); g.fillRect(11,11,2,2); });
makeTex(12, g => { g.drawImage(TEX[3],0,0); g.fillStyle="#d8af93"; g.fillRect(3,3,3,2); g.fillRect(10,5,3,3); g.fillRect(4,10,3,3); g.fillRect(11,11,2,2); });
makeTex(13, g => { g.drawImage(TEX[3],0,0); g.fillStyle="#4ee8e0"; g.fillRect(3,4,3,2); g.fillRect(10,3,2,3); g.fillRect(5,11,3,2); g.fillRect(11,10,3,3); });
makeTex(14, g => { g.fillStyle="#2b2b2b"; g.fillRect(0,0,16,16); noise(g,["#111","#4a4a4a","#000","#5e5e5e"],65,2); });
makeTex(15, g => { g.fillStyle="rgba(200,240,255,0.28)"; g.fillRect(0,0,16,16); g.strokeStyle="#d9f5ff"; g.strokeRect(0.5,0.5,15,15); g.fillStyle="#fff"; g.fillRect(3,3,2,1); g.fillRect(4,4,1,2); });
makeTex(16, g => { g.fillStyle="#7a5832"; g.fillRect(7,6,2,10); g.fillStyle="#ff9900"; g.fillRect(6,3,4,4); g.fillStyle="#ffee55"; g.fillRect(7,4,2,2); });
makeTex(17, g => { g.drawImage(TEX[6],0,0); g.fillStyle="#5c3b1e"; g.fillRect(0,0,16,4); g.fillStyle="#a33327"; g.fillRect(3,1,10,2); g.fillStyle="#333"; g.fillRect(3,6,2,5); g.fillRect(11,6,2,5); });
makeTex(18, g => { g.drawImage(TEX[7],0,0); g.fillStyle="#222"; g.fillRect(4,3,8,3); g.fillRect(4,8,8,6); g.fillStyle="#ff6a00"; g.fillRect(5,10,6,3); });
makeTex(19, g => { g.fillStyle="#9e7b47"; g.fillRect(2,0,12,16); g.fillStyle="#6b5029"; g.strokeRect(2.5,0.5,11,15); g.fillRect(4,2,3,4); g.fillRect(9,2,3,4); g.fillStyle="#222"; g.fillRect(11,8,2,2); });
makeTex(20, g => { g.fillStyle="#7a5d34"; g.fillRect(0,0,4,16); g.fillStyle="#222"; g.fillRect(2,8,1,2); });
makeTex(21, g => { g.fillStyle="#4b942b"; g.fillRect(3,7,2,9); g.fillRect(7,4,2,12); g.fillRect(11,6,2,10); g.fillStyle="#6cc443"; g.fillRect(2,5,2,4); g.fillRect(8,2,2,5); g.fillRect(12,4,2,4); });
makeTex(22, g => { g.drawImage(TEX[2],0,0); g.fillStyle="#5e4028"; g.fillRect(0,0,16,3); g.fillStyle="#452e1c"; [2,6,10,14].forEach(x=>g.fillRect(x,0,2,2)); });
makeTex(23, g => { g.fillStyle="#4a311d"; g.fillRect(0,0,16,16); g.fillStyle="#2e1d10"; [2,6,10,14].forEach(x=>g.fillRect(x,0,2,3)); });
makeTex(24, g => { g.fillStyle="#59a832"; [3,7,11].forEach(x=>g.fillRect(x,11,2,5)); });
makeTex(25, g => { g.fillStyle="#6db83b"; [3,7,11].forEach(x=>g.fillRect(x,6,2,10)); g.fillStyle="#b5ba45"; [3,7,11].forEach(x=>g.fillRect(x,5,2,2)); });
makeTex(26, g => { g.fillStyle="#d4b238"; [3,7,11].forEach(x=>g.fillRect(x,2,2,14)); g.fillStyle="#f2d357"; [3,7,11].forEach(x=>g.fillRect(x,1,2,4)); });
makeTex(27, g => { g.fillStyle="#9e7134"; g.fillRect(1,2,14,13); g.strokeStyle="#3b2810"; g.strokeRect(1.5,2.5,13,12); g.fillStyle="#222"; g.fillRect(1,6,14,1); g.fillStyle="#dcdcdc"; g.fillRect(7,5,2,3); });
makeTex(28, g => { g.fillStyle="#db3226"; g.fillRect(0,0,16,16); g.fillStyle="#fff"; g.fillRect(0,5,16,6); g.fillStyle="#000"; g.fillRect(2,6,3,1); g.fillRect(3,6,1,4); g.fillRect(6,6,1,4); g.fillRect(8,6,1,4); g.fillRect(7,7,1,2); g.fillRect(11,6,3,1); g.fillRect(12,6,1,4); });
makeTex(29, g => { g.fillStyle="#9c4738"; g.fillRect(0,0,16,16); g.fillStyle="#c7c2b8"; [0,4,8,12].forEach(y=>g.fillRect(0,y,16,1)); });
makeTex(30, g => { g.drawImage(TEX[3],0,0); g.fillStyle="#2ecc71"; g.fillRect(4,4,8,8); });
makeTex(31, g => { g.fillStyle="#ffffff"; g.fillRect(0,0,16,16); });
makeTex(32, g => { g.fillStyle="#4a3525"; g.fillRect(0,0,16,16); });
makeTex(33, g => { g.fillStyle="#1e4620"; g.fillRect(0,0,16,16); });

// Bed Texture (Red top, white pillow, wooden frame)
makeTex(34, g => {
  g.fillStyle = "#6e4225"; g.fillRect(0, 12, 16, 4); // Wooden legs/frame
  g.fillStyle = "#ffffff"; g.fillRect(1, 4, 4, 8);  // Pillow
  g.fillStyle = "#c22727"; g.fillRect(5, 4, 10, 8); // Red Blanket
});



const BG_STONE = document.createElement("canvas");
BG_STONE.width = 16; BG_STONE.height = 16;
(() => {
  const g = BG_STONE.getContext("2d");
  g.fillStyle = "#3a3634"; g.fillRect(0,0,16,16);
  noise(g, ["#2e2a28", "#47423f", "#242120"], 50, 2);
})();

const BG_COAL = document.createElement("canvas");
BG_COAL.width = 16; BG_COAL.height = 16;
(() => {
  const g = BG_COAL.getContext("2d");
  g.drawImage(BG_STONE, 0, 0);
  g.fillStyle = "#161616";
  g.fillRect(3,4,3,3); g.fillRect(10,5,3,2); g.fillRect(6,11,3,2);
})();

const BG_MOSS = document.createElement("canvas");
BG_MOSS.width = 16; BG_MOSS.height = 16;
(() => {
  const g = BG_MOSS.getContext("2d");
  g.drawImage(BG_STONE, 0, 0);
  g.fillStyle = "#2b4724";
  g.fillRect(2,2,4,3); g.fillRect(9,7,5,4); g.fillRect(4,12,4,3);
})();

const BG_CRYSTAL = document.createElement("canvas");
BG_CRYSTAL.width = 16; BG_CRYSTAL.height = 16;
(() => {
  const g = BG_CRYSTAL.getContext("2d");
  g.drawImage(BG_STONE, 0, 0);
  g.fillStyle = "#296973"; g.fillRect(4,5,2,4); g.fillRect(10,9,2,3);
  g.fillStyle = "#48a9b8"; g.fillRect(4,5,1,2);
})();

makeTex(100, g => { g.fillStyle="#7a5832"; for(let i=0;i<10;i++) g.fillRect(3+i,12-i,2,2); });
makeTex(101, g => { g.fillStyle="#b8322c"; g.fillRect(3,4,10,8); g.fillStyle="#f2d5cf"; g.fillRect(4,5,3,2); g.fillRect(9,9,3,2); });
makeTex(102, g => { g.fillStyle="#eb8f8f"; g.fillRect(3,4,10,8); g.fillStyle="#ffd6d6"; g.fillRect(5,5,6,2); });
makeTex(103, g => { g.fillStyle="#a83232"; g.fillRect(4,3,8,10); g.fillStyle="#e8c3c3"; g.fillRect(5,4,2,8); });
makeTex(104, g => { g.fillStyle="#f2c4b8"; g.fillRect(4,4,8,8); g.fillStyle="#fff"; g.fillRect(2,9,3,3); });
makeTex(105, g => { g.fillStyle="#f0f0f0"; g.fillRect(2,2,12,12); noise(g,["#dcdcdc","#ffffff"],24,2); });
makeTex(106, g => { g.fillStyle="#9e5628"; g.fillRect(3,3,10,10); g.fillStyle="#783e19"; g.fillRect(5,5,6,6); });
makeTex(107, g => { g.fillStyle="#fff"; for(let i=0;i<9;i++) g.fillRect(4+i,11-i,3,2); g.fillStyle="#ccc"; g.fillRect(3,12,2,2); });
makeTex(108, g => { g.fillStyle="#d92626"; g.fillRect(4,4,8,8); g.fillStyle="#5c3b1e"; g.fillRect(7,2,2,2); g.fillStyle="#59a832"; g.fillRect(9,2,2,2); });
makeTex(109, g => { g.fillStyle="#c98e38"; g.fillRect(2,6,12,5); g.fillStyle="#e8b864"; g.fillRect(4,5,8,2); });
makeTex(110, g => { g.fillStyle="#262626"; g.fillRect(4,3,8,10); g.fillStyle="#454545"; g.fillRect(5,4,3,3); });
makeTex(111, g => { g.fillStyle="#d66936"; g.fillRect(3,5,10,6); g.fillStyle="#f2996d"; g.fillRect(4,6,8,2); });
makeTex(112, g => { g.fillStyle="#d8d8d8"; g.fillRect(3,5,10,6); g.fillStyle="#ffffff"; g.fillRect(4,6,8,2); });
makeTex(113, g => { g.fillStyle="#4ee8e0"; g.fillRect(5,3,6,10); g.fillRect(3,5,10,6); g.fillStyle="#b8fffa"; g.fillRect(5,5,3,3); });
makeTex(120, g => { g.fillStyle="#59a832"; g.fillRect(4,6,2,2); g.fillRect(9,5,2,2); g.fillRect(6,10,2,2); g.fillRect(10,9,2,2); });
makeTex(121, g => { g.fillStyle="#deb83c"; for(let i=0;i<9;i++) g.fillRect(3+i,12-i,3,2); });
makeTex(122, g => { g.fillStyle="#9aa1a6"; g.fillRect(3,4,10,9); g.fillStyle="#444"; g.fillRect(5,4,6,2); });
makeTex(123, g => { g.drawImage(TEX[122],0,0); g.fillStyle="#2b7fff"; g.fillRect(4,5,8,3); });
makeTex(140, g => { g.fillStyle="#2ecc71"; g.fillRect(4,4,8,8); });
makeTex(37, g => { g.fillStyle="#7e7a7a"; g.fillRect(0,0,16,16); noise(g,["#636060","#969292","#4f4c4c"],55,2); });
makeTex(38, g => { g.fillStyle="#140e1f"; g.fillRect(0,0,16,16); noise(g,["#281842","#0c0814","#3c2463"],55,2); });
makeTex(39, g => { g.fillStyle="rgba(148,40,245,0.78)"; g.fillRect(0,0,16,16); g.fillStyle="rgba(215,120,255,0.65)"; g.fillRect(3,2,4,12); g.fillRect(9,4,4,10); });
makeTex(40, g => { g.fillStyle="#6b2525"; g.fillRect(0,0,16,16); noise(g,["#521a1a","#873232","#421414"],55,2); });
makeTex(41, g => { g.fillStyle="#4d3b2e"; g.fillRect(0,0,16,16); noise(g,["#3b2c22","#614b3c","#2b2019"],45,2); });
makeTex(42, g => { g.fillStyle="#e85810"; g.fillRect(0,0,16,16); g.fillStyle="#ff9922"; g.fillRect(1,2,6,3); g.fillRect(9,9,5,3); g.fillStyle="#ffe066"; g.fillRect(3,3,2,1); });
makeTex(43, g => { g.fillStyle="#33e6ff"; g.fillRect(3,6,10,10); g.fillStyle="#b8fbff"; g.fillRect(5,3,6,9); g.fillRect(7,1,2,4); });
makeTex(44, g => { g.fillStyle="#38181f"; g.fillRect(0,0,16,16); g.fillStyle="#240e13"; [0,4,8,12].forEach(y=>g.fillRect(0,y,16,1)); });
makeTex(45, g => { g.fillStyle="#787878"; g.fillRect(0,0,16,16); g.fillStyle="#525252"; [0,4,8,12].forEach(y=>g.fillRect(0,y,16,1)); g.fillRect(7,0,1,4); g.fillRect(3,4,1,4); g.fillRect(11,8,1,4); });
makeTex(46, g => { g.fillStyle="#3b6e66"; g.fillRect(0,0,16,16); g.fillStyle="#d6cf96"; g.fillRect(0,6,16,10); g.fillStyle="#1e3d38"; g.fillRect(4,2,8,4); });
makeTex(47, g => { g.drawImage(TEX[46],0,0); g.fillStyle="#39e68a"; g.fillRect(5,2,6,4); });
makeTex(48, g => { g.fillStyle="#060412"; g.fillRect(0,0,16,16); g.fillStyle="#2ee6c5"; g.fillRect(3,4,2,2); g.fillRect(10,10,2,2); g.fillStyle="#9b4dff"; g.fillRect(11,3,2,2); });
makeTex(49, g => { g.fillStyle="#dcd99c"; g.fillRect(0,0,16,16); noise(g,["#c7c383","#ece9b5"],40,2); });
makeTex(50, g => { g.fillStyle="#120c1c"; g.fillRect(4,3,8,13); g.fillRect(5,1,6,2); g.fillStyle="#9e3dff"; g.fillRect(6,5,2,2); g.fillRect(9,9,2,2); });

// Ladder (51)
makeTex(51, g => {
  g.fillStyle = "#8c6239";
  g.fillRect(2, 0, 2, 16); g.fillRect(12, 0, 2, 16);
  g.fillStyle = "#b58352";
  [2, 6, 10, 14].forEach(y => g.fillRect(2, y, 12, 2));
});
// Smooth Stone (52)
makeTex(52, g => {
  g.fillStyle = "#9e9e9e"; g.fillRect(0,0,16,16);
  g.strokeStyle = "#7a7a7a"; g.strokeRect(0.5,0.5,15,15);
  g.fillStyle = "#b5b5b5"; g.fillRect(2,2,12,2);
});
// Chiseled Stone Bricks (53)
makeTex(53, g => {
  g.drawImage(TEX[45], 0, 0);
  g.strokeStyle = "#3f3f3f"; g.strokeRect(3.5,3.5,9,9); g.strokeRect(6.5,6.5,3,3);
});
// Mossy Stone Bricks (54)
makeTex(54, g => {
  g.drawImage(TEX[45], 0, 0);
  g.fillStyle = "#3d7a2c"; g.fillRect(2,3,4,3); g.fillRect(9,8,5,4); g.fillRect(4,12,4,3);
});
// Sandstone (55), Smooth Sandstone (56), Cut Sandstone (57)
makeTex(55, g => { g.fillStyle = "#e3d69e"; g.fillRect(0,0,16,16); noise(g, ["#d1c286","#efe5b9"], 45); g.fillStyle="#c9b879"; g.fillRect(0,11,16,5); });
makeTex(56, g => { g.fillStyle = "#ebe0b2"; g.fillRect(0,0,16,16); g.strokeStyle = "#cfc188"; g.strokeRect(0.5,0.5,15,15); });
makeTex(57, g => { g.drawImage(TEX[56],0,0); g.fillStyle="#bfb075"; g.fillRect(0,7,16,1); g.fillRect(7,0,1,8); g.fillRect(14,8,1,8); });
// Granite (58, 59), Diorite (60, 61), Andesite (62, 63)
makeTex(58, g => { g.fillStyle = "#9c6b58"; g.fillRect(0,0,16,16); noise(g, ["#7d5141","#b88470","#5c3a2e"], 55, 2); });
makeTex(59, g => { g.fillStyle = "#a87663"; g.fillRect(0,0,16,16); g.strokeStyle = "#7a5040"; g.strokeRect(0.5,0.5,15,15); });
makeTex(60, g => { g.fillStyle = "#cfcfcf"; g.fillRect(0,0,16,16); noise(g, ["#9e9e9e","#ffffff","#787878"], 55, 2); });
makeTex(61, g => { g.fillStyle = "#dedede"; g.fillRect(0,0,16,16); g.strokeStyle = "#a8a8a8"; g.strokeRect(0.5,0.5,15,15); });
makeTex(62, g => { g.fillStyle = "#878787"; g.fillRect(0,0,16,16); noise(g, ["#6e6e6e","#a1a1a1","#595959"], 55, 2); });
makeTex(63, g => { g.fillStyle = "#949494"; g.fillRect(0,0,16,16); g.strokeStyle = "#6b6b6b"; g.strokeRect(0.5,0.5,15,15); });

// Birch, Spruce, Jungle, Dark Oak Logs & Planks (64-69)
makeTex(64, g => { g.fillStyle = "#e8e6df"; g.fillRect(0,0,16,16); g.fillStyle = "#2b2b2b"; g.fillRect(2,3,5,2); g.fillRect(9,7,6,2); g.fillRect(3,12,4,2); });
makeTex(65, g => { g.fillStyle = "#d9c98f"; g.fillRect(0,0,16,16); g.fillStyle = "#b5a46b"; [0,4,8,12].forEach(y=>g.fillRect(0,y,16,1)); });
makeTex(66, g => { g.fillStyle = "#3b2614"; g.fillRect(0,0,16,16); g.fillStyle = "#26170b"; [3,7,11,15].forEach(x=>g.fillRect(x,0,1,16)); });
makeTex(67, g => { g.fillStyle = "#735230"; g.fillRect(0,0,16,16); g.fillStyle = "#52381e"; [0,4,8,12].forEach(y=>g.fillRect(0,y,16,1)); });
makeTex(68, g => { g.fillStyle = "#a87654"; g.fillRect(0,0,16,16); g.fillStyle = "#82573a"; [0,4,8,12].forEach(y=>g.fillRect(0,y,16,1)); });
makeTex(69, g => { g.fillStyle = "#452d19"; g.fillRect(0,0,16,16); g.fillStyle = "#2b1b0e"; [0,4,8,12].forEach(y=>g.fillRect(0,y,16,1)); });
makeTex(70, g => {
  g.drawImage(TEX[6],0,0);
  g.fillStyle="#2b1b0e"; g.fillRect(1,2,14,5); g.fillRect(1,9,14,5);
  ["#c93232","#326bc9","#32a852","#d4a828"].forEach((c,i)=>{ g.fillStyle=c; g.fillRect(2+i*3,3,2,4); g.fillRect(3+i*3,10,2,4); });
});

// Helper to draw Stairs (71-80) & Slabs (81-90) from base texture
function makeStairTex(id, baseTex) {
  makeTex(id, g => {
    g.drawImage(baseTex, 0, 0);
    g.clearRect(8, 0, 8, 8);
  });
}
function makeSlabTex(id, baseTex) {
  makeTex(id, g => {
    g.drawImage(baseTex, 0, 0);
    g.clearRect(0, 0, 16, 8);
  });
}
const STAIR_BASES = [[71,6],[72,65],[73,67],[74,68],[75,7],[76,3],[77,52],[78,45],[79,29],[80,55]];
STAIR_BASES.forEach(([id, base]) => makeStairTex(id, TEX[base]));
const SLAB_BASES = [[81,6],[82,65],[83,67],[84,68],[85,7],[86,3],[87,52],[88,45],[89,29],[90,55]];
SLAB_BASES.forEach(([id, base]) => makeSlabTex(id, TEX[base]));

// Fences (91-95) & Fence Gates (96-99)
function makeFenceTex(id, col, darkCol) {
  makeTex(id, g => {
    g.fillStyle = col;
    g.fillRect(6, 2, 4, 14);
    g.fillRect(0, 5, 16, 3);
    g.fillRect(0, 11, 16, 3);
    g.fillStyle = darkCol;
    g.fillRect(6, 2, 1, 14);
  });
}
makeFenceTex(91, "#b8945f", "#8c6d41");
makeFenceTex(92, "#d9c98f", "#b5a46b");
makeFenceTex(93, "#735230", "#52381e");
makeFenceTex(94, "#7a7a7a", "#555555");
makeFenceTex(95, "#6e6e6e", "#4a4a4a");

makeTex(96, g => { g.fillStyle="#8c6d41"; g.fillRect(0,3,2,13); g.fillRect(14,3,2,13); g.fillStyle="#b8945f"; g.fillRect(2,5,12,8); g.fillStyle="#6b5029"; g.fillRect(7,5,2,8); });
makeTex(97, g => { g.fillStyle="#8c6d41"; g.fillRect(0,3,2,13); g.fillRect(14,3,2,13); g.fillStyle="#b8945f"; g.fillRect(0,5,3,8); g.fillRect(13,5,3,8); });
makeTex(98, g => { g.fillStyle="#555"; g.fillRect(0,3,2,13); g.fillRect(14,3,2,13); g.fillStyle="#888"; g.fillRect(2,5,12,8); g.fillStyle="#444"; g.fillRect(7,5,2,8); });
makeTex(99, g => { g.fillStyle="#555"; g.fillRect(0,3,2,13); g.fillRect(14,3,2,13); g.fillStyle="#888"; g.fillRect(0,5,3,8); g.fillRect(13,5,3,8); });

// Extra Building & Decorative Blocks (141-149, 160-175)
makeTex(141, g => { g.fillStyle="#e6e6e6"; g.fillRect(0,0,16,16); g.strokeStyle="#b8b8b8"; g.strokeRect(0.5,0.5,15,15); });
makeTex(142, g => { g.fillStyle="#5ef2eb"; g.fillRect(0,0,16,16); g.strokeStyle="#2bb8b1"; g.strokeRect(0.5,0.5,15,15); });
makeTex(143, g => { g.fillStyle="#3be37a"; g.fillRect(0,0,16,16); g.strokeStyle="#1ea350"; g.strokeRect(0.5,0.5,15,15); });
makeTex(144, g => { g.fillStyle="#d66936"; g.fillRect(0,0,16,16); g.strokeStyle="#9c4821"; g.strokeRect(0.5,0.5,15,15); });
makeTex(145, g => { g.fillStyle="#1f1f1f"; g.fillRect(0,0,16,16); noise(g,["#121212","#333333"],40,2); });
makeTex(146, g => { g.drawImage(TEX[7],0,0); g.fillStyle="#3d7a2c"; g.fillRect(2,2,4,4); g.fillRect(9,7,5,4); g.fillRect(3,12,5,3); });
makeTex(147, g => { g.fillStyle="#333"; g.fillRect(7,0,2,4); g.fillRect(5,4,6,2); g.fillRect(5,13,6,2); g.fillStyle="#ffbb33"; g.fillRect(5,6,6,7); g.fillStyle="#fff3a1"; g.fillRect(6,7,4,5); });
makeTex(148, g => { g.fillStyle="#454a4f"; g.fillRect(7,0,2,16); g.fillStyle="#737a82"; g.fillRect(6,2,4,3); g.fillRect(6,8,4,3); g.fillRect(6,13,4,3); });
makeTex(149, g => { g.strokeStyle="rgba(245,245,245,0.85)"; g.beginPath(); g.moveTo(0,0); g.lineTo(16,16); g.moveTo(16,0); g.lineTo(0,16); g.moveTo(8,0); g.lineTo(8,16); g.moveTo(0,8); g.lineTo(16,8); g.stroke(); });

const WOOL_COLORS = [[160,"#c92a2a"],[161,"#2b5bc9"],[162,"#358f2b"],[163,"#e6c629"],[164,"#222226"]];
WOOL_COLORS.forEach(([id, col]) => makeTex(id, g => { g.fillStyle=col; g.fillRect(0,0,16,16); noise(g,["rgba(255,255,255,0.12)","rgba(0,0,0,0.12)"],30,2); }));
const CONC_COLORS = [[165,"#f0f2f5"],[166,"#a82424"],[167,"#233f8f"],[168,"#d9b126"],[169,"#16161a"]];
CONC_COLORS.forEach(([id, col]) => makeTex(id, g => { g.fillStyle=col; g.fillRect(0,0,16,16); }));
makeTex(170, g => { g.fillStyle="#9c5d44"; g.fillRect(0,0,16,16); });
makeTex(171, g => { g.fillStyle="#2a2630"; g.fillRect(0,0,16,16); g.strokeStyle="#17141c"; g.strokeRect(0.5,0.5,15,15); });
makeTex(172, g => { g.fillStyle="#ebe6dc"; g.fillRect(0,0,16,16); g.strokeStyle="#cfc8ba"; g.strokeRect(0.5,0.5,15,15); });
makeTex(173, g => { g.fillStyle="#8cb8ff"; g.fillRect(0,0,16,16); g.fillStyle="#b8d5ff"; g.fillRect(2,2,5,2); g.fillRect(9,10,5,2); });
makeTex(174, g => { g.fillStyle="#d4b038"; g.fillRect(0,0,16,16); g.fillStyle="#b82929"; g.fillRect(0,5,16,2); g.fillRect(0,11,16,2); });
makeTex(175, g => { g.fillStyle="#b88428"; g.fillRect(0,0,16,16); noise(g,["#ffdd55","#fff2a6","#8f6218"],55,2); });

// Lava Bucket (124) & Shears (158)
makeTex(124, g => { g.drawImage(TEX[122],0,0); g.fillStyle="#ff5500"; g.fillRect(4,5,8,3); g.fillStyle="#ffbb22"; g.fillRect(5,5,5,2); });
makeTex(158, g => {
  g.fillStyle = "#d8d8d8";
  g.fillRect(4, 2, 3, 7); g.fillRect(9, 2, 3, 7);
  g.fillStyle = "#b8322c";
  g.fillRect(3, 9, 4, 5); g.fillRect(9, 9, 4, 5);
  g.clearRect(4, 10, 2, 3); g.clearRect(10, 10, 2, 3);
});


// Flint (black triangle from gravel)
makeTex(150, g => { g.fillStyle="#1c1c1e"; for(let y=0;y<10;y++){ const w=Math.max(2,y+1); g.fillRect(8-Math.floor(w/2), 3+y, w, 1); } g.fillStyle="#45454d"; g.fillRect(7,5,2,4); });
// String
makeTex(151, g => { g.fillStyle="#efefef"; for(let i=0;i<10;i++) g.fillRect(3+i,12-i,2,1); g.fillRect(4,12,8,1); });
// Arrow
makeTex(152, g => { g.fillStyle="#7a5832"; for(let i=0;i<9;i++) g.fillRect(3+i,12-i,2,1); g.fillStyle="#2b2b2b"; g.fillRect(10,2,4,4); g.fillStyle="#fff"; g.fillRect(2,11,3,3); });
// Flint & Steel
makeTex(153, g => { g.fillStyle="#c8c8c8"; g.fillRect(3,4,6,8); g.clearRect(5,6,2,4); g.fillStyle="#222"; g.fillRect(9,8,4,4); g.fillStyle="#ff8800"; g.fillRect(9,5,2,2); });
// Blaze Rod (yellow stick)
makeTex(154, g => { g.fillStyle="#ffaa00"; for(let i=0;i<11;i++) g.fillRect(3+i,13-i,2,2); g.fillStyle="#ffee55"; for(let i=2;i<9;i++) g.fillRect(3+i,13-i,1,1); });
// Blaze Powder
makeTex(155, g => { g.fillStyle="#ff7700"; g.fillRect(4,5,8,7); g.fillStyle="#ffdd33"; g.fillRect(5,6,5,4); });
// Ender Pearl
makeTex(156, g => { g.fillStyle="#0e4a40"; g.fillRect(4,4,8,8); g.fillStyle="#2bd9b9"; g.fillRect(5,5,5,5); g.fillStyle="#b5fff1"; g.fillRect(6,6,2,2); });
// Eye of Ender
makeTex(157, g => { g.drawImage(TEX[156],0,0); g.fillStyle="#a8ff78"; g.fillRect(6,5,4,6); g.fillStyle="#111"; g.fillRect(7,6,2,4); });
// Bow
makeTex(250, g => { g.fillStyle="#7a5832"; g.fillRect(9,2,2,3); g.fillRect(11,5,2,6); g.fillRect(9,11,2,3); g.fillStyle="#ddd"; g.fillRect(8,3,1,10); });

makeTex(130, g => { g.fillStyle="#6e2d1a"; g.fillRect(3,4,10,8); g.fillStyle="#d99368"; g.fillRect(4,5,3,2); });
makeTex(131, g => { g.fillStyle="#9c5e48"; g.fillRect(3,4,10,8); g.fillStyle="#e0b4a4"; g.fillRect(5,5,6,2); });
makeTex(132, g => { g.fillStyle="#6e2d1a"; g.fillRect(4,3,8,10); g.fillStyle="#d99368"; g.fillRect(5,4,2,8); });
makeTex(133, g => { g.fillStyle="#bd886b"; g.fillRect(4,4,8,8); g.fillStyle="#edd9ce"; g.fillRect(2,9,3,3); });

const TIER_COLS = { 1: "#9e7b47", 2: "#8c8c8c", 3: "#d66936", 4: "#e0e0e0", 5: "#4ee8e0" };
for (let t = 1; t <= 5; t++) {
  const col = TIER_COLS[t];
  makeTex(200 + t, g => { g.fillStyle = "#6b4c28"; for(let i=0;i<9;i++) g.fillRect(3+i,12-i,2,2); g.fillStyle = col; g.fillRect(4,2,8,2); g.fillRect(3,3,2,3); g.fillRect(11,3,2,3); });
  makeTex(210 + t, g => { g.fillStyle = "#6b4c28"; for(let i=0;i<9;i++) g.fillRect(3+i,12-i,2,2); g.fillStyle = col; g.fillRect(8,2,5,6); g.fillRect(7,3,2,4); });
  makeTex(220 + t, g => { g.fillStyle = "#6b4c28"; for(let i=0;i<8;i++) g.fillRect(3+i,12-i,2,2); g.fillStyle = col; g.fillRect(10,2,4,4); });
  makeTex(230 + t, g => { g.fillStyle = "#6b4c28"; for(let i=0;i<9;i++) g.fillRect(3+i,12-i,2,2); g.fillStyle = col; g.fillRect(6,2,7,2); g.fillRect(6,3,2,2); });
  makeTex(240 + t, g => { g.fillStyle = "#6b4c28"; g.fillRect(3,11,2,2); g.fillRect(5,9,2,2); g.fillStyle = col; g.fillRect(4,7,5,2); g.fillRect(7,8,2,4); for(let i=0;i<6;i++) g.fillRect(7+i,7-i,2,2); });
}

const ARMOR_SETS = [
  { base: 300, col: "#d66936" },
  { base: 310, col: "#e0e0e0" },
  { base: 320, col: "#4ee8e0" }
];
ARMOR_SETS.forEach(s => {
  makeTex(s.base + 1, g => { g.fillStyle = s.col; g.fillRect(3,4,10,7); g.clearRect(6,8,4,3); });
  makeTex(s.base + 2, g => { g.fillStyle = s.col; g.fillRect(2,3,12,10); g.clearRect(6,3,4,2); });
  makeTex(s.base + 3, g => { g.fillStyle = s.col; g.fillRect(3,3,10,10); g.clearRect(7,7,2,6); });
  makeTex(s.base + 4, g => { g.fillStyle = s.col; g.fillRect(2,8,5,5); g.fillRect(9,8,5,5); });
});

const RECIPES = [
  { out: 6, count: 4, cat: "blocks", req: { 4: 1 }, size: 2, desc: "4x לוחות עץ (1 עץ גזע)" },
  { out: 100, count: 4, cat: "blocks", req: { 6: 2 }, size: 2, desc: "4x מקלות (2 לוחות עץ)" },
  { out: 17, count: 1, cat: "blocks", req: { 6: 4 }, size: 2, desc: "שולחן עבודה / Crafting Table (4 לוחות עץ)" },
  { out: 16, count: 4, cat: "blocks", req: { 110: 1, 100: 1 }, size: 2, desc: "4x לפידים (1 פחם + 1 מקל)" },
  { out: 18, count: 1, cat: "blocks", req: { 7: 8 }, size: 3, desc: "תנור / Furnace (8 אבנים משתלבות)" },
  { out: 27, count: 1, cat: "blocks", req: { 6: 8 }, size: 3, desc: "ארגז / Chest (8 לוחות עץ)" },
  { out: 19, count: 3, cat: "blocks", req: { 6: 6 }, size: 3, desc: "3x דלתות עץ (6 לוחות עץ)" },
  { out: 109, count: 1, cat: "blocks", req: { 121: 3 }, size: 3, desc: "לחם (3 חיטים)" },
  { out: 122, count: 1, cat: "tools", req: { 112: 3 }, size: 3, desc: "דלי ריק (3 מטליות ברזל)" },
  { out: 28, count: 1, cat: "blocks", req: { 8: 4, 110: 5 }, size: 3, desc: "TNT (4 חול + 5 פחם)" },
  { out: 29, count: 4, cat: "blocks", req: { 7: 2 }, size: 2, desc: "4x לבנים (2 אבנים משתלבות)" },
  { out: 15, count: 4, cat: "blocks", req: { 8: 2 }, size: 2, desc: "4x זכוכית (2 חול)" },

  { out: 201, count: 1, cat: "tools", req: { 6: 3, 100: 2 }, size: 2, desc: "מכוש עץ (3 לוחות + 2 מקלות)" },
  { out: 211, count: 1, cat: "tools", req: { 6: 3, 100: 2 }, size: 2, desc: "גרזן עץ (3 לוחות + 2 מקלות)" },
  { out: 221, count: 1, cat: "tools", req: { 6: 1, 100: 2 }, size: 2, desc: "את חפירה עץ (1 לוח + 2 מקלות)" },
  { out: 231, count: 1, cat: "tools", req: { 6: 2, 100: 2 }, size: 2, desc: "מעדר עץ (2 לוחות + 2 מקלות)" },
  { out: 241, count: 1, cat: "tools", req: { 6: 2, 100: 1 }, size: 2, desc: "חרב עץ (2 לוחות + 1 מקל)" },

  { out: 202, count: 1, cat: "tools", req: { 7: 3, 100: 2 }, size: 3, desc: "מכוש אבן (3 אבנים + 2 מקלות)" },
  { out: 212, count: 1, cat: "tools", req: { 7: 3, 100: 2 }, size: 3, desc: "גרזן אבן (3 אבנים + 2 מקלות)" },
  { out: 222, count: 1, cat: "tools", req: { 7: 1, 100: 2 }, size: 3, desc: "את חפירה אבן (1 אבן + 2 מקלות)" },
  { out: 232, count: 1, cat: "tools", req: { 7: 2, 100: 2 }, size: 3, desc: "מעדר אבן (2 אבנים + 2 מקלות)" },
  { out: 242, count: 1, cat: "tools", req: { 7: 2, 100: 1 }, size: 3, desc: "חרב אבן (2 אבנים + 1 מקל)" },

  { out: 203, count: 1, cat: "tools", req: { 111: 3, 100: 2 }, size: 3, desc: "מכוש נחושת (3 נחושת + 2 מקלות)" },
  { out: 213, count: 1, cat: "tools", req: { 111: 3, 100: 2 }, size: 3, desc: "גרזן נחושת (3 נחושת + 2 מקלות)" },
  { out: 223, count: 1, cat: "tools", req: { 111: 1, 100: 2 }, size: 3, desc: "את חפירה נחושת (1 נחושת + 2 מקלות)" },
  { out: 233, count: 1, cat: "tools", req: { 111: 2, 100: 2 }, size: 3, desc: "מעדר נחושת (2 נחושת + 2 מקלות)" },
  { out: 243, count: 1, cat: "tools", req: { 111: 2, 100: 1 }, size: 3, desc: "חרב נחושת (2 נחושת + 1 מקל)" },

  { out: 204, count: 1, cat: "tools", req: { 112: 3, 100: 2 }, size: 3, desc: "מכוש ברזל (3 ברזל + 2 מקלות)" },
  { out: 214, count: 1, cat: "tools", req: { 112: 3, 100: 2 }, size: 3, desc: "גרזן ברזל (3 ברזל + 2 מקלות)" },
  { out: 224, count: 1, cat: "tools", req: { 112: 1, 100: 2 }, size: 3, desc: "את חפירה ברזל (1 ברזל + 2 מקלות)" },
  { out: 234, count: 1, cat: "tools", req: { 112: 2, 100: 2 }, size: 3, desc: "מעדר ברזל (2 ברזל + 2 מקלות)" },
  { out: 244, count: 1, cat: "tools", req: { 112: 2, 100: 1 }, size: 3, desc: "חרב ברזל (2 ברזל + 1 מקל)" },

  { out: 205, count: 1, cat: "tools", req: { 113: 3, 100: 2 }, size: 3, desc: "מכוש יהלום (3 יהלומים + 2 מקלות)" },
  { out: 215, count: 1, cat: "tools", req: { 113: 3, 100: 2 }, size: 3, desc: "גרזן יהלום (3 יהלומים + 2 מקלות)" },
  { out: 225, count: 1, cat: "tools", req: { 113: 1, 100: 2 }, size: 3, desc: "את חפירה יהלום (1 יהלום + 2 מקלות)" },
  { out: 235, count: 1, cat: "tools", req: { 113: 2, 100: 2 }, size: 3, desc: "מעדר יהלום (2 יהלומים + 2 מקלות)" },
  { out: 245, count: 1, cat: "tools", req: { 113: 2, 100: 1 }, size: 3, desc: "חרב יהלום (2 יהלומים + 1 מקל)" },

  { out: 301, count: 1, cat: "armor", req: { 111: 5 }, size: 3, desc: "קסדת נחושת (5 נחושת)" },
  { out: 302, count: 1, cat: "armor", req: { 111: 8 }, size: 3, desc: "שריון גוף נחושת (8 נחושת)" },
  { out: 303, count: 1, cat: "armor", req: { 111: 7 }, size: 3, desc: "מכנסי נחושת (7 נחושת)" },
  { out: 304, count: 1, cat: "armor", req: { 111: 4 }, size: 3, desc: "מגפי נחושת (4 נחושת)" },

  { out: 311, count: 1, cat: "armor", req: { 112: 5 }, size: 3, desc: "קסדת ברזל (5 ברזל)" },
  { out: 312, count: 1, cat: "armor", req: { 112: 8 }, size: 3, desc: "שריון גוף ברזל (8 ברזל)" },
  { out: 313, count: 1, cat: "armor", req: { 112: 7 }, size: 3, desc: "מכנסי ברזל (7 ברזל)" },
  { out: 314, count: 1, cat: "armor", req: { 112: 4 }, size: 3, desc: "מגפי ברזל (4 ברזל)" },

  { out: 321, count: 1, cat: "armor", req: { 113: 5 }, size: 3, desc: "קסדת יהלום (5 יהלומים)" },
  { out: 322, count: 1, cat: "armor", req: { 113: 8 }, size: 3, desc: "שריון גוף יהלום (8 יהלומים)" },
  { out: 323, count: 1, cat: "armor", req: { 113: 7 }, size: 3, desc: "מכנסי יהלום (7 יהלומים)" },
  { out: 324, count: 1, cat: "armor", req: { 113: 4 }, size: 3, desc: "מגפי יהלום (4 יהלומים)" },

  { out: 153, count: 1, cat: "tools", req: { 112: 1, 150: 1 }, size: 2, desc: "מצית / Flint & Steel (1 ברזל + 1 צור)" },
  { out: 250, count: 1, cat: "tools", req: { 151: 3, 100: 3 }, size: 3, desc: "קשת / Bow (3 חוטים + 3 מקלות)" },
  { out: 152, count: 4, cat: "tools", req: { 150: 1, 100: 1, 107: 1 }, size: 2, desc: "4x חצים (1 צור + 1 מקל + 1 נוצה)" },
  { out: 155, count: 2, cat: "blocks", req: { 154: 1 }, size: 2, desc: "2x אבקת בלייז (1 מקל בלייז)" },
  { out: 157, count: 1, cat: "tools", req: { 155: 1, 156: 1 }, size: 2, desc: "עין אנדר / Eye of Ender (1 אבקת בלייז + 1 פנינת אנדר)" },
  { out: 158, count: 1, cat: "tools", req: { 112: 2 }, size: 2, desc: "מספריים / Shears (2 מטליות ברזל)" },
  { out: 51, count: 3, cat: "blocks", req: { 100: 7 }, size: 3, desc: "3x סולמות / Ladder (7 מקלות)" },
  { out: 34, count: 1, cat: "blocks", req: { 105: 3, 6: 3 }, size: 3, desc: "מיטה / Bed (3 צמר לבן + 3 לוחות עץ)" },
  { out: 147, count: 1, cat: "blocks", req: { 16: 1, 112: 1 }, size: 2, desc: "פנס / Lantern (1 לפיד + 1 ברזל)" },
  { out: 148, count: 2, cat: "blocks", req: { 112: 2 }, size: 2, desc: "2x שרשראות / Chain (2 ברזל)" },
  { out: 70, count: 1, cat: "blocks", req: { 6: 6 }, size: 3, desc: "ספרייה / Bookshelf (6 לוחות עץ)" },

  // Stone & Wood Variants
  { out: 45, count: 4, cat: "blocks", req: { 3: 4 }, size: 2, desc: "4x לבני אבן / Stone Bricks (4 אבן חלקה מתנור)" },
  { out: 53, count: 2, cat: "blocks", req: { 88: 2 }, size: 2, desc: "2x לבני אבן מגולפות (2 חצאי לבני אבן)" },
  { out: 54, count: 1, cat: "blocks", req: { 45: 1, 21: 1 }, size: 2, desc: "לבני אבן מעופשות (לבני אבן + עשב)" },
  { out: 55, count: 1, cat: "blocks", req: { 8: 4 }, size: 2, desc: "אבן חול / Sandstone (4 חול)" },
  { out: 57, count: 4, cat: "blocks", req: { 55: 4 }, size: 2, desc: "4x אבן חול חתוכה (4 אבן חול)" },
  { out: 65, count: 4, cat: "blocks", req: { 64: 1 }, size: 2, desc: "4x לוחות ליבנה / Birch Planks" },
  { out: 67, count: 4, cat: "blocks", req: { 66: 1 }, size: 2, desc: "4x לוחות אשוח / Spruce Planks" },
  { out: 68, count: 4, cat: "blocks", req: { 32: 1 }, size: 2, desc: "4x לוחות ג'ונגל / Jungle Planks" },

  // Stairs (71-80)
  { out: 71, count: 4, cat: "blocks", req: { 6: 6 }, size: 3, desc: "4x מדרגות עץ אלון (6 לוחות עץ)" },
  { out: 72, count: 4, cat: "blocks", req: { 65: 6 }, size: 3, desc: "4x מדרגות ליבנה (6 לוחות ליבנה)" },
  { out: 73, count: 4, cat: "blocks", req: { 67: 6 }, size: 3, desc: "4x מדרגות אשוח (6 לוחות אשוח)" },
  { out: 74, count: 4, cat: "blocks", req: { 68: 6 }, size: 3, desc: "4x מדרגות ג'ונגל (6 לוחות ג'ונגל)" },
  { out: 75, count: 4, cat: "blocks", req: { 7: 6 }, size: 3, desc: "4x מדרגות אבן משתלבת (6 Cobblestone)" },
  { out: 76, count: 4, cat: "blocks", req: { 3: 6 }, size: 3, desc: "4x מדרגות אבן (6 Stone)" },
  { out: 77, count: 4, cat: "blocks", req: { 52: 6 }, size: 3, desc: "4x מדרגות אבן חלקה (6 Smooth Stone)" },
  { out: 78, count: 4, cat: "blocks", req: { 45: 6 }, size: 3, desc: "4x מדרגות לבני אבן (6 Stone Bricks)" },
  { out: 79, count: 4, cat: "blocks", req: { 29: 6 }, size: 3, desc: "4x מדרגות לבנים אדומות (6 Bricks)" },
  { out: 80, count: 4, cat: "blocks", req: { 55: 6 }, size: 3, desc: "4x מדרגות אבן חול (6 Sandstone)" },

  // Slabs (81-90)
  { out: 81, count: 6, cat: "blocks", req: { 6: 3 }, size: 3, desc: "6x חצאי בלוק עץ אלון (3 לוחות עץ)" },
  { out: 82, count: 6, cat: "blocks", req: { 65: 3 }, size: 3, desc: "6x חצאי בלוק ליבנה (3 לוחות ליבנה)" },
  { out: 83, count: 6, cat: "blocks", req: { 67: 3 }, size: 3, desc: "6x חצאי בלוק אשוח (3 לוחות אשוח)" },
  { out: 84, count: 6, cat: "blocks", req: { 68: 3 }, size: 3, desc: "6x חצאי בלוק ג'ונגל (3 לוחות ג'ונגל)" },
  { out: 85, count: 6, cat: "blocks", req: { 7: 3 }, size: 3, desc: "6x חצאי בלוק אבן משתלבת (3 Cobblestone)" },
  { out: 86, count: 6, cat: "blocks", req: { 3: 3 }, size: 3, desc: "6x חצאי בלוק אבן (3 Stone)" },
  { out: 87, count: 6, cat: "blocks", req: { 52: 3 }, size: 3, desc: "6x חצאי בלוק אבן חלקה (3 Smooth Stone)" },
  { out: 88, count: 6, cat: "blocks", req: { 45: 3 }, size: 3, desc: "6x חצאי בלוק לבני אבן (3 Stone Bricks)" },
  { out: 89, count: 6, cat: "blocks", req: { 29: 3 }, size: 3, desc: "6x חצאי בלוק לבנים אדומות (3 Bricks)" },
  { out: 90, count: 6, cat: "blocks", req: { 55: 3 }, size: 3, desc: "6x חצאי בלוק אבן חול (3 Sandstone)" },

  // Fences & Fence Gates (91-98)
  { out: 91, count: 3, cat: "blocks", req: { 6: 4, 100: 2 }, size: 3, desc: "3x גדר עץ אלון (4 לוחות + 2 מקלות)" },
  { out: 92, count: 3, cat: "blocks", req: { 65: 4, 100: 2 }, size: 3, desc: "3x גדר ליבנה (4 לוחות ליבנה + 2 מקלות)" },
  { out: 93, count: 3, cat: "blocks", req: { 67: 4, 100: 2 }, size: 3, desc: "3x גדר אשוח (4 לוחות אשוח + 2 מקלות)" },
  { out: 94, count: 6, cat: "blocks", req: { 7: 6 }, size: 3, desc: "6x גדר אבן משתלבת (6 Cobblestone)" },
  { out: 95, count: 6, cat: "blocks", req: { 45: 6 }, size: 3, desc: "6x גדר לבני אבן (6 Stone Bricks)" },
  { out: 96, count: 1, cat: "blocks", req: { 6: 2, 100: 4 }, size: 3, desc: "שער גדר מעץ / Fence Gate (2 לוחות + 4 מקלות)" },
  { out: 98, count: 1, cat: "blocks", req: { 7: 2, 100: 4 }, size: 3, desc: "שער גדר מאבן / Stone Gate (2 אבן + 4 מקלות)" },

  // Mineral & Wool Blocks
  { out: 141, count: 1, cat: "blocks", req: { 112: 9 }, size: 3, desc: "בלוק ברזל (9 מטליות ברזל)" },
  { out: 142, count: 1, cat: "blocks", req: { 113: 9 }, size: 3, desc: "בלוק יהלום (9 יהלומים)" },
  { out: 143, count: 1, cat: "blocks", req: { 140: 9 }, size: 3, desc: "בלוק אמרלד (9 אמרלדים)" },
  { out: 144, count: 1, cat: "blocks", req: { 111: 9 }, size: 3, desc: "בלוק נחושת (9 נחושת)" },
  { out: 145, count: 1, cat: "blocks", req: { 110: 9 }, size: 3, desc: "בלוק פחם (9 פחם)" },
  { out: 174, count: 1, cat: "blocks", req: { 121: 9 }, size: 3, desc: "חבילת חציר / Hay Bale (9 חיטים)" }
];

let ws = null;
let myId = null;
let world = [];
let heights = [];
let players = {};
let entities = [];
let villagers = [];
let golems = [];
let villageHouses = [];
let selectedSkin = 0;
let worldTime = 0;

const inv = new Array(36).fill(null);
const armorSlots = [null, null, null, null];
let craftSlots = new Array(9).fill(null);
let craftSize = 2;
let cursorItem = null;
let selectedSlot = 0;
let invOpen = false;
let chestOpen = false;
let activeChestPos = null;
let chestSlots = new Array(27).fill(null);
let currentDim = "overworld";
let endCrystals = [];
let enderDragon = null;
let projectiles = [];
let portalCooldown = 0;
let bookOpen = true;
let bookCat = "all";

const me = {
  x: 140, y: 46,
  w: 0.68, h: 1.78,
  vx: 0, vy: 0,
  onGround: false,
  fallStartY: null,
  dir: 1,
  swing: 0,
  hp: 20,
  hunger: 20,
  hungerTick: 0,
  spawnX: 140, spawnY: 46
};

document.querySelectorAll(".skin-btn").forEach(btn => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".skin-btn").forEach(b => b.classList.remove("active"));
    btn.classList.add("active");
    selectedSkin = parseInt(btn.dataset.skin);
  });
});
document.getElementById("join-btn").addEventListener("click", tryAuthAndJoin);
document.getElementById("player-name").addEventListener("keydown", e => { if (e.key === "Enter") tryAuthAndJoin(); });
document.getElementById("player-password").addEventListener("keydown", e => { if (e.key === "Enter") tryAuthAndJoin(); });

function tryAuthAndJoin() {
  const name = document.getElementById("player-name").value.trim();
  const password = document.getElementById("player-password").value;
  const msgEl = document.getElementById("auth-msg");

  if (!name) {
    msgEl.textContent = "אנא הכנס שם משתמש חוקי!";
    return;
  }
  msgEl.textContent = "מתחבר לשרת...";

  const proto = location.protocol === "https:" ? "wss:" : "ws:";
  ws = new WebSocket(`${proto}//${location.host}/ws`);

  ws.onopen = () => {
    ws.send(JSON.stringify({ type: "auth", name, password, skin: selectedSkin }));
  };

  ws.onmessage = e => {
    const msg = JSON.parse(e.data);
    if (msg.type === "auth_error") {
      msgEl.textContent = msg.msg;
      try { ws.close(); } catch(err){}
    } else if (msg.type === "auth_ok") {
      ws.send(JSON.stringify({ type: "join" }));
    } else if (msg.type === "init") {
      myId = msg.id;
      world = msg.world;
      heights = msg.heights || [];
      players = msg.players;
      entities = msg.entities || [];
      villagers = msg.villagers || [];
      golems = msg.golems || [];
      villageHouses = msg.village_houses || [];
      
      if (msg.saved_inv) {
        for(let i=0; i<36; i++) inv[i] = msg.saved_inv[i];
      }
      if (msg.saved_armor) {
        for(let i=0; i<4; i++) armorSlots[i] = msg.saved_armor[i];
      }

      me.spawnX = msg.spawn.x;
      me.spawnY = msg.spawn.y;
      me.x = me.spawnX;
      me.y = me.spawnY;
      me.fallStartY = me.y;

      document.getElementById("join-screen").style.display = "none";
      document.getElementById("hud").style.display = "block";
      renderHotbar();
      renderStatusBars();
      updatePlayerList();
    } else if (msg.type === "world_sync") {
      entities = msg.entities || [];
      villagers = msg.villagers || [];
      golems = msg.golems || [];
      endCrystals = msg.crystals || [];
      enderDragon = msg.dragon || null;
      if (msg.world_time !== undefined) worldTime = msg.world_time;
      updateDragonBar();
    } else if (msg.type === "dimension_change") {
      currentDim = msg.dim;
      world = msg.world;
      heights = msg.heights;
      me.x = msg.spawn.x;
      me.y = msg.spawn.y;
      me.vx = 0; me.vy = 0; me.fallStartY = me.y;
      endCrystals = msg.crystals || [];
      enderDragon = msg.dragon || null;
      projectiles = [];
      portalCooldown = 2.5;
      updateDragonBar();
      const dNames = { overworld: "העולם הרגיל", nether: "הנדר (Nether)", end: "הסוף (The End)" };
      addChat("שער", `עברת אל ${dNames[currentDim] || currentDim}!`);
    } else if (msg.type === "mob_hit_player" && msg.target_id === myId) {
      takeDamage(msg.dmg);
    } else if (msg.type === "player_join") {
      players[msg.player.id] = msg.player;
      addChat("שרת", `${msg.player.name} הצטרף לעולם`);
      updatePlayerList();
    } else if (msg.type === "player_move") {
      if (msg.player.id !== myId) players[msg.player.id] = msg.player;
    } else if (msg.type === "player_leave") {
      if (players[msg.id]) {
        addChat("שרת", `${players[msg.id].name} עזב`);
        delete players[msg.id];
        updatePlayerList();
      }
    } else if (msg.type === "block_update") {
      if ((!msg.dim || msg.dim === currentDim) && world[msg.y]) world[msg.y][msg.x] = msg.val;
    } else if (msg.type === "mob_drops") {
      (msg.drops || []).forEach(([id, cnt]) => giveItem(id, cnt));
    } else if (msg.type === "pvp_hit" && msg.target_id === myId) {
      takeDamage(msg.dmg);
    } else if (msg.type === "chat") {
      addChat(msg.name, msg.text);
    } else if (msg.type === "chest_data") {
      activeChestPos = { x: msg.x, y: msg.y };
      chestSlots = msg.slots || new Array(27).fill(null);
      chestOpen = true;
      document.getElementById("chest-overlay").style.display = "flex";
      renderChestUI();
    } else if (msg.type === "chest_sync") {
      if (chestOpen && activeChestPos && activeChestPos.x === msg.x && activeChestPos.y === msg.y) {
        chestSlots = msg.slots || new Array(27).fill(null);
        renderChestUI();
      }
    } else if (msg.type === "wake_up") {
      worldTime = msg.world_time ?? 0.02;
      me.sleeping = false;
    } else if (msg.type === "trade_success") {
      giveItem(140, 1);
      addChat("כפרי", "העסקה בוצעה בהצלחה! קיבלת אמרלד.");
      document.getElementById("trade-overlay").style.display = "none";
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
  document.getElementById("player-list").innerHTML = "<b>שחקנים מחוברים:</b><br>" + list.map(p => "• " + p.name).join("<br>");
}

function getArmorDefense() {
  return armorSlots.reduce((sum, s) => sum + (s && ITEMS[s.id]?.def ? ITEMS[s.id].def : 0), 0);
}

function saveGameState() {
  if (ws && ws.readyState === 1) {
    ws.send(JSON.stringify({
      type: "save_state",
      inv: inv,
      armor: armorSlots,
      x: me.x,
      y: me.y
    }));
  }
}

function takeDamage(rawDmg) {
  const def = getArmorDefense();
  const reduced = Math.max(1, Math.round(rawDmg * (1 - def * 0.035)));
  me.hp = Math.max(0, me.hp - reduced);
  renderStatusBars();
  if (me.hp <= 0) {
    addChat("מוות", "הפסדת את כל החפצים בתיקך וחידשת הופעה בנקודת הספאון!");
    me.hp = 20;
    me.hunger = 20;
    me.x = me.spawnX;
    me.y = me.spawnY;
    me.vx = 0; me.vy = 0;
    me.fallStartY = me.y;
    for(let i=0; i<36; i++) inv[i] = null;
    for(let i=0; i<4; i++) armorSlots[i] = null;
    saveGameState();
    renderHotbar();
    renderStatusBars();
    if (invOpen) renderInventoryUI();
  }
}

function updateDragonBar() {
  const wrap = document.getElementById("dragon-bar-wrap");
  const fill = document.getElementById("dragon-bar-fill");
  if (!wrap || !fill) return;
  if (currentDim === "end" && enderDragon && enderDragon.alive) {
    wrap.style.display = "block";
    fill.style.width = Math.max(0, (enderDragon.hp / enderDragon.max_hp) * 100) + "%";
  } else {
    wrap.style.display = "none";
  }
}

function renderStatusBars() {
  const hb = document.getElementById("hearts-bar");
  const fb = document.getElementById("hunger-bar");
  const ab = document.getElementById("armor-bar");
  if (!hb || !fb || !ab) return;
  hb.innerHTML = ""; fb.innerHTML = ""; ab.innerHTML = "";

  for (let i = 0; i < 10; i++) {
    const f = document.createElement("span");
    f.textContent = (i * 2 < me.hunger) ? "🍗" : "🦴";
    f.style.fontSize = "14px";
    fb.appendChild(f);

    const h = document.createElement("span");
    const hpVal = me.hp - i * 2;
    h.textContent = hpVal >= 2 ? "❤️" : (hpVal === 1 ? "💔" : "🖤");
    h.style.fontSize = "14px";
    hb.appendChild(h);
  }

  const def = getArmorDefense();
  if (def > 0) {
    for (let i = 0; i < Math.ceil(def / 2); i++) {
      const a = document.createElement("span");
      a.textContent = "🛡️";
      a.style.fontSize = "13px";
      ab.appendChild(a);
    }
  }
}

function makeSlotIcon(item) {
  const wrap = document.createDocumentFragment();
  if (item && item.count > 0 && TEX[item.id]) {
    const icon = document.createElement("canvas");
    icon.width = 28; icon.height = 28;
    const ig = icon.getContext("2d");
    ig.imageSmoothingEnabled = false;
    ig.drawImage(TEX[item.id], 0, 0, 28, 28);
    wrap.appendChild(icon);
    
    if (item.count > 1) {
      const cnt = document.createElement("span");
      cnt.className = "slot-count";
      cnt.textContent = item.count;
      wrap.appendChild(cnt);
    }

    const itemDef = ITEMS[item.id];
    const maxDur = itemDef?.durability;
    if (maxDur !== undefined) {
      const curDur = item.durability !== undefined ? item.durability : maxDur;
      const pct = Math.max(0, Math.min(100, (curDur / maxDur) * 100));
      const durBar = document.createElement("div");
      durBar.className = "slot-durability";
      const durFill = document.createElement("div");
      durFill.className = "slot-durability-fill";
      durFill.style.width = pct + "%";
      if (pct < 30) durFill.style.backgroundColor = "#ff4444";
      durBar.appendChild(durFill);
      wrap.appendChild(durBar);
    }
  }
  return wrap;
}

function renderHotbar() {
  const hb = document.getElementById("hotbar");
  hb.innerHTML = "";
  for (let i = 0; i < 9; i++) {
    const el = document.createElement("div");
    el.className = "hotbar-slot" + (i === selectedSlot ? " selected" : "");
    el.innerHTML = `<span class="slot-num">${i + 1}</span>`;
    el.appendChild(makeSlotIcon(inv[i]));
    hb.appendChild(el);
  }
  const cur = inv[selectedSlot];
  document.getElementById("item-label").textContent = (cur && ITEMS[cur.id]) ? ITEMS[cur.id].name : "";
}

function giveItem(id, amount) {
  if (!id || !ITEMS[id]) return;
  const itemDef = ITEMS[id];
  const maxS = itemDef.stack || 64;
  
  if (itemDef.durability !== undefined) {
    for(let k=0; k<amount; k++) {
      for (let i = 0; i < 36; i++) {
        if (!inv[i]) {
          inv[i] = { id, count: 1, durability: itemDef.durability };
          break;
        }
      }
    }
    renderHotbar();
    if (invOpen) renderInventoryUI();
    saveGameState();
    return;
  }

  for (let i = 0; i < 36; i++) {
    if (inv[i] && inv[i].id === id && inv[i].count < maxS) {
      const add = Math.min(maxS - inv[i].count, amount);
      inv[i].count += add;
      amount -= add;
      if (amount <= 0) { renderHotbar(); if (invOpen) renderInventoryUI(); saveGameState(); return; }
    }
  }
  for (let i = 0; i < 36; i++) {
    if (!inv[i]) {
      const put = Math.min(maxS, amount);
      inv[i] = { id, count: put };
      amount -= put;
      if (amount <= 0) break;
    }
  }
  renderHotbar();
  if (invOpen) renderInventoryUI();
  saveGameState();
}

function countTotalItem(id) {
  let total = 0;
  inv.forEach(s => { if (s && s.id === id) total += s.count; });
  craftSlots.forEach(s => { if (s && s.id === id) total += s.count; });
  return total;
}

function consumeTotalItem(id, needed) {
  for (let i = 0; i < 36 && needed > 0; i++) {
    if (inv[i] && inv[i].id === id) {
      const take = Math.min(inv[i].count, needed);
      inv[i].count -= take;
      needed -= take;
      if (inv[i].count <= 0) inv[i] = null;
    }
  }
  for (let i = 0; i < 9 && needed > 0; i++) {
    if (craftSlots[i] && craftSlots[i].id === id) {
      const take = Math.min(craftSlots[i].count, needed);
      craftSlots[i].count -= take;
      needed -= take;
      if (craftSlots[i].count <= 0) craftSlots[i] = null;
    }
  }
}

function canCraftRecipe(r) {
  if (r.size === 3 && craftSize < 3) return false;
  for (const [idStr, reqCnt] of Object.entries(r.req)) {
    if (countTotalItem(parseInt(idStr)) < reqCnt) return false;
  }
  return true;
}

function matchManualCraftGrid() {
  const counts = {};
  craftSlots.forEach(s => { if (s) counts[s.id] = (counts[s.id] || 0) + s.count; });
  const keys = Object.keys(counts);
  if (keys.length === 0) return null;
  for (const r of RECIPES) {
    if (r.size === 3 && craftSize < 3) continue;
    const rKeys = Object.keys(r.req);
    if (rKeys.length !== keys.length) continue;
    let ok = true;
    for (const k of rKeys) {
      if ((counts[k] || 0) < r.req[k]) { ok = false; break; }
    }
    if (ok) return r;
  }
  return null;
}

function openInventory(size = 2) {
  craftSize = size;
  invOpen = true;
  document.getElementById("inv-overlay").style.display = "flex";
  document.getElementById("recipe-book-panel").style.display = bookOpen ? "flex" : "none";
  document.getElementById("craft-title").textContent = size === 3 ? "שולחן עבודה (3x3)" : "יצירה מהירה (2x2)";
  renderInventoryUI();
}

function closeInventory() {
  if (cursorItem) { giveItem(cursorItem.id, cursorItem.count); cursorItem = null; }
  for (let i = 0; i < 9; i++) {
    if (craftSlots[i]) { giveItem(craftSlots[i].id, craftSlots[i].count); craftSlots[i] = null; }
  }
  invOpen = false;
  document.getElementById("inv-overlay").style.display = "none";
  renderHotbar();
  renderStatusBars();
  saveGameState();
}

function syncChestToServer() {
  if (ws && ws.readyState === 1 && activeChestPos) {
    ws.send(JSON.stringify({ type: "update_chest", x: activeChestPos.x, y: activeChestPos.y, slots: chestSlots }));
  }
}

function closeChest() {
  if (cursorItem) { giveItem(cursorItem.id, cursorItem.count); cursorItem = null; }
  chestOpen = false;
  activeChestPos = null;
  document.getElementById("chest-overlay").style.display = "none";
  renderHotbar();
  saveGameState();
}

document.getElementById("close-chest-x").addEventListener("click", closeChest);

function quickTransferToArray(srcArr, idx, dstArr) {
  const item = srcArr[idx];
  if (!item) return;
  const maxS = ITEMS[item.id]?.stack || 64;
  if (ITEMS[item.id]?.durability === undefined) {
    for (let i = 0; i < dstArr.length && item.count > 0; i++) {
      if (dstArr[i] && dstArr[i].id === item.id && dstArr[i].count < maxS) {
        const add = Math.min(maxS - dstArr[i].count, item.count);
        dstArr[i].count += add;
        item.count -= add;
      }
    }
  }
  for (let i = 0; i < dstArr.length && item.count > 0; i++) {
    if (!dstArr[i]) {
      dstArr[i] = { id: item.id, count: item.count, durability: item.durability };
      item.count = 0;
      break;
    }
  }
  if (item.count <= 0) srcArr[idx] = null;
}

function handleChestSlotClick(arr, idx, e, isChestArr) {
  e.preventDefault();
  if (e.shiftKey && !cursorItem) {
    if (isChestArr) quickTransferToArray(chestSlots, idx, inv);
    else quickTransferToArray(inv, idx, chestSlots);
  } else {
    const isRight = e.button === 2;
    const cur = arr[idx];
    if (!cursorItem) {
      if (!cur) return;
      if (isRight && cur.count > 1) {
        const half = Math.ceil(cur.count / 2);
        cursorItem = { id: cur.id, count: half, durability: cur.durability };
        cur.count -= half;
      } else {
        cursorItem = cur;
        arr[idx] = null;
      }
    } else {
      if (!cur) {
        if (isRight) {
          arr[idx] = { id: cursorItem.id, count: 1, durability: cursorItem.durability };
          cursorItem.count--;
          if (cursorItem.count <= 0) cursorItem = null;
        } else {
          arr[idx] = cursorItem;
          cursorItem = null;
        }
      } else if (cur.id === cursorItem.id && cur.durability === cursorItem.durability && ITEMS[cur.id]?.durability === undefined) {
        const maxS = ITEMS[cur.id].stack || 64;
        const move = isRight ? 1 : Math.min(maxS - cur.count, cursorItem.count);
        cur.count += move;
        cursorItem.count -= move;
        if (cursorItem.count <= 0) cursorItem = null;
      } else {
        arr[idx] = cursorItem;
        cursorItem = cur;
      }
    }
  }
  renderChestUI();
  renderHotbar();
  saveGameState();
  syncChestToServer();
}

function renderChestUI() {
  const cg = document.getElementById("chest-slots-grid");
  cg.innerHTML = "";
  for (let i = 0; i < 27; i++) {
    const s = document.createElement("div");
    s.className = "inv-slot";
    s.appendChild(makeSlotIcon(chestSlots[i]));
    s.onmousedown = e => handleChestSlotClick(chestSlots, i, e, true);
    cg.appendChild(s);
  }
  const mg = document.getElementById("chest-main-inv-grid");
  mg.innerHTML = "";
  for (let i = 9; i < 36; i++) {
    const s = document.createElement("div");
    s.className = "inv-slot";
    s.appendChild(makeSlotIcon(inv[i]));
    s.onmousedown = e => handleChestSlotClick(inv, i, e, false);
    mg.appendChild(s);
  }
  const hg = document.getElementById("chest-hotbar-grid");
  hg.innerHTML = "";
  for (let i = 0; i < 9; i++) {
    const s = document.createElement("div");
    s.className = "inv-slot";
    s.appendChild(makeSlotIcon(inv[i]));
    s.onmousedown = e => handleChestSlotClick(inv, i, e, false);
    hg.appendChild(s);
  }
}

document.getElementById("toggle-book-btn").addEventListener("click", () => {
  bookOpen = !bookOpen;
  document.getElementById("recipe-book-panel").style.display = bookOpen ? "flex" : "none";
});

document.querySelectorAll(".rb-tab").forEach(btn => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".rb-tab").forEach(b => b.classList.remove("active"));
    btn.classList.add("active");
    bookCat = btn.dataset.cat;
    renderRecipeBook();
  });
});

function handleSlotClick(arr, idx, isRight, armorFilter = -1) {
  const cur = arr[idx];
  if (!cursorItem) {
    if (!cur) return;
    if (isRight && cur.count > 1) {
      const half = Math.ceil(cur.count / 2);
      cursorItem = { id: cur.id, count: half, durability: cur.durability };
      cur.count -= half;
    } else {
      cursorItem = cur;
      arr[idx] = null;
    }
  } else {
    if (armorFilter !== -1 && ITEMS[cursorItem.id]?.armorSlot !== armorFilter) return;
    if (!cur) {
      if (isRight) {
        arr[idx] = { id: cursorItem.id, count: 1, durability: cursorItem.durability };
        cursorItem.count--;
        if (cursorItem.count <= 0) cursorItem = null;
      } else {
        arr[idx] = cursorItem;
        cursorItem = null;
      }
    } else if (cur.id === cursorItem.id && cur.durability === cursorItem.durability) {
      const maxS = ITEMS[cur.id].stack || 64;
      const move = isRight ? 1 : Math.min(maxS - cur.count, cursorItem.count);
      cur.count += move;
      cursorItem.count -= move;
      if (cursorItem.count <= 0) cursorItem = null;
    } else {
      arr[idx] = cursorItem;
      cursorItem = cur;
    }
  }
  renderInventoryUI();
  renderHotbar();
  renderStatusBars();
  saveGameState();
}

function renderRecipeBook() {
  const grid = document.getElementById("rb-grid");
  if (!grid) return;
  grid.innerHTML = "";
  RECIPES.forEach(r => {
    if (bookCat !== "all" && r.cat !== bookCat) return;
    if (r.size === 3 && craftSize < 3) return;
    const ready = canCraftRecipe(r);
    const cell = document.createElement("div");
    cell.className = "rb-item" + (ready ? " craftable" : "");
    if (TEX[r.out]) {
      const c = document.createElement("canvas");
      c.width = 30; c.height = 30;
      const g = c.getContext("2d");
      g.imageSmoothingEnabled = false;
      g.drawImage(TEX[r.out], 0, 0, 30, 30);
      cell.appendChild(c);
    }
    cell.onmouseenter = () => {
      document.getElementById("rb-tooltip").innerHTML =
        `<b>${ITEMS[r.out].name}</b><br><span style="color:${ready ? '#ffea61' : '#ccc'}">${r.desc}</span>`;
    };
    cell.onclick = () => {
      if (canCraftRecipe(r)) {
        for (const [idStr, reqCnt] of Object.entries(r.req)) {
          consumeTotalItem(parseInt(idStr), reqCnt);
        }
        giveItem(r.out, r.count);
        renderInventoryUI();
      } else {
        document.getElementById("rb-tooltip").innerHTML =
          `<span style="color:#ff7b7b">חסרים חומרים או דורש שולחן עבודה 3x3:</span> ${r.desc}`;
      }
    };
    grid.appendChild(cell);
  });
}

function renderInventoryUI() {
  renderRecipeBook();

  const aWrap = document.getElementById("armor-slots");
  aWrap.innerHTML = "";
  const armorLabels = ["⛑️", "👕", "👖", "👢"];
  for (let i = 0; i < 4; i++) {
    const s = document.createElement("div");
    s.className = "inv-slot";
    if (armorSlots[i]) s.appendChild(makeSlotIcon(armorSlots[i]));
    else s.innerHTML = `<span style="opacity:0.35;font-size:18px;">${armorLabels[i]}</span>`;
    s.onmousedown = e => { e.preventDefault(); handleSlotClick(armorSlots, i, e.button === 2, i); };
    aWrap.appendChild(s);
  }

  const prev = document.getElementById("char-preview");
  const pg = prev.getContext("2d");
  pg.clearRect(0, 0, 112, 204);
  pg.imageSmoothingEnabled = false;
  drawCharacterOnCtx(pg, 56, 178, 1, selectedSkin, inv[selectedSlot]?.id || 0, 0, armorSlots.map(a => a ? a.id : 0), 1.75);

  const cg = document.getElementById("craft-grid");
  cg.className = craftSize === 3 ? "craft-grid-3x3" : "craft-grid-2x2";
  cg.innerHTML = "";
  const totalCraftSlots = craftSize * craftSize;
  for (let i = 0; i < totalCraftSlots; i++) {
    const s = document.createElement("div");
    s.className = "inv-slot";
    s.appendChild(makeSlotIcon(craftSlots[i]));
    s.onmousedown = e => { e.preventDefault(); handleSlotClick(craftSlots, i, e.button === 2); };
    cg.appendChild(s);
  }

  const outSlot = document.getElementById("craft-output");
  outSlot.innerHTML = "";
  const matched = matchManualCraftGrid();
  if (matched) {
    outSlot.appendChild(makeSlotIcon({ id: matched.out, count: matched.count }));
    outSlot.onmousedown = e => {
      e.preventDefault();
      for (const [idStr, reqCnt] of Object.entries(matched.req)) {
        consumeTotalItem(parseInt(idStr), reqCnt);
      }
      giveItem(matched.out, matched.count);
      renderInventoryUI();
    };
  } else {
    outSlot.onmousedown = null;
  }

  const mg = document.getElementById("main-inv-grid");
  mg.innerHTML = "";
  for (let i = 9; i < 36; i++) {
    const s = document.createElement("div");
    s.className = "inv-slot";
    s.appendChild(makeSlotIcon(inv[i]));
    s.onmousedown = e => { e.preventDefault(); handleSlotClick(inv, i, e.button === 2); };
    mg.appendChild(s);
  }

  const hg = document.getElementById("hotbar-inv-grid");
  hg.innerHTML = "";
  for (let i = 0; i < 9; i++) {
    const s = document.createElement("div");
    s.className = "inv-slot";
    s.appendChild(makeSlotIcon(inv[i]));
    s.onmousedown = e => { e.preventDefault(); handleSlotClick(inv, i, e.button === 2); };
    hg.appendChild(s);
  }
}

const keys = {};
let mouse = { x: 0, y: 0, left: false, right: false };
let mining = { bx: -1, by: -1, progress: 0 };

window.addEventListener("keydown", e => {
  const chatInput = document.getElementById("chat-input");
  if (document.activeElement === chatInput) {
    if (e.key === "Enter") {
      const txt = chatInput.value.trim();
      if (txt && ws && ws.readyState === 1) ws.send(JSON.stringify({ type: "chat", text: txt }));
      chatInput.value = "";
      chatInput.style.display = "none";
      chatInput.blur();
    } else if (e.key === "Escape") {
      chatInput.style.display = "none";
      chatInput.blur();
    }
    return;
  }

  if (e.code === "KeyE" && !invOpen && !chestOpen) {
    // Check if near a Bed (34)
    const px = Math.floor(me.x), py = Math.floor(me.y - 0.5);
    let nearBed = false;
    let bedX = px, bedY = py;
    for (let dy = -2; dy <= 2; dy++) {
      for (let dx = -2; dx <= 2; dx++) {
        if (world[py + dy]?.[px + dx] === 34) {
          nearBed = true;
          bedX = px + dx;
          bedY = py + dy;
          break;
        }
      }
    }
    if (nearBed) {
      e.preventDefault();
      me.spawnX = float(bedX) + 0.5 if false else (bedX + 0.5);
      me.spawnY = float(bedY) if false else (bedY);
      me.x = me.spawnX;
      me.y = me.spawnY;
      addChat("מיטה", "נקודת הספאון שלך עודכנה ליד המיטה!");
      return;
    }

    // Check if near a villager to open trade overlay directly via 'E' key
    for (const v of villagers) {
      if (Math.hypot(v.x - me.x, v.y - me.y) < 2.5) {
        e.preventDefault();
        document.getElementById("trade-overlay").style.display = "flex";
        return;
      }
    }
  }

  if (chestOpen && (e.code === "KeyE" || e.code === "Escape")) {
    e.preventDefault();
    closeChest();
    return;
  }
  if (e.code === "KeyE" || (e.code === "Escape" && invOpen)) {
    e.preventDefault();
    if (invOpen) closeInventory();
    else openInventory(2);
    return;
  }
  if (invOpen || chestOpen) return;

  if (e.code === "KeyT") {
    e.preventDefault();
    chatInput.style.display = "block";
    chatInput.focus();
    return;
  }
  if (e.code === "KeyR") {
    me.x = me.spawnX; me.y = me.spawnY;
    me.vx = 0; me.vy = 0; me.fallStartY = me.y;
    return;
  }
  if (e.code >= "Digit1" && e.code <= "Digit9") {
    selectedSlot = parseInt(e.code.replace("Digit", "")) - 1;
    renderHotbar();
  }
  keys[e.code] = true;
});

window.addEventListener("keyup", e => { keys[e.code] = false; });
window.addEventListener("wheel", e => {
  if (invOpen) return;
  selectedSlot = (selectedSlot + (e.deltaY > 0 ? 1 : 8)) % 9;
  renderHotbar();
});

const canvas = document.getElementById("game");
const ctx = canvas.getContext("2d");
function resize() { canvas.width = window.innerWidth; canvas.height = window.innerHeight; }
window.addEventListener("resize", resize);
resize();

canvas.addEventListener("mousemove", e => { mouse.x = e.clientX; mouse.y = e.clientY; });
canvas.addEventListener("mousedown", e => {
  if (!myId || invOpen || chestOpen) return;
  if (e.button === 0) {
    mouse.left = true;
    me.swing = 1.0;
    tryAttackTarget();
  }
  if (e.button === 2) {
    mouse.right = true;
    tryRightClickAction();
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
  // Allow walking through trees (logs and leaves)
  if ([4, 5, 32, 33, 64, 65, 66, 67, 68, 69].includes(id)) return false;
  return ITEMS[id]?.solid || false;
}

function hasLineOfSight(x1, y1, x2, y2) {
  const steps = Math.max(Math.abs(x2 - x1), Math.abs(y2 - y1)) * 2;
  if (steps === 0) return true;
  for (let i = 1; i < steps; i++) {
    const t = i / steps;
    const cx = Math.floor(x1 + (x2 - x1) * t);
    const cy = Math.floor(y1 + (y2 - y1) * t);
    if (isSolid(cx, cy)) {
      // Allow tree blocks or non-solid
      const id = world[cy]?.[cx] || 0;
      if (![4, 5, 32, 33, 64, 65, 66, 67, 68, 69].includes(id)) {
        return false;
      }
    }
  }
  return true;
}

function getTargetBlock() {
  const camX = me.x * TILE - canvas.width / 2;
  const camY = me.y * TILE - canvas.height / 2;
  const wx = (mouse.x + camX) / TILE;
  const wy = (mouse.y + camY) / TILE;
  const bx = Math.floor(wx);
  const by = Math.floor(wy);
  const dist = Math.hypot(bx + 0.5 - me.x, by + 0.5 - (me.y - 0.9));
  const los = hasLineOfSight(me.x, me.y - 1.0, bx + 0.5, by + 0.5);
  return { bx, by, wx, wy, inRange: dist <= 5.5 && los };
}

function tryAttackTarget() {
  const { wx, wy } = getTargetBlock();
  const curItem = inv[selectedSlot];
  const held = curItem ? ITEMS[curItem.id] : null;
  const dmg = held?.dmg || 2;

  for (const g of golems) {
    if (Math.hypot(g.x - wx, (g.y - 1.0) - wy) < 1.6 && Math.hypot(g.x - me.x, g.y - me.y) < 4.5 && hasLineOfSight(me.x, me.y - 1.0, g.x, g.y - 1.0)) {
      if (ws && ws.readyState === 1) ws.send(JSON.stringify({ type: "hit_golem", gid: g.id, dmg }));
      damageSelectedItem();
      return;
    }
  }

  for (const ent of entities) {
    if ((ent.dim || "overworld") !== currentDim) continue;
    if (currentDim === "overworld" && ent.hostile && worldTime < 0.65) continue;
    if (ent.hurt_cd > 0) continue;
    if (Math.hypot(ent.x - wx, (ent.y - 0.5) - wy) < 1.15 && Math.hypot(ent.x - me.x, ent.y - me.y) < 4.5 && hasLineOfSight(me.x, me.y - 1.0, ent.x, ent.y - 0.5)) {
      ent.hurt_cd = 0.45;
      if (ws && ws.readyState === 1) ws.send(JSON.stringify({ type: "hit_entity", eid: ent.id, dmg }));
      damageSelectedItem();
      return;
    }
  }
  for (const pid in players) {
    if (pid === myId) continue;
    const p = players[pid];
    if (Math.hypot(p.x - wx, (p.y - 0.9) - wy) < 1.1 && Math.hypot(p.x - me.x, p.y - me.y) < 4.5) {
      if (ws && ws.readyState === 1) ws.send(JSON.stringify({ type: "hit_player", target_id: pid, dmg }));
      damageSelectedItem();
      return;
    }
  }
}

function damageSelectedItem() {
  const cur = inv[selectedSlot];
  if (!cur) return;
  const itemDef = ITEMS[cur.id];
  if (itemDef?.durability !== undefined) {
    if (cur.durability === undefined) cur.durability = itemDef.durability;
    cur.durability -= 1;
    if (cur.durability <= 0) {
      inv[selectedSlot] = null;
      addChat("מערכת", `החפץ ${itemDef.name} שלך נשבר!`);
    }
    renderHotbar();
    saveGameState();
  }
}

function tryRightClickAction() {
  const { bx, by, inRange } = getTargetBlock();
  const cur = inv[selectedSlot];
  const curInfo = cur ? ITEMS[cur.id] : null;

  if (curInfo?.food && me.hunger < 20) {
    me.hunger = Math.min(20, me.hunger + curInfo.food);
    me.hp = Math.min(20, me.hp + 2);
    cur.count--;
    if (cur.count <= 0) inv[selectedSlot] = null;
    renderHotbar();
    renderStatusBars();
    saveGameState();
    return;
  }

  if (curInfo && curInfo.armorSlot !== undefined) {
    const slotIdx = curInfo.armorSlot;
    const prev = armorSlots[slotIdx];
    armorSlots[slotIdx] = cur;
    inv[selectedSlot] = prev;
    renderHotbar();
    renderStatusBars();
    saveGameState();
    return;
  }

  if (!inRange || bx < 0 || bx >= WORLD_W || by < 0 || by >= WORLD_H - 1) return;
  const targetBlock = world[by][bx];

  if (targetBlock === 17) {
    openInventory(3);
    return;
  }
  if (targetBlock === 27) {
    if (ws && ws.readyState === 1) ws.send(JSON.stringify({ type: "open_chest", x: bx, y: by }));
    return;
  }
  // Shears (158) on Sheep
  if (cur && cur.id === 158) {
    const { wx, wy } = getTargetBlock();
    for (const ent of entities) {
      if (ent.type === "sheep" && !ent.sheared && Math.hypot(ent.x - wx, (ent.y - 0.5) - wy) < 1.3 && Math.hypot(ent.x - me.x, ent.y - me.y) < 4.5) {
        ent.sheared = true;
        damageSelectedItem();
        me.swing = 1.0;
        if (ws && ws.readyState === 1) ws.send(JSON.stringify({ type: "shear_sheep", eid: ent.id }));
        return;
      }
    }
  }

  if (targetBlock === 18) {
    if (curInfo?.cookResult) {
      const cookedId = curInfo.cookResult;
      cur.count--;
      if (cur.count <= 0) inv[selectedSlot] = null;
      giveItem(cookedId, 1);
      me.swing = 1.0;
      addChat("תנור", `החפץ הותך/בושל בהצלחה בתנור ל-${ITEMS[cookedId]?.name}!`);
      return;
    } else {
      addChat("תנור", "החזק אוכל נא, חול, אבן משתלבת או אבן רגילה ולחץ ימני על התנור!");
      return;
    }
  }

  if (targetBlock === 19 || targetBlock === 20) {
    const newVal = targetBlock === 19 ? 20 : 19;
    world[by][bx] = newVal;
    if (ws && ws.readyState === 1) ws.send(JSON.stringify({ type: "block", x: bx, y: by, val: newVal }));
    return;
  }

  // Fence Gates toggle open/close (96<->97, 98<->99)
  if (targetBlock === 96 || targetBlock === 97 || targetBlock === 98 || targetBlock === 99) {
    const newVal = (targetBlock === 96) ? 97 : (targetBlock === 97) ? 96 : (targetBlock === 98) ? 99 : 98;
    world[by][bx] = newVal;
    if (ws && ws.readyState === 1) ws.send(JSON.stringify({ type: "block", x: bx, y: by, val: newVal }));
    return;
  }

  // Bow shooting
  if (cur && cur.id === 250) {
    let arrowSlot = -1;
    for (let i = 0; i < 36; i++) {
      if (inv[i] && inv[i].id === 152 && inv[i].count > 0) { arrowSlot = i; break; }
    }
    if (arrowSlot === -1) {
      addChat("קשת", "אין לך חצים בתיק! צור חץ מצור (גראבל) + מקל + נוצה.");
      return;
    }
    inv[arrowSlot].count--;
    if (inv[arrowSlot].count <= 0) inv[arrowSlot] = null;
    damageSelectedItem();
    renderHotbar();
    const { wx, wy } = getTargetBlock();
    const dx = wx - me.x, dy = wy - (me.y - 1.2);
    const len = Math.max(0.1, Math.hypot(dx, dy));
    projectiles.push({ type: "arrow", x: me.x, y: me.y - 1.2, vx: (dx / len) * 24, vy: (dy / len) * 24 - 2.0, life: 4.0 });
    me.swing = 1.0;
    return;
  }

  // Ender Pearl (156): Teleport instantly to where the mouse clicks!
  if (cur && cur.id === 156) {
    const { wx, wy } = getTargetBlock();
    me.x = wx;
    me.y = wy;
    me.vx = 0; me.vy = 0;
    cur.count--;
    if (cur.count <= 0) inv[selectedSlot] = null;
    renderHotbar();
    saveGameState();
    addChat("אנדר פרל", "השתגרת למיקום שהעכבר הסתכל עליו!");
    return;
  }

  // Eye of Ender (157): activate End Portal Frame or fly toward Stronghold
  if (cur && cur.id === 157) {
    if (inRange && targetBlock === 46) {
      world[by][bx] = 47;
      if (ws && ws.readyState === 1) ws.send(JSON.stringify({ type: "block", x: bx, y: by, val: 47 }));
      cur.count--;
      if (cur.count <= 0) inv[selectedSlot] = null;
      renderHotbar(); saveGameState();
      // Open End Portal between frames
      for (let fx = bx - 4; fx <= bx + 4; fx++) {
        if (fx >= 0 && fx < WORLD_W && world[by][fx] === 47 && fx !== bx) {
          const minX = Math.min(bx, fx) + 1, maxX = Math.max(bx, fx) - 1;
          for (let px = minX; px <= maxX; px++) {
            world[by][px] = 48;
            if (ws && ws.readyState === 1) ws.send(JSON.stringify({ type: "block", x: px, y: by, val: 48 }));
          }
          addChat("שער הסוף", "שער הדרקון נפתח!! קפוץ לתוך השער!");
        }
      }
      return;
    }
    const dirX = 270 > me.x ? 1 : -1;
    const dist = Math.round(Math.hypot(270 - me.x, 86 - me.y));
    projectiles.push({ type: "eye", x: me.x, y: me.y - 1.4, vx: dirX * 5.0, vy: -3.5, life: 2.5 });
    addChat("עין אנדר", `שער הדרקון נמצא ${dirX > 0 ? "ימינה" : "שמאלה"} בעומק האדמה (מרחק: ${dist} בלוקים, X=270, Y=44).`);
    return;
  }

  // Flint & Steel (153): ignite Nether Portal inside Obsidian frame
  if (cur && cur.id === 153 && inRange && targetBlock === 0) {
    let hasObsidianNear = false;
    for (let dy = -3; dy <= 3; dy++) {
      for (let dx = -2; dx <= 2; dx++) {
        if (world[by + dy]?.[bx + dx] === 38) hasObsidianNear = true;
      }
    }
    if (hasObsidianNear) {
      // Fill connected air interior bounded by obsidian (up to 3x4)
      for (let py = by - 2; py <= by + 2; py++) {
        for (let px = bx - 1; px <= bx + 1; px++) {
          if (world[py]?.[px] === 0) {
            const leftObs = world[py]?.[px - 1] === 38 || world[py]?.[px - 2] === 38;
            const rightObs = world[py]?.[px + 1] === 38 || world[py]?.[px + 2] === 38;
            const upObs = world[py - 1]?.[px] === 38 || world[py - 2]?.[px] === 38 || world[py - 3]?.[px] === 38;
            const downObs = world[py + 1]?.[px] === 38 || world[py + 2]?.[px] === 38 || world[py + 3]?.[px] === 38;
            if (leftObs && rightObs && upObs && downObs) {
              world[py][px] = 39;
              if (ws && ws.readyState === 1) ws.send(JSON.stringify({ type: "block", x: px, y: py, val: 39 }));
            }
          }
        }
      }
      damageSelectedItem();
      me.swing = 1.0;
      return;
    }
  }

  if (cur && cur.id === 122 && (targetBlock === 9 || targetBlock === 42)) {
    inv[selectedSlot] = { id: targetBlock === 9 ? 123 : 124, count: 1 };
    world[by][bx] = 0;
    if (ws && ws.readyState === 1) ws.send(JSON.stringify({ type: "block", x: bx, y: by, val: 0 }));
    renderHotbar();
    saveGameState();
    return;
  }
  if (cur && cur.id === 123 && (targetBlock === 0 || targetBlock === 21 || targetBlock === 42)) {
    inv[selectedSlot] = { id: 122, count: 1 };
    // Pouring water onto or next to Lava turns Lava into Obsidian (38)!
    let turnedObsidian = false;
    if (targetBlock === 42) {
      world[by][bx] = 38;
      if (ws && ws.readyState === 1) ws.send(JSON.stringify({ type: "block", x: bx, y: by, val: 38 }));
      turnedObsidian = true;
    } else {
      world[by][bx] = 9;
      if (ws && ws.readyState === 1) ws.send(JSON.stringify({ type: "block", x: bx, y: by, val: 9 }));
      for (const [dx, dy] of [[1,0],[-1,0],[0,1],[0,-1]]) {
        if (world[by + dy]?.[bx + dx] === 42) {
          world[by + dy][bx + dx] = 38;
          if (ws && ws.readyState === 1) ws.send(JSON.stringify({ type: "block", x: bx + dx, y: by + dy, val: 38 }));
          turnedObsidian = true;
        }
      }
    }
    if (turnedObsidian) addChat("אובסידיאן", "מים פגעו בלבה ונוצר אובסידיאן! בנה מסגרת והדלק עם מצית.");
    renderHotbar();
    saveGameState();
    return;
  }
  if (cur && cur.id === 124 && (targetBlock === 0 || targetBlock === 21 || targetBlock === 9)) {
    inv[selectedSlot] = { id: 122, count: 1 };
    if (targetBlock === 9) {
      world[by][bx] = 38;
      if (ws && ws.readyState === 1) ws.send(JSON.stringify({ type: "block", x: bx, y: by, val: 38 }));
    } else {
      world[by][bx] = 42;
      if (ws && ws.readyState === 1) ws.send(JSON.stringify({ type: "block", x: bx, y: by, val: 42 }));
      for (const [dx, dy] of [[1,0],[-1,0],[0,1],[0,-1]]) {
        if (world[by + dy]?.[bx + dx] === 9) {
          world[by][bx] = 38;
          if (ws && ws.readyState === 1) ws.send(JSON.stringify({ type: "block", x: bx, y: by, val: 38 }));
        }
      }
    }
    renderHotbar();
    saveGameState();
    return;
  }

  if (curInfo?.toolType === "hoe" && (targetBlock === 1 || targetBlock === 2) && world[by - 1]?.[bx] === 0) {
    world[by][bx] = 22;
    me.swing = 1.0;
    damageSelectedItem();
    if (ws && ws.readyState === 1) ws.send(JSON.stringify({ type: "block", x: bx, y: by, val: 22 }));
    return;
  }

  if (cur && cur.id === 120 && (targetBlock === 22 || targetBlock === 23) && world[by - 1]?.[bx] === 0) {
    world[by - 1][bx] = 24;
    cur.count--;
    if (cur.count <= 0) inv[selectedSlot] = null;
    me.swing = 1.0;
    renderHotbar();
    saveGameState();
    if (ws && ws.readyState === 1) ws.send(JSON.stringify({ type: "block", x: bx, y: by - 1, val: 24 }));
    return;
  }

  if (cur && curInfo?.block && (targetBlock === 0 || targetBlock === 9 || targetBlock === 21)) {
    const hasAdjacentBlock = [[1,0],[-1,0],[0,1],[0,-1]].some(([dx, dy]) => {
      const nx = bx + dx, ny = by + dy;
      if (nx < 0 || nx >= WORLD_W || ny < 0 || ny >= WORLD_H) return false;
      const nb = world[ny][nx];
      return nb !== 0 && nb !== 9 && nb !== 21;
    });
    if (!hasAdjacentBlock) return;
    if (curInfo.solid) {
      const px1 = me.x - me.w / 2, px2 = me.x + me.w / 2;
      const py1 = me.y - me.h, py2 = me.y;
      if (bx + 1 > px1 && bx < px2 && by + 1 > py1 && by < py2) return;
    }
    world[by][bx] = cur.id;
    me.swing = 1.0;
    if (ws && ws.readyState === 1) ws.send(JSON.stringify({ type: "block", x: bx, y: by, val: cur.id }));
    cur.count--;
    if (cur.count <= 0) inv[selectedSlot] = null;
    renderHotbar();
    saveGameState();
  }
}

document.getElementById("close-trade-x").addEventListener("click", () => {
  document.getElementById("trade-overlay").style.display = "none";
});
document.getElementById("trade-result-slot").addEventListener("click", () => {
  let hasWheat = false;
  for (let i = 0; i < 36; i++) {
    if (inv[i] && inv[i].id === 121 && inv[i].count >= 3) {
      inv[i].count -= 3;
      if (inv[i].count <= 0) inv[i] = null;
      hasWheat = true;
      break;
    }
  }
  if (hasWheat) {
    if (ws && ws.readyState === 1) ws.send(JSON.stringify({ type: "trade_villager", vtype: "librarian" }));
  } else {
    addChat("כפרי", "אין לך מספיק חיטה (דרוש 3 חיטים) לבצע את העסקה!");
    document.getElementById("trade-overlay").style.display = "none";
  }
});

let lastNetSend = 0;
function update(dt) {
  if (!myId || !world.length) return;
  worldTime = (worldTime + dt * 0.0017) % 1;
  if (portalCooldown > 0) portalCooldown = Math.max(0, portalCooldown - dt);

  // Check if player is standing in a Portal (39=Nether, 48=End) or Lava (42)
  const pbx = Math.floor(me.x), pby = Math.floor(me.y - 0.5);
  const standBlock = world[pby]?.[pbx] || 0;
  if (portalCooldown <= 0 && (standBlock === 39 || standBlock === 48)) {
    portalCooldown = 3.0;
    if (ws && ws.readyState === 1) {
      ws.send(JSON.stringify({ type: "enter_portal", portal: standBlock === 39 ? "nether" : "end" }));
    }
  }
  if (standBlock === 42 && Math.random() < dt * 2.5) {
    takeDamage(2);
  }

  // Update arrows & Eye of Ender projectiles
  for (let i = projectiles.length - 1; i >= 0; i--) {
    const pr = projectiles[i];
    pr.life -= dt;
    if (pr.type === "arrow") {
      pr.vy += 18 * dt;
      pr.x += pr.vx * dt;
      pr.y += pr.vy * dt;
      // Hit End Crystals
      let hit = false;
      if (currentDim === "end") {
        for (const c of endCrystals) {
          if (c.alive && Math.hypot(c.x - pr.x, (c.y - 0.5) - pr.y) < 1.2) {
            c.alive = false;
            if (ws && ws.readyState === 1) ws.send(JSON.stringify({ type: "hit_crystal", cid: c.id }));
            hit = true; break;
          }
        }
        if (!hit && enderDragon && enderDragon.alive && Math.hypot(enderDragon.x - pr.x, enderDragon.y - pr.y) < 3.2) {
          if (ws && ws.readyState === 1) ws.send(JSON.stringify({ type: "hit_dragon", dmg: 12 }));
          hit = true;
        }
      }
      if (!hit) {
        for (const ent of entities) {
          if ((ent.dim || "overworld") !== currentDim) continue;
          if (currentDim === "overworld" && ent.hostile && worldTime < 0.65) continue;
          if (Math.hypot(ent.x - pr.x, (ent.y - 0.7) - pr.y) < 1.1) {
            if (ws && ws.readyState === 1) ws.send(JSON.stringify({ type: "hit_entity", eid: ent.id, dmg: 7 }));
            hit = true; break;
          }
        }
      }
      if (hit || isSolid(Math.floor(pr.x), Math.floor(pr.y)) || pr.life <= 0) {
        projectiles.splice(i, 1);
      }
    } else {
      pr.x += pr.vx * dt;
      pr.y += pr.vy * dt;
      if (pr.life <= 0) projectiles.splice(i, 1);
    }
  }

  me.hungerTick += dt;
  if (me.hungerTick > 25) {
    me.hungerTick = 0;
    if (me.hunger > 0) {
      me.hunger--;
    } else if (me.hp > 2) {
      takeDamage(1);
    }
    if (me.hunger >= 20 && me.hp < 20) {
      me.hp = Math.min(20, me.hp + 1);
    }
    renderStatusBars();
  }

  const speed = 6.2;
  let move = 0;
  if (!invOpen) {
    if (keys["KeyA"] || keys["ArrowLeft"]) move -= 1;
    if (keys["KeyD"] || keys["ArrowRight"]) move += 1;
  }
  me.vx = move * speed;
  if (move !== 0) me.dir = move;

  const feetBlock = world[Math.floor(me.y - 0.2)]?.[Math.floor(me.x)] || 0;
  const bodyBlock = world[Math.floor(me.y - 1.0)]?.[Math.floor(me.x)] || 0;
  const inWater = feetBlock === 9;
  const onLadder = feetBlock === 51 || bodyBlock === 51;
  const inCobweb = feetBlock === 149 || bodyBlock === 149;

  if (inCobweb) {
    me.vx *= 0.35;
  }

  if (!invOpen && (keys["KeyW"] || keys["ArrowUp"] || keys["Space"])) {
    if (onLadder) {
      me.vy = -5.2;
      me.fallStartY = me.y;
    } else if (inWater) {
      me.vy = -4.5;
      me.fallStartY = me.y;
    } else if (me.onGround) {
      me.vy = -10.8;
      me.onGround = false;
    }
  } else if (onLadder && !invOpen && (keys["KeyS"] || keys["ArrowDown"])) {
    me.vy = 4.5;
    me.fallStartY = me.y;
  }

  if (onLadder) {
    if (!(keys["KeyW"] || keys["ArrowUp"] || keys["Space"] || keys["KeyS"] || keys["ArrowDown"])) {
      me.vy = 0;
    }
    me.fallStartY = me.y;
  } else {
    me.vy += (inWater ? 12 : (inCobweb ? 5 : 28)) * dt;
  }
  if (inWater && me.vy > 3.5) me.vy = 3.5;
  if (inCobweb && me.vy > 1.8) me.vy = 1.8;
  if (me.vy > 24) me.vy = 24;

  if (inWater || onLadder || inCobweb) {
    me.fallStartY = me.y;
  } else if (!me.onGround && me.vy > 0 && me.fallStartY === null) {
    me.fallStartY = me.y;
  }

  me.x += me.vx * dt;
  resolveCollisionX();

  const wasOnGround = me.onGround;
  me.y += me.vy * dt;
  me.onGround = false;
  resolveCollisionY();

  if (!wasOnGround && me.onGround && !inWater && me.fallStartY !== null) {
    const fallenBlocks = me.y - me.fallStartY;
    if (fallenBlocks >= 3.85) {
      const dmg = Math.floor(fallenBlocks - 3);
      if (dmg > 0) takeDamage(dmg);
    }
    me.fallStartY = null;
  } else if (me.onGround) {
    me.fallStartY = null;
  }

  if (mouse.left && !invOpen) {
    me.swing = Math.max(me.swing, 0.8);
    const { bx, by, inRange } = getTargetBlock();
    const id = world[by]?.[bx] || 0;
    const bInfo = ITEMS[id];
    if (inRange && id !== 0 && id !== 9 && id !== 14) {
      if (id === 30) {
        const curItem = inv[selectedSlot];
        const held = curItem ? ITEMS[curItem.id] : null;
        const myTier = (held && held.toolType === "pickaxe") ? (held.tier || 0) : 0;
        if (myTier < 4) {
          addChat("מערכת", "דרוש מכוש ברזל (Iron Pickaxe) או גבוה יותר כדי לחצוב אמרלד!");
          mouse.left = false;
          mining.progress = 0;
          return;
        }
      }

      if (mining.bx !== bx || mining.by !== by) {
        mining.bx = bx; mining.by = by; mining.progress = 0;
      }
      const curItem = inv[selectedSlot];
      const held = curItem ? ITEMS[curItem.id] : null;
      let speedMult = 1.0;
      if (held && bInfo.tool && held.toolType === bInfo.tool) {
        speedMult = held.speed || 2.0;
      }
      mining.progress += (dt * speedMult) / (bInfo.hard || 0.7);
      if (mining.progress >= 1) {
        world[by][bx] = 0;
        if (ws && ws.readyState === 1) ws.send(JSON.stringify({ type: "block", x: bx, y: by, val: 0 }));

        const reqTier = bInfo.minTier || 0;
        const myTier = (held && held.toolType === bInfo.tool) ? (held.tier || 0) : 0;
        if (myTier >= reqTier) {
          if (bInfo.chanceDrop) {
            if (Math.random() < bInfo.chanceDrop.chance) giveItem(bInfo.chanceDrop.id, 1);
          } else {
            giveItem(bInfo.drop || id, 1);
            if (bInfo.bonusSeed) giveItem(120, randomInt(1, 2));
          }
        }
        damageSelectedItem();
        mining.progress = 0;
      }
    } else {
      mining.progress = 0;
    }
  }

  if (me.swing > 0) me.swing = Math.max(0, me.swing - dt * 4);
  document.getElementById("coords").textContent = `${Math.floor(me.x)}, ${WORLD_H - Math.floor(me.y)}`;
  document.getElementById("time-label").textContent = worldTime < 0.65 ? "יום" : "לילה";

  const now = performance.now();
  if (ws && ws.readyState === 1 && now - lastNetSend > 45) {
    lastNetSend = now;
    ws.send(JSON.stringify({
      type: "move",
      x: me.x, y: me.y, dir: me.dir,
      held: inv[selectedSlot]?.id || 0,
      swing: me.swing, hp: me.hp,
      armor: armorSlots.map(a => a ? a.id : 0)
    }));
  }
}

function randomInt(a, b) { return Math.floor(Math.random() * (b - a + 1)) + a; }

function resolveCollisionX() {
  const hw = me.w / 2;
  const top = Math.floor(me.y - me.h + 0.05);
  const bot = Math.floor(me.y - 0.05);
  if (me.vx > 0) {
    const right = Math.floor(me.x + hw);
    const botId = world[bot]?.[right] || 0;
    const isStepBlock = (botId >= 71 && botId <= 90);
    if (isStepBlock && me.onGround && !isSolid(right, bot - 1) && !isSolid(right, top - 1)) {
      me.y = bot;
      return;
    }
    for (let y = top; y <= bot; y++) {
      if (isSolid(right, y)) { me.x = right - hw; me.vx = 0; break; }
    }
  } else if (me.vx < 0) {
    const left = Math.floor(me.x - hw);
    const botId = world[bot]?.[left] || 0;
    const isStepBlock = (botId >= 71 && botId <= 90);
    if (isStepBlock && me.onGround && !isSolid(left, bot - 1) && !isSolid(left, top - 1)) {
      me.y = bot;
      return;
    }
    for (let y = top; y <= bot; y++) {
      if (isSolid(left, y)) { me.x = left + 1 + hw; me.vx = 0; break; }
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
      if (isSolid(x, bot)) { me.y = bot; me.vy = 0; me.onGround = true; break; }
    }
  } else if (me.vy < 0) {
    const top = Math.floor(me.y - me.h);
    for (let x = left; x <= right; x++) {
      if (isSolid(x, top)) { me.y = top + 1 + me.h; me.vy = 0; me.onGround = true; break; }
    }
  }
}

function getArmorColor(id) {
  if (!id) return null;
  if (id >= 320) return "#4ee8e0";
  if (id >= 310) return "#e0e0e0";
  if (id >= 300) return "#d66936";
  return null;
}

function drawCharacterOnCtx(g, px, py, dir, skin, held, swing, armorArr, scale = 1, walkPhase = 0, name = null) {
  const palettes = [
    { hair: "#3b2716", skin: "#e0aa84", shirt: "#00a8a8", pants: "#3b449b" },
    { hair: "#d4792a", skin: "#f2c19d", shirt: "#5da632", pants: "#5c422c" },
    { hair: "#555555", skin: "#d9a37c", shirt: "#8c969e", pants: "#464d54" }
  ];
  const pal = palettes[(skin || 0) % palettes.length];
  const [helmId, chestId, legsId, bootsId] = armorArr || [0,0,0,0];

  g.save();
  g.translate(px, py);
  g.scale(scale, scale);

  if (name) {
    g.font = "bold 13px 'Courier New', monospace";
    g.textAlign = "center";
    const tagW = g.measureText(name).width + 10;
    g.fillStyle = "rgba(0,0,0,0.45)";
    g.fillRect(-tagW / 2, -88, tagW, 18);
    g.fillStyle = "#fff";
    g.fillText(name, 0, -75);
  }

  g.scale(dir || 1, 1);
  const legSwing = Math.sin(walkPhase) * 0.45;
  const armSwing = -legSwing + (swing ? Math.sin(swing * Math.PI) * 1.3 : 0);

  g.save(); g.translate(0, -26); g.rotate(-legSwing);
  g.fillStyle = getArmorColor(legsId) || "#2b3275";
  g.fillRect(-5, 0, 10, 26);
  if (bootsId) { g.fillStyle = getArmorColor(bootsId); g.fillRect(-5, 19, 10, 7); }
  g.restore();

  g.save(); g.translate(0, -26); g.rotate(legSwing);
  g.fillStyle = getArmorColor(legsId) || pal.pants;
  g.fillRect(-5, 0, 10, 26);
  if (bootsId) { g.fillStyle = getArmorColor(bootsId); g.fillRect(-5, 19, 10, 7); }
  g.restore();

  g.fillStyle = getArmorColor(chestId) || pal.shirt;
  g.fillRect(-6, -50, 12, 24);

  g.fillStyle = pal.skin;
  g.fillRect(-9, -68, 18, 18);
  g.fillStyle = pal.hair;
  g.fillRect(-9, -68, 18, 5);
  g.fillRect(-9, -63, 4, 5);
  g.fillStyle = "#fff"; g.fillRect(3, -61, 4, 3);
  g.fillStyle = "#3f2a75"; g.fillRect(5, -61, 2, 3);

  if (helmId) {
    g.fillStyle = getArmorColor(helmId);
    g.fillRect(-10, -70, 20, 7);
    g.fillRect(-10, -63, 6, 13);
  }

  g.save(); g.translate(0, -47); g.rotate(armSwing);
  g.fillStyle = getArmorColor(chestId) || pal.shirt;
  g.fillRect(-4, 0, 8, 8);
  g.fillStyle = pal.skin;
  g.fillRect(-4, 8, 8, 14);
  if (held && TEX[held]) {
    g.drawImage(TEX[held], 2, 12, 16, 16);
  }
  g.restore();
  g.restore();
}

function drawAnimal(ent) {
  const px = ent.x * TILE;
  const py = ent.y * TILE;
  ctx.save();
  ctx.translate(px, py);
  ctx.scale(ent.dir || 1, 1);

  if (ent.type === "sheep") {
    ctx.fillStyle = ent.sheared ? "#d9b39c" : "#f2f2f2";
    ctx.fillRect(-16, -24, 32, ent.sheared ? 12 : 16);
    ctx.fillStyle = "#d9b39c"; ctx.fillRect(12, -26, 10, 10);
    ctx.fillStyle = "#555"; ctx.fillRect(-12, -8, 5, 8); ctx.fillRect(8, -8, 5, 8);
  } else if (ent.type === "cow") {
    ctx.fillStyle = "#4a3525"; ctx.fillRect(-18, -26, 36, 18);
    ctx.fillStyle = "#e8e8e8"; ctx.fillRect(-10, -24, 10, 8); ctx.fillRect(4, -18, 9, 8);
    ctx.fillStyle = "#3b291c"; ctx.fillRect(14, -28, 11, 11);
    ctx.fillStyle = "#2b1d14"; ctx.fillRect(-14, -8, 6, 8); ctx.fillRect(10, -8, 6, 8);
  } else if (ent.type === "pig") {
    ctx.fillStyle = "#f29cb7"; ctx.fillRect(-15, -20, 30, 14);
    ctx.fillRect(11, -22, 10, 10);
    ctx.fillStyle = "#d97795"; ctx.fillRect(19, -18, 4, 5);
    ctx.fillRect(-12, -6, 5, 6); ctx.fillRect(8, -6, 5, 6);
  } else if (ent.type === "chicken") {
    ctx.fillStyle = "#ffffff"; ctx.fillRect(-8, -14, 16, 10);
    ctx.fillRect(5, -20, 7, 8);
    ctx.fillStyle = "#f2a922"; ctx.fillRect(12, -17, 4, 3);
    ctx.fillStyle = "#d92626"; ctx.fillRect(10, -14, 2, 3);
    ctx.fillStyle = "#f2a922"; ctx.fillRect(-3, -4, 2, 4); ctx.fillRect(3, -4, 2, 4);
  } else if (ent.type === "horse") {
    ctx.fillStyle = "#8a522a"; ctx.fillRect(-20, -32, 40, 18);
    ctx.fillRect(14, -44, 10, 18);
    ctx.fillRect(16, -46, 14, 9);
    ctx.fillStyle = "#26170c"; ctx.fillRect(12, -44, 3, 14);
    ctx.fillStyle = "#5c3519"; ctx.fillRect(-16, -14, 6, 14); ctx.fillRect(12, -14, 6, 14);
  }

  else if (ent.type === "zombie") {
    ctx.fillStyle = "#2b3d8f"; ctx.fillRect(-5, -26, 10, 26);
    ctx.fillStyle = "#009999"; ctx.fillRect(-6, -50, 12, 24);
    ctx.fillStyle = "#528c3e"; ctx.fillRect(-9, -68, 18, 18);
    ctx.fillStyle = "#111"; ctx.fillRect(3, -61, 4, 3);
    ctx.fillStyle = "#528c3e"; ctx.fillRect(2, -47, 16, 7);
  } else if (ent.type === "skeleton") {
    ctx.fillStyle = "#d9d9d9"; ctx.fillRect(-4, -26, 8, 26);
    ctx.fillRect(-5, -50, 10, 24);
    ctx.fillRect(-8, -68, 16, 18);
    ctx.fillStyle = "#222"; ctx.fillRect(2, -61, 4, 3); ctx.fillRect(2, -55, 5, 2);
  } else if (ent.type === "spider") {
    ctx.fillStyle = "#1f1d24"; ctx.fillRect(-16, -18, 32, 12);
    ctx.fillRect(10, -20, 10, 10);
    ctx.fillStyle = "#e61919"; ctx.fillRect(16, -17, 3, 3);
    ctx.fillStyle = "#121014"; [-14,-6,2,10].forEach(lx => ctx.fillRect(lx, -6, 3, 6));
  } else if (ent.type === "enderman") {
    ctx.fillStyle = "#141418"; ctx.fillRect(-4, -44, 8, 44);
    ctx.fillRect(-6, -74, 12, 30);
    ctx.fillRect(-8, -92, 16, 18);
    ctx.fillRect(2, -72, 5, 36);
    ctx.fillStyle = "#e66bff"; ctx.fillRect(2, -85, 5, 3);
  } else if (ent.type === "blaze") {
    ctx.fillStyle = "#ffaa00"; ctx.fillRect(-8, -44, 16, 16);
    ctx.fillStyle = "#442200"; ctx.fillRect(2, -39, 4, 3);
    ctx.fillStyle = "#ffdd33";
    ctx.fillRect(-16, -40, 4, 14); ctx.fillRect(12, -36, 4, 14);
    ctx.fillRect(-4, -24, 4, 14);
  } else if (ent.type === "strider") {
    ctx.fillStyle = "#b83535"; ctx.fillRect(-14, -30, 28, 18);
    ctx.fillStyle = "#4d3838"; ctx.fillRect(-10, -12, 5, 12); ctx.fillRect(5, -12, 5, 12);
    ctx.fillStyle = "#fff"; ctx.fillRect(-17, -28, 3, 10); ctx.fillRect(14, -28, 3, 10);
    ctx.fillStyle = "#111"; ctx.fillRect(6, -24, 3, 3);
  }

  if (ent.hurt_cd > 0) {
    ctx.fillStyle = "rgba(255, 40, 40, 0.45)";
    ctx.fillRect(-20, -92, 42, 92);
  }
  ctx.restore();
}

function getCaveWallTexture(x, y) {
  const h = (x * 374761393 + y * 668265263) ^ (x * y);
  const mod = Math.abs(h) % 29;
  if (mod === 0 || mod === 1) return BG_COAL;
  if (mod === 2 && y < 78) return BG_MOSS;
  if (mod === 3 && y > 85) return BG_CRYSTAL;
  return BG_STONE;
}

function render() {
  if (!myId || !world.length) { requestAnimationFrame(render); return; }
  ctx.imageSmoothingEnabled = false;

  const isNight = worldTime >= 0.65;
  if (currentDim === "nether") {
    ctx.fillStyle = "#194d4d";
    ctx.fillRect(0, 0, canvas.width, canvas.height);
  } else if (currentDim === "end") {
    ctx.fillStyle = "#080412";
    ctx.fillRect(0, 0, canvas.width, canvas.height);
  } else {
    ctx.fillStyle = isNight ? "#0d1426" : "#78a7ff";
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    const celRatio = isNight ? (worldTime - 0.65) / 0.35 : worldTime / 0.65;
    const celX = canvas.width * (0.1 + celRatio * 0.8);
    const celY = 85 + Math.abs(0.5 - celRatio) * 180;
    ctx.fillStyle = isNight ? "#e6eeff" : "#fff48f";
    ctx.fillRect(celX, celY, 44, 44);
  }

  const camX = Math.floor(me.x * TILE - canvas.width / 2);
  const camY = Math.floor(me.y * TILE - canvas.height / 2);

  ctx.save();
  ctx.translate(-camX, -camY);

  const startX = Math.max(0, Math.floor(camX / TILE) - 1);
  const endX = Math.min(WORLD_W - 1, Math.ceil((camX + canvas.width) / TILE) + 1);
  const startY = Math.max(0, Math.floor(camY / TILE) - 1);
  const endY = Math.min(WORLD_H - 1, Math.ceil((camY + canvas.height) / TILE) + 1);

  // Render Village House background walls & windows FIRST so beds, torches, chests, etc. are visible on top!
  if (currentDim === "overworld") villageHouses.forEach(h => {
    const x0 = (h.x - 3) * TILE;
    const y0 = (h.y - 4) * TILE;
    const w = 7 * TILE;
    const hh = 4 * TILE;
    if (x0 + w < camX || x0 > camX + canvas.width) return;

    // Warm shaded cobblestone + plank interior back wall
    ctx.fillStyle = "#6e5638";
    ctx.fillRect(x0, y0, w, TILE);
    ctx.fillStyle = "#5b5b5b";
    ctx.fillRect(x0, y0 + TILE, w, 3 * TILE);
    ctx.fillStyle = "rgba(0,0,0,0.28)";
    ctx.fillRect(x0, y0, w, hh);

    // 3-wide glass window in the center (matching reference house)
    const winX = (h.x - 1) * TILE;
    const winY = (h.y - 3) * TILE + 6;
    const winW = 3 * TILE;
    const winH = 2 * TILE - 12;
    ctx.fillStyle = "#a8ecff";
    ctx.fillRect(winX, winY, winW, winH);
    ctx.strokeStyle = "#4d3922";
    ctx.lineWidth = 3;
    ctx.strokeRect(winX, winY, winW, winH);
    ctx.fillStyle = "rgba(255,255,255,0.45)";
    ctx.fillRect(winX + 6, winY + 6, 10, 4);
    ctx.fillRect(winX + TILE + 8, winY + 12, 8, 4);
  });

  for (let y = startY; y <= endY; y++) {
    for (let x = startX; x <= endX; x++) {
      const id = world[y][x];
      const surfY = heights[x] ?? 46;

      if (y > surfY + 2 && (id === 0 || id === 16 || id === 20 || id === 21 || id === 24 || id === 25 || id === 26)) {
        ctx.drawImage(getCaveWallTexture(x, y), x * TILE, y * TILE, TILE, TILE);
      }

      if (id !== 0 && TEX[id]) {
        ctx.drawImage(TEX[id], x * TILE, y * TILE, TILE, TILE);
      }

      if (id !== 16 && id !== 9) {
        let dark = isNight ? 0.38 : 0;
        if (y > surfY + 6) dark = Math.max(dark, Math.min(0.68, (y - (surfY + 6)) * 0.015));
        if (dark > 0) {
          ctx.fillStyle = `rgba(0,0,0,${dark})`;
          ctx.fillRect(x * TILE, y * TILE, TILE, TILE);
        }
      }
    }
  }

  entities.filter(e => (e.dim || "overworld") === currentDim && !(currentDim === "overworld" && e.hostile && worldTime < 0.65)).forEach(drawAnimal);

  // Render End Crystals, Dragon Healing Beams, and Ender Dragon in The End
  if (currentDim === "end") {
    const pulse = Math.sin(performance.now() * 0.006) * 4;
    endCrystals.forEach(c => {
      if (!c.alive) return;
      const cx = c.x * TILE, cy = c.y * TILE + pulse;
      if (enderDragon && enderDragon.alive) {
        ctx.strokeStyle = "rgba(205, 65, 255, 0.65)";
        ctx.lineWidth = 4;
        ctx.beginPath();
        ctx.moveTo(cx, cy - 16);
        ctx.lineTo(enderDragon.x * TILE, enderDragon.y * TILE);
        ctx.stroke();
      }
      ctx.fillStyle = "#d44dff";
      ctx.fillRect(cx - 12, cy - 28, 24, 24);
      ctx.fillStyle = "#ffb8ff";
      ctx.fillRect(cx - 6, cy - 22, 12, 12);
    });

    if (enderDragon && enderDragon.alive) {
      const dx = enderDragon.x * TILE, dy = enderDragon.y * TILE;
      const flap = Math.sin(performance.now() * 0.012) * 26;
      ctx.save();
      ctx.translate(dx, dy);
      ctx.scale(enderDragon.dir || 1, 1);
      // Wings
      ctx.fillStyle = "#222228";
      ctx.beginPath();
      ctx.moveTo(-10, -10);
      ctx.lineTo(-48, -42 + flap);
      ctx.lineTo(10, -16);
      ctx.closePath();
      ctx.fill();
      // Body & Tail
      ctx.fillStyle = "#16161b";
      ctx.fillRect(-34, -14, 68, 26);
      ctx.fillRect(-70, -6, 36, 10);
      // Head & Purple Eyes
      ctx.fillRect(32, -22, 26, 20);
      ctx.fillStyle = "#e040fb";
      ctx.fillRect(46, -16, 6, 4);
      if (enderDragon.hurt_cd > 0) {
        ctx.fillStyle = "rgba(255,50,50,0.45)";
        ctx.fillRect(-40, -30, 100, 50);
      }
      ctx.restore();
    }
  }

  // Render Arrows & Eye of Ender projectiles
  projectiles.forEach(pr => {
    const px = pr.x * TILE, py = pr.y * TILE;
    if (pr.type === "arrow") {
      ctx.fillStyle = "#7a5832";
      ctx.fillRect(px - 6, py - 2, 12, 3);
      ctx.fillStyle = "#eee";
      ctx.fillRect(px - 8, py - 3, 3, 5);
    } else {
      ctx.fillStyle = "#2bd9b9";
      ctx.fillRect(px - 6, py - 6, 12, 12);
      ctx.fillStyle = "#a8ff78";
      ctx.fillRect(px - 2, py - 4, 4, 8);
    }
  });

  const mobAnimT = performance.now() * 0.01;

  // Render Villagers (Player height: 68px, detailed face with unibrow, green eyes, big nose, crossed arms, profession hat)
  if (currentDim === "overworld") villagers.forEach(v => {
    const vx = v.x * TILE;
    const vy = v.y * TILE;
    const moving = Math.abs(v.vx || 0) > 0.05;
    const legSwing = moving ? Math.sin(mobAnimT) * 0.25 : 0;

    let robeCol = "#6b4832";
    let trimCol = "#4a3020";
    let apronCol = null;
    if (v.profession === "farmer") { robeCol = "#6e4e34"; trimCol = "#b8925a"; }
    else if (v.profession === "weaponsmith") { robeCol = "#524136"; trimCol = "#2e2e2e"; apronCol = "#333333"; }
    else if (v.profession === "butcher") { robeCol = "#6b4832"; trimCol = "#3d281c"; apronCol = "#ececec"; }

    ctx.save();
    ctx.translate(vx, vy);
    ctx.scale(v.dir || 1, 1);

    // Legs (0 to -26, same height as player)
    ctx.save(); ctx.translate(0, -26); ctx.rotate(-legSwing);
    ctx.fillStyle = trimCol;
    ctx.fillRect(-5, 0, 10, 26);
    ctx.restore();

    ctx.save(); ctx.translate(0, -26); ctx.rotate(legSwing);
    ctx.fillStyle = robeCol;
    ctx.fillRect(-5, 0, 10, 26);
    ctx.restore();

    // Torso / Robe (-50 to -26)
    ctx.fillStyle = robeCol;
    ctx.fillRect(-7, -50, 14, 24);
    if (apronCol) {
      ctx.fillStyle = apronCol;
      ctx.fillRect(-4, -48, 10, 20);
    }

    // Crossed Villager Arms in front
    ctx.fillStyle = trimCol;
    ctx.fillRect(-3, -45, 11, 11);
    ctx.fillStyle = "#d49b72";
    ctx.fillRect(5, -42, 4, 6);

    // Head (-68 to -50, same height as player)
    ctx.fillStyle = "#d49b72";
    ctx.fillRect(-9, -68, 18, 18);
    ctx.fillStyle = "#bc825b";
    ctx.fillRect(-9, -68, 5, 18); // Back-of-head shading

    // Iconic Villager Unibrow
    ctx.fillStyle = "#472c18";
    ctx.fillRect(-5, -62, 14, 3);

    // Expressive Green Eyes
    ctx.fillStyle = "#ffffff";
    ctx.fillRect(1, -59, 6, 3);
    ctx.fillStyle = "#2b9e38";
    ctx.fillRect(4, -59, 3, 3);

    // Mouth line
    ctx.fillStyle = "#7a4a2b";
    ctx.fillRect(3, -52, 4, 1);

    // Protruding 3D-shaded Big Villager Nose
    ctx.fillStyle = "#c28459";
    ctx.fillRect(5, -58, 6, 9);
    ctx.fillStyle = "#9e643d";
    ctx.fillRect(5, -51, 6, 2);

    // Straw Hat for Farmer (matching thumbnail 1)
    if (v.profession === "farmer") {
      ctx.fillStyle = "#d9b33b";
      ctx.fillRect(-10, -74, 20, 6);
      ctx.fillStyle = "#a8821d";
      ctx.fillRect(-10, -70, 20, 2);
      ctx.fillStyle = "#ebd05e";
      ctx.fillRect(-14, -69, 28, 3);
    }

    ctx.restore();
  });

  // Render Iron Golems (Normal Minecraft Iron Golem proportions, brow, nose, red eyes, shading, vines)
  if (currentDim === "overworld") golems.forEach(g => {
    if (g.alive === false) return;
    const gx = g.x * TILE;
    const gy = g.y * TILE;
    const moving = Math.abs(g.vx || 0) > 0.05;
    const step = moving ? Math.sin(mobAnimT * 0.8) * 0.25 : 0;

    ctx.save();
    ctx.translate(gx, gy);
    ctx.scale(g.dir || 1, 1);

    // Sturdy Iron Legs (-30 to 0)
    ctx.save(); ctx.translate(-6, -30); ctx.rotate(-step);
    ctx.fillStyle = "#b5aea3";
    ctx.fillRect(-5, 0, 11, 30);
    ctx.fillStyle = "#8f887d";
    ctx.fillRect(-5, 22, 11, 8);
    ctx.restore();

    ctx.save(); ctx.translate(6, -30); ctx.rotate(step);
    ctx.fillStyle = "#ccc5ba";
    ctx.fillRect(-5, 0, 11, 30);
    ctx.fillStyle = "#9e978c";
    ctx.fillRect(-5, 22, 11, 8);
    ctx.restore();

    // Narrower Waist (-44 to -30)
    ctx.fillStyle = "#b5aea3";
    ctx.fillRect(-10, -44, 20, 14);

    // Broad Muscular Upper Torso (-72 to -44)
    ctx.fillStyle = "#dcd6cd";
    ctx.fillRect(-17, -72, 34, 28);
    ctx.fillStyle = "#c2bbb0";
    ctx.fillRect(-17, -72, 10, 28);
    ctx.fillStyle = "#9c958a";
    ctx.fillRect(-17, -56, 34, 2); // Chest plate seam

    // Vines / Moss on Torso
    ctx.fillStyle = "#4d8f38";
    ctx.fillRect(-13, -68, 5, 14);
    ctx.fillRect(-8, -62, 4, 8);
    ctx.fillStyle = "#6ab04c";
    ctx.fillRect(6, -54, 6, 10);

    // Head (-94 to -72)
    ctx.fillStyle = "#dcd6cd";
    ctx.fillRect(-9, -94, 18, 22);
    ctx.fillStyle = "#c2bbb0";
    ctx.fillRect(-9, -94, 5, 22);

    // Heavy Brow Ridge
    ctx.fillStyle = "#aba499";
    ctx.fillRect(-6, -86, 15, 4);

    // Deep-set Glowing Red Eyes
    ctx.fillStyle = "#2b1616";
    ctx.fillRect(1, -82, 6, 4);
    ctx.fillStyle = "#e62e2e";
    ctx.fillRect(4, -82, 3, 3);

    // Long Protruding Iron Golem Nose
    ctx.fillStyle = "#c9c2b6";
    ctx.fillRect(5, -82, 6, 11);
    ctx.fillStyle = "#9e978c";
    ctx.fillRect(5, -73, 6, 2);

    // Long Heavy Hanging Arms (-70 to -14)
    ctx.save(); ctx.translate(0, -68); ctx.rotate(step * 0.6);
    ctx.fillStyle = "#d1cbc1";
    ctx.fillRect(-23, 0, 8, 54);
    ctx.fillStyle = "#a39c91";
    ctx.fillRect(-23, 40, 8, 14);
    ctx.fillStyle = "#4d8f38";
    ctx.fillRect(-22, 14, 4, 10);
    ctx.restore();

    ctx.save(); ctx.translate(0, -68); ctx.rotate(-step * 0.6);
    ctx.fillStyle = "#e3ddd4";
    ctx.fillRect(15, 0, 8, 54);
    ctx.fillStyle = "#b0a99e";
    ctx.fillRect(15, 40, 8, 14);
    ctx.restore();

    ctx.restore();
  });

  const t = performance.now() * 0.012;
  for (const id in players) {
    if (id !== myId && (players[id].dim || "overworld") === currentDim) {
      const p = players[id];
      drawCharacterOnCtx(ctx, p.x * TILE, p.y * TILE, p.dir, p.skin, p.held, p.swing, p.armor, 1, t, p.name);
    }
  }

  const moving = Math.abs(me.vx) > 0.1;
  drawCharacterOnCtx(
    ctx, me.x * TILE, me.y * TILE, me.dir, selectedSkin,
    inv[selectedSlot]?.id || 0, me.swing,
    armorSlots.map(a => a ? a.id : 0), 1, moving ? t : 0,
    document.getElementById("player-name").value || "Steve"
  );

  const { bx, by, inRange } = getTargetBlock();
  if (!invOpen && inRange && bx >= 0 && bx < WORLD_W && by >= 0 && by < WORLD_H) {
    ctx.strokeStyle = "rgba(0,0,0,0.75)";
    ctx.lineWidth = 2;
    ctx.strokeRect(bx * TILE + 1, by * TILE + 1, TILE - 2, TILE - 2);
    if (mining.progress > 0 && mining.bx === bx && mining.by === by) {
      ctx.fillStyle = `rgba(0,0,0,${mining.progress * 0.55})`;
      ctx.fillRect(bx * TILE, by * TILE, TILE, TILE);
    }
  }

  ctx.restore();

  const cf = document.getElementById("cursor-float");
  if ((invOpen || chestOpen) && cursorItem && TEX[cursorItem.id]) {
    cf.style.display = "block";
    cf.style.left = (mouse.x - 18) + "px";
    cf.style.top = (mouse.y - 18) + "px";
    const cg = cf.getContext("2d");
    cg.clearRect(0, 0, 36, 36);
    cg.imageSmoothingEnabled = false;
    cg.drawImage(TEX[cursorItem.id], 2, 2, 32, 32);
    if (cursorItem.count > 1) {
      cg.font = "bold 13px 'Courier New', monospace";
      cg.fillStyle = "#000";
      cg.fillText(cursorItem.count, 20, 33);
      cg.fillStyle = "#fff";
      cg.fillText(cursorItem.count, 19, 32);
    }
  } else {
    cf.style.display = "none";
  }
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
    return web.Response(text=HTML_PATH if 'HTML_PATH' in globals() else HTML_PAGE, content_type="text/html")

app = web.Application()
app.on_startup.append(start_background_tasks)
app.on_cleanup.append(cleanup_background_tasks)
app.router.add_get("/", index)
app.router.add_get("/ws", ws_handler)

if __name__ == "__main__":
    print(f"Starting Minecraft 2D Survival Server on port {PORT}...")
    web.run_app(app, host="0.0.0.0", port=PORT)
