// Keyboard + mouse for one player and up to four standard gamepads.
// Blood receives only normalized per-player inputs; this class owns browser events.

const DEADZONE = 0.18
const MOVE_KEYS = new Set(['KeyW', 'KeyA', 'KeyS', 'KeyD', 'ArrowUp', 'ArrowLeft', 'ArrowDown', 'ArrowRight'])
// TV remotes and some set-top browsers report remote keys with non-standard
// codes (or an empty code). Normalise them to the keyboard codes the game uses.
const KEY_ALIASES = {
  Select: 'Enter', Accept: 'Enter', KeyCenter: 'Enter', Center: 'Enter', DPAD_CENTER: 'Enter',
  ButtonA: 'Enter', ButtonSelect: 'Enter',
  GoBack: 'Escape', BrowserBack: 'Escape', XF86Back: 'Escape',
}
const KEY_FALLBACKS = {
  Enter: 'Enter', Select: 'Enter', Accept: 'Enter', ' ': 'Space', Spacebar: 'Space',
  Escape: 'Escape', Esc: 'Escape', Up: 'ArrowUp', Down: 'ArrowDown',
  Left: 'ArrowLeft', Right: 'ArrowRight',
}
const KEYCODE_FALLBACKS = {
  4: 'Escape', 8: 'Backspace', 13: 'Enter', 23: 'Enter', 27: 'Escape', 32: 'Space',
  37: 'ArrowLeft', 38: 'ArrowUp', 39: 'ArrowRight', 40: 'ArrowDown',
}
function eventCode(e) {
  let code = e.code && e.code !== 'Unidentified' ? e.code : ''
  if (KEY_ALIASES[code]) return KEY_ALIASES[code]
  if (!code && e.key) code = KEY_FALLBACKS[e.key] || KEY_FALLBACKS[String(e.key).toLowerCase()] || ''
  if (!code) code = KEYCODE_FALLBACKS[e.keyCode || e.which] || ''
  return code
}

// Standard Gamepad buttons are binary on most pads but analog triggers (6/7)
// can report only a value in some browsers. Accept either representation.
function buttonDown(b) {
  return !!(b && (b.pressed || (b.value || 0) > 0.5))
}
function triggerDown(b) {
  return !!(b && (b.pressed || (b.value || 0) > 0.35))
}
function padIndex(g, fallback) {
  return typeof g.index === 'number' ? g.index : fallback
}
// 8BitDo pads in Android/D-input mode swap the A and B keycodes in the OS
// key layout: physical A arrives as standard button 1 and physical B as 0.
// For those pads any face button confirms and Back/Select is back, so an
// A/B swap cannot send a "continue" press backwards.
function isAltFaceLayout(g) {
  return /8BitDo|D-Input|Pro Controller|Switch/i.test((g && g.id) || '')
}

export class InputManager {
  constructor(canvas) {
    this.canvas = canvas
    this.joined = [null, null, null, null] // { kind: 'kbm' } | { kind: 'pad', pad: number }
    this.keysDown = new Set()
    this.keyPressed = new Set()
    this.pendingKeys = new Set()
    // Pickup presses are latched per slot until a fixed simulation tick reads
    // them, so a Space/Y tap on a frame with no tick is never dropped.
    this.pickupQueue = [false, false, false, false]
    this.mouse = { x: 160, y: 90, left: false, right: false, used: false }
    this.pads = new Map()
    this.padPrev = new Map()
    this.padEdges = new Map()
    this.padStickEdges = new Map()
    this.padStickPrev = new Map()

    addEventListener('keydown', (e) => {
      if (e.ctrlKey || e.metaKey || e.altKey) return
      const code = eventCode(e)
      if (!code) return
      if (MOVE_KEYS.has(code) || code === 'Space') e.preventDefault()
      if (!e.repeat) this.pendingKeys.add(code)
      this.keysDown.add(code)
    })
    addEventListener('keyup', (e) => {
      const code = eventCode(e)
      if (code) this.keysDown.delete(code)
    })
    addEventListener('blur', () => this.dropKeys())

    const toWorld = (e) => {
      const r = this.canvas.getBoundingClientRect()
      this.mouse.x = (e.clientX - r.left) / r.width * 320
      this.mouse.y = (e.clientY - r.top) / r.height * 180
      this.mouse.used = true
    }
    this.canvas.addEventListener('pointermove', toWorld)
    const press = (e) => {
      toWorld(e)
      if (e.button === 0) this.mouse.left = true
      if (e.button === 2) this.mouse.right = true
      if (e.button === 2) e.preventDefault()
    }
    this.canvas.addEventListener('pointerdown', press)
    // Browsers only fire pointerdown for the first mouse button. Pressing RMB
    // while LMB is already held fires mousedown only, so listen to both: the
    // right-click ability must work while the player is holding fire.
    this.canvas.addEventListener('mousedown', press)
    const release = (e) => {
      if (e.type === 'pointercancel') {
        this.mouse.left = false
        this.mouse.right = false
        return
      }
      if (e.button === 0) this.mouse.left = false
      if (e.button === 2) this.mouse.right = false
      if (e.buttons === 0) {
        this.mouse.left = false
        this.mouse.right = false
      }
    }
    addEventListener('pointerup', release)
    addEventListener('mouseup', release)
    addEventListener('pointercancel', release)
    this.canvas.addEventListener('contextmenu', (e) => e.preventDefault())
  }

