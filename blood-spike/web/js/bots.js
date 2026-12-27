// Scripted guild inputs for the four-player demo and Node integration tests.
// Host-side controls only: movement, aim, fire and ability still go through Blood.

const DIRS = [0, Math.PI / 4, -Math.PI / 4, Math.PI / 2, -Math.PI / 2, Math.PI * 0.75, -Math.PI * 0.75, Math.PI]
const PLAYER_R = 4.5
const NAV = 4
const NAV_X0 = 12
const NAV_Y0 = 26
const NAV_W = 320
const NAV_H = 180
const NAV_COLS = Math.floor((NAV_W - 24) / NAV)
const NAV_ROWS = Math.floor((NAV_H - 52) / NAV)
const NAV_MARGIN = 5.2

function blocked(room, covers, x, y, r = PLAYER_R) {
  if (x - r < 12 || x + r > 308 || y - r < 26 || y + r > 154) return true
  for (const [sx, sy, sw, sh] of room.solids || []) {
    if (x + r > sx && x - r < sx + sw && y + r > sy && y - r < sy + sh) return true
  }
  for (const c of covers || []) {
    if (x + r > c.x && x - r < c.x + c.w && y + r > c.y && y - r < c.y + c.h) return true
  }
  return false
}

function inHazard(room, x, y) {
  for (const [hx, hy, hw, hh] of room.hazards || []) {
    if (x >= hx && x <= hx + hw && y >= hy && y <= hy + hh) return true
  }
  return false
}

/** Steer a bot off floor hazards (spikes/mud): push toward the nearest safe edge. */
// The two exit doorways sit at the bottom of every arena (x 84..112 and
// 208..236, y 136..150). The room opens the instant the last enemy falls, so a
// bot lingering inside one would take that exit before reaching its chosen door.
function doorwayPush(p) {
  if (p.y < 126) return [0, 0]
  if (p.x > 76 && p.x < 120) return [1.4, -2.6]
  if (p.x > 200 && p.x < 244) return [-1.4, -2.6]
  return [0, 0]
}

function hazardPush(room, p) {
  let dx = 0
  let dy = 0
  const pad = 9
  for (const [hx, hy, hw, hh] of room.hazards || []) {
    if (p.x > hx - pad && p.x < hx + hw + pad && p.y > hy - pad && p.y < hy + hh + pad) {
      const left = p.x - (hx - pad)
      const right = hx + hw + pad - p.x
      const top = p.y - (hy - pad)
      const bottom = hy + hh + pad - p.y
      const m = Math.min(left, right, top, bottom)
      if (m === left) dx -= 2.6
      else if (m === right) dx += 2.6
      else if (m === top) dy -= 2.6
      else dy += 2.6
    }
  }
  return [dx, dy]
}

function losClear(room, covers, x1, y1, x2, y2) {
  for (let s = 1; s < 36; s++) {
    const t = s / 36
    const x = x1 + (x2 - x1) * t
    const y = y1 + (y2 - y1) * t
    for (const [sx, sy, sw, sh] of room.solids || []) {
      if (x >= sx && x <= sx + sw && y >= sy && y <= sy + sh) return false
    }
    for (const c of covers || []) {
      if (x >= c.x && x <= c.x + c.w && y >= c.y && y <= c.y + c.h) return false
    }
  }
  return true
}

function nearestEnemy(snap, p, room) {
  let best = null
  let bestD = Infinity
  let bestLos = null
  let bestLosD = Infinity
  for (const e of snap.enemies) {
    const d = Math.hypot(e.x - p.x, e.y - p.y)
    if (d < bestD) { bestD = d; best = e }
    if (losClear(room, snap.covers, p.x, p.y, e.x, e.y) && d < bestLosD) { bestLosD = d; bestLos = e }
  }
  return { enemy: bestLos || best, dist: bestLos ? bestLosD : bestD, visible: Boolean(bestLos) }
}

