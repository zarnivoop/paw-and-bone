import { readFileSync } from 'node:fs'
import { Engine, PHASE } from '../web/js/engine.js'
import { botInputs, resetBotNav } from '../web/js/bots.js'
import { FLOOR_ROSTERS, FLOOR_SKIRMISH_ROSTERS, FLOOR_SIDE_ROSTERS, FLOOR_PICKUP_KINDS } from '../web/js/data.js'
const wasm = readFileSync('web/wasm/spike.wasm')
const rooms = JSON.parse(readFileSync('web/assets/rooms/rooms.json','utf8')).floors
const skirmishRooms = JSON.parse(readFileSync('web/assets/rooms/skirmish.json','utf8')).floors
const sideRooms = JSON.parse(readFileSync('web/assets/rooms/side.json','utf8')).floors
const shopRoom = JSON.parse(readFileSync('web/assets/rooms/fence.json','utf8'))
const { instance } = await WebAssembly.instantiate(wasm)
const mk = () => new Engine(instance.exports)
const sideMode = process.argv.includes('--side')
const pickupsFor = (room, floor) => { const kinds = FLOOR_PICKUP_KINDS[floor] || [1,2]; const pos = room.pickupSpawns || [[160,90],[160,90]]; return kinds.map((kind,i)=>({kind,x:pos[i][0],y:pos[i][1]})) }
const doorGoal = (snap, idx) => { const d = snap.doors[idx]; return { x: d.x + d.w/2, y: d.y + d.h/2 } }
// Same stable side-room treasure roll as main.js (seed + map, w5..w21).
const sideWeaponFor = (seed, floor) => {
  let h = ((seed || 1) ^ Math.imul(Number(floor) || 1, 0x9e3779b1)) >>> 0
  h ^= h >>> 16; h = Math.imul(h, 0x7feb352d); h ^= h >>> 15; h = Math.imul(h, 0x846ca68b); h ^= h >>> 16
  return 5 + ((h >>> 0) % 17)
}
const sidePickupsFor = (room, floor, seed) => {
  const spot = room.treasureSpawn || [160, 64]
  return [{ kind: 100 + sideWeaponFor(seed, floor), x: spot[0], y: spot[1] }]
}
async function runSeed(seed) {
  resetBotNav()
  const e = mk()
  let redemptions = 0, purchases = 0, shopVisits = 0, skipped = 0, roomsFought = 0, t = 0, guard = 0
  // Every map has two main rooms (skirmish → guardian), an optional side room
  // off the skirmish room, and The Fence's camp. Pickups and the post-guardian
  // camp door belong to the guardian room; the side room's left door can also
  // enter the camp, which then exits into the same map's guardian room.
  const configureCombat = (floor, phase) => {
    const room = phase === 'skirmish' ? skirmishRooms.find(r => r.id === floor)
      : phase === 'side' ? sideRooms.find(r => r.id === floor)
        : rooms.find(r => r.id === floor)
    const roster = phase === 'skirmish' ? FLOOR_SKIRMISH_ROSTERS[floor]
      : phase === 'side' ? FLOOR_SIDE_ROSTERS[floor]
        : FLOOR_ROSTERS[floor]
    const pickups = phase === 'skirmish' ? []
      : phase === 'side' ? sidePickupsFor(room, floor, seed)
        : pickupsFor(room, floor)
    roomsFought += 1
    return { room, snap: e.configureFloor(floor, room, roster, pickups) }
  }
  const buildPlan = (snap) => {
    const plan = [[],[],[],[]]
    const altars = shopRoom.altars || []; const weapons = shopRoom.weapons || []; const approachY = shopRoom.weaponApproachY || 107
    for (let i=0;i<4;i++) {
      const p = snap.players[i]; if (!p.active || p.hp <= 0) continue
      const curses = [1, 2, 4, 8, 16, 32, 64, 128].filter((bit) => (p.curse & bit) !== 0).length
      if (curses > 0 && altars.length) {
        const idx = i % altars.length; let riskAfter = p.risk
        for (let c=0;c<curses;c++) { riskAfter = Math.max(0, riskAfter - 2); plan[i].push({ type:'altar', index:idx, x:altars[idx][0], y:altars[idx][1], done:false, riskAfter }) }
      }
    }
    let budget = snap.coins; const assigned = new Set()
    for (let sIdx=0;sIdx<2;sIdx++) {
      const wid = snap.shop[sIdx]; const price = snap.shopPrices[sIdx]
      if (!wid || price > budget) continue
      let buyer = -1
      for (let i=0;i<4;i++) { const p = snap.players[i]; if (!p.active || p.hp <= 0 || assigned.has(i) || p.weaponId === wid) continue; buyer = i; break }
      if (buyer < 0) continue
      assigned.add(buyer); budget -= price; plan[buyer].push({ type:'buy', slot:sIdx, x:weapons[sIdx][0], y:approachY, done:false })
    }
    return plan
  }
  e.init(seed, 0b1111)
  let floor = 1
  let phase = 'skirmish'
  let { room, snap } = configureCombat(floor, phase)
  let stage = 'combat', plan = null, campReturn = null
  const route = []
  while (guard++ < 60 * 600) {
    if (snap.phase === PHASE.END) break
    if (stage === 'combat') {
      if (snap.enemiesLeft > 0) { snap = e.tick(botInputs(snap, t, room), 1/60); t += 1/60; continue }
      if (route[route.length - 1] !== `${floor}:${phase}`) route.push(`${floor}:${phase}`)
      if (phase === 'skirmish') {
        // Left door is the optional side room, right is the guardian room.
        const targetIdx = sideMode ? 0 : 1
        snap = e.tick(botInputs(snap, t, room, doorGoal(snap, targetIdx)), 1/60); t += 1/60
        if (snap.exitDoor) {
          phase = sideMode ? 'side' : 'guardian'
          ;({ room, snap } = configureCombat(floor, phase))
        }
        continue
      }
      if (phase === 'side') {
        // Odd maps visit the camp from the side room on the way to the guardian.
        const visitMidCamp = floor % 2 === 1
        const targetIdx = visitMidCamp ? 0 : 1
        snap = e.tick(botInputs(snap, t, room, doorGoal(snap, targetIdx)), 1/60); t += 1/60
        if (snap.exitDoor) {
          if (visitMidCamp) {
            campReturn = 'guardian'
            snap = e.configureFloor(floor, shopRoom, [], [])
            plan = buildPlan(snap); room = shopRoom; stage = 'shop'; shopVisits += 1
            if (route[route.length - 1] !== `${floor}:camp`) route.push(`${floor}:camp`)
          } else {
            phase = 'guardian'
            ;({ room, snap } = configureCombat(floor, phase))
          }
        }
        continue
      }
      // Guardian room: odd maps take the camp door, even maps take onward/finish.
      const visitShop = floor % 2 === 1
      const targetIdx = visitShop ? 0 : 1
      snap = e.tick(botInputs(snap, t, room, doorGoal(snap, targetIdx)), 1/60); t += 1/60
      if (snap.exitDoor) {
        if (visitShop) {
          campReturn = 'next'
          snap = e.configureFloor(floor, shopRoom, [], [])
          plan = buildPlan(snap); room = shopRoom; stage = 'shop'; shopVisits += 1
          if (route[route.length - 1] !== `${floor}:camp`) route.push(`${floor}:camp`)
        } else {
          skipped += 1
          if (floor >= rooms.length) { snap = e.finishRun(true); break }
          floor += 1; phase = 'skirmish'; ({ room, snap } = configureCombat(floor, phase)); stage = 'combat'
        }
      }
      continue
    }
    // The Fence's camp: bots walk to their altars/weapon displays, use them, then leave north.
    const goals = [null,null,null,null]
    for (let i=0;i<4;i++) {
      const p = snap.players[i]; if (!p.active || p.hp <= 0) continue
      let step = plan[i].find(st => !st.done)
      if (step) {
        if (Math.hypot(p.x - step.x, p.y - step.y) <= 9) {
          let ok = false
          if (step.type === 'altar') { ok = e.redeem(i, step.index + 1); if (ok) redemptions += 1 }
          else { ok = e.buy(i, step.slot); if (ok) purchases += 1 }
          step.done = true; snap = e.snapshot(); step = plan[i].find(st => !st.done)
        }
        if (step) { goals[i] = { x: step.x, y: step.y }; continue }
      }
      const allDone = plan.every((steps, k) => { const q = snap.players[k]; return !q.active || q.hp <= 0 || steps.every(st => st.done) })
      if (!allDone) continue
      goals[i] = doorGoal(snap, 0)
    }
    snap = e.tick(botInputs(snap, t, room, goals), 1/60); t += 1/60
    if (snap.exitDoor) {
      if (campReturn === 'guardian') {
        // Camp entered from a side room exits into the same map's guardian room.
        phase = 'guardian'; ({ room, snap } = configureCombat(floor, phase)); stage = 'combat'; campReturn = null
      } else {
        if (floor >= rooms.length) { snap = e.finishRun(true); break }
        floor += 1; phase = 'skirmish'; ({ room, snap } = configureCombat(floor, phase)); stage = 'combat'; campReturn = null
      }
    }
  }
  const st = e.runStats()
  const alive = [0,1,2,3].filter(i => st.players[i]?.active && snap.players[i]?.hp > 0).length
  const people = [0,1,2,3].filter(i => st.players[i]?.active).map(i => ({ i, hp: snap.players[i].hp, downs: st.players[i].downs, cause: st.players[i].deathCause, actor: st.players[i].deathActor, floor: st.players[i].downFloor }))
  return { seed, win: st.win, cleared: st.cleared, kills: st.kills, time: st.time, coins: st.coinsEarned, alive, redemptions, purchases, shopVisits, skipped, roomsFought, route, people }
}
const seeds = Array.from({length:20},(_,i)=>i+1)
const out = []
for (const seed of seeds) {
  const r = await runSeed(seed)
  out.push(r)
  console.log(`seed ${r.seed}: win=${r.win} cleared=${r.cleared} kills=${r.kills} t=${r.time.toFixed(1)} coins=${r.coins} alive=${r.alive} red=${r.redemptions} buy=${r.purchases} rooms=${r.roomsFought} shops=${r.shopVisits}`)
}
const wins = out.filter(r=>r.win).length, kills = out.reduce((n,r)=>n+r.kills,0), full = out.filter(r=>r.alive===4).length
const avg = out.reduce((n,r)=>n+r.time,0)/out.length
const red = out.reduce((n,r)=>n+r.redemptions,0), buy = out.reduce((n,r)=>n+r.purchases,0)
const shops = out.reduce((n,r)=>n+r.shopVisits,0), rms = out.reduce((n,r)=>n+r.roomsFought,0)
console.log(`TOTAL mode=${sideMode?'side':'direct'} wins=${wins}/20 kills=${kills} fullAlive=${full} avg=${avg.toFixed(1)}s redemptions=${red} purchases=${buy} shops=${shops} rooms=${rms}`)
