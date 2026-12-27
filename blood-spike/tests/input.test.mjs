// InputManager pickup-latching tests. These run in Node with tiny browser
// shims so they can simulate a keypress arriving on a frame without a tick.
import test from 'node:test'
import assert from 'node:assert/strict'

const listeners = { keydown: [], keyup: [], blur: [] }
globalThis.addEventListener = (type, fn) => {
  if (!listeners[type]) listeners[type] = []
  listeners[type].push(fn)
}
const pads = []
Object.defineProperty(globalThis, 'navigator', {
  value: { getGamepads: () => pads },
  configurable: true,
})

const { InputManager } = await import('../web/js/input.js')

const snap = { players: [{ x: 160, y: 90 }] }

function fakeCanvas() {
  const canvasListeners = {}
  return {
    addEventListener(type, fn) {
      if (!canvasListeners[type]) canvasListeners[type] = []
      canvasListeners[type].push(fn)
    },
    emit(type, event) {
      for (const fn of canvasListeners[type] || []) fn(event)
    },
    getBoundingClientRect() { return { left: 0, top: 0, width: 1280, height: 720 } },
  }
}

function key(type, code) {
  for (const fn of listeners[type] || []) {
    fn({ code, repeat: false, ctrlKey: false, metaKey: false, altKey: false, preventDefault() {} })
  }
}

function windowEvent(type, event) {
  for (const fn of listeners[type] || []) fn(event)
}

function mouseEvent(button, buttons = 0) {
  return { button, buttons, type: 'mouse', clientX: 640, clientY: 360, preventDefault() {} }
}

function fakePad(index = 0) {
  return {
    connected: true,
    index,
    axes: [0, 0, 0, 0],
    buttons: Array.from({ length: 16 }, () => ({ pressed: false })),
  }
}

test('a Space tap is latched and survives a frame with no simulation tick', () => {
  const input = new InputManager(fakeCanvas())
  input.joinKeyboard()
  key('keydown', 'Space')
  key('keyup', 'Space')
  input.poll()
  assert.deepEqual(input.interactSlots(), [0], 'Space still acts in camp')
  input.poll() // next frame: the keyPressed edge is gone, but no tick read it
  assert.equal(input.readGameplay(snap)[6], 1, 'latched pickup reaches the next tick')
  assert.equal(input.readGameplay(snap)[6], 0, 'one tap only sends one pickup request')
})

test('holding Space sends pickup requests without a fresh tap each tick', () => {
  const input = new InputManager(fakeCanvas())
  input.joinKeyboard()
  key('keydown', 'Space')
  input.poll()
  assert.equal(input.readGameplay(snap)[6], 1)
  assert.equal(input.readGameplay(snap)[6], 1, 'held Space keeps requesting pickup')
  key('keyup', 'Space')
  input.poll()
  assert.equal(input.readGameplay(snap)[6], 0, 'release stops the requests')
})

test('a pad Y edge is latched until a tick and held Y keeps requesting', () => {
  pads.length = 0
  const pad = fakePad(0)
  pads.push(pad)
  const input = new InputManager(fakeCanvas())
  input.joinPad(0)
  input.poll() // calibrate the previous button state
  pad.buttons[3] = { pressed: true }
  input.poll() // Y edge
  input.poll() // tickless frame
  assert.equal(input.readGameplay(snap)[6], 1, 'latched Y reaches the next tick')
  input.poll()
  assert.equal(input.readGameplay(snap)[6], 1, 'held Y keeps requesting pickup')
  pad.buttons[3] = { pressed: false }
  input.poll()
  assert.equal(input.readGameplay(snap)[6], 0)
  // Pad B is the camp-action alternative; it must not request a pickup.
  pad.buttons[1] = { pressed: true }
  input.poll()
  assert.deepEqual(input.interactSlots(), [0], 'pad B interacts in camp')
  assert.equal(input.readGameplay(snap)[6], 0, 'pad B is not a pickup')
})