// Mirrors the engine's pickup reach: 28px base, +20px per Magnet Paws stack
// (cap +60), -12px for Butterfingers (min 12px).
function pickupReachFor(p) {
  const packs = p?.blessingPack2 || 0
  let reach = 28 + Math.min((packs >>> 4) & 0xf, 3) * 20
  if ((p?.curse || 0) & (1 << 7)) reach = Math.max(12, reach - 12)
  return reach
}

function nearestPickup(snap, p) {
  let best = null
  let bestD = Infinity
  for (const k of snap.pickups) {
    const d = Math.hypot(k.x - p.x, k.y - p.y)
    if (d < bestD) { bestD = d; best = k }
  }
  return { pickup: best, dist: bestD }
}

function steer(room, covers, p, dx, dy, wantDist = 0, target = null) {
  const len = Math.hypot(dx, dy) || 1
  const base = Math.atan2(dy, dx)
  let best = null
  let bestScore = -Infinity
  for (const off of DIRS) {
    const a = base + off
    const mx = Math.cos(a)
    const my = Math.sin(a)
    const step = Math.max(8, wantDist)
    const nx = p.x + mx * step
    const ny = p.y + my * step
    if (blocked(room, covers, nx, ny)) continue
    let score = Math.cos(off) * 2
    if (target) {
      const nd = Math.hypot(target.x - nx, target.y - ny)
      score -= nd * 0.02
    }
    if (inHazard(room, nx, ny) && !inHazard(room, p.x, p.y)) score -= 4
    if (score > bestScore) { bestScore = score; best = [mx, my] }
  }
  if (!best) return [0, 0]
  return best
}

// ---------------------------------------------------------------------------
// Navigation: BFS over a 4px grid so bots can route around pillars and crates
// instead of walking straight into them when an enemy is out of line of sight.
// ---------------------------------------------------------------------------

let navCache = new WeakMap()

/** Clear cached bot navigation plans (used between scripted simulations). */
export function resetBotNav() {
  navCache = new WeakMap()
}

function cellCenter(cx, cy) {
  return [NAV_X0 + cx * NAV + NAV / 2, NAV_Y0 + cy * NAV + NAV / 2]
}

function navBlocked(room, covers, x, y) {
  if (x < NAV_X0 + NAV_MARGIN || x > 308 - NAV_MARGIN) return true
  if (y < NAV_Y0 + NAV_MARGIN || y > 154 - NAV_MARGIN) return true
  for (const [sx, sy, sw, sh] of room.solids || []) {
    if (x + NAV_MARGIN > sx && x - NAV_MARGIN < sx + sw &&
        y + NAV_MARGIN > sy && y - NAV_MARGIN < sy + sh) return true
  }
  for (const c of covers || []) {
    if (x + NAV_MARGIN > c.x && x - NAV_MARGIN < c.x + c.w &&
        y + NAV_MARGIN > c.y && y - NAV_MARGIN < c.y + c.h) return true
  }
  // Route around floor hazards too; otherwise the hazard repulsion can pin a
  // bot against the room edge on the far side of the pit (vault, seed 8).
  for (const [hx, hy, hw, hh] of room.hazards || []) {
    if (x + NAV_MARGIN > hx && x - NAV_MARGIN < hx + hw &&
        y + NAV_MARGIN > hy && y - NAV_MARGIN < hy + hh) return true
  }
  return false
}

