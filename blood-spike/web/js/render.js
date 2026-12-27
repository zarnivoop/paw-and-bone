// Canvas 2D renderer for Paw & Bone. Gameplay coordinates are native 320x180 pixels,
// drawn at 4x on a 1280x720 canvas. The Blood engine is renderer-agnostic.

import {
  PLAYER_SLOTS, WEAPONS, CURSES, BLESSINGS, APPRAISER_SPRITE, CRATE_SPRITE, DOOR_SPRITE,
  BOSS_INFO,
} from './data.js?v=0.19.0'

const SCALE = 4
const W = 320
const H = 180
const DIR_INDEX = [0, 1, 3, 2] // engine face (down, left, up, right) -> sheet rows (down, left, right, up)
const DIR_NAME = ['down', 'left', 'right', 'up']
const TAU = Math.PI * 2
const clamp01 = (v) => Math.max(0, Math.min(1, v))

function hexToRgba(hex, alpha) {
  const h = String(hex || '#ffffff').replace('#', '')
  const n = parseInt(h.length === 3 ? h.split('').map((c) => c + c).join('') : h, 16)
  if (!Number.isFinite(n)) return `rgba(255,255,255,${alpha})`
  return `rgba(${(n >> 16) & 255},${(n >> 8) & 255},${n & 255},${alpha})`
}

function bossColor(e) {
  const info = BOSS_INFO[e.kind]
  if (!info) return '#ffb347'
  const i = Math.max(0, Math.min(info.colors.length - 1, (e.phase || 1) - 1))
  return info.colors[i]
}

function enemyBulletStyle(b) {
  if (b.style) return b.style
  if (b.sourceKind === 9) return 20
  if (b.sourceKind === 10) return 21
  if (b.sourceKind === 11) return 22
  if (b.sourceKind === 12) return 23
  if (b.sourceKind === 13) return 25
  return 0
}

/**
 * Which sign a door carries. Room door labels are machine-readable metadata
 * only; the renderer no longer draws label text. The right-hand combat door
 * becomes the contract finish on the final floor, and the camp's north gate
 * uses the onward arrow.
 */
export function doorSignKind(room, index, floorCount = 4) {
  const def = room?.doors?.[index] || {}
  if (def.to === 'shop') return 'shop'
  // The optional side/treasure branch gets its own treasure-chest badge.
  if (def.to === 'side') return 'treasure'
  // A side room's remaining door always leads into the guardian room; it is
  // never a finish seal, even on the route's last map.
  if (room?.stage === 'side') return 'next'
  // Contracts set `finalMap` on the current room so a route that starts deep
  // (e.g. ruins -> vault) or ends early (forest -> oasis) gets the gold seal
  // on the right map. Without it, fall back to the legacy 4-floor rule.
  const finalMap = room?.finalMap
  if (room?.kind === 'shop') return finalMap ? 'finish' : 'exit'
  if (typeof finalMap === 'boolean') return finalMap ? 'finish' : 'next'
  return Number(room?.id || 0) >= Number(floorCount || 4) ? 'finish' : 'next'
}

export class Renderer {
  constructor(canvas) {
    this.canvas = canvas
    this.ctx = canvas.getContext('2d')
    this.ctx.imageSmoothingEnabled = false
    this.images = new Map()
    this.rooms = []
    this.currentRoom = null
    this.shopOptions = null
    this.heroes = PLAYER_SLOTS
    this.enemyMeta = {}
    this.particles = []
    this.rings = []
    this.lines = []
    this.texts = []
    this.shakeT = 0
    this.shakeDur = 0
    this.shakeAmp = 0
    this.flashT = 0
    this.flashDur = 0
    this.flashColor = '255,255,255'
    this.playerWeaponIds = []
    this.now = 0
    // Character animation clock: advances with the simulation (so idle/Fence
    // freeze behind the pause/guide overlays) and never runs backwards.
    this.animNow = 0
  }

  async load(paths) {
    const unique = [...new Set(paths)]
    await Promise.all(unique.map((src) => new Promise((resolve, reject) => {
      if (this.images.has(src)) { resolve(); return }
      const img = new Image()
      img.onload = () => { this.images.set(src, img); resolve() }
      img.onerror = () => reject(new Error(`Could not load ${src}`))
      img.src = src
    })))
  }

  img(src) { return this.images.get(src) }

  clear() {
    this.ctx.setTransform(1, 0, 0, 1, 0, 0)
    this.ctx.clearRect(0, 0, this.canvas.width, this.canvas.height)
  }

  // ---- game feel ---------------------------------------------------------------------------

  shake(amount = 2, duration = 0.22) {
    this.shakeAmp = Math.max(this.shakeAmp, amount)
    this.shakeT = Math.max(this.shakeT, duration)
    this.shakeDur = Math.max(this.shakeDur, duration)
  }

  flash(rgb = '255,255,255', duration = 0.16) {
    this.flashColor = rgb
    this.flashT = Math.max(this.flashT, duration)
    this.flashDur = Math.max(this.flashDur, duration)
  }

  burst(x, y, { count = 10, colors = ['#ffe29a', '#ffb347', '#fff2c8'], speed = 60, life = 0.45, size = 1.8, gravity = 70, spread = Math.PI * 2 } = {}) {
    for (let i = 0; i < count; i++) {
      const a = Math.random() * spread - spread / 2 - Math.PI / 2
      const v = speed * (0.35 + Math.random() * 0.9)
      this.particles.push({
        x, y, vx: Math.cos(a) * v, vy: Math.sin(a) * v,
        life: life * (0.55 + Math.random() * 0.75), maxLife: life,
        size: size * (0.6 + Math.random() * 0.8),
        color: colors[i % colors.length], gravity,
      })
    }
  }

  ring(x, y, { radius = 20, color = '#fff2c8', life = 0.3, width = 2 } = {}) {
    this.rings.push({ x, y, radius, color, life, maxLife: life, width })
  }

  zap(x1, y1, x2, y2, { color = '#9ff2ff', life = 0.22 } = {}) {
    this.lines.push({ x1, y1, x2, y2, color, life, maxLife: life, bend: (Math.random() * 2 - 1) * 5 })
  }

  text(x, y, str, color = '#fff2c8', big = false) {
    this.texts.push({ x, y, str, color, life: 0.75, maxLife: 0.75, big })
  }

  update(dt) {
    this.animNow += dt
    for (const p of this.particles) {
      p.life -= dt
      p.x += p.vx * dt
      p.y += p.vy * dt
      p.vy += p.gravity * dt
      p.vx *= 0.985
    }
    this.particles = this.particles.filter((p) => p.life > 0)
    for (const r of this.rings) r.life -= dt
    this.rings = this.rings.filter((r) => r.life > 0)
    for (const l of this.lines) l.life -= dt
    this.lines = this.lines.filter((l) => l.life > 0)
    for (const t of this.texts) { t.life -= dt; t.y -= 12 * dt }
    this.texts = this.texts.filter((t) => t.life > 0)
    if (this.shakeT > 0) {
      this.shakeT = Math.max(0, this.shakeT - dt)
      if (this.shakeT === 0) this.shakeAmp = 0
    }
    if (this.flashT > 0) this.flashT = Math.max(0, this.flashT - dt)
  }

  /** Drop combat FX when the guild walks into a different map. */
  resetEffects() {
    this.particles = []
    this.rings = []
    this.lines = []
    this.texts = []
    this.shakeT = 0
    this.shakeDur = 0
    this.shakeAmp = 0
    this.flashT = 0
    this.flashDur = 0
  }

  // ---- draw ---------------------------------------------------------------------------------

  roomFor(floor) {
    return this.rooms.find((r) => r.id === floor) || this.rooms[0] || null
  }

  draw(snap, { now = 0 } = {}) {
    const ctx = this.ctx
    this.clear()
    this.now = now
    ctx.save()
    ctx.imageSmoothingEnabled = false
    ctx.setTransform(SCALE, 0, 0, SCALE, 0, 0)
    if (this.shakeT > 0) {
      const k = this.shakeDur > 0 ? this.shakeT / this.shakeDur : 0
      const amp = this.shakeAmp * k
      ctx.translate((Math.random() * 2 - 1) * amp, (Math.random() * 2 - 1) * amp)
    }
    if (!snap) {
      // Lobby backdrop is captured as the forest room.
      const lobbyRoom = this.roomFor(1)
      const bg0 = lobbyRoom ? this.img(lobbyRoom.bg) : null
      if (bg0) ctx.drawImage(bg0, 0, 0, W, H)
      ctx.restore()
      return
    }

    this.playerWeaponIds = snap.players.map((p) => p.weaponId)
    const room = this.currentRoom || this.roomFor(snap.floor) || { bg: '' }
    const bg = this.img(room.bg)
    if (bg) ctx.drawImage(bg, 0, 0, W, H)
    else { ctx.fillStyle = '#18201c'; ctx.fillRect(0, 0, W, H) }

    for (let d = 0; d < (snap.doors || []).length; d++) {
      if (snap.doors[d].active) this.drawDoor(ctx, snap.doors[d], room, d, now)
    }
    if (room.kind === 'shop') this.drawShopGround(ctx, snap, room, now)
    for (const k of snap.pickups) this.drawPickup(ctx, k, now)
    for (const c of snap.covers) this.drawCover(ctx, c, room)
    this.drawBossTelegraphs(ctx, snap, now)

    // Actors sorted by feet so the room reads as a 3/4 space.
    const actors = []
    for (const e of snap.enemies) actors.push({ y: e.y, draw: () => this.drawEnemy(ctx, e, now) })
    if (room.kind === 'shop' && room.fence) {
      actors.push({ y: room.fence.y, draw: () => this.drawFence(ctx, now, room.fence) })
    }
    // The counter foreground crop and the shop displays belong to the cart, not
    // the floor. Give them their own feet depth so they cover the Fence, who
    // stands behind the counter, but never a hero standing in front of it.
    let fgBottom = 0
    if (bg && room.foreground) {
      for (const [fx, fy, fw, fh] of room.foreground) {
        fgBottom = Math.max(fgBottom, fy + fh)
        actors.push({ y: fy + fh, draw: () => ctx.drawImage(bg, fx, fy, fw, fh, fx, fy, fw, fh) })
      }
    }
    if (room.kind === 'shop') {
      const displayY = fgBottom > 0 ? fgBottom + 0.01 : 100.01
      actors.push({ y: displayY, draw: () => this.drawShopDisplays(ctx, snap, room, now) })
    }
    for (let i = 0; i < 4; i++) {
      const p = snap.players[i]
      if (p.active) actors.push({ y: p.y, draw: () => this.drawPlayer(ctx, i, p, now) })
    }
    actors.sort((a, b) => a.y - b.y)
    for (const a of actors) a.draw()

    for (const b of snap.bullets) this.drawBullet(ctx, b, now)
    this.drawEffects(ctx, now)
    ctx.restore()

    if (this.flashT > 0) {
      const k = this.flashDur > 0 ? this.flashT / this.flashDur : 0
      ctx.save()
      ctx.setTransform(1, 0, 0, 1, 0, 0)
      ctx.fillStyle = `rgba(${this.flashColor},${0.28 * k})`
      ctx.fillRect(0, 0, this.canvas.width, this.canvas.height)
      ctx.restore()
    }
  }