test('E and F are camp-action alternatives and do not request pickups', () => {
  const input = new InputManager(fakeCanvas())
  input.joinKeyboard()
  for (const code of ['KeyE', 'KeyF']) {
    key('keydown', code)
    input.poll()
    assert.deepEqual(input.interactSlots(), [0], `${code} interacts in camp`)
    assert.equal(input.readGameplay(snap)[6], 0, `${code} is not a pickup`)
    key('keyup', code)
    input.poll()
  }
})

test('lobby hero switching: keyboard A/D and arrows give one edge per press', () => {
  const input = new InputManager(fakeCanvas())
  input.joinKeyboard()
  key('keydown', 'KeyD')
  input.poll()
  assert.deepEqual(input.heroSwitchEdges(), [{ slot: 0, dir: 1 }])
  input.poll()
  assert.deepEqual(input.heroSwitchEdges(), [], 'holding D does not repeat')
  key('keyup', 'KeyD')
  key('keydown', 'ArrowLeft')
  input.poll()
  assert.deepEqual(input.heroSwitchEdges(), [{ slot: 0, dir: -1 }])
  key('keyup', 'ArrowLeft')
  input.poll()
  assert.deepEqual(input.heroSwitchEdges(), [])
  // Both directions in one frame cancel out.
  key('keydown', 'KeyA')
  key('keydown', 'KeyD')
  input.poll()
  assert.deepEqual(input.heroSwitchEdges(), [])
})

test('lobby hero switching: pad D-pad, bumper and left-stick flicks', () => {
  pads.length = 0
  const pad = fakePad(0)
  pads.push(pad)
  const input = new InputManager(fakeCanvas())
  input.joinPad(0)
  input.poll() // calibrate the previous button/stick state
  pad.buttons[15] = { pressed: true }
  input.poll()
  assert.deepEqual(input.heroSwitchEdges(), [{ slot: 0, dir: 1 }], 'D-pad right next hero')
  input.poll()
  assert.deepEqual(input.heroSwitchEdges(), [], 'held D-pad does not repeat')
  pad.buttons[15] = { pressed: false }
  input.poll()
  pad.buttons[14] = { pressed: true }
  input.poll()
  assert.deepEqual(input.heroSwitchEdges(), [{ slot: 0, dir: -1 }], 'D-pad left previous hero')
  pad.buttons[14] = { pressed: false }
  input.poll()
  pad.buttons[5] = { pressed: true }
  input.poll()
  assert.deepEqual(input.heroSwitchEdges(), [{ slot: 0, dir: 1 }], 'RB next hero')
  pad.buttons[5] = { pressed: false }
  input.poll()
  pad.axes = [0.9, 0, 0, 0]
  input.poll()
  assert.deepEqual(input.heroSwitchEdges(), [{ slot: 0, dir: 1 }], 'left-stick flick next hero')
  input.poll()
  assert.deepEqual(input.heroSwitchEdges(), [], 'held stick does not repeat')
  pad.axes = [-0.9, 0, 0, 0]
  input.poll()
  assert.deepEqual(input.heroSwitchEdges(), [{ slot: 0, dir: -1 }], 'left-stick flick previous hero')
})

test('contract-board menu navigation: keyboard and pad confirm/back', () => {
  const input = new InputManager(fakeCanvas())
  input.joinKeyboard()
  key('keydown', 'ArrowRight')
  key('keydown', 'Enter')
  input.poll()
  assert.deepEqual(input.menuNav(), { dir: 1, confirm: true, back: false })
  key('keyup', 'ArrowRight')
  key('keyup', 'Enter')
  key('keydown', 'Escape')
  input.poll()
  assert.deepEqual(input.menuNav(), { dir: 0, confirm: false, back: true })
  key('keyup', 'Escape')
  input.poll()
  assert.deepEqual(input.menuNav(), { dir: 0, confirm: false, back: false })

  pads.length = 0
  const pad = fakePad(1)
  pads.push(pad)
  const padInput = new InputManager(fakeCanvas())
  padInput.joinPad(1)
  padInput.poll()
  pad.buttons[14] = { pressed: true }
  padInput.poll()
  assert.deepEqual(padInput.menuNav(), { dir: -1, confirm: false, back: false }, 'D-pad left selects the previous contract')
  pad.buttons[14] = { pressed: false }
  padInput.poll()
  pad.buttons[0] = { pressed: true }
  padInput.poll()
  assert.deepEqual(padInput.menuNav(), { dir: 0, confirm: true, back: false }, 'pad A takes the contract')
  pad.buttons[0] = { pressed: false }
  padInput.poll()
  pad.buttons[1] = { pressed: true }
  padInput.poll()
  assert.deepEqual(padInput.menuNav(), { dir: 0, confirm: false, back: true }, 'pad B goes back')
})

