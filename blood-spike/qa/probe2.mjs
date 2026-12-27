import { readFileSync } from 'node:fs'
import { Engine } from '../web/js/engine.js'
const wasm = readFileSync('web/wasm/spike.wasm')
const shopRoom = JSON.parse(readFileSync('web/assets/rooms/fence.json','utf8'))
const emptyRoom = (o={}) => ({ solids: [], covers: [], hazards: [], enemySpawns: [], ...o })
const { instance } = await WebAssembly.instantiate(wasm)
const mk = () => new Engine(instance.exports)
const found = {}
const shopSamples = []
for (let seed=1; seed<=200; seed++) {
  const x = mk(); x.init(seed, 0b0001); x.configureFloor(1, emptyRoom({enemySpawns:[[40,40]]}), [1], []); x.configureFloor(1, shopRoom, [], [])
  const opts = x.draft()[0].options
  for (const id of [7,8,9,10,11,12]) if (!found[id] && opts.includes(id)) found[id] = { seed, opts }
  if (shopSamples.length < 6) shopSamples.push({ seed, shop: x.snapshot().shop, prices: x.snapshot().shopPrices })
}
console.log('blessing seeds:', JSON.stringify(found))
console.log('shop samples:', JSON.stringify(shopSamples))
