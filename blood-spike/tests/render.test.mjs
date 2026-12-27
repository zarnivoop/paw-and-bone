// Door-sign tests: the renderer draws distinct icon signs instead of text labels.
import test from 'node:test'
import assert from 'node:assert/strict'
import { doorSignKind } from '../web/js/render.js'

const arena = (id) => ({
  kind: 'combat',
  id,
  doors: [
    { to: 'shop', label: 'SHOP' },
    { to: 'next', label: 'NEXT' },
  ],
})
const camp = { kind: 'shop', id: 1, doors: [{ to: 'next', label: 'EXIT' }] }

test('door signs identify shop, onward, finish and camp exits', () => {
  assert.equal(doorSignKind(arena(1), 0, 4), 'shop')
  assert.equal(doorSignKind(arena(1), 1, 4), 'next')
  assert.equal(doorSignKind(arena(2), 1, 4), 'next')
  assert.equal(doorSignKind(arena(3), 1, 4), 'next')
  assert.equal(doorSignKind(arena(4), 1, 4), 'finish', 'the vault right door is the finish door')
  assert.equal(doorSignKind(arena(4), 0, 4), 'shop', 'the vault left door still leads to the camp')
  assert.equal(doorSignKind(camp, 0, 4), 'exit', 'the camp north gate is an onward exit')
})

test('side-room doors carry a treasure sign, and the skirmish exits split side vs guardian', () => {
  const skirmish = {
    kind: 'combat', id: 1, stage: 'skirmish', finalMap: false,
    doors: [{ to: 'side', label: 'SIDE' }, { to: 'next', label: 'NEXT' }],
  }
  assert.equal(doorSignKind(skirmish, 0, 4), 'treasure', 'skirmish left door is the optional side branch')
  assert.equal(doorSignKind(skirmish, 1, 4), 'next', 'skirmish right door is the guardian')
  const side = {
    kind: 'combat', id: 1, stage: 'side', finalMap: false,
    doors: [{ to: 'shop', label: 'SHOP' }, { to: 'next', label: 'NEXT' }],
  }
  assert.equal(doorSignKind(side, 0, 4), 'shop', 'side room left door goes to camp')
  assert.equal(doorSignKind(side, 1, 4), 'next', 'side room right door goes to the guardian')
  assert.equal(doorSignKind({ ...side, id: 4, finalMap: true }, 1, 4), 'next', 'the side room is never the finish seal')
})

test('door signs derive the finish from the floor, not the legacy label text', () => {
  const mislabelled = {
    kind: 'combat',
    id: 4,
    doors: [{ to: 'shop', label: 'NEXT' }, { to: 'next', label: 'NEXT' }],
  }
  assert.equal(doorSignKind(mislabelled, 1, 4), 'finish')
  assert.equal(doorSignKind(mislabelled, 0, 4), 'shop')
})

test('contract routes move the finish seal to their final map', () => {
  // A contract ending on the oasis: map 2's right door is the finish, map 1's is onward.
  const oasisFinal = { ...arena(2), finalMap: true }
  const gladeNext = { ...arena(1), finalMap: false }
  assert.equal(doorSignKind(oasisFinal, 1, 4), 'finish')
  assert.equal(doorSignKind(oasisFinal, 0, 4), 'shop')
  assert.equal(doorSignKind(gladeNext, 1, 4), 'next')
  // A contract starting deep in the ruins: map 3 is not the finish, even with
  // the legacy four-floor rule saying only map 4 is.
  const ruinsNext = { ...arena(3), finalMap: false }
  assert.equal(doorSignKind(ruinsNext, 1, 4), 'next')
  // The camp north gate becomes the finish seal when the camp sits on the last map.
  const campFinal = { ...camp, finalMap: true }
  assert.equal(doorSignKind(campFinal, 0, 4), 'finish')
  assert.equal(doorSignKind({ ...camp, finalMap: false }, 0, 4), 'exit')
  // A camp entered from the vault's side room returns to the guardian room, so
  // even on the final map its north gate is an onward arrow, not the finish seal.
  assert.equal(doorSignKind({ ...camp, id: 4, finalMap: false }, 0, 4), 'exit')
})