function findPath(room, covers, fromX, fromY, toX, toY) {
  const startX = Math.max(0, Math.min(NAV_COLS - 1, Math.floor((fromX - NAV_X0) / NAV)))
  const startY = Math.max(0, Math.min(NAV_ROWS - 1, Math.floor((fromY - NAV_Y0) / NAV)))
  const start = startY * NAV_COLS + startX
  const total = NAV_COLS * NAV_ROWS
  const came = new Int32Array(total).fill(-1)
  const queue = new Int32Array(total)
  const seen = new Uint8Array(total)
  let head = 0
  let tail = 0
  queue[tail++] = start
  seen[start] = 1
  let goal = -1
  let best = -1
  let bestDist = Infinity

  while (head < tail) {
    const cur = queue[head++]
    const cx = cur % NAV_COLS
    const cy = Math.floor(cur / NAV_COLS)
    const [wx, wy] = cellCenter(cx, cy)
    const d = Math.hypot(wx - toX, wy - toY)
    if (d < bestDist) { bestDist = d; best = cur }
    if (d <= 26 && losClear(room, covers, wx, wy, toX, toY)) { goal = cur; break }
    for (let oy = -1; oy <= 1; oy++) {
      for (let ox = -1; ox <= 1; ox++) {
        if (ox === 0 && oy === 0) continue
        const nx = cx + ox
        const ny = cy + oy
        if (nx < 0 || ny < 0 || nx >= NAV_COLS || ny >= NAV_ROWS) continue
        const ni = ny * NAV_COLS + nx
        if (seen[ni]) continue
        const [cx2, cy2] = cellCenter(nx, ny)
        if (navBlocked(room, covers, cx2, cy2)) continue
        if (ox !== 0 && oy !== 0) {
          // Do not cut corners of pillars/crates.
          const [ax, ay] = cellCenter(cx + ox, cy)
          const [bx, by] = cellCenter(cx, cy + oy)
          if (navBlocked(room, covers, ax, ay) || navBlocked(room, covers, bx, by)) continue
        }
        seen[ni] = 1
        came[ni] = cur
        queue[tail++] = ni
      }
    }
  }
  if (goal < 0) goal = best
  if (goal < 0 || goal === start) return []
  const cells = []
  for (let at = goal; at >= 0 && at !== start; at = came[at]) {
    const cx = at % NAV_COLS
    const cy = Math.floor(at / NAV_COLS)
    const [px, py] = cellCenter(cx, cy)
    cells.push({ x: px, y: py })
  }
  cells.reverse()
  return cells
}

function getNav(room) {
  let nav = navCache.get(room)
  if (!nav) {
    nav = { bots: [null, null, null, null] }
    navCache.set(room, nav)
  }
  return nav
}

/** Next unit movement vector for a bot that needs to close distance around terrain. */
function pathDirection(room, covers, p, i, e, nowSec) {
  const nav = getNav(room)
  const coversKey = covers.map((c) => `${c.x},${c.y}`).join('|')
  let st = nav.bots[i]
  const moved = st ? Math.hypot(e.x - st.tx, e.y - st.ty) : Infinity
  if (!st || nowSec - st.planAt > 0.35 || st.coversKey !== coversKey || moved > 10 || st.path.length === 0) {
    st = {
      planAt: nowSec,
      tx: e.x,
      ty: e.y,
      coversKey,
      path: findPath(room, covers, p.x, p.y, e.x, e.y),
      idx: 0,
    }
    nav.bots[i] = st
  }
  while (st.idx < st.path.length && Math.hypot(st.path[st.idx].x - p.x, st.path[st.idx].y - p.y) < 5) st.idx++
  const wp = st.path[st.idx]
  const targetX = wp ? wp.x : e.x
  const targetY = wp ? wp.y : e.y
  const dx = targetX - p.x
  const dy = targetY - p.y
  const d = Math.hypot(dx, dy) || 1
  return [dx / d, dy / d]
}

/**
 * Boss telegraph avoidance for the scripted guild. The canvas draws the same
 * lanes, cones and circles, so the bots react to the same readable cues a
 * player can see. Returns a small steering nudge away from danger.
 */