  drawShadow(ctx, x, y, rx = 7, ry = 2.6, alpha = 0.24) {
    ctx.save()
    ctx.fillStyle = `rgba(20, 14, 10, ${alpha})`
    ctx.beginPath()
    ctx.ellipse(x, y, rx, ry, 0, 0, Math.PI * 2)
    ctx.fill()
    ctx.restore()
  }

  drawIcon(ctx, src, x, y, maxSize) {
    const img = this.img(src)
    if (!img) return
    const s = Math.min(maxSize / img.width, maxSize / img.height)
    const w = img.width * s
    const h = img.height * s
    ctx.drawImage(img, x - w / 2, y - h / 2, w, h)
  }

  drawPlayer(ctx, slot, p, now) {
    const def = this.heroes?.[slot] || PLAYER_SLOTS[slot]
    const dead = p.hp <= 0
    const slow = p.slowT > 0.05
    const img = this.img(def.sheet)
    const groundY = p.y + 8
    this.drawShadow(ctx, p.x, groundY, 7.5, 2.7)
    ctx.save()
    ctx.strokeStyle = def.color
    ctx.globalAlpha = dead ? 0.45 : 0.85
    ctx.lineWidth = 1.4
    ctx.beginPath()
    ctx.ellipse(p.x, groundY, 8.2, 3.2, 0, 0, Math.PI * 2)
    ctx.stroke()
    ctx.restore()

    if (dead) {
      if (img) {
        const row = DIR_INDEX[Math.max(0, Math.min(3, p.face))]
        ctx.save()
        ctx.globalAlpha = 0.75
        ctx.drawImage(img, 9 * 20, row * 20, 20, 20, p.x - 10, p.y - 10, 20, 20)
        ctx.restore()
      }
      ctx.save()
      ctx.fillStyle = 'rgba(10, 8, 12, .42)'
      ctx.beginPath()
      ctx.ellipse(p.x, groundY, 8.5, 3.4, 0, 0, Math.PI * 2)
      ctx.fill()
      ctx.restore()
      return
    }

    if (p.shield > 0) {
      ctx.save()
      ctx.strokeStyle = `rgba(120, 230, 255, ${0.55 + Math.sin(now * 5 + slot) * 0.2})`
      ctx.lineWidth = 1.4
      ctx.beginPath()
      ctx.ellipse(p.x, p.y - 1, 11.5, 12.5, 0, 0, Math.PI * 2)
      ctx.stroke()
      ctx.restore()
    }

    if (img) {
      const row = DIR_INDEX[Math.max(0, Math.min(3, p.face))]
      let col = 0
      if (p.hit > 0) col = 8
      else if (p.attackT > 0) col = p.attackT > 0.09 ? 6 : 7
      else if (p.moving) col = 2 + (Math.floor(p.anim * 11) % 4)
      // The hero sheet's authored idle loop is frames [0, 1] at 2.5 fps
      // (frame 1 lifts the body 1px and flicks the tail; Marmalade winks).
      // p.anim is only advanced by Blood while moving, so idle must use the
      // renderer clock. The per-slot phase keeps the guildmates out of sync.
      else col = Math.floor(this.animNow * 2.5 + slot * 0.37) % 2
      ctx.save()
      if (p.hit > 0) ctx.filter = 'brightness(2.4)'
      else if (slow) ctx.filter = 'saturate(0.32) brightness(0.9)'
      if (p.invulnT > 0 && Math.floor(now * 18) % 2 === 0) ctx.globalAlpha = 0.55
      ctx.drawImage(img, col * 20, row * 20, 20, 20, p.x - 10, p.y - 10, 20, 20)
      ctx.restore()
    } else {
      ctx.save()
      ctx.fillStyle = def.color
      ctx.beginPath()
      ctx.arc(p.x, p.y - 2, 7, 0, Math.PI * 2)
      ctx.fill()
      ctx.restore()
    }

    // Small player marker above the head.
    ctx.save()
    ctx.fillStyle = def.color
    ctx.beginPath()
    ctx.moveTo(p.x, p.y - 20)
    ctx.lineTo(p.x - 3, p.y - 16.8)
    ctx.lineTo(p.x + 3, p.y - 16.8)
    ctx.closePath()
    ctx.fill()
    ctx.restore()

    // Petrified: Basilisk stone shards slow the hero; show grey stone cracks
    // around the feet and a draining stone timer above the head.
    if (slow) {
      ctx.save()
      ctx.strokeStyle = 'rgba(232, 223, 182, 0.85)'
      ctx.lineWidth = 1.2
      ctx.beginPath()
      ctx.ellipse(p.x, groundY, 8.6, 3.4, 0, 0, TAU)
      ctx.stroke()
      ctx.strokeStyle = 'rgba(255, 240, 190, 0.75)'
      ctx.lineWidth = 0.9
      ctx.beginPath()
      ctx.moveTo(p.x - 5.5, groundY - 1.4); ctx.lineTo(p.x - 2.8, groundY + 0.8); ctx.lineTo(p.x - 1.2, groundY - 0.6); ctx.lineTo(p.x + 1.6, groundY + 1.2)
      ctx.moveTo(p.x + 2.2, groundY - 1.6); ctx.lineTo(p.x + 4.4, groundY + 0.2); ctx.lineTo(p.x + 6.2, groundY - 0.8)
      ctx.stroke()
      const frac = Math.max(0, Math.min(1, p.slowT / 1.9))
      ctx.strokeStyle = '#ffe6a0'
      ctx.lineWidth = 1.4
      ctx.beginPath()
      ctx.arc(p.x, p.y - 21, 3.3, -Math.PI / 2, -Math.PI / 2 + TAU * frac)
      ctx.stroke()
      ctx.restore()
    }

    // Attack swipe so shots read as coming from the character, not just the muzzle.
    if (p.attackT > 0) {
      const k = Math.min(1, p.attackT / 0.18)
      const a = Math.atan2(p.aimY, p.aimX)
      ctx.save()
      const wdef = WEAPONS[p.weaponId]
      if (wdef && wdef.behavior === 'melee') {
        // Big Stick: a wide two-arc sweep that matches the engine's 34px / ~128° cone.
        const half = ((wdef.arc || 128) * Math.PI) / 360
        const reach = wdef.reach || 34
        ctx.strokeStyle = '#ffe9a8'
        ctx.globalAlpha = 0.9 * k
        ctx.lineWidth = 3.4
        ctx.beginPath()
        ctx.arc(p.x, p.y - 2, reach * 0.88, a - half, a + half)
        ctx.stroke()
        ctx.strokeStyle = def.color
        ctx.globalAlpha = 0.55 * k
        ctx.lineWidth = 1.4
        ctx.beginPath()
        ctx.arc(p.x, p.y - 2, reach * 0.62, a - half * 0.8, a + half * 0.8)
        ctx.stroke()
      } else {
        ctx.strokeStyle = def.color
        ctx.globalAlpha = 0.75 * k
        ctx.lineWidth = 1.6
        ctx.beginPath()
        ctx.arc(p.x, p.y - 2, 12, a - 0.5, a + 0.5)
        ctx.stroke()
      }
      ctx.restore()
    }

    // Curse icons above the head.
    const curses = Object.keys(CURSES).map(Number).filter((id) => (p.curse & (1 << (id - 1))) !== 0).sort((a, b) => a - b).map((id) => CURSES[id].icon)
    curses.forEach((icon, i) => {
      const x = p.x + (i - (curses.length - 1) / 2) * 10
      ctx.save()
      ctx.fillStyle = 'rgba(40, 20, 56, .78)'
      ctx.beginPath()
      ctx.arc(x, p.y - 29, 5.4, 0, Math.PI * 2)
      ctx.fill()
      ctx.restore()
      this.drawIcon(ctx, icon, x, p.y - 29, 9)
    })

    if (p.pulse > 0) {
      const k = Math.max(0, Math.min(1, p.pulse / 0.25))
      ctx.save()
      ctx.strokeStyle = def.color
      ctx.globalAlpha = k
      ctx.lineWidth = 2
      ctx.beginPath()
      ctx.arc(p.x, p.y, 32 - k * 6, 0, Math.PI * 2)
      ctx.stroke()
      ctx.restore()
    }
    if (p.zoomiesT > 0) {
      ctx.save()
      ctx.strokeStyle = def.color
      ctx.globalAlpha = 0.35
      ctx.lineWidth = 1
      for (let i = 0; i < 3; i++) {
        const bx = p.x - p.aimX * (14 + i * 4)
        const by = p.y - p.aimY * (14 + i * 4)
        ctx.beginPath()
        ctx.moveTo(bx - p.aimY * 3, by + p.aimX * 3)
        ctx.lineTo(bx + p.aimY * 3, by - p.aimX * 3)
        ctx.stroke()
      }
      ctx.restore()
    }
    if (p.hit > 0) {
      ctx.save()
      ctx.strokeStyle = 'rgba(255, 90, 70, .9)'
      ctx.lineWidth = 1.4
      ctx.beginPath()
      ctx.arc(p.x, p.y - 2, 12, 0, Math.PI * 2)
      ctx.stroke()
      ctx.restore()
    }

    // Aim reticle (kept subtle so four players stay legible).
    const ax = p.x + p.aimX * 18
    const ay = p.y + p.aimY * 18
    ctx.save()
    ctx.strokeStyle = def.color
    ctx.globalAlpha = 0.7
    ctx.lineWidth = 1
    ctx.beginPath()
    ctx.moveTo(ax - 2.5, ay); ctx.lineTo(ax + 2.5, ay)
    ctx.moveTo(ax, ay - 2.5); ctx.lineTo(ax, ay + 2.5)
    ctx.stroke()
    ctx.restore()
  }