  dropKeys() {
    this.keysDown.clear()
    this.mouse.left = false
    this.mouse.right = false
  }

  reset() {
    this.joined = [null, null, null, null]
    this.dropKeys()
    this.keyPressed.clear()
    this.pendingKeys.clear()
    this.pickupQueue.fill(false)
  }

  joinedCount() {
    return this.joined.filter(Boolean).length
  }

  keyboardSlot() {
    return this.joined.findIndex((j) => j && j.kind === 'kbm')
  }

  padSlot(padIndex) {
    return this.joined.findIndex((j) => j && j.kind === 'pad' && j.pad === padIndex)
  }

  joinKeyboard() {
    const existing = this.keyboardSlot()
    if (existing >= 0) return existing
    const free = this.joined.findIndex((j) => !j)
    if (free < 0) return -1
    this.joined[free] = { kind: 'kbm' }
    return free
  }

  joinPad(padIndex) {
    const existing = this.padSlot(padIndex)
    if (existing >= 0) return existing
    const free = this.joined.findIndex((j) => !j)
    if (free < 0) return -1
    this.joined[free] = { kind: 'pad', pad: padIndex }
    return free
  }

  /** Poll gamepads and keyboard edges once per frame. */
  poll() {
    this.keyPressed = new Set(this.pendingKeys)
    this.pendingKeys.clear()
    const pads = navigator.getGamepads ? [...navigator.getGamepads()] : []
    this.padEdges = new Map()
    this.padStickEdges = new Map()
    const seen = new Set()
    for (let p = 0; p < pads.length; p++) {
      const g = pads[p]
      if (!g || g.connected === false) continue
      const index = padIndex(g, p)
      if (seen.has(index)) continue
      seen.add(index)
      this.pads.set(index, g)
      const buttons = g.buttons || []
      const now = buttons.map(buttonDown)
      const before = this.padPrev.get(index)
      const edges = new Set()
      if (before) {
        for (let i = 0; i < now.length; i++) {
          if (now[i] && !before[i]) edges.add(i)
        }
      } else {
        // Android Chrome/WebView only exposes a gamepad after its first button
        // press (anti-fingerprinting). Treat already-pressed buttons on first
        // sight as edges so that first press can join P1 instead of being lost.
        for (let i = 0; i < now.length; i++) {
          if (now[i]) edges.add(i)
        }
      }
      this.padPrev.set(index, now)
      this.padEdges.set(index, edges)
      const axes = g.axes || []
      const lx = axes[0] || 0
      const dir = lx < -0.6 ? -1 : lx > 0.6 ? 1 : 0
      const prevDir = this.padStickPrev.get(index) || 0
      if (dir !== 0 && dir !== prevDir) this.padStickEdges.set(index, dir)
      this.padStickPrev.set(index, dir)
    }
    // A sleeping Bluetooth pad can vanish from getGamepads() with its buttons
    // still "pressed" in our cache. Drop stale pads so a hero never keeps
    // firing after a disconnect; a reconnect with the same index resumes.
    for (const index of [...this.pads.keys()]) {
      if (seen.has(index)) continue
      this.pads.delete(index)
      this.padPrev.delete(index)
      this.padStickPrev.delete(index)
    }
    // Latch pickup edges for the next gameplay tick.
    if (this.keyPressed.has('Space')) {
      const s = this.keyboardSlot()
      if (s >= 0) this.pickupQueue[s] = true
    }
    for (const [pad, edges] of this.padEdges) {
      if (!edges.has(3)) continue
      const s = this.padSlot(pad)
      if (s >= 0) this.pickupQueue[s] = true
    }
  }