function bossDanger(snap, p) {
  let dx = 0
  let dy = 0
  const push = (vx, vy, weight = 1) => {
    dx += vx * weight
    dy += vy * weight
  }
  for (const e of snap.enemies) {
    if (e.kind < 9 || e.shiftT > 0) continue
    if (e.kind === 13) {
      // King Slime body slam: clear the marked landing ring.
      if (e.specialKind === 1 || e.specialKind === 2) {
        const ex = p.x - e.specialX
        const ey = p.y - e.specialY
        const d = Math.hypot(ex, ey)
        const reach = e.phase === 2 ? 36 : 30
        if (d < reach) push(ex / (d || 1), ey / (d || 1), 3.8)
      }
    } else if (e.kind === 10 && e.specialKind === 1) {
      // Petrifying gaze cone: step sideways out of the locked cone.
      const ex = p.x - e.x
      const ey = p.y - e.y
      const d = Math.hypot(ex, ey)
      if (d < 122) {
        let diff = Math.atan2(ey, ex) - e.specialDir
        while (diff > Math.PI) diff -= Math.PI * 2
        while (diff < -Math.PI) diff += Math.PI * 2
        if (Math.abs(diff) < 0.56) {
          const side = diff >= 0 ? 1 : -1
          push(-Math.sin(e.specialDir) * side, Math.cos(e.specialDir) * side, 3.2)
        }
      }
    } else if (e.kind === 11) {
      if (e.specialKind === 1 || e.specialKind === 2) {
        // Charge lane.
        const lx = Math.cos(e.specialDir)
        const ly = Math.sin(e.specialDir)
        const ex = p.x - e.x
        const ey = p.y - e.y
        const along = ex * lx + ey * ly
        const side = -ex * ly + ey * lx
        if (along > -10 && along < 140 && Math.abs(side) < 23) {
          const sign = side >= 0 ? 1 : -1
          push(-ly * sign, lx * sign, 3.4)
        }
      } else if (e.specialKind === 3) {
        // Ground slam: clear the boss's landing circle.
        const ex = p.x - e.x
        const ey = p.y - e.y
        const d = Math.hypot(ex, ey)
        if (d < 44) push(ex / (d || 1), ey / (d || 1), 3.6)
      }
    } else if (e.kind === 12) {
      if (e.specialKind === 1 || e.specialKind === 2) {
        // Dive lane toward the stored landing point.
        const lx = e.specialX - e.x
        const ly = e.specialY - e.y
        const ll = Math.hypot(lx, ly) || 1
        const ux = lx / ll
        const uy = ly / ll
        const ex = p.x - e.x
        const ey = p.y - e.y
        const along = ex * ux + ey * uy
        const side = -ex * uy + ey * ux
        if (along > -12 && along < ll + 20 && Math.abs(side) < 21) {
          const sign = side >= 0 ? 1 : -1
          push(-uy * sign, ux * sign, 3.4)
        }
      } else if (e.specialKind === 3) {
        // Storm strike marker: leave the circle.
        const ex = p.x - e.specialX
        const ey = p.y - e.specialY
        const d = Math.hypot(ex, ey)
        if (d < 30) push(ex / (d || 1), ey / (d || 1), 3.8)
      }
    } else if (e.kind === 9 && e.specialKind === 1) {
      // Blink landing ring: don't stand on the foxfire circle.
      const ex = p.x - e.specialX
      const ey = p.y - e.specialY
      const d = Math.hypot(ex, ey)
      if (d < 24) push(ex / (d || 1), ey / (d || 1), 2.2)
    }
  }
  return [dx, dy]
}