  drawEnemy(ctx, e, now) {
    const baseMeta = this.enemyMeta[e.kind] || this.enemyMeta[String(e.kind)]
    if (!baseMeta) return
    // Phase forms live beside the base sheet in enemies.json; a missing form
    // falls back to the base sheet so alt forms stay optional.
    const form = Array.isArray(baseMeta.forms) ? baseMeta.forms[e.phase - 1] : null
    const meta = form
      ? { ...baseMeta, ...form, animations: { ...(baseMeta.animations || {}), ...(form.animations || {}) } }
      : baseMeta
    const formScale = meta.scale || 1
    // barGap is the visible top of the idle art above the ground pivot (from
    // prepare_boss_v11_assets.py); it keeps bars and markers off the frame's
    // transparent padding.
    const barGap = meta.barGap || 0
    const visibleTop = barGap > 0 ? e.y + 8 - barGap * formScale : null
    const img = this.img(meta.img)
    const radius = e.radius || 6.5
    if (e.kind >= 9) this.drawBossAura(ctx, e, now, radius * formScale)
    this.drawShadow(ctx, e.x, e.y + 8, Math.max(5, radius * 1.1 * formScale), 2.5)
    let topY = e.y - 8
    let bottomY = e.y + 8
    if (meta.type === '0x72') {
      const row = (e.moving || e.attackT > 0) ? meta.runRow : meta.idleRow
      const fps = e.moving ? 11 : 6
      const col = Math.floor(e.anim * fps) % meta.frames
      const w = meta.cellW
      const h = meta.cellH
      topY = e.y + 8 - h
      if (img) {
        ctx.save()
        if (e.hit > 0) ctx.filter = 'brightness(2.6)'
        if (e.face === 1) {
          ctx.translate(e.x, 0)
          ctx.scale(-1, 1)
          ctx.drawImage(img, col * w, row * h, w, h, -w / 2, topY, w, h)
        } else {
          ctx.drawImage(img, col * w, row * h, w, h, e.x - w / 2, topY, w, h)
        }
        ctx.restore()
      }
    } else {
      const dir = DIR_NAME[DIR_INDEX[Math.max(0, Math.min(3, e.face))]]
      const anims = meta.animations || {}
      let anim = 'idle'
      if (e.attackT > 0 && anims.attack) anim = 'attack'
      else if (e.moving && anims.walk) anim = 'walk'
      const a = anims[anim] || anims.idle
      if (a && img) {
        const row = a.rows[dir]
        let col
        if (anim === 'attack') {
          const total = 0.34
          const t = Math.max(0, Math.min(1, 1 - e.attackT / total))
          col = Math.min(a.frames - 1, Math.floor(t * a.frames))
        } else {
          col = Math.floor(e.anim * a.fps) % a.frames
        }
        const w = meta.frameW
        const h = meta.frameH
        const dx = e.x - meta.pivot[0] * formScale
        const dy = e.y + 8 - meta.pivot[1] * formScale
        topY = dy + 6 * formScale
        if (e.hit > 0) ctx.save()
        if (e.hit > 0) ctx.filter = (e.kind >= 9 && e.shiftT > 0) ? 'brightness(1.8) saturate(1.35)' : 'brightness(2.4)'
        ctx.drawImage(img, col * w, row * h, w, h, dx, dy, w * formScale, h * formScale)
        if (e.hit > 0) ctx.restore()
      }
    }

    // Aggro marker: a little red exclamation when an enemy has noticed a player.
    if (e.aggro && e.kind < 9) {
      ctx.save()
      ctx.font = 'bold 8px NormalFont, monospace'
      ctx.textAlign = 'center'
      ctx.lineWidth = 2
      ctx.strokeStyle = 'rgba(30, 10, 10, .95)'
      ctx.fillStyle = e.attackT > 0 ? '#fff2c8' : e.kind >= 9 ? bossColor(e) : '#ff7a5c'
      const y = topY - 2
      ctx.strokeText('!', e.x, y)
      ctx.fillText('!', e.x, y)
      ctx.restore()
    }

    // Boss health lives in the wide Gungeon-style HUD; only ordinary enemies
    // keep a small floating bar.
    if (e.hp < e.maxHp && e.kind < 9) {
      const w = Math.max(12, Math.min(30, radius * 2.6))
      const y = (visibleTop ?? topY) - 7
      ctx.save()
      ctx.fillStyle = 'rgba(20, 14, 12, .85)'
      ctx.fillRect(e.x - w / 2, y, w, 2.4)
      ctx.fillStyle = '#ff6b5e'
      ctx.fillRect(e.x - w / 2 + 0.5, y + 0.5, (w - 1) * Math.max(0, e.hp / e.maxHp), 1.4)
      ctx.restore()
    }
  }

  drawBossAura(ctx, e, now, radius) {
    const info = BOSS_INFO[e.kind]
    if (!info) return
    const color = bossColor(e)
    const shifting = e.shiftT > 0
    const base = Math.max(13, radius * 1.75)
    const pulse = 0.5 + 0.5 * Math.sin(now * 4.2 + e.x * 0.11)
    ctx.save()
    ctx.globalCompositeOperation = 'lighter'
    const grad = ctx.createRadialGradient(e.x, e.y + 4, 1, e.x, e.y + 4, base)
    grad.addColorStop(0, hexToRgba(color, shifting ? 0.66 : 0.28 + 0.08 * pulse))
    grad.addColorStop(0.55, hexToRgba(color, shifting ? 0.32 : 0.12 + 0.05 * pulse))
    grad.addColorStop(1, hexToRgba(color, 0))
    ctx.fillStyle = grad
    ctx.beginPath()
    ctx.ellipse(e.x, e.y + 4, base, base * 0.62, 0, 0, TAU)
    ctx.fill()
    if (shifting) {
      const k = clamp01(1 - e.shiftT / 1.05)
      for (let i = 0; i < 3; i++) {
        const phase = (k + i / 3) % 1
        const rr = 9 + phase * base * 1.9
        ctx.strokeStyle = hexToRgba(color, 0.55 * (1 - phase))
        ctx.lineWidth = 1.6
        ctx.beginPath()
        ctx.ellipse(e.x, e.y + 4, rr, rr * 0.55, 0, 0, TAU)
        ctx.stroke()
      }
      // Rising light column sells the transformation beat.
      const pillar = ctx.createLinearGradient(0, e.y - 78, 0, e.y + 8)
      pillar.addColorStop(0, hexToRgba(color, 0))
      pillar.addColorStop(0.55, hexToRgba(color, 0.16))
      pillar.addColorStop(1, hexToRgba(color, 0.42))
      ctx.fillStyle = pillar
      ctx.fillRect(e.x - base * 0.5, e.y - 78, base, 86)
    }
    ctx.restore()
  }

  drawBossTelegraphs(ctx, snap, now) {
    for (const e of snap.enemies) {
      if (e.kind < 9 || e.kind > 13 || e.shiftT > 0 || !e.specialKind) continue
      const color = bossColor(e)
      if (e.kind === 9) this.drawTelegraphKitsune(ctx, e, now, color)
      else if (e.kind === 10) this.drawTelegraphBasilisk(ctx, e, now, color)
      else if (e.kind === 11) this.drawTelegraphOwlbear(ctx, e, now, color)
      else if (e.kind === 12) this.drawTelegraphGriffin(ctx, e, now, color)
      else if (e.kind === 13) this.drawTelegraphKingSlime(ctx, e, now, color)
    }
  }

  drawTelegraphKingSlime(ctx, e, now, color) {
    if (e.specialKind !== 1 && e.specialKind !== 2) return
    const reach = e.phase === 1 ? 20 : 24
    const x = e.specialX
    const y = e.specialY
    const windup = e.phase === 1 ? 0.72 : 0.62
    const t = e.specialKind === 1 ? clamp01(1 - e.specialT / windup) : 1
    ctx.save()
    // Dotted leap path from the current spot to the marked landing.
    ctx.strokeStyle = hexToRgba(color, 0.42)
    ctx.setLineDash([3, 3])
    ctx.lineWidth = 1.2
    ctx.beginPath(); ctx.moveTo(e.x, e.y); ctx.lineTo(x, y); ctx.stroke()
    ctx.setLineDash([])
    const grad = ctx.createRadialGradient(x, y, 1, x, y, reach)
    grad.addColorStop(0, hexToRgba(color, 0.32 + 0.22 * t))
    grad.addColorStop(0.75, hexToRgba(color, 0.14 + 0.10 * t))
    grad.addColorStop(1, hexToRgba(color, 0.02))
    ctx.fillStyle = grad
    ctx.beginPath(); ctx.arc(x, y, reach, 0, TAU); ctx.fill()
    ctx.strokeStyle = color
    ctx.globalAlpha = 0.65 + 0.25 * Math.sin(now * 24)
    ctx.lineWidth = 1.8
    ctx.beginPath(); ctx.arc(x, y, reach, 0, TAU); ctx.stroke()
    ctx.globalAlpha = 0.85
    ctx.lineWidth = 1.4
    ctx.beginPath(); ctx.arc(x, y, Math.max(1, reach * t), 0, TAU); ctx.stroke()
    for (let k = 0; k < 7; k++) {
      const a = k * TAU / 7 + now * 0.8
      const rr = reach + 4 + (k % 2) * 3
      ctx.fillStyle = color
      ctx.globalAlpha = 0.55 + 0.3 * Math.sin(now * 6 + k)
      ctx.beginPath(); ctx.arc(x + Math.cos(a) * rr, y + Math.sin(a) * rr, 1.6, 0, TAU); ctx.fill()
    }
    ctx.globalAlpha = 0.75
    ctx.strokeStyle = '#eaffd8'
    ctx.lineWidth = 1.1
    for (let k = 0; k < 5; k++) {
      const a = -Math.PI / 2 + (k - 2) * 0.38
      ctx.beginPath()
      ctx.moveTo(x + Math.cos(a) * 4, y + Math.sin(a) * 4)
      ctx.lineTo(x + Math.cos(a) * (reach * 0.55), y + Math.sin(a) * (reach * 0.55))
      ctx.stroke()
    }
    ctx.restore()
  }

