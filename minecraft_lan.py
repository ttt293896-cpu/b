<div id="modal"><div class="window"><button id="close">X</button><h2>Crafting</h2><p>Combine materials to create useful blocks.</p><div class="recipes" id="recipes"></div></div></div>
<div id="join"><div id="joinbox"><h1>BLOCKBOUND</h1><div style="color:#e2c38b;font-size:12px;letter-spacing:3px">2D MULTIPLAYER SURVIVAL</div><p>Enter a name to join this shared world. Build, explore and survive together.</p><input id="name" maxlength="18" placeholder="Your player name" autocomplete="off"><button id="play">JOIN WORLD</button><p>Tip: use a keyboard for the best experience.</p></div></div>
<script>
(() => {
"use strict";
const canvas=document.getElementById("game"),ctx=canvas.getContext("2d");
const TILE=32, socket=io({transports:["websocket","polling"]});
let world=[],W=0,H=0,blockInfo={},hotbar=[5,7,2,4,8,9,10,11,13],myId=null;
let players={},me={x:0,y:0,vx:0,vy:0,w:21,h:43,facing:1,onGround:false,health:20,hunger:20,inventory:{}};
let camera={x:0,y:0},keys={},selected=0,lastSend=0,lastHunger=0,joined=false;
let mobs=[],particles=[],toastTimer=0;
const colors={1:"#659b45",2:"#805333",3:"#777b80",4:"#343943",5:"#80542f",6:"#477d3d",7:"#bd8a50",8:"#a9dce2",9:"#bd965b",10:"#bd4d55",11:"#bd754c",12:"#542c35",13:"#f4bd55",14:"#9b6538",15:"#a96d32",16:"#e8f0f4",17:"#53575c",18:"#a18b7b",19:"#f06b24",20:"#9ed8e8"};
const names={5:"Oak Log",7:"Oak Planks",2:"Dirt",4:"Deepslate",8:"Glass",9:"Ladder",10:"Bed",11:"Copper",13:"Lantern"};
function resize(){canvas.width=innerWidth*devicePixelRatio;canvas.height=innerHeight*devicePixelRatio;ctx.setTransform(devicePixelRatio,0,0,devicePixelRatio,0,0)}
addEventListener("resize",resize);resize();
function block(x,y){return (x>=0&&x<W&&y>=0&&y<H)?(world[y]?.[x]||0):0}
function solid(id){return !!({1:1,2:1,3:1,4:1,5:1,6:1,7:1,8:1,10:1,11:1,12:1,14:1,15:1,16:1,17:1,18:1,20:1}[id])}
function ladderAt(x,y){return block(x,y)===9}
function toast(msg){const el=document.getElementById("toast");el.textContent=msg;el.style.display="block";clearTimeout(toastTimer);toastTimer=setTimeout(()=>el.style.display="none",1900)}
function tileRect(x,y){return {x:x*TILE,y:y*TILE,w:TILE,h:TILE}}
function addMob(x,y,type){mobs.push({x:x*TILE,y:y*TILE,vx:(Math.random()-.5)*.55,type,phase:Math.random()*8})}
function initMobs(){for(let i=0;i<44;i++){let x=8+Math.random()*(W-16),y=0;while(y<H-1&&!solid(block(Math.floor(x),y)))y++;if(y>0)addMob(x,y*TILE-24,["pig","cow","sheep","zombie","skeleton","creeper"][Math.floor(Math.random()*6)])}}
async function loadWorld(){const r=await fetch("/api/world");const d=await r.json();world=d.blocks;W=d.width;H=d.height;blockInfo=d.block_info;hotbar=d.hotbar;initMobs();drawHotbar()}
function drawHotbar(){const bar=document.getElementById("hotbar");bar.innerHTML="";hotbar.forEach((id,i)=>{const el=document.createElement("div");el.className="slot"+(i===selected?" selected":"");el.innerHTML=`<em>${i+1}</em><canvas width="32" height="32"></canvas><small>${me.inventory[id]||0}</small>`;drawIcon(el.querySelector("canvas").getContext("2d"),id);el.onclick=()=>{selected=i;drawHotbar()};bar.appendChild(el)})}
function drawIcon(c,id){c.clearRect(0,0,32,32);c.fillStyle=colors[id]||"#aaa";c.fillRect(5,5,22,22);c.fillStyle="#ffffff33";c.fillRect(5,5,22,4);c.fillStyle="#0003";c.fillRect(5,25,22,3);if(id===8||id===20){c.strokeStyle="#e8ffff";c.lineWidth=2;c.strokeRect(7,7,18,18)}if(id===9){c.strokeStyle="#e3bd79";c.lineWidth=3;c.beginPath();c.moveTo(10,5);c.lineTo(10,27);c.moveTo(22,5);c.lineTo(22,27);for(let y=10;y<27;y+=7){c.moveTo(10,y);c.lineTo(22,y)}c.stroke()}if(id===13){c.fillStyle="#fff0a3";c.fillRect(12,9,8,14);c.fillStyle="#f0a832";c.fillRect(10,6,12,3);c.fillRect(10,23,12,3)}}
function drawBlock(id,x,y,sx,sy){const px=sx*TILE,py=sy*TILE;cBlock(id,px,py);function cBlock(id,px,py){ctx.fillStyle=colors[id]||"#777";ctx.fillRect(px,py,TILE,TILE);ctx.fillStyle="#ffffff17";ctx.fillRect(px,py,TILE,4);ctx.fillStyle="#00000017";ctx.fillRect(px,py+TILE-4,TILE,4);
if(id===1){ctx.fillStyle="#78b94f";ctx.fillRect(px,py,TILE,7);ctx.fillStyle="#4e8138";ctx.fillRect(px,py+7,TILE,3)}
if(id===5){ctx.fillStyle="#56351f";ctx.fillRect(px+8,py,3,TILE);ctx.fillRect(px+22,py,3,TILE)}
if(id===6){ctx.fillStyle="#6ca34d";ctx.fillRect(px+4,py+5,8,7);ctx.fillRect(px+18,py+16,9,9)}
if(id===8||id===20){ctx.fillStyle="#d9faff99";ctx.fillRect(px+4,py+4,7,3);ctx.strokeStyle="#d8faff88";ctx.strokeRect(px+3,py+3,TILE-6,TILE-6)}
if(id===9){ctx.strokeStyle="#d5aa67";ctx.lineWidth=3;ctx.beginPath();ctx.moveTo(px+9,py);ctx.lineTo(px+9,py+TILE);ctx.moveTo(px+23,py);ctx.lineTo(px+23,py+TILE);for(let y=8;y<32;y+=8){ctx.moveTo(px+9,py+y);ctx.lineTo(px+23,py+y)}ctx.stroke()}
if(id===10){ctx.fillStyle="#d8c8a2";ctx.fillRect(px+2,py+3,28,8);ctx.fillStyle="#ba4553";ctx.fillRect(px+2,py+12,28,18)}
if(id===13){ctx.fillStyle="#ffe69a";ctx.fillRect(px+12,py+8,8,16);ctx.fillStyle="#e9a844";ctx.fillRect(px+10,py+5,12,3);ctx.shadowColor="#ffc95d";ctx.shadowBlur=18;ctx.fillRect(px+14,py+10,4,12);ctx.shadowBlur=0}
if(id===15){ctx.fillStyle="#e2b45e";ctx.fillRect(px+3,py+9,26,20);ctx.fillStyle="#f0cc7a";ctx.fillRect(px+3,py+9,26,5);ctx.fillStyle="#59432d";ctx.fillRect(px+14,py+15,4,7)}
if(id===19){ctx.fillStyle="#ffb33d";ctx.fillRect(px+3,py+6,26,24);ctx.fillStyle="#ffdf54";ctx.fillRect(px+8,py+9,7,4)}
}}
function drawPlayer(p,isMe=false){const x=p.x-camera.x,y=p.y-camera.y,face=p.facing||1;ctx.save();ctx.translate(x+10,y+8);ctx.scale(face,1);ctx.fillStyle="#2b2630";ctx.fillRect(-8,21,7,15);ctx.fillRect(2,21,7,15);ctx.fillStyle=isMe?"#3c80c8":"#4d9b75";ctx.fillRect(-10,4,20,20);ctx.fillStyle="#e5b78d";ctx.fillRect(-9,-10,18,16);ctx.fillStyle="#65452f";ctx.fillRect(-10,-12,20,6);ctx.fillStyle="#252525";ctx.fillRect(2,-3,3,3);ctx.restore();ctx.font="bold 12px Arial";ctx.textAlign="center";ctx.lineWidth=3;ctx.strokeStyle="#111";ctx.strokeText(p.name||"Player",x+10,y-10);ctx.fillStyle=isMe?"#fff1b5":"#ffffff";ctx.fillText(p.name||"Player",x+10,y-10)}
function drawMob(m){const x=m.x-camera.x,y=m.y-camera.y;ctx.save();ctx.translate(x,y);let col={pig:"#e7a4a5",cow:"#8b6349",sheep:"#e7e4d7",zombie:"#568d54",skeleton:"#d5d0c2",creeper:"#4b9b48"}[m.type];ctx.fillStyle=col;ctx.fillRect(0,0,25,25);ctx.fillStyle="#292929";ctx.fillRect(5,7,4,4);ctx.fillRect(17,7,4,4);if(m.type==="creeper"){ctx.fillRect(10,13,5,8);ctx.fillRect(7,18,4,6);ctx.fillRect(15,18,4,6)}else{ctx.fillRect(4,25,6,7);ctx.fillRect(16,25,6,7)}ctx.restore()}
function drawSky(){const g=ctx.createLinearGradient(0,0,0,innerHeight);g.addColorStop(0,"#6da8d0");g.addColorStop(.65,"#b6d7d9");g.addColorStop(1,"#e5c58b");ctx.fillStyle=g;ctx.fillRect(0,0,innerWidth,innerHeight);ctx.fillStyle="#fff1b5";ctx.beginPath();ctx.arc(innerWidth*.78,innerHeight*.18,34,0,Math.PI*2);ctx.fill();ctx.fillStyle="#ffffff55";for(let i=0;i<5;i++){let x=(i*277-camera.x*.12)%(innerWidth+180);ctx.fillRect(x,70+(i%3)*45,80,17);ctx.fillRect(x+20,57+(i%3)*45,50,18)}}
function render(){ctx.clearRect(0,0,innerWidth,innerHeight);drawSky();const sx=Math.max(0,Math.floor(camera.x/TILE)-1),ex=Math.min(W,Math.ceil((camera.x+innerWidth)/TILE)+1),sy=Math.max(0,Math.floor(camera.y/TILE)-1),ey=Math.min(H,Math.ceil((camera.y+innerHeight)/TILE)+1);
for(let y=sy;y<ey;y++)for(let x=sx;x<ex;x++){const id=block(x,y);if(id)drawBlock(id,x-camera.x/TILE,y-camera.y/TILE)}
// Soft lighting around lanterns and lava.
ctx.save();ctx.globalCompositeOperation="screen";for(let y=sy;y<ey;y++)for(let x=sx;x<ex;x++){const id=block(x,y);if(id===13||id===19){const px=x*TILE-camera.x+16,py=y*TILE-camera.y+16,g=ctx.createRadialGradient(px,py,2,px,py,id===19?90:75);g.addColorStop(0,id===19?"#ff8c36aa":"#ffe08a88");g.addColorStop(1,"#ffcf5500");ctx.fillStyle=g;ctx.fillRect(px-100,py-100,200,200)}}ctx.restore();
mobs.forEach(drawMob);Object.values(players).forEach(p=>drawPlayer(p,false));if(joined)drawPlayer(me,true);
const cx=Math.floor((mouse.x+camera.x)/TILE),cy=Math.floor((mouse.y+camera.y)/TILE);if(joined&&cx>=0&&cy>=0&&cx<W&&cy<H){ctx.strokeStyle="#fff";ctx.lineWidth=2;ctx.strokeRect(cx*TILE-camera.x+1,cy*TILE-camera.y+1,TILE-2,TILE-2)}
requestAnimationFrame(render)}
let mouse={x:0,y:0};canvas.addEventListener("mousemove",e=>{mouse.x=e.clientX;mouse.y=e.clientY});
function collides(nx,ny){const l=Math.floor(nx/TILE),r=Math.floor((nx+me.w)/TILE),t=Math.floor(ny/TILE),b=Math.floor((ny+me.h)/TILE);for(let y=t;y<=b;y++)for(let x=l;x<=r;x++)if(solid(block(x,y)))return true;return false}
function physics(dt){const speed=185,climb=135;const tx=Math.floor((me.x+me.w/2)/TILE),ty=Math.floor((me.y+me.h/2)/TILE),onLadder=ladderAt(tx,ty)||ladderAt(tx,ty+1);
let dir=(keys.KeyA||keys.ArrowLeft?-1:0)+(keys.KeyD||keys.ArrowRight?1:0);me.vx=dir*speed;if(dir)me.facing=dir;
if(onLadder){me.vy=0;if(keys.KeyW||keys.ArrowUp)me.vy=-climb;if(keys.KeyS||keys.ArrowDown)me.vy=climb}
else me.vy=Math.min(850,me.vy+1750*dt);
if((keys.Space||keys.KeyW||keys.ArrowUp)&&me.onGround&&!onLadder){me.vy=-570;me.onGround=false}
let nx=me.x+me.vx*dt;if(!collides(nx,me.y))me.x=nx;else me.vx=0;
let ny=me.y+me.vy*dt;if(!collides(me.x,ny)){me.y=ny;me.onGround=false}else{if(me.vy>0)me.onGround=true;me.vy=0}
me.x=Math.max(0,Math.min(W*TILE-me.w,me.x));me.y=Math.max(0,Math.min(H*TILE-me.h,me.y));
camera.x+=(me.x+me.w/2-innerWidth/2-camera.x)*Math.min(1,dt*7);camera.y+=(me.y+me.h/2-innerHeight/2-camera.y)*Math.min(1,dt*6);
camera.x=Math.max(0,Math.min(W*TILE-innerWidth,camera.x));camera.y=Math.max(0,Math.min(H*TILE-innerHeight,camera.y));
}
function updateMobs(dt){for(const m of mobs){m.phase+=dt;if(Math.random()<.006)m.vx=(Math.random()-.5)*.8;m.x+=m.vx*30*dt;if(m.x<0||m.x>W*TILE-25)m.vx*=-1;if(m.type==="zombie"||m.type==="skeleton"||m.type==="creeper"){if(Math.abs(m.x-me.x)<180&&Math.abs(m.y-me.y)<100)m.vx=Math.sign(me.x-m.x)*.6}}}
function updateHud(){document.getElementById("hearts").textContent="♥ ".repeat(Math.ceil(me.health/2))+"♡ ".repeat(10-Math.ceil(me.health/2));document.getElementById("hunger").textContent="● ".repeat(Math.ceil(me.hunger/2))+"○ ".repeat(10-Math.ceil(me.hunger/2));document.getElementById("coords").textContent=`X: ${Math.floor(me.x/TILE)}  Y: ${Math.floor(me.y/TILE)}`}
let prev=performance.now();function loop(now){const dt=Math.min(.033,(now-prev)/1000);prev=now;if(joined){physics(dt);updateMobs(dt);if(now-lastSend>50){socket.emit("move",{x:me.x,y:me.y,facing:me.facing});lastSend=now}if(now-lastHunger>18000){me.hunger=Math.max(0,me.hunger-1);if(me.hunger===0)me.health=Math.max(0,me.health-1);lastHunger=now}updateHud()}requestAnimationFrame(loop)}
function targetTile(){return {x:Math.floor((mouse.x+camera.x)/TILE),y:Math.floor((mouse.y+camera.y)/TILE)}}
function changeBlock(id){const t=targetTile();if(t.x<0||t.x>=W||t.y<0||t.y>=H)return;if(Math.hypot(t.x-me.x/TILE,t.y-me.y/TILE)>7.5){toast("Too far away");return}socket.emit("block_change",{x:t.x,y:t.y,block:id})}
canvas.addEventListener("contextmenu",e=>e.preventDefault());
canvas.addEventListener("mousedown",e=>{if(!joined)return;const t=targetTile();if(e.button===0){if(block(t.x,t.y)!==0)changeBlock(0)}else if(e.button===2){const id=hotbar[selected];if((me.inventory[id]||0)>0)changeBlock(id);else toast("No blocks in this slot")}});
addEventListener("keydown",e=>{keys[e.code]=true;if(["Space","ArrowUp","ArrowDown","ArrowLeft","ArrowRight"].includes(e.code))e.preventDefault();if(e.code.startsWith("Digit")){const n=Number(e.code.slice(5));if(n>=1&&n<=9){selected=n-1;drawHotbar()}}if(e.code==="KeyE"){toggleCraft(true)}});
addEventListener("keyup",e=>keys[e.code]=false);
function toggleCraft(open){document.getElementById("modal").style.display=open?"flex":"none"}
document.getElementById("craftBtn").onclick=()=>toggleCraft(true);document.getElementById("close").onclick=()=>toggleCraft(false);document.getElementById("modal").onclick=e=>{if(e.target.id==="modal")toggleCraft(false)};
document.getElementById("helpBtn").onclick=()=>toast("WASD move · Space jump · W/S climb · Left mine · Right place · E craft");
const recipeList=[["planks","4 Oak Planks","1 Oak Log"],["glass","2 Glass","2 Stone"],["panes","6 Window Blocks","3 Glass"],["ladder","6 Ladders","2 Oak Logs"],["lantern","1 Lantern","2 Copper + 1 Coal Ore"],["copper","2 Copper","2 Iron Ore"],["nether","2 Nether Bricks","4 Deepslate"]];
function buildRecipes(){const el=document.getElementById("recipes");el.innerHTML="";recipeList.forEach(([id,out,needs])=>{const b=document.createElement("button");b.className="recipe";b.innerHTML=`<div>${out}<br><span>${needs}</span></div><b>＋</b>`;b.onclick=()=>socket.emit("craft",{recipe:id});el.appendChild(b)})}
buildRecipes();
document.getElementById("play").onclick=joinGame;document.getElementById("name").addEventListener("keydown",e=>{if(e.key==="Enter")joinGame()});
function joinGame(){const name=document.getElementById("name").value.trim()||"Player";socket.emit("join",{name});document.getElementById("join").style.display="none"}
socket.on("connect",()=>{if(joined)socket.emit("join",{name:me.name})});
socket.on("welcome",d=>{myId=d.id;me={...me,...d.player,w:21,h:43,vx:0,vy:0,onGround:false};players={};d.players.forEach(p=>{if(p.id!==myId)players[p.id]=p});joined=true;drawHotbar();document.getElementById("playerList").textContent=Object.keys(players).length+1+" online"});
socket.on("player_moved",p=>{if(p.id!==myId){if(!players[p.id])players[p.id]=p;else Object.assign(players[p.id],p)}});
socket.on("player_left",d=>{delete players[d.id];document.getElementById("playerList").textContent=Object.keys(players).length+1+" online"});
socket.on("block_changed",d=>{if(d.x>=0&&d.x<W&&d.y>=0&&d.y<H){world[d.y][d.x]=d.block;const p=players[d.by];}});
socket.on("inventory",p=>{if(p.id===myId){me.inventory=p.inventory;drawHotbar()}});
socket.on("notice",d=>toast(d.message));
socket.on("disconnect",()=>toast("Connection lost — reconnecting…"));
socket.on("connect_error",()=>toast("Connecting to world…"));
loadWorld().then(()=>{requestAnimationFrame(render);requestAnimationFrame(loop)}).catch(()=>toast("Could not load world. Refresh the page."));
})();
</script>
</body>
</html>
"""

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    socketio.run(app, host='0.0.0.0', port=port, allow_unsafe_werkzeug=True)