test('start-menu vertical navigation accepts up/down keys and D-pad', () => {
  const input = new InputManager(fakeCanvas())
  input.joinKeyboard()
  key('keydown', 'ArrowDown')
  input.poll()
  assert.deepEqual(input.menuNav(true), { dir: 1, confirm: false, back: false }, 'ArrowDown moves down')
  key('keyup', 'ArrowDown')
  key('keydown', 'KeyS')
  input.poll()
  assert.deepEqual(input.menuNav(true), { dir: 1, confirm: false, back: false }, 'S moves down')
  key('keyup', 'KeyS')
  key('keydown', 'KeyW')
  input.poll()
  assert.deepEqual(input.menuNav(true), { dir: -1, confirm: false, back: false }, 'W moves up')
  key('keyup', 'KeyW')
  input.poll()
  assert.deepEqual(input.menuNav(), { dir: 0, confirm: false, back: false }, 'vertical keys do not move the horizontal map')

  pads.length = 0
  const pad = fakePad(1)
  pads.push(pad)
  const padInput = new InputManager(fakeCanvas())
  padInput.joinPad(1)
  padInput.poll()
  pad.buttons[13] = { pressed: true }
  padInput.poll()
  assert.deepEqual(padInput.menuNav(true), { dir: 1, confirm: false, back: false }, 'D-pad down moves down')
  pad.buttons[13] = { pressed: false }
  padInput.poll()
  pad.buttons[12] = { pressed: true }
  padInput.poll()
  assert.deepEqual(padInput.menuNav(true), { dir: -1, confirm: false, back: false }, 'D-pad up moves up')
  pad.buttons[12] = { pressed: false }
  padInput.poll()
  pad.buttons[0] = { pressed: true }
  padInput.poll()
  assert.deepEqual(padInput.menuNav(true), { dir: 0, confirm: true, back: false }, 'pad A confirms a menu item')
})

test('right-click ability registers while the fire button is held', () => {
  const canvas = fakeCanvas()
  const input = new InputManager(canvas)
  input.joinKeyboard()
  // LMB starts firing through pointerdown.
  canvas.emit('pointerdown', mouseEvent(0, 1))
  input.poll()
  let row = input.readGameplay(snap)
  assert.equal(row[4], 1, 'LMB fires')
  assert.equal(row[5], 0, 'no ability yet')
  // While LMB is still down, browsers fire mousedown (not pointerdown) for RMB.
  canvas.emit('mousedown', mouseEvent(2, 3))
  input.poll()
  row = input.readGameplay(snap)
  assert.equal(row[4], 1, 'still firing while RMB is held')
  assert.equal(row[5], 1, 'RMB ability registers while firing')
  // Releasing RMB while LMB is still down stops the ability but keeps firing.
  windowEvent('mouseup', mouseEvent(2, 1))
  input.poll()
  row = input.readGameplay(snap)
  assert.equal(row[5], 0, 'releasing RMB stops the ability')
  assert.equal(row[4], 1, 'LMB still fires after RMB is released')
  // Releasing LMB stops firing.
  windowEvent('mouseup', mouseEvent(0, 0))
  input.poll()
  assert.equal(input.readGameplay(snap)[4], 0, 'releasing LMB stops firing')
  // Right-click on its own still works through the pointerdown path.
  canvas.emit('pointerdown', mouseEvent(2, 2))
  input.poll()
  assert.equal(input.readGameplay(snap)[5], 1, 'RMB alone activates the ability')
  windowEvent('pointerup', mouseEvent(2, 0))
  input.poll()
  assert.equal(input.readGameplay(snap)[5], 0, 'releasing RMB clears the ability')
})