  drawTelegraphKitsune(ctx, e, now, color) {
    if (e.specialKind !== 1) return
    const total = e.phase === 1 ? 0.34 : 0.28
    const t = clamp01(1 - e.specialT / total)
    const x = e.specialX
    const y = e.specialY
    ctx.save()
    ctx.globalCompositeOperation = 'lighter'
    ctx.strokeStyle = hexToRgba(color, 0.32)
    ctx.setLineDash([3, 3])
    ctx.lineWidth = 1
    ctx.beginPath(); ctx.moveTo(e.x, e.y); ctx.lineTo(x, y); ctx.stroke()
    ctx.setLineDash([])
    ctx.strokeStyle = color
    ctx.globalAlpha = 0.65 + 0.25 * Math.sin(now * 26)
    ctx.lineWidth = 1.6
    ctx.beginPath(); ctx.ellipse(x, y + 5, 8 + t * 4, 3.6 + t * 1.6, 0, 0, TAU); ctx.stroke()
    ctx.globalAlpha = 0.85
    ctx.setLineDash([2, 2])
    ctx.lineWidth = 1
    ctx.beginPath(); ctx.arc(x, y, 3 + (1 - t) * 5, 0, TAU); ctx.stroke()
    ctx.setLineDash([])
    for (let k = 0; k < 5; k++) {
      const a = now * 2.4 + k * TAU / 5
      ctx.fillStyle = color
      ctx.globalAlpha = 0.78
      ctx.beginPath(); ctx.arc(x + Math.cos(a) * 10, y + Math.sin(a) * 5 - 3, 1.4, 0, TAU); ctx.fill()
    }
    ctx.restore()
  }

  drawTelegraphBasilisk(ctx, e, now, color) {
    if (e.specialKind !== 1) return
    const total = e.phase === 1 ? 0.95 : 0.80
    const t = clamp01(1 - e.specialT / total)
    const half = e.phase === 1 ? 0.36 : 0.48
    const range = e.phase === 1 ? 104 : 116
    const ox = e.x
    const oy = e.y - 2
    ctx.save()
    const grad = ctx.createRadialGradient(ox, oy, 8, ox, oy, range)
    grad.addColorStop(0, hexToRgba(color, 0.28 + 0.18 * t))
    grad.addColorStop(0.75, hexToRgba(color, 0.10 + 0.10 * t))
    grad.addColorStop(1, hexToRgba(color, 0.01))
    ctx.fillStyle = grad
    ctx.beginPath()
    ctx.moveTo(ox, oy)
    ctx.arc(ox, oy, range, e.specialDir - half, e.specialDir + half)
    ctx.closePath()
    ctx.fill()
    ctx.strokeStyle = '#ffe6a0'
    ctx.globalAlpha = 0.45 + 0.4 * t
    ctx.lineWidth = 1.2
    for (const s of [-1, 1]) {
      const a = e.specialDir + half * s
      ctx.beginPath()
      ctx.moveTo(ox + Math.cos(a) * 6, oy + Math.sin(a) * 6)
      ctx.lineTo(ox + Math.cos(a) * range, oy + Math.sin(a) * range)
      ctx.stroke()
    }
    // Stone eye focusing at the cone's origin.
    const ex = ox + Math.cos(e.specialDir) * 11
    const ey = oy + Math.sin(e.specialDir) * 11
    ctx.globalAlpha = 0.85
    ctx.fillStyle = '#fff2c8'
    ctx.beginPath(); ctx.ellipse(ex, ey, 4.2, 2.3, e.specialDir, 0, TAU); ctx.fill()
    ctx.fillStyle = '#3c3320'
    ctx.beginPath(); ctx.arc(ex + Math.cos(e.specialDir), ey + Math.sin(e.specialDir), 1.5, 0, TAU); ctx.fill()
    // Charge arc across the cone's far edge.
    ctx.strokeStyle = '#fff0b8'
    ctx.globalAlpha = 0.8
    ctx.lineWidth = 1.6
    ctx.beginPath(); ctx.arc(ox, oy, range, e.specialDir - half, e.specialDir - half + 2 * half * t); ctx.stroke()
    // A few rune ticks along the edges.
    for (let k = 0; k < 5; k++) {
      const rr = 22 + k * 17
      ctx.globalAlpha = 0.25 + 0.3 * t
      ctx.lineWidth = 1
      for (const s of [-1, 1]) {
        const a = e.specialDir + half * s
        ctx.beginPath()
        ctx.moveTo(ox + Math.cos(a) * rr, oy + Math.sin(a) * rr)
        ctx.lineTo(ox + Math.cos(a - s * 0.06) * (rr + 4), oy + Math.sin(a - s * 0.06) * (rr + 4))
        ctx.stroke()
      }
    }
    ctx.restore()
  }

  drawTelegraphOwlbear(ctx, e, now, color) {
    if (e.specialKind === 1 || e.specialKind === 2) {
      const dir = e.specialDir || 0
      const ux = Math.cos(dir)
      const uy = Math.sin(dir)
      const px = -uy
      const py = ux
      const ox = e.x
      const oy = e.y + 4
      const halfW = (e.radius || 9) + 3
      const len = 142
      const windup = e.phase === 1 ? 0.65 : 0.56
      const t = e.specialKind === 1 ? clamp01(1 - e.specialT / windup) : 1
      const alpha = e.specialKind === 2 ? 0.5 : 1
      ctx.save()
      const grad = ctx.createLinearGradient(ox, oy, ox + ux * len, oy + uy * len)
      grad.addColorStop(0, hexToRgba(color, (0.14 + 0.24 * t) * alpha))
      grad.addColorStop(0.7, hexToRgba(color, (0.08 + 0.16 * t) * alpha))
      grad.addColorStop(1, hexToRgba(color, 0))
      ctx.fillStyle = grad
      ctx.beginPath()
      ctx.moveTo(ox + px * halfW, oy + py * halfW)
      ctx.lineTo(ox + ux * len + px * halfW, oy + uy * len + py * halfW)
      ctx.lineTo(ox + ux * len - px * halfW, oy + uy * len - py * halfW)
      ctx.lineTo(ox - px * halfW, oy - py * halfW)
      ctx.closePath()
      ctx.fill()
      ctx.strokeStyle = '#ffd08a'
      ctx.globalAlpha = (0.35 + 0.45 * t) * alpha
      ctx.lineWidth = 1.3
      for (let s = 18; s < len - 8; s += 18) {
        const cx = ox + ux * s
        const cy = oy + uy * s
        ctx.beginPath()
        ctx.moveTo(cx - ux * 5 + px * 6, cy - uy * 5 + py * 6)
        ctx.lineTo(cx + ux * 2, cy + uy * 2)
        ctx.lineTo(cx - ux * 5 - px * 6, cy - uy * 5 - py * 6)
        ctx.stroke()
      }
      ctx.globalAlpha = 0.55 * alpha
      ctx.lineWidth = 1
      for (const s of [-1, 1]) {
        ctx.beginPath()
        ctx.moveTo(ox + px * halfW * s, oy + py * halfW * s)
        ctx.lineTo(ox + ux * len + px * halfW * s, oy + uy * len + py * halfW * s)
        ctx.stroke()
      }
      ctx.restore()
      return
    }
    if (e.specialKind === 3) {
      const total = 0.72
      const t = clamp01(1 - e.specialT / total)
      const r = 28
      ctx.save()
      const grad = ctx.createRadialGradient(e.x, e.y, 2, e.x, e.y, r)
      grad.addColorStop(0, hexToRgba(color, 0.30 + 0.25 * t))
      grad.addColorStop(1, hexToRgba(color, 0.04))
      ctx.fillStyle = grad
      ctx.beginPath(); ctx.arc(e.x, e.y, r, 0, TAU); ctx.fill()
      ctx.strokeStyle = '#ffd08a'
      ctx.globalAlpha = 0.65 + 0.25 * Math.sin(now * 24)
      ctx.lineWidth = 1.8
      ctx.beginPath(); ctx.arc(e.x, e.y, r, 0, TAU); ctx.stroke()
      ctx.globalAlpha = 0.85
      ctx.lineWidth = 1.4
      ctx.beginPath(); ctx.arc(e.x, e.y, Math.max(1, r * t), 0, TAU); ctx.stroke()
      ctx.globalAlpha = 0.6
      ctx.lineWidth = 1
      for (let k = 0; k < 8; k++) {
        const a = k * TAU / 8
        ctx.beginPath()
        ctx.moveTo(e.x + Math.cos(a) * (r - 4), e.y + Math.sin(a) * (r - 4))
        ctx.lineTo(e.x + Math.cos(a) * r, e.y + Math.sin(a) * r)
        ctx.stroke()
      }
      ctx.restore()
    }
  }