  /** Join any unassigned gamepad whose button was pressed this frame. Returns newly claimed slots. */
  joinNewPads() {
    const newly = []
    for (const [pad, edges] of this.padEdges) {
      if (edges.size === 0) continue
      if (this.padSlot(pad) >= 0) continue
      const slot = this.joinPad(pad)
      if (slot >= 0) {
        // A Y press used to join must not also latch a pickup for the first tick.
        this.pickupQueue[slot] = false
        newly.push(slot)
      }
    }
    return newly
  }

  /** A Start press on an already-joined pad; used by the lobby. */
  startPressed() {
    for (const [pad, edges] of this.padEdges) {
      if (edges.has(9) && this.padSlot(pad) >= 0) return true
    }
    return false
  }

  /**
   * Any face button (A/B/X/Y) or Start on an already-joined pad. The hero
   * select accepts every face button so an 8BitDo/MiFi A-B swap still
   * continues, and Start covers pads whose face buttons report oddly.
   */
  confirmPressed() {
    for (const [pad, edges] of this.padEdges) {
      if (this.padSlot(pad) < 0) continue
      if (edges.has(9) || edges.has(0) || edges.has(1) || edges.has(2) || edges.has(3)) return true
    }
    return false
  }

  /** Esc/Backspace or Back/Select on a pad; unlike dismissPressed, Start is not a back. */
  backPressed() {
    if (this.keyPressed.has('Escape') || this.keyPressed.has('Backspace')) return true
    for (const [, edges] of this.padEdges) {
      if (edges.has(8)) return true
    }
    return false
  }

  /** Esc/Backspace, any face button, Back/Select or Start: dismiss an overlay. */
  dismissPressed() {
    if (this.keyPressed.has('Escape') || this.keyPressed.has('Backspace')) return true
    for (const [, edges] of this.padEdges) {
      if (edges.has(0) || edges.has(1) || edges.has(2) || edges.has(3) || edges.has(8) || edges.has(9)) return true
    }
    return false
  }

  /**
   * Lobby hero switching, one edge per joined player: A/D or arrows on the
   * keyboard, D-pad left/right, LB/RB or a left-stick flick on a pad.
   * Returns [{ slot, dir }] with dir -1 (previous) or +1 (next).
   */
  heroSwitchEdges() {
    const out = []
    const ks = this.keyboardSlot()
    if (ks >= 0) {
      let dir = 0
      if (this.keyPressed.has('KeyA') || this.keyPressed.has('ArrowLeft')) dir -= 1
      if (this.keyPressed.has('KeyD') || this.keyPressed.has('ArrowRight')) dir += 1
      if (dir !== 0) out.push({ slot: ks, dir })
    }
    for (const [pad, edges] of this.padEdges) {
      const slot = this.padSlot(pad)
      if (slot < 0) continue
      let dir = 0
      if (edges.has(14) || edges.has(4)) dir -= 1
      if (edges.has(15) || edges.has(5)) dir += 1
      if (dir === 0) dir = this.padStickEdges.get(pad) || 0
      if (dir !== 0) out.push({ slot, dir })
    }
    return out
  }