test('pad RT fire and X/RB ability work together', () => {
  pads.length = 0
  const pad = fakePad(0)
  pads.push(pad)
  const input = new InputManager(fakeCanvas())
  input.joinPad(0)
  input.poll() // calibrate
  pad.buttons[7] = { pressed: true } // RT fire
  input.poll()
  let row = input.readGameplay(snap)
  assert.equal(row[4], 1, 'RT fires')
  assert.equal(row[5], 0, 'no ability yet')
  pad.buttons[2] = { pressed: true } // X ability while RT is held
  input.poll()
  row = input.readGameplay(snap)
  assert.equal(row[4], 1, 'RT still fires while X is held')
  assert.equal(row[5], 1, 'X ability registers while firing')
  pad.buttons[5] = { pressed: true } // RB is the alternate ability button
  input.poll()
  row = input.readGameplay(snap)
  assert.equal(row[4], 1, 'RT still fires')
  assert.equal(row[5], 1, 'RB ability registers while firing')
})

test('any face button or Start confirms the hero select for a joined pad only', () => {
  pads.length = 0
  const pad = fakePad(0)
  pads.push(pad)
  const input = new InputManager(fakeCanvas())
  input.poll()
  pad.buttons[0] = { pressed: true } // A joins P1
  input.poll()
  assert.deepEqual(input.joinNewPads(), [0])
  assert.equal(input.confirmPressed(), true, 'A on a joined pad confirms')
  input.poll()
  assert.equal(input.confirmPressed(), false, 'holding A does not repeat')
  pad.buttons[0] = { pressed: false }
  pad.buttons[1] = { pressed: true } // B is also a face button
  input.poll()
  assert.equal(input.confirmPressed(), true, 'B also confirms the hero select')
  pad.buttons[1] = { pressed: false }
  pad.buttons[2] = { pressed: true } // X
  input.poll()
  assert.equal(input.confirmPressed(), true, 'X also confirms the hero select')
  pad.buttons[2] = { pressed: false }
  pad.buttons[3] = { pressed: true } // Y
  input.poll()
  assert.equal(input.confirmPressed(), true, 'Y also confirms the hero select')
  pad.buttons[3] = { pressed: false }
  pad.buttons[9] = { pressed: true } // Start
  input.poll()
  assert.equal(input.confirmPressed(), true, 'Start on a joined pad confirms')
  // An unjoined pad must not confirm, even though its press joins it.
  pads.length = 0
  const pad2 = fakePad(3)
  pad2.buttons[0] = { pressed: true }
  pads.push(pad2)
  const input2 = new InputManager(fakeCanvas())
  input2.poll()
  assert.equal(input2.confirmPressed(), false, 'unjoined pad A is only a join press')
  assert.deepEqual(input2.joinNewPads(), [0])
  assert.equal(input2.startPressed(), false, 'A is not Start')
})

test('hero-select back is Esc or Back/Select, while face buttons and Start confirm', () => {
  pads.length = 0
  const pad = fakePad(0)
  pads.push(pad)
  const input = new InputManager(fakeCanvas())
  input.joinPad(0)
  input.poll()
  pad.buttons[9] = { pressed: true }
  input.poll()
  assert.equal(input.confirmPressed(), true, 'Start confirms')
  assert.equal(input.backPressed(), false, 'Start is not back')
  pad.buttons[9] = { pressed: false }
  pad.buttons[1] = { pressed: true } // B
  input.poll()
  assert.equal(input.confirmPressed(), true, 'B is a face confirm on the hero select')
  assert.equal(input.backPressed(), false, 'B is not back on the hero select')
  pad.buttons[1] = { pressed: false }
  pad.buttons[8] = { pressed: true } // Back / Select
  input.poll()
  assert.equal(input.backPressed(), true, 'Back/Select goes back')
  assert.equal(input.confirmPressed(), false, 'Back/Select does not confirm')
  key('keydown', 'Escape')
  input.poll()
  assert.equal(input.backPressed(), true, 'Esc is back')
})