  drawTelegraphGriffin(ctx, e, now, color) {
    if (e.specialKind === 1 || e.specialKind === 2) {
      const tx = e.specialX
      const ty = e.specialY
      const dx = tx - e.x
      const dy = ty - e.y
      const len = Math.hypot(dx, dy)
      if (len < 2) return
      const ux = dx / len
      const uy = dy / len
      const px = -uy
      const py = ux
      const halfW = 11
      const windup = e.phase === 1 ? 0.66 : e.phase === 2 ? 0.58 : 0.50
      const t = e.specialKind === 1 ? clamp01(1 - e.specialT / windup) : 1
      const alpha = e.specialKind === 2 ? 0.55 : 1
      ctx.save()
      const grad = ctx.createLinearGradient(e.x, e.y, tx, ty)
      grad.addColorStop(0, hexToRgba(color, (0.14 + 0.2 * t) * alpha))
      grad.addColorStop(1, hexToRgba(color, (0.06 + 0.14 * t) * alpha))
      ctx.fillStyle = grad
      ctx.beginPath()
      ctx.moveTo(e.x + px * halfW, e.y + py * halfW)
      ctx.lineTo(tx + px * halfW, ty + py * halfW)
      ctx.lineTo(tx - px * halfW, ty - py * halfW)
      ctx.lineTo(e.x - px * halfW, e.y - py * halfW)
      ctx.closePath()
      ctx.fill()
      ctx.strokeStyle = hexToRgba('#e8f4ff', 0.7 * alpha)
      ctx.lineWidth = 1
      ctx.setLineDash([4, 4])
      ctx.beginPath()
      ctx.moveTo(e.x + px * halfW, e.y + py * halfW); ctx.lineTo(tx + px * halfW, ty + py * halfW)
      ctx.moveTo(e.x - px * halfW, e.y - py * halfW); ctx.lineTo(tx - px * halfW, ty - py * halfW)
      ctx.stroke()
      ctx.setLineDash([])
      ctx.strokeStyle = hexToRgba('#ffffff', 0.55 + 0.25 * t)
      ctx.lineWidth = 1.2
      ctx.setLineDash([2, 5])
      ctx.beginPath(); ctx.moveTo(e.x, e.y); ctx.lineTo(tx, ty); ctx.stroke()
      ctx.setLineDash([])
      ctx.strokeStyle = color
      ctx.globalAlpha = 0.7 + 0.25 * Math.sin(now * 22)
      ctx.lineWidth = 1.6
      ctx.beginPath(); ctx.ellipse(tx, ty + 4, 11 + 3 * t, 4.6 + 1.2 * t, 0, 0, TAU); ctx.stroke()
      ctx.globalAlpha = 0.8
      ctx.fillStyle = color
      const ah = 7
      ctx.beginPath()
      ctx.moveTo(tx + ux * ah, ty + uy * ah)
      ctx.lineTo(tx - ux * 4 + px * 6, ty - uy * 4 + py * 6)
      ctx.lineTo(tx - ux * 4 - px * 6, ty - uy * 4 - py * 6)
      ctx.closePath()
      ctx.fill()
      ctx.restore()
      return
    }
    if (e.specialKind === 3) {
      const t = clamp01(1 - e.specialT / 0.84)
      const x = e.specialX
      const y = e.specialY
      const r = 17
      ctx.save()
      ctx.globalCompositeOperation = 'lighter'
      const grad = ctx.createRadialGradient(x, y, 1, x, y, r)
      grad.addColorStop(0, hexToRgba(color, 0.28 + 0.26 * t))
      grad.addColorStop(1, hexToRgba(color, 0.02))
      ctx.fillStyle = grad
      ctx.beginPath(); ctx.arc(x, y, r, 0, TAU); ctx.fill()
      ctx.strokeStyle = '#fff2a8'
      ctx.globalAlpha = 0.65 + 0.25 * Math.sin(now * 28)
      ctx.lineWidth = 1.5
      ctx.beginPath(); ctx.arc(x, y, r, 0, TAU); ctx.stroke()
      ctx.globalAlpha = 0.85
      ctx.lineWidth = 1.3
      ctx.beginPath(); ctx.arc(x, y, Math.max(1, r * (1 - t)), 0, TAU); ctx.stroke()
      ctx.globalAlpha = 0.5
      ctx.strokeStyle = '#fff8d8'
      ctx.lineWidth = 1
      ctx.beginPath()
      ctx.moveTo(x - r - 4, y); ctx.lineTo(x + r + 4, y)
      ctx.moveTo(x, y - r - 4); ctx.lineTo(x, y + r + 4)
      ctx.stroke()
      // Jagged bolt descending from the top of the room.
      ctx.globalAlpha = 0.35 + 0.4 * t
      ctx.strokeStyle = '#fff2a8'
      ctx.lineWidth = 1.2
      ctx.beginPath()
      ctx.moveTo(x, 0)
      let yy = 0
      let k = 0
      while (yy < y - r - 2) {
        yy += 12
        ctx.lineTo(x + (k % 2 === 0 ? 3.5 : -3.5), Math.min(y - r - 2, yy))
        k++
      }
      ctx.lineTo(x, y - r - 2)
      ctx.stroke()
      ctx.restore()
    }
  }

  drawBullet(ctx, b, now = 0) {
    const enemyShot = b.owner >= 100
    const radius = Math.max(1.4, b.radius || 2)
    ctx.save()
    if (enemyShot) {
      const style = enemyBulletStyle(b)
      const angle = Math.atan2(b.vy, b.vx)
      if (style === 20) {
        // Foxfire: a cyan teardrop flame trailing its flight path.
        ctx.translate(b.x, b.y)
        ctx.rotate(angle)
        ctx.globalCompositeOperation = 'lighter'
        const flick = 0.85 + 0.15 * Math.sin(now * 22 + b.x * 0.3)
        ctx.fillStyle = 'rgba(64, 232, 214, 0.30)'
        ctx.beginPath(); ctx.ellipse(-1.4, 0, radius + 3.0, radius + 1.6, 0, 0, TAU); ctx.fill()
        ctx.fillStyle = 'rgba(90, 248, 228, 0.72)'
        ctx.beginPath()
        ctx.moveTo(radius * 1.1, 0)
        ctx.quadraticCurveTo(radius * 0.1, -radius * 1.35, -radius * 2.6 * flick, 0)
        ctx.quadraticCurveTo(radius * 0.1, radius * 1.35, radius * 1.1, 0)
        ctx.fill()
        ctx.fillStyle = '#eafffb'
        ctx.beginPath(); ctx.arc(radius * 0.35, 0, radius * 0.68, 0, TAU); ctx.fill()
        ctx.fillStyle = '#7df5e8'
        ctx.beginPath(); ctx.arc(radius * 0.35, 0, radius * 0.34, 0, TAU); ctx.fill()
        ctx.restore()
        return
      }
      if (style === 21 || style === 24) {
        // Stone shards; the Basilisk's gaze shards (24) are larger with an amber rim.
        const gaze = style === 24
        ctx.translate(b.x, b.y)
        ctx.rotate(angle)
        ctx.fillStyle = gaze ? 'rgba(255, 224, 138, 0.28)' : 'rgba(190, 180, 130, 0.22)'
        ctx.beginPath(); ctx.arc(0, 0, radius + (gaze ? 3.2 : 2.2), 0, TAU); ctx.fill()
        const r = radius + (gaze ? 0.7 : 0)
        ctx.fillStyle = gaze ? '#f6e7a8' : '#e3d6a4'
        ctx.strokeStyle = gaze ? '#7a5a22' : '#5a4a2a'
        ctx.lineWidth = 0.8
        ctx.beginPath()
        ctx.moveTo(r * 1.75, 0)
        ctx.lineTo(r * 0.25, -r * 1.05)
        ctx.lineTo(-r * 1.25, -r * 0.55)
        ctx.lineTo(-r * 1.55, r * 0.25)
        ctx.lineTo(-r * 0.3, r * 1.05)
        ctx.lineTo(r * 0.85, r * 0.65)
        ctx.closePath()
        ctx.fill()
        ctx.stroke()
        ctx.fillStyle = gaze ? '#fffbe0' : '#fff6d4'
        ctx.beginPath()
        ctx.moveTo(r * 0.9, -r * 0.1)
        ctx.lineTo(r * 0.15, -r * 0.55)
        ctx.lineTo(-r * 0.4, -r * 0.25)
        ctx.closePath()
        ctx.fill()
        ctx.restore()
        return
      }
      if (style === 22) {
        // Rage embers: an orange shard with a hot core.
        ctx.translate(b.x, b.y)
        ctx.rotate(angle)
        ctx.globalCompositeOperation = 'lighter'
        ctx.fillStyle = 'rgba(255, 112, 62, 0.32)'
        ctx.beginPath(); ctx.arc(0, 0, radius + 2.8, 0, TAU); ctx.fill()
        ctx.fillStyle = '#ff8a4c'
        ctx.beginPath()
        ctx.moveTo(radius * 1.55, 0)
        ctx.lineTo(-radius * 0.2, -radius * 1.25)
        ctx.lineTo(-radius * 1.0, 0)
        ctx.lineTo(-radius * 0.2, radius * 1.25)
        ctx.closePath()
        ctx.fill()
        ctx.fillStyle = '#fff0c8'
        ctx.beginPath(); ctx.arc(radius * 0.25, 0, radius * 0.62, 0, TAU); ctx.fill()
        ctx.restore()
        return
      }
      if (style === 23) {
        // Storm sparks: a white-hot core with a yellow cross.
        ctx.translate(b.x, b.y)
        ctx.rotate(angle)
        ctx.globalCompositeOperation = 'lighter'
        const flick = 0.8 + 0.2 * Math.sin(now * 30 + b.x * 0.2)
        ctx.fillStyle = 'rgba(255, 230, 100, 0.28)'
        ctx.beginPath(); ctx.arc(0, 0, radius + 3.2, 0, TAU); ctx.fill()
        ctx.strokeStyle = '#ffe56a'
        ctx.lineWidth = 1.1
        ctx.beginPath()
        ctx.moveTo(radius * 2.2, 0); ctx.lineTo(-radius * 1.8, 0)
        ctx.moveTo(-radius * 0.9, -radius * 1.6); ctx.lineTo(radius * 0.9, radius * 1.6)
        ctx.stroke()
        ctx.fillStyle = '#fff8cc'
        ctx.beginPath(); ctx.arc(0, 0, radius * 0.82 * flick, 0, TAU); ctx.fill()
        ctx.fillStyle = '#ffffff'
        ctx.beginPath(); ctx.arc(0, 0, radius * 0.4, 0, TAU); ctx.fill()
        ctx.restore()
        return
      }
      if (style === 25) {
        // Slime glob: a wobbly green drop with a glossy highlight.
        ctx.translate(b.x, b.y)
        ctx.globalCompositeOperation = 'lighter'
        const wob = 1 + 0.08 * Math.sin(now * 16 + b.x * 0.2)
        ctx.fillStyle = 'rgba(110, 230, 90, 0.28)'
        ctx.beginPath(); ctx.arc(0, 0, radius + 2.8, 0, TAU); ctx.fill()
        ctx.globalCompositeOperation = 'source-over'
        ctx.fillStyle = '#6fe05a'
        ctx.strokeStyle = '#1d5a22'
        ctx.lineWidth = 0.8
        ctx.beginPath(); ctx.ellipse(0, 0.3, radius * 1.12 * wob, radius * 0.95, 0, 0, TAU); ctx.fill(); ctx.stroke()
        ctx.fillStyle = '#d9ffb8'
        ctx.beginPath(); ctx.arc(-radius * 0.32, -radius * 0.35, radius * 0.42, 0, TAU); ctx.fill()
        ctx.fillStyle = '#f6ffe8'
        ctx.beginPath(); ctx.arc(-radius * 0.42, -radius * 0.45, radius * 0.18, 0, TAU); ctx.fill()
        ctx.restore()
        return
      }
      ctx.fillStyle = '#ff8a5c'
      ctx.globalAlpha = 0.28
      ctx.beginPath()
      ctx.arc(b.x, b.y, radius + 2.2, 0, Math.PI * 2)
      ctx.fill()
      ctx.globalAlpha = 1
      ctx.fillStyle = '#ffd6b0'
      ctx.beginPath()
      ctx.arc(b.x, b.y, radius, 0, Math.PI * 2)
      ctx.fill()
      ctx.strokeStyle = '#8a2d1f'
      ctx.lineWidth = 0.8
      ctx.stroke()
      ctx.restore()
      return
    }

    const def = this.heroes?.[b.owner] || PLAYER_SLOTS[b.owner] || PLAYER_SLOTS[0]
    const wid = this.playerWeaponIds?.[b.owner] || 0
    const w = WEAPONS[wid]
    const behavior = w?.behavior || 'single'
    const color = w?.color || def.color
    const angle = Math.atan2(b.vy, b.vx)

    if (behavior === 'bounce') {
      // Soap bubble: a bright ring rather than a solid shot.
      ctx.fillStyle = color
      ctx.globalAlpha = 0.16
      ctx.beginPath()
      ctx.arc(b.x, b.y, radius + 2.2, 0, Math.PI * 2)
      ctx.fill()
      ctx.globalAlpha = 0.92
      ctx.strokeStyle = color
      ctx.lineWidth = 1.1
      ctx.beginPath()
      ctx.arc(b.x, b.y, radius + 1.2, 0, Math.PI * 2)
      ctx.stroke()
      ctx.fillStyle = '#ffffff'
      ctx.globalAlpha = 0.82
      ctx.beginPath()
      ctx.arc(b.x - radius * 0.3, b.y - radius * 0.35, Math.max(0.6, radius * 0.3), 0, Math.PI * 2)
      ctx.fill()
      ctx.restore()
      return
    }

    if (behavior === 'pierce') {
      // Tin Whistle note / Bone Thrower: a bright dart pointing along its path.
      ctx.translate(b.x, b.y)
      ctx.rotate(angle)
      ctx.fillStyle = color
      ctx.globalAlpha = 0.3
      ctx.beginPath()
      ctx.ellipse(-1.5, 0, radius + 4.8, radius + 1.2, 0, 0, Math.PI * 2)
      ctx.fill()
      ctx.globalAlpha = 1
      ctx.fillStyle = '#f4fbff'
      ctx.beginPath()
      ctx.ellipse(0, 0, radius + 2.4, Math.max(1, radius * 0.8), 0, 0, Math.PI * 2)
      ctx.fill()
      ctx.fillStyle = color
      ctx.beginPath()
      ctx.ellipse(-1.2, 0, radius * 0.9, Math.max(0.7, radius * 0.45), 0, 0, Math.PI * 2)
      ctx.fill()
      ctx.restore()
      return
    }

    if (behavior === 'boomerang' || behavior === 'homing' || behavior === 'explosive' || behavior === 'chain') {
      const pulse = 0.5 + Math.sin(this.now * 14 + b.x * 0.2) * 0.5
      ctx.fillStyle = color
      ctx.globalAlpha = 0.2 + pulse * 0.14
      ctx.beginPath()
      ctx.arc(b.x, b.y, radius + 3.2, 0, Math.PI * 2)
      ctx.fill()
      if (behavior === 'homing' || behavior === 'chain') {
        ctx.globalAlpha = 0.5
        ctx.strokeStyle = color
        ctx.lineWidth = 1.3
        ctx.beginPath()
        ctx.moveTo(b.x - b.vx * 0.045, b.y - b.vy * 0.045)
        ctx.lineTo(b.x, b.y)
        ctx.stroke()
      }
      ctx.globalAlpha = 1
      ctx.save()
      if (behavior === 'chain') {
        ctx.translate(b.x + Math.sin(this.now * 42) * 0.7, b.y + Math.cos(this.now * 37) * 0.7)
      } else {
        ctx.translate(b.x, b.y)
      }
      ctx.rotate(behavior === 'boomerang' ? this.now * 10 : angle)
      if (w) this.drawIcon(ctx, w.icon, 0, 0, 12)
      ctx.restore()
      ctx.restore()
      return
    }

    // Standard rounds (starters, fan, rapid): coloured orb with a soft glow.
    ctx.fillStyle = color
    ctx.globalAlpha = 0.28
    ctx.beginPath()
    ctx.arc(b.x, b.y, radius + 2.2, 0, Math.PI * 2)
    ctx.fill()
    ctx.globalAlpha = 1
    ctx.beginPath()
    ctx.arc(b.x, b.y, radius, 0, Math.PI * 2)
    ctx.fill()
    ctx.fillStyle = '#fff9e8'
    ctx.globalAlpha = 0.8
    ctx.beginPath()
    ctx.arc(b.x, b.y, Math.max(0.8, radius * 0.45), 0, Math.PI * 2)
    ctx.fill()
    ctx.restore()
  }