  /**
   * Menu navigation. By default: left/right (A/D, arrows, D-pad, LB/RB or stick),
   * confirm (Enter/Space, pad A or Start) and back (Esc, pad B). With
   * `vertical` the start menu also accepts up/down (W/S, arrows, D-pad up/down).
   */
  menuNav(vertical = false) {
    let dir = 0
    let confirm = false
    let back = false
    if (vertical) {
      if (this.keyPressed.has('KeyW') || this.keyPressed.has('ArrowUp') || this.keyPressed.has('KeyA') || this.keyPressed.has('ArrowLeft')) dir -= 1
      if (this.keyPressed.has('KeyS') || this.keyPressed.has('ArrowDown') || this.keyPressed.has('KeyD') || this.keyPressed.has('ArrowRight')) dir += 1
    } else {
      if (this.keyPressed.has('KeyA') || this.keyPressed.has('ArrowLeft')) dir -= 1
      if (this.keyPressed.has('KeyD') || this.keyPressed.has('ArrowRight')) dir += 1
    }
    if (this.keyPressed.has('Enter') || this.keyPressed.has('NumpadEnter') || this.keyPressed.has('Space')) confirm = true
    if (this.keyPressed.has('Escape') || this.keyPressed.has('Backspace')) back = true
    for (const [pad, edges] of this.padEdges) {
      if (this.padSlot(pad) < 0) continue
      const alt = isAltFaceLayout(this.pads.get(pad))
      if (vertical) {
        if (edges.has(12) || edges.has(4) || edges.has(14)) dir -= 1
        if (edges.has(13) || edges.has(5) || edges.has(15)) dir += 1
      } else {
        if (edges.has(14) || edges.has(4)) dir -= 1
        if (edges.has(15) || edges.has(5)) dir += 1
      }
      if (dir === 0) dir = this.padStickEdges.get(pad) || 0
      if (edges.has(9) || edges.has(0) || (alt && (edges.has(1) || edges.has(2) || edges.has(3)))) confirm = true
      if (edges.has(8) || (!alt && edges.has(1))) back = true
    }
    return { dir, confirm, back }
  }

  /** Per-slot input for the Blood tick: mx, my, ax, ay, fire, ability, pickup. */
  readGameplay(snap) {
    const out = new Array(28).fill(0)
    for (let slot = 0; slot < 4; slot++) {
      const j = this.joined[slot]
      if (!j) continue
      const base = slot * 7
      if (j.kind === 'kbm') {
        const k = this.keysDown
        const mx = (k.has('KeyD') || k.has('ArrowRight') ? 1 : 0) - (k.has('KeyA') || k.has('ArrowLeft') ? 1 : 0)
        const my = (k.has('KeyS') || k.has('ArrowDown') ? 1 : 0) - (k.has('KeyW') || k.has('ArrowUp') ? 1 : 0)
        const p = snap.players[slot]
        let ax = 0, ay = 0
        if (p) {
          const dx = this.mouse.x - p.x
          const dy = this.mouse.y - p.y
          if (Math.hypot(dx, dy) > 0.8) { ax = dx; ay = dy }
        }
        const fire = this.mouse.left || k.has('KeyJ') ? 1 : 0
        const ability = this.mouse.right || k.has('KeyQ') || this.keyPressed.has('KeyQ') ? 1 : 0
        // Deliberate pickup: a latched tap or holding Space sends the pickup
        // request; walking over an item without either still does nothing.
        const pickup = this.pickupQueue[slot] || k.has('Space') ? 1 : 0
        if (pickup) this.pickupQueue[slot] = false
        out[base] = mx; out[base + 1] = my; out[base + 2] = ax; out[base + 3] = ay
        out[base + 4] = fire; out[base + 5] = ability; out[base + 6] = pickup
      } else {
        const g = this.pads.get(j.pad)
        if (!g) continue
        const axes = g.axes || []
        const buttons = g.buttons || []
        const lx = Math.abs(axes[0] || 0) > DEADZONE ? axes[0] : 0
        const ly = Math.abs(axes[1] || 0) > DEADZONE ? axes[1] : 0
        const rx = Math.abs(axes[2] || 0) > 0.25 ? axes[2] : 0
        const ry = Math.abs(axes[3] || 0) > 0.25 ? axes[3] : 0
        const rightMag = Math.hypot(rx, ry)
        const fire = triggerDown(buttons[7]) || buttonDown(buttons[0]) || rightMag > 0.65
        const ability = buttonDown(buttons[2]) || buttonDown(buttons[5])
        // Same deliberate pickup rule on a pad: latched tap or held Y.
        const pickup = this.pickupQueue[slot] || buttonDown(buttons[3]) ? 1 : 0
        if (pickup) this.pickupQueue[slot] = false
        out[base] = lx; out[base + 1] = ly; out[base + 2] = rx; out[base + 3] = ry
        out[base + 4] = fire ? 1 : 0; out[base + 5] = ability ? 1 : 0; out[base + 6] = pickup
      }
    }
    return out
  }