export function botInputs(snap, nowSec, room = { solids: [], hazards: [] }, goal = null) {
  const input = new Array(28).fill(0)
  for (let i = 0; i < 4; i++) {
    const p = snap.players[i]
    if (!p.active || p.hp <= 0) continue
    const base = i * 7
    const myGoal = Array.isArray(goal) ? goal[i] : goal
    if (myGoal && snap.enemies.length === 0) {
      const gx = myGoal.x - p.x
      const gy = myGoal.y - p.y
      if (Math.hypot(gx, gy) > 5) {
        // Step around hazards and lingering shots on the way to the exit.
        const haz = hazardPush(room, p)
        // If the straight line to the goal crosses a hazard, follow the BFS
        // route around it instead of letting the local hazard nudge trap us
        // against the pit's edge (e.g. the vault spikes beside the right door).
        const crossHazard = (room.hazards || []).some(([hx, hy, hw, hh]) => {
          for (let s = 1; s < 24; s++) {
            const t = s / 24
            const x = p.x + gx * t
            const y = p.y + gy * t
            if (x >= hx - 2 && x <= hx + hw + 2 && y >= hy - 2 && y <= hy + hh + 2) return true
          }
          return false
        })
        const dir = pathDirection(room, snap.covers, p, i, myGoal, nowSec)
        let tx = 0
        let ty = 0
        for (const b of snap.bullets) {
          if (b.owner < 100) continue
          const ex = p.x - b.x
          const ey = p.y - b.y
          const ed = Math.hypot(ex, ey)
          if (ed < 34) {
            const push = (34 - ed) / 34
            tx += (ex / (ed || 1)) * push
            ty += (ey / (ed || 1)) * push
          }
          const fx = b.x + b.vx * 0.3 - p.x
          const fy = b.y + b.vy * 0.3 - p.y
          const fd = Math.hypot(fx, fy)
          if (fd < 24) {
            const push = (24 - fd) / 24
            tx -= (fx / (fd || 1)) * push
            ty -= (fy / (fd || 1)) * push
          }
        }
        let mx
        let my
        if (crossHazard) {
          // BFS route around the hazard, with only the lingering-shot dodge blended in.
          mx = dir[0] + tx
          my = dir[1] + ty
          if (myGoal.x > 160 && p.x < 150 && mx < 0) mx = 0
          if (myGoal.x < 160 && p.x > 170 && mx > 0) mx = 0
          if (myGoal.x < 160 && p.x > 200 && p.y > 130) { mx = Math.min(mx, 0); my = Math.min(my, -1) }
          if (myGoal.x > 160 && p.x < 120 && p.y > 130) { mx = Math.max(mx, 0); my = Math.min(my, -1) }
          if (mx === 0 && my === 0) { mx = gx; my = gy }
        } else if (Math.hypot(tx, ty) > 0.2) {
          // Local dodge only: never let it carry a bot through the other open door.
          mx = tx + haz[0]
          my = ty + haz[1]
          if (myGoal.x > 160 && p.x < 150 && mx < 0) mx = 0
          if (myGoal.x < 160 && p.x > 170 && mx > 0) mx = 0
          // Never drift into the other exit's doorway on the way to the goal.
          if (myGoal.x < 160 && p.x > 200 && p.y > 130) { mx = Math.min(mx, 0); my = Math.min(my, -1) }
          if (myGoal.x > 160 && p.x < 120 && p.y > 130) { mx = Math.max(mx, 0); my = Math.min(my, -1) }
          if (mx === 0 && my === 0) { mx = gx; my = gy }
        } else {
          mx = dir[0] + haz[0]
          my = dir[1] + haz[1]
        }
        const ml = Math.hypot(mx, my) || 1
        input[base] = mx / ml
        input[base + 1] = my / ml
        input[base + 2] = gx
        input[base + 3] = gy
      }
      continue
    }
    const near = nearestEnemy(snap, p, room)
    const pick = nearestPickup(snap, p)
    let mx = 0
    let my = 0
    let ax = 0
    let ay = 0
    let fire = 0
    let ability = 0
    let pickup = 0

    // Scripted guildmates skip fresh curses in the vault (no camp follows, and
    // Cursed Mirror can wipe a clustered party against two bosses); earlier
    // floors still grab them so the camp altars have work to do.
    const vaultFloor = snap.floor >= 4
    const wantPickup = pick.pickup && pick.dist < 150 && (!near.enemy || near.dist > 44) && (pick.pickup.kind >= 100 || (p.risk === 0 && !vaultFloor))
    if (wantPickup) {
      const dx = pick.pickup.x - p.x
      const dy = pick.pickup.y - p.y
      const reach = pickupReachFor(p)
      const st = steer(room, snap.covers, p, dx, dy, Math.min(16, Math.max(8, reach - 6)), pick.pickup)
      mx = st[0]; my = st[1]
      ax = dx; ay = dy
      // Bots deliberately press the pickup button once they are in reach.
      if (pick.dist <= reach - 3) pickup = 1
    } else if (near.enemy) {
      const e = near.enemy
      const dx = e.x - p.x
      const dy = e.y - p.y
      const d = Math.hypot(dx, dy) || 1
      const ux = dx / d
      const uy = dy / d
      const side = Math.sin(nowSec * 1.7 + i * 1.9) >= 0 ? 1 : -1
      // Big Stick is a short melee sweep: close in instead of kiting at range.
      const melee = p.weaponId === 7
      const retreatAt = melee ? 16 : 64
      const approachAt = melee ? 30 : 108
      let vx = 0
      let vy = 0
      // Read boss telegraphs: step out of charge/dive lanes, gaze cones, slam
      // circles and storm-strike markers. Humans get the same cues from the canvas.
      const dodge = bossDanger(snap, p)
      const hazard = hazardPush(room, p)
      if (!near.visible) {
        const around = pathDirection(room, snap.covers, p, i, e, nowSec)
        vx = around[0]; vy = around[1]
      } else if (d < retreatAt) {
        vx = -ux * 0.95 - uy * side * 0.55
        vy = -uy * 0.95 + ux * side * 0.55
      } else if (d > approachAt) {
        vx = ux * 0.9 - uy * side * 0.35
        vy = uy * 0.9 + ux * side * 0.35
      } else {
        vx = -uy * side
        vy = ux * side
      }
      // Projectile repulsion + a short look-ahead keeps the demo out of the bullet hell.
      let bx = 0
      let by = 0
      for (const b of snap.bullets) {
        if (b.owner < 100) continue
        const ex = p.x - b.x
        const ey = p.y - b.y
        const ed = Math.hypot(ex, ey)
        if (ed < 52) {
          const push = (52 - ed) / 52
          bx += (ex / (ed || 1)) * push
          by += (ey / (ed || 1)) * push
        }
        const fx = b.x + b.vx * 0.24 - p.x
        const fy = b.y + b.vy * 0.24 - p.y
        const fd = Math.hypot(fx, fy)
        if (fd < 26) {
          const push = (26 - fd) / 26
          bx -= (fx / (fd || 1)) * push
          by -= (fy / (fd || 1)) * push
        }
      }
      if (bx !== 0 || by !== 0) {
        vx += bx * 2.4
        vy += by * 2.4
      }
      vx += dodge[0]
      vy += dodge[1]
      vx += hazard[0]
      vy += hazard[1]
      const door = doorwayPush(p)
      vx += door[0]
      vy += door[1]
      const st = steer(room, snap.covers, p, vx, vy, 14, e)
      mx = st[0]; my = st[1]
      ax = dx; ay = dy
      fire = 1

      if (p.abilityCd <= 0.01) {
        let hurtNear = false
        for (let j = 0; j < 4; j++) {
          if (j === i) continue
          const q = snap.players[j]
          if (q.active && q.hp > 0 && q.hp < q.maxHp && Math.hypot(q.x - p.x, q.y - p.y) <= 70) { hurtNear = true; break }
        }
        if (p.abilityId === 1 && near.visible && p.hp <= 2 && d < 72) {
          // Low health: Pounce away from the pack instead of into it.
          ability = 1
          ax = -dx; ay = -dy
          fire = 0
        } else if (p.abilityId === 1 && d < 52 && near.visible) ability = 1
        else if (p.abilityId === 2 && d < 120 && near.visible) ability = 1
        else if (p.abilityId === 3 && d < 34 && near.visible) {
          let mateNear = false
          for (let j = 0; j < 4; j++) {
            if (j === i) continue
            const q = snap.players[j]
            if (q.active && q.hp > 0 && Math.hypot(q.x - p.x, q.y - p.y) < 38) { mateNear = true; break }
          }
          if (!mateNear) ability = 1
        } else if (p.abilityId === 4 && near.visible) ability = 1
        else if (p.abilityId === 5 && near.visible && d < 170) ability = 1
        else if (p.abilityId === 6 && (p.hp <= p.maxHp - 1 || hurtNear)) ability = 1
        else if (p.abilityId === 7 && near.visible && d < 90) ability = 1
        else if (p.abilityId === 8 && near.visible && d < 55) ability = 1
      }
    }

    input[base] = mx
    input[base + 1] = my
    input[base + 2] = ax
    input[base + 3] = ay
    input[base + 4] = fire
    input[base + 5] = ability
    input[base + 6] = pickup
  }
  return input
}