  drawPickup(ctx, k, now) {
    const isWeapon = k.kind >= 100
    const def = isWeapon ? WEAPONS[k.kind - 100] : CURSES[k.kind]
    if (!def) return
    const bob = Math.sin(now * 3 + k.x * 0.1) * 2
    const pulse = 0.5 + Math.sin(now * 4 + k.y * 0.1) * 0.25
    const glow = isWeapon ? '255,213,90' : '178,120,255'
    ctx.save()
    ctx.fillStyle = `rgba(${glow}, ${0.14 + pulse * 0.18})`
    ctx.beginPath()
    ctx.arc(k.x, k.y + bob, 12 + pulse * 2, 0, Math.PI * 2)
    ctx.fill()
    ctx.strokeStyle = `rgba(${glow}, ${0.65 + pulse * 0.3})`
    ctx.lineWidth = 1.2
    ctx.beginPath()
    ctx.arc(k.x, k.y + bob, 10.5, 0, Math.PI * 2)
    ctx.stroke()
    ctx.restore()
    this.drawShadow(ctx, k.x, k.y + 8 + bob, 7, 2.2, 0.18)
    this.drawIcon(ctx, def.icon, k.x, k.y + bob, 19)
  }

  drawCover(ctx, c, room) {
    const img = this.img(CRATE_SPRITE)
    const groundY = c.y + c.h
    this.drawShadow(ctx, c.x + c.w / 2, groundY - 2, c.w * 0.55, 2.2, 0.22)
    if (img) {
      const hpK = Math.max(0, c.hp / c.maxHp)
      ctx.save()
      if (hpK < 0.55) ctx.globalAlpha = 0.82
      ctx.drawImage(img, c.x, c.y, c.w, c.h)
      ctx.restore()
    }
    if (c.hp < c.maxHp) {
      const w = Math.max(10, c.w)
      ctx.save()
      ctx.fillStyle = 'rgba(20, 14, 12, .85)'
      ctx.fillRect(c.x + c.w / 2 - w / 2, c.y - 5, w, 2)
      ctx.fillStyle = '#f2b54b'
      ctx.fillRect(c.x + c.w / 2 - w / 2 + 0.5, c.y - 4.5, (w - 1) * (c.hp / c.maxHp), 1)
      ctx.restore()
    }
  }

  drawEffects(ctx, now) {
    for (const l of this.lines) {
      const k = Math.max(0, l.life / l.maxLife)
      const dx = l.x2 - l.x1
      const dy = l.y2 - l.y1
      const len = Math.hypot(dx, dy) || 1
      const px = -dy / len
      const py = dx / len
      ctx.save()
      ctx.strokeStyle = l.color
      ctx.globalAlpha = Math.min(1, k * 1.4)
      ctx.lineWidth = 1.5
      ctx.beginPath()
      ctx.moveTo(l.x1, l.y1)
      ctx.lineTo(l.x1 + dx * 0.35 + px * l.bend, l.y1 + dy * 0.35 + py * l.bend)
      ctx.lineTo(l.x1 + dx * 0.68 - px * l.bend * 0.7, l.y1 + dy * 0.68 - py * l.bend * 0.7)
      ctx.lineTo(l.x2, l.y2)
      ctx.stroke()
      ctx.strokeStyle = '#ffffff'
      ctx.globalAlpha = 0.45 * k
      ctx.lineWidth = 0.6
      ctx.stroke()
      ctx.restore()
    }
    for (const r of this.rings) {
      const k = Math.max(0, r.life / r.maxLife)
      ctx.save()
      ctx.strokeStyle = r.color
      ctx.globalAlpha = Math.min(1, k * 1.2)
      ctx.lineWidth = r.width * (0.5 + k * 0.8)
      ctx.beginPath()
      ctx.arc(r.x, r.y, r.radius * (1.15 - k * 0.35), 0, Math.PI * 2)
      ctx.stroke()
      ctx.restore()
    }
    for (const p of this.particles) {
      const k = Math.max(0, Math.min(1, p.life / p.maxLife))
      ctx.save()
      ctx.globalAlpha = k
      ctx.fillStyle = p.color
      const s = Math.max(0.8, p.size * (0.5 + k * 0.5))
      ctx.fillRect(p.x - s / 2, p.y - s / 2, s, s)
      ctx.restore()
    }
    for (const t of this.texts) {
      const k = Math.max(0, Math.min(1, t.life / t.maxLife))
      ctx.save()
      ctx.globalAlpha = Math.min(1, k * 1.4)
      ctx.font = `${t.big ? 8 : 6}px NormalFont, monospace`
      ctx.textAlign = 'center'
      ctx.lineWidth = 2.4
      ctx.strokeStyle = 'rgba(24, 14, 10, .95)'
      ctx.strokeText(t.str, t.x, t.y)
      ctx.fillStyle = t.color
      ctx.fillText(t.str, t.x, t.y)
      ctx.restore()
    }
  }