test('8BitDo D-input A/B swap: face buttons confirm menus, Back/Select backs', () => {
  pads.length = 0
  const pad = fakePad(0)
  pad.id = '8BitDo Pro 2'
  pads.push(pad)
  const input = new InputManager(fakeCanvas())
  input.joinPad(0)
  input.poll()
  // In Android/D-input mode the OS swaps A and B: physical A arrives as 1.
  pad.buttons[1] = { pressed: true }
  input.poll()
  assert.deepEqual(input.menuNav(true), { dir: 0, confirm: true, back: false }, 'swapped A confirms')
  assert.equal(input.confirmPressed(), true, 'swapped A continues the hero select')
  assert.equal(input.backPressed(), false, 'swapped A is not back')
  pad.buttons[1] = { pressed: false }
  input.poll()
  pad.buttons[0] = { pressed: true } // physical B -> 0
  input.poll()
  assert.equal(input.menuNav(true).confirm, true, 'physical B also confirms')
  pad.buttons[0] = { pressed: false }
  input.poll()
  pad.buttons[8] = { pressed: true } // Back / Select
  input.poll()
  assert.equal(input.menuNav(true).back, true, 'Back/Select goes back for 8BitDo')
  assert.equal(input.menuNav(true).confirm, false, 'Back/Select does not confirm')
  assert.equal(input.backPressed(), true)
})

test('TV remote Select/GoBack and unidentified Enter drive menu navigation', () => {
  const input = new InputManager(fakeCanvas())
  const raw = (code, key = '') => ({ code, key, keyCode: 0, repeat: false, ctrlKey: false, metaKey: false, altKey: false, preventDefault() {} })
  windowEvent('keydown', raw('Select'))
  windowEvent('keyup', raw('Select'))
  input.poll()
  assert.equal(input.menuNav(true).confirm, true, 'Select confirms like Enter')
  windowEvent('keydown', raw('GoBack'))
  windowEvent('keyup', raw('GoBack'))
  input.poll()
  assert.equal(input.dismissPressed(), true, 'GoBack dismisses like Escape')
  windowEvent('keydown', raw('', 'Enter'))
  windowEvent('keyup', raw('', 'Enter'))
  input.poll()
  assert.equal(input.menuNav(true).confirm, true, 'an unidentified code with key Enter still confirms')
})

test('the first button press on a newly exposed pad joins immediately', () => {
  // Android Chrome/WebView returns no Gamepad object until the first press;
  // when the pad appears its button is already down. That first press must
  // still claim a lobby slot.
  pads.length = 0
  const input = new InputManager(fakeCanvas())
  input.poll()
  assert.deepEqual(input.joinNewPads(), [], 'no pad exposed yet')
  const pad = fakePad(4)
  pad.buttons[0] = { pressed: true } // A appears already down
  pads.push(pad)
  input.poll()
  assert.deepEqual(input.joinNewPads(), [0], 'first press joins P1')
  assert.equal(input.padSlot(4), 0)
  assert.equal(input.readGameplay(snap)[4], 1, 'A doubles as a fire button once play starts')
  // A Y press used to join must not stay latched as a pickup request.
  pads.length = 0
  const pad2 = fakePad(5)
  pad2.buttons[3] = { pressed: true }
  pads.push(pad2)
  const input2 = new InputManager(fakeCanvas())
  input2.poll()
  assert.deepEqual(input2.joinNewPads(), [0])
  pad2.buttons[3] = { pressed: false }
  input2.poll()
  assert.equal(input2.readGameplay(snap)[6], 0, 'Y used to join does not latch a pickup')
})

test('a disconnected Bluetooth pad stops sending stale input and resumes on reconnect', () => {
  pads.length = 0
  const pad = fakePad(0)
  pads.push(pad)
  const input = new InputManager(fakeCanvas())
  input.joinPad(0)
  input.poll()
  pad.buttons[7] = { pressed: true }
  input.poll()
  assert.equal(input.readGameplay(snap)[4], 1, 'RT fires before disconnect')
  pads.length = 0
  input.poll()
  assert.equal(input.readGameplay(snap)[4], 0, 'disconnect clears stale fire')
  assert.equal(input.readGameplay(snap)[5], 0)
  // Same Bluetooth pad index reconnects.
  const again = fakePad(0)
  pads.push(again)
  input.poll()
  assert.equal(input.readGameplay(snap)[4], 0, 'reconnected pad starts neutral')
  again.buttons[7] = { pressed: true }
  input.poll()
  assert.equal(input.readGameplay(snap)[4], 1, 'reconnected pad controls the same slot again')
})