  /**
   * Live snapshot for the lobby's Controller test overlay: which pads the
   * browser exposes, what each button/axis reports, and how the game maps them.
   */
  padDiagnostics() {
    const supported = typeof navigator.getGamepads === 'function'
    if (!supported) return { supported: false, pads: [] }
    let list = []
    try { list = [...(navigator.getGamepads() || [])] } catch { list = [] }
    const pads = []
    for (let p = 0; p < list.length; p++) {
      const g = list[p]
      if (!g || g.connected === false) continue
      const index = padIndex(g, p)
      const buttons = g.buttons || []
      const axes = g.axes || []
      const b = (i) => buttonDown(buttons[i])
      const pressed = []
      for (let i = 0; i < buttons.length; i++) if (buttonDown(buttons[i])) pressed.push(i)
      const rx = axes[2] || 0
      const ry = axes[3] || 0
      pads.push({
        index,
        id: g.id || 'Gamepad',
        mapping: g.mapping || 'non-standard',
        slot: this.padSlot(index),
        pressed,
        axes: [...axes].map((v) => +Number(v).toFixed(2)),
        actions: {
          fire: triggerDown(buttons[7]) || b(0) || Math.hypot(rx, ry) > 0.65 ? 1 : 0,
          ability: b(2) || b(5) ? 1 : 0,
          action: b(3) || b(1) ? 1 : 0,
          guide: b(8) ? 1 : 0,
          pause: b(9) ? 1 : 0,
          dpadLeft: b(14) ? 1 : 0,
          dpadRight: b(15) ? 1 : 0,
          moveX: +(axes[0] || 0).toFixed(2),
          moveY: +(axes[1] || 0).toFixed(2),
          aimX: +rx.toFixed(2),
          aimY: +ry.toFixed(2),
        },
      })
    }
    pads.sort((a, b) => a.index - b.index)
    return { supported, pads }
  }

  /** Escape or Start on any joined pad: toggles the pause overlay in play. */
  pausePressed() {
    if (this.keyPressed.has('Escape') || this.keyPressed.has('KeyP')) return true
    for (const [pad, edges] of this.padEdges) {
      if (edges.has(9) && this.padSlot(pad) >= 0) return true
    }
    return false
  }

  /** H or Back/Select on any joined pad: opens/closes the camp stock guide. */
  guidePressed() {
    if (this.keyPressed.has('KeyH')) return true
    for (const [pad, edges] of this.padEdges) {
      if (edges.has(8) && this.padSlot(pad) >= 0) return true
    }
    return false
  }

  /** L or Y (button 3) on any joined pad: opens/closes the guild ledger. */
  ledgerPressed() {
    if (this.keyPressed.has('KeyL')) return true
    for (const [pad, edges] of this.padEdges) {
      if (edges.has(3) && this.padSlot(pad) >= 0) return true
    }
    return false
  }

  /** Camp actions: Space (unified action key) or E/F on keyboard; pad Y or B. */
  interactSlots() {
    const out = []
    if (this.keyPressed.has('Space') || this.keyPressed.has('KeyE') || this.keyPressed.has('KeyF')) {
      const s = this.keyboardSlot()
      out.push(s >= 0 ? s : 0)
    }
    for (const [pad, edges] of this.padEdges) {
      if (this.padSlot(pad) < 0) continue
      if (edges.has(1) || edges.has(3)) out.push(this.padSlot(pad))
    }
    return out
  }

}