  drawDoor(ctx, door, room, index, now) {
    const open = door.open
    const img = this.img(DOOR_SPRITE)
    const kind = doorSignKind(room, index, this.rooms?.length || 4)
    const north = door.y <= 90
    const dw = Math.max(32, door.w + 4)
    const dh = Math.max(24, door.h + 6)
    const dx = door.x + door.w / 2 - dw / 2
    const dy = door.y > 90 ? door.y - 4 : door.y - 3
    // Warm light spills out of an open doorway; a closed one stays quiet.
    if (open) {
      const pulse = 0.16 + Math.sin(now * 3.2) * 0.06
      const glow = kind === 'next' || kind === 'exit' ? '132, 232, 213'
        : kind === 'finish' ? '255, 228, 150'
          : kind === 'treasure' ? '214, 156, 255'
            : '255, 202, 108'
      ctx.save()
      ctx.fillStyle = `rgba(${glow}, ${pulse})`
      ctx.beginPath()
      ctx.ellipse(door.x + door.w / 2, door.y + door.h / 2, door.w * 1.15, door.h * 1.2, 0, 0, Math.PI * 2)
      ctx.fill()
      ctx.restore()
    }
    if (img) {
      const fw = img.width / 2
      const fh = img.height
      const frame = open ? 1 : 0
      ctx.drawImage(img, frame * fw, 0, fw, fh, dx, dy, dw, dh)
    } else {
      // Fallback until the authored door sheet loads.
      ctx.save()
      ctx.fillStyle = open ? '#141a16' : '#6b4428'
      ctx.fillRect(dx, dy, dw, dh)
      ctx.strokeStyle = '#e2b05a'
      ctx.lineWidth = 1
      ctx.strokeRect(dx + 0.5, dy + 0.5, dw - 1, dh - 1)
      ctx.restore()
    }
    // Icon signs replace the old SHOP / NEXT / FINISH / EXIT labels and sit on
    // the door arch itself, clear of the cursed pickups just above each door.
    const signX = door.x + door.w / 2
    const signY = dy + dh / 2
    this.drawDoorSign(ctx, kind, signX, signY, north, open, now)
  }

  drawSparkle(ctx, x, y, r, color) {
    ctx.save()
    ctx.fillStyle = color
    ctx.beginPath()
    ctx.moveTo(x, y - r)
    ctx.lineTo(x + r * 0.32, y - r * 0.32)
    ctx.lineTo(x + r, y)
    ctx.lineTo(x + r * 0.32, y + r * 0.32)
    ctx.lineTo(x, y + r)
    ctx.lineTo(x - r * 0.32, y + r * 0.32)
    ctx.lineTo(x - r, y)
    ctx.lineTo(x - r * 0.32, y - r * 0.32)
    ctx.closePath()
    ctx.fill()
    ctx.restore()
  }

  drawDoorSign(ctx, kind, cx, cy, north, open, now) {
    const bob = open ? Math.sin(now * 4 + cx * 0.05) * 1.1 : 0
    ctx.save()
    ctx.globalAlpha = open ? 1 : 0.55
    if (kind === 'shop') this.drawShopSign(ctx, cx, cy + bob, open, now)
    else if (kind === 'treasure') this.drawTreasureSign(ctx, cx, cy + bob, open, now)
    else if (kind === 'finish') this.drawFinishSign(ctx, cx, cy + bob, open, now)
    else this.drawArrowSign(ctx, cx, cy + bob, north, open, now)
    ctx.restore()
  }

  /** Striped market awning + hanging paw-coin: The Fence's Camp (shop). */
  drawShopSign(ctx, cx, cy, open, now) {
    const pulse = 0.5 + Math.sin(now * 4) * 0.5
    if (open) {
      ctx.fillStyle = `rgba(255, 196, 96, ${0.13 + pulse * 0.10})`
      ctx.beginPath()
      ctx.ellipse(cx, cy - 2, 21, 16, 0, 0, Math.PI * 2)
      ctx.fill()
    }
    const top = cy - 16
    const x0 = cx - 18
    // Dark backing, striped canopy and scalloped valance.
    ctx.fillStyle = 'rgba(24, 14, 10, .94)'
    ctx.fillRect(x0 - 1, top - 2, 38, 10)
    ctx.fillStyle = '#2a1712'
    ctx.fillRect(x0 - 2, top - 3, 40, 2)
    for (let i = 0; i < 6; i++) {
      ctx.fillStyle = i % 2 ? '#f4dcae' : '#b13a34'
      ctx.fillRect(x0 + i * 6, top, 6, 6)
    }
    for (let i = 0; i < 6; i++) {
      ctx.fillStyle = 'rgba(24, 14, 10, .94)'
      ctx.beginPath()
      ctx.arc(x0 + i * 6 + 3, top + 6, 3.7, 0, Math.PI)
      ctx.closePath()
      ctx.fill()
      ctx.fillStyle = i % 2 ? '#f4dcae' : '#b13a34'
      ctx.beginPath()
      ctx.arc(x0 + i * 6 + 3, top + 6, 2.8, 0, Math.PI)
      ctx.closePath()
      ctx.fill()
    }
    // Hanging chain and coin sign with a paw print.
    ctx.fillStyle = '#2a1712'
    ctx.fillRect(cx - 1, top + 9, 2, 6)
    const coinY = cy + 2
    const r = 8
    ctx.fillStyle = 'rgba(24, 14, 10, .96)'
    ctx.beginPath()
    ctx.arc(cx, coinY, r + 1.5, 0, Math.PI * 2)
    ctx.fill()
    ctx.fillStyle = '#b26f1d'
    ctx.beginPath()
    ctx.arc(cx, coinY, r, 0, Math.PI * 2)
    ctx.fill()
    ctx.fillStyle = '#f8cc52'
    ctx.beginPath()
    ctx.arc(cx, coinY, r - 1.3, 0, Math.PI * 2)
    ctx.fill()
    ctx.strokeStyle = '#ffe9a0'
    ctx.lineWidth = 1.25
    ctx.lineCap = 'round'
    ctx.beginPath()
    ctx.arc(cx, coinY, r - 2.7, Math.PI * 1.06, Math.PI * 1.72)
    ctx.stroke()
    ctx.fillStyle = '#7c4a19'
    ctx.beginPath()
    ctx.ellipse(cx, coinY + 2, 3.1, 2.3, 0, 0, Math.PI * 2)
    ctx.fill()
    for (const [ox, oy] of [[-3.8, -0.8], [-1.3, -2.3], [1.3, -2.3], [3.8, -0.8]]) {
      ctx.beginPath()
      ctx.arc(cx + ox, coinY + oy, 1.15, 0, Math.PI * 2)
      ctx.fill()
    }
    if (open) {
      const glint = 0.55 + Math.sin(now * 6 + 1.3) * 0.35
      this.drawSparkle(ctx, cx + 9.2, coinY - 7.6, 3.2, `rgba(255, 246, 205, ${glint})`)
      this.drawSparkle(ctx, cx - 10.5, coinY - 5.5, 1.8, `rgba(255, 246, 205, ${glint * 0.75})`)
    }
  }

  /** Mint arrow in a round badge: onward to the next floor, or out of camp. */
  drawArrowSign(ctx, cx, cy, north, open, now) {
    const pulse = 0.5 + Math.sin(now * 4) * 0.5
    const r = 10.2
    const dir = north ? -1 : 1
    if (open) {
      ctx.fillStyle = `rgba(125, 236, 216, ${0.15 + pulse * 0.10})`
      ctx.beginPath()
      ctx.arc(cx, cy, r + 7, 0, Math.PI * 2)
      ctx.fill()
      ctx.strokeStyle = `rgba(160, 248, 230, ${0.35 + pulse * 0.35})`
      ctx.lineWidth = 1.2
      ctx.beginPath()
      ctx.arc(cx, cy, r + 3.6, 0, Math.PI * 2)
      ctx.stroke()
    }
    ctx.fillStyle = 'rgba(18, 12, 10, .94)'
    ctx.beginPath()
    ctx.arc(cx, cy, r + 1.8, 0, Math.PI * 2)
    ctx.fill()
    ctx.fillStyle = '#0d3836'
    ctx.beginPath()
    ctx.arc(cx, cy, r + 0.7, 0, Math.PI * 2)
    ctx.fill()
    ctx.strokeStyle = '#6fe2cf'
    ctx.lineWidth = 1.5
    ctx.beginPath()
    ctx.arc(cx, cy, r - 0.7, 0, Math.PI * 2)
    ctx.stroke()
    ctx.fillStyle = 'rgba(111, 226, 207, .16)'
    ctx.beginPath()
    ctx.arc(cx, cy, r - 2.2, 0, Math.PI * 2)
    ctx.fill()
    // Bold arrow pointing into the south door (or up and out of the camp gate).
    const tipY = cy + dir * 6.8
    const baseY = cy + dir * 0.7
    const backY = cy - dir * 6.2
    ctx.beginPath()
    ctx.moveTo(cx, tipY)
    ctx.lineTo(cx - 6.2, baseY)
    ctx.lineTo(cx - 2.7, baseY)
    ctx.lineTo(cx - 2.7, backY)
    ctx.lineTo(cx + 2.7, backY)
    ctx.lineTo(cx + 2.7, baseY)
    ctx.lineTo(cx + 6.2, baseY)
    ctx.closePath()
    ctx.lineJoin = 'round'
    ctx.strokeStyle = 'rgba(10, 28, 27, .96)'
    ctx.lineWidth = 2.4
    ctx.stroke()
    ctx.fillStyle = '#f2fffb'
    ctx.fill()
  }