test('analog trigger values count as fire even when pressed is not set', () => {
  pads.length = 0
  const pad = fakePad(0)
  pads.push(pad)
  const input = new InputManager(fakeCanvas())
  input.joinPad(0)
  input.poll()
  pad.buttons[7] = { pressed: false, value: 0.6 }
  input.poll()
  assert.equal(input.readGameplay(snap)[4], 1, 'RT analog value above threshold fires')
  pad.buttons[7] = { pressed: false, value: 0.2 }
  input.poll()
  assert.equal(input.readGameplay(snap)[4], 0, 'released trigger value does not fire')
})

test('pad diagnostics report id, mapping, pressed buttons, axes and mapped actions', () => {
  pads.length = 0
  const pad = fakePad(0)
  pad.id = 'Xbox Wireless Controller'
  pad.mapping = 'standard'
  pads.push(pad)
  const input = new InputManager(fakeCanvas())
  input.joinPad(0)
  input.poll()
  pad.buttons[2] = { pressed: true }
  pad.buttons[7] = { pressed: true }
  pad.axes = [0.5, 0, 0.7, 0]
  input.poll()
  const d = input.padDiagnostics()
  assert.equal(d.supported, true)
  assert.equal(d.pads.length, 1)
  const p = d.pads[0]
  assert.equal(p.index, 0)
  assert.equal(p.id, 'Xbox Wireless Controller')
  assert.equal(p.mapping, 'standard')
  assert.equal(p.slot, 0)
  assert.deepEqual(p.pressed, [2, 7])
  assert.deepEqual(p.axes, [0.5, 0, 0.7, 0])
  assert.equal(p.actions.fire, 1)
  assert.equal(p.actions.ability, 1)
  assert.equal(p.actions.moveX, 0.5)
  assert.equal(p.actions.aimX, 0.7)
  assert.equal(p.actions.pause, 0)
  assert.equal(p.actions.guide, 0)
})

test('dismissPressed accepts B or Start on any pad, even before it joins', () => {
  pads.length = 0
  const pad = fakePad(0)
  pads.push(pad)
  const input = new InputManager(fakeCanvas())
  input.poll()
  pad.buttons[1] = { pressed: true }
  input.poll()
  assert.equal(input.dismissPressed(), true, 'B dismisses an overlay for an unjoined pad')
  pad.buttons[1] = { pressed: false }
  pad.buttons[9] = { pressed: true }
  input.poll()
  assert.equal(input.dismissPressed(), true, 'Start dismisses an overlay for an unjoined pad')
  pad.buttons[9] = { pressed: false }
  input.poll()
  assert.equal(input.dismissPressed(), false)
  key('keydown', 'Escape')
  input.poll()
  assert.equal(input.dismissPressed(), true, 'Esc dismisses an overlay')
  key('keyup', 'Escape')
})

test('ledgerPressed accepts L or Y on a joined pad, not an unjoined pad', () => {
  pads.length = 0
  const pad = fakePad(0)
  pads.push(pad)
  const input = new InputManager(fakeCanvas())
  input.poll()
  pad.buttons[3] = { pressed: true }
  input.poll()
  assert.equal(input.ledgerPressed(), false, 'Y on an unjoined pad does not open the ledger')
  input.joinPad(0)
  input.poll()
  pad.buttons[3] = { pressed: false }
  input.poll()
  pad.buttons[3] = { pressed: true }
  input.poll()
  assert.equal(input.ledgerPressed(), true, 'Y on a joined pad opens the ledger')
  pad.buttons[3] = { pressed: false }
  input.poll()
  assert.equal(input.ledgerPressed(), false, 'ledgerPressed is an edge, not a hold')
  key('keydown', 'KeyL')
  input.poll()
  assert.equal(input.ledgerPressed(), true, 'L opens the ledger')
  key('keyup', 'KeyL')
  input.poll()
  assert.equal(input.ledgerPressed(), false)
})