  /** Purple badge with a gold treasure chest: the optional side room. */
  drawTreasureSign(ctx, cx, cy, open, now) {
    const pulse = 0.5 + Math.sin(now * 4) * 0.5
    const r = 10.2
    if (open) {
      ctx.fillStyle = `rgba(214, 156, 255, ${0.15 + pulse * 0.10})`
      ctx.beginPath()
      ctx.arc(cx, cy, r + 7, 0, Math.PI * 2)
      ctx.fill()
      ctx.strokeStyle = `rgba(236, 202, 255, ${0.35 + pulse * 0.35})`
      ctx.lineWidth = 1.2
      ctx.beginPath()
      ctx.arc(cx, cy, r + 3.6, 0, Math.PI * 2)
      ctx.stroke()
    }
    // Dark rim, plum ring, then a small gold chest in the middle.
    ctx.fillStyle = 'rgba(18, 12, 10, .94)'
    ctx.beginPath()
    ctx.arc(cx, cy, r + 1.8, 0, Math.PI * 2)
    ctx.fill()
    ctx.fillStyle = '#341a4d'
    ctx.beginPath()
    ctx.arc(cx, cy, r + 0.7, 0, Math.PI * 2)
    ctx.fill()
    ctx.strokeStyle = '#c58cff'
    ctx.lineWidth = 1.5
    ctx.beginPath()
    ctx.arc(cx, cy, r - 0.7, 0, Math.PI * 2)
    ctx.stroke()
    // Chest body, lid, iron bands and lock.
    ctx.fillStyle = '#2a1712'
    ctx.fillRect(cx - 7.8, cy - 4.8, 15.6, 10.6)
    ctx.fillStyle = '#b26f1d'
    ctx.fillRect(cx - 6.8, cy - 0.6, 13.6, 5.6)
    ctx.fillStyle = '#f8cc52'
    ctx.fillRect(cx - 6.8, cy - 0.6, 13.6, 1.3)
    ctx.fillStyle = '#d89a2e'
    ctx.beginPath()
    ctx.moveTo(cx - 6.8, cy - 1.4)
    ctx.quadraticCurveTo(cx, cy - 7.6, cx + 6.8, cy - 1.4)
    ctx.lineTo(cx + 6.8, cy - 0.6)
    ctx.lineTo(cx - 6.8, cy - 0.6)
    ctx.closePath()
    ctx.fill()
    ctx.fillStyle = '#f8cc52'
    ctx.fillRect(cx - 2.4, cy - 1.0, 4.8, 4.2)
    ctx.fillStyle = '#3a2410'
    ctx.fillRect(cx - 1.0, cy + 0.2, 2.0, 2.2)
    ctx.fillStyle = '#7c4a19'
    ctx.fillRect(cx - 5.2, cy - 0.6, 1.4, 5.6)
    ctx.fillRect(cx + 3.8, cy - 0.6, 1.4, 5.6)
    if (open) {
      const glint = 0.55 + Math.sin(now * 6 + 0.8) * 0.35
      this.drawSparkle(ctx, cx + 7.4, cy - 5.8, 3.0, `rgba(255, 244, 190, ${glint})`)
      this.drawSparkle(ctx, cx - 7.2, cy - 4.2, 1.7, `rgba(236, 202, 255, ${glint * 0.8})`)
    }
  }

  /** Gold check-seal with crimson ribbons: the vault's contract finish. */
  drawFinishSign(ctx, cx, cy, open, now) {
    const pulse = 0.5 + Math.sin(now * 4) * 0.5
    const r = 9.8
    if (open) {
      ctx.fillStyle = `rgba(255, 222, 140, ${0.17 + pulse * 0.12})`
      ctx.beginPath()
      ctx.arc(cx, cy - 1, r + 8.5, 0, Math.PI * 2)
      ctx.fill()
    }
    // Ribbon tails behind the seal.
    for (const s of [-1, 1]) {
      ctx.beginPath()
      ctx.moveTo(cx + s * 4.6, cy + 3.2)
      ctx.lineTo(cx + s * 9.6, cy + 12.6)
      ctx.lineTo(cx + s * 5.3, cy + 11.5)
      ctx.lineTo(cx + s * 2.2, cy + 6.2)
      ctx.closePath()
      ctx.fillStyle = '#b13a34'
      ctx.strokeStyle = 'rgba(18, 12, 10, .96)'
      ctx.lineWidth = 1.6
      ctx.lineJoin = 'round'
      ctx.fill()
      ctx.stroke()
    }
    // Gold-rimmed seal with a deep green centre.
    ctx.fillStyle = 'rgba(18, 12, 10, .96)'
    ctx.beginPath()
    ctx.arc(cx, cy, r + 1.8, 0, Math.PI * 2)
    ctx.fill()
    ctx.fillStyle = '#b26f1d'
    ctx.beginPath()
    ctx.arc(cx, cy, r + 0.6, 0, Math.PI * 2)
    ctx.fill()
    ctx.fillStyle = '#f8cc52'
    ctx.beginPath()
    ctx.arc(cx, cy, r - 0.6, 0, Math.PI * 2)
    ctx.fill()
    ctx.strokeStyle = '#fff0b0'
    ctx.lineWidth = 1.1
    ctx.lineCap = 'round'
    ctx.beginPath()
    ctx.arc(cx, cy, r - 1.0, Math.PI * 1.06, Math.PI * 1.68)
    ctx.stroke()
    ctx.fillStyle = 'rgba(18, 12, 10, .96)'
    ctx.beginPath()
    ctx.arc(cx, cy, r - 2.1, 0, Math.PI * 2)
    ctx.fill()
    ctx.fillStyle = '#1c5a44'
    ctx.beginPath()
    ctx.arc(cx, cy, r - 2.7, 0, Math.PI * 2)
    ctx.fill()
    // Check mark: dark outline first, then cream.
    ctx.lineCap = 'round'
    ctx.lineJoin = 'round'
    ctx.beginPath()
    ctx.moveTo(cx - 3.9, cy + 0.2)
    ctx.lineTo(cx - 1.2, cy + 3.3)
    ctx.lineTo(cx + 4.5, cy - 3.5)
    ctx.strokeStyle = 'rgba(12, 34, 26, .96)'
    ctx.lineWidth = 3.8
    ctx.stroke()
    ctx.strokeStyle = '#fff4cf'
    ctx.lineWidth = 2.25
    ctx.stroke()
    if (open) {
      const a = 0.55 + Math.sin(now * 5.5 + 0.8) * 0.35
      this.drawSparkle(ctx, cx + 11.2, cy - 8.4, 3.2, `rgba(255, 244, 200, ${a})`)
      this.drawSparkle(ctx, cx - 11.0, cy + 3.4, 2.0, `rgba(255, 244, 200, ${a * 0.85})`)
    }
  }

  drawShopGround(ctx, snap, room, now) {
    const opts = this.shopOptions || []
    const altars = room.altars || []
    for (let i = 0; i < altars.length; i++) {
      const [x, y] = altars[i]
      const pulse = 0.5 + Math.sin(now * 3 + i * 1.7) * 0.5
      ctx.save()
      ctx.fillStyle = `rgba(150, 110, 235, ${0.16 + pulse * 0.12})`
      ctx.beginPath()
      ctx.ellipse(x, y + 2, 14, 7, 0, 0, Math.PI * 2)
      ctx.fill()
      ctx.strokeStyle = `rgba(214, 180, 255, ${0.55 + pulse * 0.3})`
      ctx.lineWidth = 1.1
      ctx.beginPath()
      ctx.ellipse(x, y + 2, 11, 5, 0, 0, Math.PI * 2)
      ctx.stroke()
      ctx.restore()
    }
    // Altar icons belong to the ground, like the glow: draw them before actors
    // so a hero standing on an altar is in front of the icon, not under it.
    for (let i = 0; i < altars.length; i++) {
      const [x, y] = altars[i]
      const b = BLESSINGS[opts[i]]
      if (!b) continue
      const bob = Math.sin(now * 3 + i * 1.5) * 1.1
      ctx.save()
      ctx.fillStyle = 'rgba(225, 205, 255, 0.16)'
      ctx.beginPath()
      ctx.ellipse(x, y - 7 + bob, 12, 12, 0, 0, Math.PI * 2)
      ctx.fill()
      ctx.restore()
      this.drawIcon(ctx, b.icon, x, y - 7 + bob, 17)
    }
  }

  drawShopDisplays(ctx, snap, room, now) {
    const weapons = room.weapons || []
    for (let i = 0; i < weapons.length; i++) {
      const [x, y] = weapons[i]
      const w = WEAPONS[snap.shop[i]]
      const price = snap.shopPrices[i]
      if (!w) continue // sold out: the display disappears from the cart
      // Keep the display and price above the spot a hero occupies at the
      // counter (approach y ~107) so the hero and the display both stay readable.
      const iconY = y - 16
      ctx.save()
      ctx.fillStyle = 'rgba(20, 14, 10, 0.45)'
      ctx.beginPath()
      ctx.ellipse(x, iconY, 11, 11, 0, 0, Math.PI * 2)
      ctx.fill()
      ctx.restore()
      this.drawIcon(ctx, w.icon, x, iconY, 18)
      ctx.save()
      ctx.font = '5px NormalFont, monospace'
      ctx.textAlign = 'center'
      ctx.lineWidth = 2.2
      ctx.strokeStyle = 'rgba(26, 16, 10, .95)'
      ctx.fillStyle = '#ffe29a'
      ctx.strokeText(`${price}c`, x, y - 5)
      ctx.fillText(`${price}c`, x, y - 5)
      ctx.restore()
    }
  }

  drawFence(ctx, now, pos) {
    const img = this.img(APPRAISER_SPRITE)
    const x = pos.x
    const y = pos.y
    const t = this.animNow
    ctx.save()
    ctx.fillStyle = `rgba(255, 210, 90, ${0.14 + Math.sin(t * 1.5) * 0.03})`
    ctx.beginPath()
    ctx.ellipse(x, y - 2, 28, 20, 0, 0, Math.PI * 2)
    ctx.fill()
    ctx.restore()
    this.drawShadow(ctx, x, y + 8, 8, 2.4, 0.26)
    if (img) {
      // The 64x64 sheet is four 16x16 frames: 0/2 face front, 1/3 face side.
      // Cycling 0-1-2-3 at 3fps made him snap left/right constantly; use only
      // the front frames on a slow ~1.1fps breath, with a 1px rise on frame 2.
      const breath = Math.floor(t * 1.1) % 2
      const frame = breath === 0 ? 0 : 2
      const bob = breath === 1 ? -1 : 0
      // 16x16 sprite at world scale (the camp art leaves a 16px spot at 88..104, 58..74).
      ctx.drawImage(img, frame * 16, 0, 16, 16, x - 8, y - 8 + bob, 16, 16)
    }
    ctx.save()
    ctx.font = '6px NormalFont, monospace'
    ctx.textAlign = 'center'
    ctx.lineWidth = 2.6
    ctx.strokeStyle = 'rgba(30, 18, 12, .95)'
    ctx.fillStyle = '#ffe29a'
    ctx.strokeText('THE FENCE', x, y - 17)
    ctx.fillText('THE FENCE', x, y - 17)
    ctx.restore()
  }
}
