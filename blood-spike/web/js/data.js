// Presentation data for Paw & Bone (v0.8). Rules and numeric weapon values live in Blood;
// names, icons, descriptions and room rosters live here.

export const GAME_TITLE = 'Paw & Bone'
export const GAME_TAGLINE = 'A scrappy cat-and-dog guild. Cursed contracts. One very shady shopkeeper.'

export const PLAYER_SLOTS = [
  {
    id: 'whiskers', name: 'Whiskers', role: 'Guild founder · Cat', color: '#57b6ff',
    face: 'assets/heroes/whiskers-face.png', sheet: 'assets/heroes/whiskers.png',
    weaponId: 1, abilityId: 1,
    weaponShort: 'Balanced single shot.', abilityShort: 'Dash to your aim; landing hits for 2.',
  },
  {
    id: 'marmalade', name: 'Marmalade', role: 'Loose cannon · Cat', color: '#65d26e',
    face: 'assets/heroes/marmalade-face.png', sheet: 'assets/heroes/marmalade.png',
    weaponId: 2, abilityId: 2,
    weaponShort: 'Four-dart close-range fan.', abilityShort: 'Five heavy hairballs in a fan (2 damage each).',
  },
  {
    id: 'biscuit', name: 'Biscuit', role: 'Heavy hitter · Dog', color: '#ff6b5e',
    face: 'assets/heroes/biscuit-face.png', sheet: 'assets/heroes/biscuit.png',
    weaponId: 3, abilityId: 3,
    weaponShort: 'Heavy bone; slow, but pierces 2 enemies.', abilityShort: 'Shockwave: 2 damage to foes, 1 to allies and self.',
  },
  {
    id: 'mochi', name: 'Mochi', role: 'Fast talker · Dog', color: '#ffd34d',
    face: 'assets/heroes/mochi-face.png', sheet: 'assets/heroes/mochi.png',
    weaponId: 4, abilityId: 4,
    weaponShort: 'Rapid squeaky pellets with light scatter.', abilityShort: '+60% speed and faster fire for 3 seconds.',
  },
  {
    id: 'pickle', name: 'Pickle', role: 'Guild scout · Cat', color: '#a78bfa',
    face: 'assets/heroes/pickle-face.png', sheet: 'assets/heroes/pickle.png',
    weaponId: 1, abilityId: 5,
    weaponShort: 'Balanced single shot.', abilityShort: 'One fast heavy snipe: 3 damage, pierces 2 enemies.',
  },
  {
    id: 'tofu', name: 'Tofu', role: 'Guild medic · Cat', color: '#5fd4c4',
    face: 'assets/heroes/tofu-face.png', sheet: 'assets/heroes/tofu.png',
    weaponId: 2, abilityId: 6,
    weaponShort: 'Four-dart close-range fan.', abilityShort: 'Heal 2 hearts, plus 1 to guildmates within 70px.',
  },
  {
    id: 'bramble', name: 'Bramble', role: 'Night watch · Dog', color: '#f472b6',
    face: 'assets/heroes/bramble-face.png', sheet: 'assets/heroes/bramble.png',
    weaponId: 3, abilityId: 7,
    weaponShort: 'Heavy bone; slow, but pierces 2 enemies.', abilityShort: 'Shield yourself and nearby guildmates; sting nearby foes.',
  },
  {
    id: 'pepper', name: 'Pepper', role: 'Guild courier · Dog', color: '#ff9f43',
    face: 'assets/heroes/pepper-face.png', sheet: 'assets/heroes/pepper.png',
    weaponId: 4, abilityId: 8,
    weaponShort: 'Rapid squeaky pellets with light scatter.', abilityShort: 'A ring of eight pellets in every direction.',
  },
]

// Weapon IDs and numeric values mirror engine/spike.blood.
export const WEAPONS = {
  1: {
    name: 'Guild Popper', icon: 'assets/weapons/w1.png', price: 0,
    desc: 'Guild-issue single shot. Balanced and dependable.',
    behavior: 'single', trait: '',
    dmg: 1, cd: 0.24, count: 1, spread: 0, speed: 190, life: 1.08, radius: 2.0,
  },
  2: {
    name: 'Scatter Yarn', icon: 'assets/weapons/w2.png', price: 0,
    desc: 'Four yarn darts in a close-range fan.',
    behavior: 'fan', trait: '', color: '#ff9bd2',
    dmg: 1, cd: 0.40, count: 4, spread: 0.34, speed: 170, life: 0.52, radius: 2.2,
  },
  3: {
    name: 'Bone Thrower', icon: 'assets/weapons/w3.png', price: 0,
    desc: 'A heavy bone. Slow, but it punches through two enemies.',
    behavior: 'pierce', trait: 'Pierces 2 enemies', pierce: 2, color: '#fff0c8',
    dmg: 2, cd: 0.48, count: 1, spread: 0, speed: 190, life: 1.22, radius: 3.0,
  },
  4: {
    name: 'Squeak Shot', icon: 'assets/weapons/w4.png', price: 0,
    desc: 'Rapid squeaky pellets with a little scatter.',
    behavior: 'single', trait: '', color: '#ffe066',
    dmg: 1, cd: 0.14, count: 1, spread: 0.06, speed: 215, life: 0.91, radius: 1.8,
  },
  5: {
    name: 'Pepper Grinder', icon: 'assets/weapons/w5.png', price: 16,
    desc: 'A blur of tiny hot pellets.',
    behavior: 'single', trait: '', color: '#ffb347',
    dmg: 1, cd: 0.11, count: 1, spread: 0.10, speed: 225, life: 0.83, radius: 1.7,
  },
  6: {
    name: 'Fishbone Fan', icon: 'assets/weapons/w6.png', price: 18,
    desc: 'Five bones in a fan. Great for crowds.',
    behavior: 'fan', trait: '', color: '#f7e6b8',
    dmg: 1, cd: 0.32, count: 5, spread: 0.30, speed: 180, life: 0.59, radius: 2.0,
  },
  7: {
    name: 'Big Stick', icon: 'assets/weapons/w7.png', price: 22,
    desc: 'A wide sweeping swing. Hits everything in front of you.',
    behavior: 'melee', trait: 'Melee sweep — hits everything in front', melee: true, reach: 34, arc: 128, color: '#ffe9a8',
    dmg: 3, cd: 0.72, count: 1, spread: 0, speed: 0, life: 0, radius: 0,
  },
  8: {
    name: 'Bubble Wand', icon: 'assets/weapons/w8.png', price: 16,
    desc: 'Two slow, fat soap bubbles per puff.',
    behavior: 'bounce', trait: 'Bubbles bounce off walls up to 3 times', bounces: 3, color: '#9ff2ff',
    dmg: 1, cd: 0.30, count: 2, spread: 0.12, speed: 125, life: 1.50, radius: 3.2,
  },
  9: {
    name: 'Tin Whistle', icon: 'assets/weapons/w9.png', price: 18,
    desc: 'A piercing twin-note whistle that threads through a crowd.',
    behavior: 'pierce', trait: 'Each note pierces up to 3 enemies', pierce: 3, color: '#cfefff',
    dmg: 1, cd: 0.22, count: 2, spread: 0.16, speed: 205, life: 1.03, radius: 1.9,
  },
  10: {
    name: 'Bone-a-rang', icon: 'assets/weapons/w10.png', price: 20,
    desc: 'Two bones thrown in a wide arc that come back to you.',
    behavior: 'boomerang', trait: 'Returns to the thrower — hits on the way out and back', range: 84, color: '#fff2c8',
    dmg: 2, cd: 0.62, count: 2, spread: 0.38, speed: 175, life: 1.70, radius: 2.6,
  },
  11: {
    name: 'Homing Whisker', icon: 'assets/weapons/w11.png', price: 20,
    desc: 'A curling whisker that seeks the nearest enemy.',
    behavior: 'homing', trait: 'Homes in on the nearest enemy', color: '#a8f0ff',
    dmg: 2, cd: 0.42, count: 1, spread: 0, speed: 135, life: 1.50, radius: 2.4,
  },
  12: {
    name: 'Fizzbang', icon: 'assets/weapons/w12.png', price: 22,
    desc: 'A fizzy charge that bursts on impact.',
    behavior: 'explosive', trait: 'Bursts on impact, hurting everything nearby (radius 26)', color: '#ffc04d',
    dmg: 2, cd: 0.62, count: 1, spread: 0, speed: 145, life: 1.25, radius: 3.0,
  },
  13: {
    name: 'Static Yarn', icon: 'assets/weapons/w13.png', price: 24,
    desc: 'A sparking yarn ball that arcs between foes.',
    behavior: 'chain', trait: 'Arcs to 2 nearby enemies on hit (range 44)', color: '#8ff7e8',
    dmg: 1, cd: 0.52, count: 1, spread: 0, speed: 170, life: 1.10, radius: 2.2,
  },
  14: {
    name: 'Whisker Storm', icon: 'assets/weapons/w14.png', price: 22,
    desc: 'Three curling whiskers that chase the nearest foes.',
    behavior: 'homing', trait: 'Three seeking whiskers in a fan', color: '#a8f0ff',
    dmg: 1, cd: 0.50, count: 3, spread: 0.34, speed: 125, life: 1.45, radius: 2.0,
  },
  15: {
    name: 'Triple Fang', icon: 'assets/weapons/w15.png', price: 24,
    desc: 'Three bones thrown in a wide arc that all come home.',
    behavior: 'boomerang', trait: 'Three returning bones — each hits out and back', range: 84, color: '#fff2c8',
    dmg: 2, cd: 0.72, count: 3, spread: 0.52, speed: 170, life: 1.70, radius: 2.4,
  },
  16: {
    name: 'Bubble Bath', icon: 'assets/weapons/w16.png', price: 18,
    desc: 'Three fat bubbles per puff; they bounce around corners.',
    behavior: 'bounce', trait: 'Three bubbles bounce off walls up to 3 times', bounces: 3, color: '#9ff2ff',
    dmg: 1, cd: 0.38, count: 3, spread: 0.26, speed: 120, life: 1.55, radius: 3.0,
  },
  17: {
    name: 'Sparkler', icon: 'assets/weapons/w17.png', price: 24,
    desc: 'A handful of fizzing sparks that pop on impact.',
    behavior: 'explosive', trait: 'Three sparks burst on impact (radius 26)', color: '#ffc04d',
    dmg: 1, cd: 0.78, count: 3, spread: 0.26, speed: 140, life: 1.15, radius: 2.2,
  },
  18: {
    name: 'Bass Cannon', icon: 'assets/weapons/w18.png', price: 26,
    desc: 'One fat, slow subwoofer shot. It hits like a dropped beat.',
    behavior: 'explosive', trait: 'Bursts on impact, hurting everything nearby (radius 26)', color: '#c79aff',
    dmg: 3, cd: 0.86, count: 1, spread: 0, speed: 150, life: 1.05, radius: 3.6,
  },
  19: {
    name: 'Needle Storm', icon: 'assets/weapons/w19.png', price: 24,
    desc: 'Three long needles thrown in a tight fan; each threads a crowd.',
    behavior: 'pierce', trait: 'Three needles — each pierces up to 3 enemies', pierce: 3, color: '#e8f4ff',
    dmg: 1, cd: 0.56, count: 3, spread: 0.18, speed: 230, life: 0.92, radius: 1.4,
  },
  20: {
    name: 'Frying Pan', icon: 'assets/weapons/w20.png', price: 26,
    desc: 'A heavy iron pan with a long reach and a ringing clang.',
    behavior: 'melee', trait: 'Melee sweep — longer reach, narrower arc', melee: true, reach: 42, arc: 104, color: '#ffd9a0',
    dmg: 4, cd: 0.92, count: 1, spread: 0, speed: 0, life: 0, radius: 0,
  },
  21: {
    name: 'Dinner Bell', icon: 'assets/weapons/w21.png', price: 24,
    desc: 'Two little bells tossed in an arc; they ring out and come home.',
    behavior: 'boomerang', trait: 'Two returning bells — each hits out and back', range: 77, color: '#ffe9a8',
    dmg: 2, cd: 0.88, count: 2, spread: 0.26, speed: 160, life: 1.80, radius: 2.4,
  },
}

export const ABILITIES = {
  1: {
    name: 'Pounce', icon: 'assets/items/feather.png', cd: 5.0,
    desc: 'Dash toward your aim and ignore danger while moving. Enemies at the landing take 2 damage.',
  },
  2: {
    name: 'Hairball', icon: 'assets/items/upgrade.png', cd: 6.0,
    desc: 'Cough up a five-shot fan of heavy hairballs (2 damage each). Great for clearing a lane.',
  },
  3: {
    name: 'Bark', icon: 'assets/items/scroll.png', cd: 5.0,
    desc: 'Shockwave (radius 34): 2 damage to enemies, 1 to nearby guildmates (plus knockback) and 1 to yourself.',
  },
  4: {
    name: 'Zoomies', icon: 'assets/items/hourglass.png', cd: 6.0,
    desc: '3 seconds of +60% movement speed and faster firing. Best served with a loud noise.',
  },
  5: {
    name: 'Snipe', icon: 'assets/items/ability-snipe.png', cd: 5.0,
    desc: 'One fast piercing shot: 3 damage, passing through 2 enemies. A clean opener for a fight.',
  },
  6: {
    name: 'First Aid', icon: 'assets/items/ability-firstaid.png', cd: 8.0,
    desc: 'Heal yourself 2 hearts and living guildmates within 70px 1 heart each. Revives nothing — the camp still does that.',
  },
  7: {
    name: 'Watchdog', icon: 'assets/items/ability-watchdog.png', cd: 8.0,
    desc: 'Gain 1 shield and give guildmates within 64px 1 shield each; enemies within 40px take 1 damage. No friendly fire.',
  },
  8: {
    name: 'Tail Spin', icon: 'assets/items/ability-tailspin.png', cd: 6.0,
    desc: 'Spin out a ring of eight pellets (1 damage each) in every direction. Made for getting surrounded.',
  },
}

export const CURSES = {
  1: {
    name: 'Haunted Pan Flute', risk: 2, icon: 'assets/items/panflute.png',
    desc: 'Monsters notice you from farther away, and nearby monsters will prefer you as their target.',
    blurb: 'Your toot draws every monster to you.',
  },
  2: {
    name: 'Cursed Mirror', risk: 2, icon: 'assets/items/mirror.png',
    desc: 'Every 2.4s it blasts nearby guildmates for 1 (plus knockback) and enemies for 2.',
    blurb: 'Every 2.4s it zaps nearby friends for 1.',
  },
  3: {
    name: 'Lead Boots', risk: 2, icon: 'assets/items/leadboots.png',
    desc: 'Your boots are packed with lead: movement is 15% slower while carried.',
    blurb: 'Every step lands like a dropped anvil.',
  },
  4: {
    name: 'Loose Trigger', risk: 2, icon: 'assets/items/loosetrigger.png',
    desc: 'Your firing pin sticks: shot cooldown is 20% longer while carried.',
    blurb: 'Click. Click. Click. Eventually: bang.',
  },
  5: {
    name: 'Dull Claws', risk: 2, icon: 'assets/items/dullclaws.png',
    desc: 'Your weapon hits for 1 less damage (minimum 1) while carried. Abilities are unaffected.',
    blurb: 'Every swing lands like a pillow fight.',
  },
  6: {
    name: 'Short Fuse', risk: 2, icon: 'assets/items/shortfuse.png',
    desc: 'Your abilities recharge 35% slower while carried.',
    blurb: 'Count to three. Maybe four.',
  },
  7: {
    name: 'Moth-eaten Purse', risk: 2, icon: 'assets/items/motheatenpurse.png',
    desc: 'Coin rewards from kills and crates are 25% smaller (minimum 1) while anyone in the guild carries it.',
    blurb: 'The moths got to the good stuff first.',
  },
  8: {
    name: 'Butterfingers', risk: 2, icon: 'assets/items/butterfingers.png',
    desc: 'Pickup reach is 12px shorter while carried (16px base instead of 28px).',
    blurb: 'It slipped. It definitely slipped.',
  },
}

export const BLESSINGS = {
  1: { name: 'Extra Heart', icon: 'assets/items/heart.png', desc: 'Gain +1 max heart and heal 1.' },
  2: { name: 'Quick Feet', icon: 'assets/items/feather.png', desc: '+15% move speed.' },
  3: { name: 'Long Shot', icon: 'assets/items/scroll.png', desc: '+25% projectile speed and flight time (so range grows faster).' },
  4: { name: 'Rapid Fire', icon: 'assets/items/hourglass.png', desc: '-22% shot cooldown.' },
  5: { name: 'Big Shot', icon: 'assets/items/upgrade.png', desc: '+1 damage and fatter shots.' },
  6: { name: 'Lucky Clover', icon: 'assets/items/clover.png', desc: 'Absorbs the next hit.' },
  7: { name: 'Lucky Bell', icon: 'assets/items/bell.png', desc: 'Gain 2 shields; each absorbs the next hit.' },
  8: { name: 'Hawk Eye', icon: 'assets/items/hawkeye.png', desc: '+15% projectile speed and +10% move speed.' },
  9: { name: 'Warm Milk', icon: 'assets/items/warmmilk.png', desc: 'Heal 2 hearts right away.' },
  10: { name: 'Magnet Paws', icon: 'assets/items/magnet.png', desc: 'Pick up items from 20px farther away (up to +60px).' },
  11: { name: 'Fury', icon: 'assets/items/fury.png', desc: 'While below half health: +25% fire rate and +15% move speed.' },
  12: { name: 'Glass Cannon', icon: 'assets/items/glasscannon.png', desc: '+2 damage and fatter shots, but lose 1 max heart (never below 1).' },
  13: { name: 'Quick Wit', icon: 'assets/items/quickwit.png', desc: 'Ability cooldowns are 15% shorter per stack (up to 45% at 3 stacks).' },
  14: { name: 'Sure Footed', icon: 'assets/items/surefooted.png', desc: 'You ignore movement slows from floor mire and the Basilisk\'s stone shards.' },
  15: { name: 'Second Helping', icon: 'assets/items/secondhelping.png', desc: 'Warm Milk, First Aid and the camp revive heal 1 extra heart per stack (up to +2).' },
  16: { name: 'Nine Lives', icon: 'assets/items/ninelives.png', desc: 'Survive a lethal hit at 1 heart, once per stack per map (up to 3). Refills at the start of each map.' },
}

export const APPRAISER_SPRITE = 'assets/enemies/appraiser.png'
export const APPRAISER_FACE = 'assets/enemies/appraiser-face.png'
export const CRATE_SPRITE = 'assets/enemies/crate.png'
export const DOOR_SPRITE = 'assets/rooms/door.png'

export const AUDIO = {
  title: 'assets/audio/title.ogg',
  fight: 'assets/audio/fight.ogg',
  boss: 'assets/audio/boss.ogg',
  appraiser: 'assets/audio/appraiser.ogg',
  shoot: 'assets/audio/shoot.wav',
  hit: 'assets/audio/hit.wav',
  pickup: 'assets/audio/pickup.wav',
  shock: 'assets/audio/shock.wav',
  explosion: 'assets/audio/explosion.wav',
  fireball: 'assets/audio/fireball.wav',
  bossRoar: 'assets/audio/boss-roar.wav',
  coin: 'assets/audio/coin.wav',
  win: 'assets/audio/win.wav',
  wipe: 'assets/audio/wipe.wav',
  uiMove: 'assets/audio/ui-move.wav',
  uiConfirm: 'assets/audio/ui-confirm.wav',
  uiBack: 'assets/audio/ui-back.wav',
  blessing: 'assets/audio/blessing.wav',
}

// Each map has two main combat rooms: a skirmish room (first) and a guardian
// room (second), plus an optional side/treasure room reachable from the
// skirmish room. The skirmish rooms bring back the non-boss cast on maps 1-3;
// map 4's vault finale is sequential, so its skirmish room is Owlbear's room
// and its guardian room is Griffin's.
export const FLOOR_SKIRMISH_ROSTERS = {
  1: [1, 1, 2, 8],             // goblin, goblin, imp, slime
  2: [2, 3, 8, 6],             // imp, skeleton, slime, orc shaman
  3: [3, 4, 5, 7],             // skeleton, chort, orc warrior, necromancer
  4: [11],                     // Owlbear (before Griffin in the guardian room)
}

// Optional side/treasure rooms (`side.json`): three heavier non-boss guards
// around a guaranteed weapon pickup and two crates. Side rooms never count as
// a cleared map; taking one is a branch choice, not the standard route.
export const FLOOR_SIDE_ROSTERS = {
  1: [4, 5, 6],                // chort, orc warrior, orc shaman
  2: [5, 6, 7],                // orc warrior, orc shaman, necromancer
  3: [6, 7, 4],                // orc shaman, necromancer, chort
  4: [7, 5, 6],                // necromancer, orc warrior, orc shaman
}

// Guardian-room rosters by floor, mapped onto the six spawn points in
// rooms.json. Guardian rooms contain ONLY their guardian: no non-boss adds. If
// a future boss summons helpers, that must be part of its own attack mechanic.
export const FLOOR_ROSTERS = {
  1: [13],                     // King Slime
  2: [9],                      // Kitsune
  3: [10],                     // Basilisk
  4: [12],                     // Griffin (Owlbear is in map 4's skirmish room)
}

// Every named boss on each map (guardian + skirmish rooms), in map order. King
// Slime, Kitsune, Basilisk, Owlbear and Griffin each have distinct multi-phase
// fights (see BOSS_INFO below).
export const FLOOR_BOSSES = {
  1: [13],
  2: [9],
  3: [10],
  4: [11, 12],
}

// Boss presentation data. The Blood engine mirrors the phase count, HP
// thresholds and attack state machines (boss_max_phases / boss_phase_threshold
// in engine/spike.blood); this table drives the HUD, banners and renderer.
// King Slime/Kitsune/Basilisk/Owlbear have two phases; the Griffin has three.
export const BOSS_INFO = {
  13: {
    name: 'King Slime',
    epithet: 'The Crowned Glob',
    colors: ['#7fe06a', '#ffd34d'],
    phases: [
      { title: 'Crowned Glob', blurb: 'Leaping body slam', warn: 'SLAM — LEAVE THE RING' },
      { title: 'Royal Meltdown', blurb: 'Glob rings + heavy slam', warn: 'SLAM — LEAVE THE RING' },
    ],
  },
  9: {
    name: 'Kitsune',
    epithet: 'The Foxfire Trickster',
    colors: ['#62e6d6', '#ffe07a'],
    phases: [
      { title: 'Pale Trickster', blurb: 'Blink and foxfire fan', warn: 'BLINK — MIND THE RING' },
      { title: 'Nine-Tail Ascendant', blurb: 'Foxfire spirals · faster blinks', warn: 'BLINK — MIND THE RING' },
    ],
  },
  10: {
    name: 'Basilisk',
    epithet: 'The Stone-Eyed Warden',
    colors: ['#bcc47e', '#f0b968'],
    phases: [
      { title: 'Stone Gaze', blurb: 'Petrifying cone — shards slow you', warn: 'GAZE — LEAVE THE CONE' },
      { title: 'Gaze of Ruin', blurb: 'Gaze cone + shard nova', warn: 'GAZE — LEAVE THE CONE' },
    ],
  },
  11: {
    name: 'Owlbear',
    epithet: 'The Rampaging Bruiser',
    colors: ['#ffb04a', '#ff6b4a'],
    phases: [
      { title: 'Territorial Bruiser', blurb: 'Telegraphed charge', warn: 'CHARGE — LEAVE THE LANE' },
      { title: 'Hound of Cinders', blurb: 'Curse-twisted hound · charge into ground slam', warn: 'CHARGE — LEAVE THE LANE' },
    ],
  },
 12: {
    name: 'Griffin',
    epithet: 'The Stormwing Sovereign',
    colors: ['#8fc9ff', '#c4a4ff', '#ffe066'],
    phases: [
      { title: 'Skyborne Hunter', blurb: 'Diving talon strike', warn: 'DIVE — LEAVE THE LANE' },
      { title: 'Tempest Wing', blurb: 'Storm-bat dive into lightning', warn: 'DIVE — LEAVE THE LANE' },
      { title: 'Cataclysm', blurb: 'Phoenix storm spiral + twin lightning', warn: 'DIVE — LEAVE THE LANE' },
    ],
  },
}

/** HP fractions where each boss phase begins, high to low. Mirrors the engine. */
export function bossPhaseBounds(kind) {
  const n = BOSS_INFO[kind]?.phases?.length || 0
  if (n === 3) return [1, 0.66, 0.33, 0]
  if (n === 2) return [1, 0.5, 0]
  return [1, 0]
}

// The Missions page (formerly the guild map). Each pin is a scenario: a short route of maps; the last map's
// onward door closes it. Rewards are paid into the saved guild purse and
// carried into the next contract's shared coin tin.
//
// `requires` is checked by profile.js: null = open from the start;
// { type:'clear', id } = clear that scenario once; { type:'wins', count } =
// win that many contracts; { type:'achievement', id } = earn that badge.
// `mods` are applied by the shell: `startCoins` is a field advance paid into
// the tin (not counted as earned). The `extraEnemies` hook still exists in the
// shell for future non-boss rooms, but no current scenario uses it: boss rooms
// stay boss-only.
export const DEFAULT_CONTRACT_ID = 'relics'
export const DEFAULT_SCENARIO_ID = DEFAULT_CONTRACT_ID
export const SCENARIOS = [
  {
    id: 'sweep',
    name: 'Mosslight Sweep',
    difficulty: 'Easy',
    maps: [1, 2],
    reward: 40,
    blurb: 'A quick sweep through the glade and oasis. Two guardians, a small purse.',
    region: 'forest',
    pin: [17, 36],
    icon: 'assets/items/clover.png',
    requires: null,
    mods: {},
    modNotes: [],
  },
  {
    id: 'relics',
    name: 'The Cursed Relics Job',
    difficulty: 'Standard',
    maps: [1, 2, 3, 4],
    reward: 100,
    blurb: 'The full guild route: forest, oasis, ruins and the Cursed Vault.',
    region: 'forest',
    pin: [28, 69],
    icon: 'assets/items/scroll.png',
    requires: null,
    mods: {},
    modNotes: [],
  },
  {
    id: 'vault',
    name: 'Vault Breaker',
    difficulty: 'Hard',
    maps: [3, 4],
    reward: 160,
    blurb: 'Start deep in the ruins and break the vault. No warm-up, three bosses.',
    region: 'ruins',
    pin: [67, 38],
    icon: 'assets/items/hourglass.png',
    requires: null,
    mods: {},
    modNotes: [],
  },
  {
    id: 'skirmish',
    name: 'Sunscorch Skirmish',
    difficulty: 'Easy',
    maps: [2],
    reward: 30,
    blurb: 'One oasis map against Kitsune, with a small field advance. A quick top-up for the purse.',
    region: 'oasis',
    pin: [45, 24],
    icon: 'assets/items/feather.png',
    requires: { type: 'clear', id: 'sweep' },
    mods: { startCoins: 10 },
    modNotes: ['Field advance: +10 starting coins'],
  },
  {
    id: 'gauntlet',
    name: 'Ruins Gauntlet',
    difficulty: 'Standard',
    maps: [3],
    reward: 85,
    blurb: 'A single ruins room against Basilisk. Short, sharp and well paid.',
    region: 'ruins',
    pin: [63, 74],
    icon: 'assets/items/upgrade.png',
    requires: { type: 'clear', id: 'vault' },
    mods: {},
    modNotes: [],
  },
  {
    id: 'descent',
    name: 'The Long Descent',
    difficulty: 'Hard',
    maps: [4, 3, 2, 1],
    reward: 200,
    blurb: 'Start in the vault and fight back down through ruins, oasis and glade. Every boss, then home.',
    region: 'vault',
    pin: [86, 56],
    icon: 'assets/items/heart.png',
    requires: { type: 'clear', id: 'relics' },
    mods: { startCoins: 25 },
    modNotes: ['Descent: Vault → Ruins → Oasis → Glade', 'Field advance: +25 starting coins'],
  },
  {
    id: 'guild-gauntlet',
    name: 'Guild Gauntlet',
    difficulty: 'Hard',
    maps: [2, 3, 4],
    reward: 150,
    blurb: 'Oasis, ruins and vault, guardian after guardian. A victory lap for a guild that looks after its own.',
    region: 'mixed',
    pin: [47, 55],
    icon: 'assets/items/mirror.png',
    requires: { type: 'achievement', id: 'curse-collector' },
    mods: { startCoins: 15 },
    modNotes: ['Field advance: +15 starting coins'],
  },
]
// Backwards-compatible alias for older callers/tests.
export const CONTRACTS = SCENARIOS

// Guild badges. Each goal is interpreted by profile.js (and its progress by the
// ledger):
//   wins n · clear scenarioId · bosses n · wipes n · lifetime <stat> n ·
//   run <flag> (fullHouse | bothCurses | noDowns) · allScenarios
// `fullHouse` requires 2+ active heroes so a solo win does not earn it.
export const ACHIEVEMENTS = [
  {
    id: 'first-win', name: 'First Contract', desc: 'Close a contract and get paid.',
    icon: 'assets/items/scroll.png', goal: { type: 'wins', count: 1 },
  },
  {
    id: 'glade-sweeper', name: 'Glade Sweeper', desc: 'Clear Mosslight Sweep.',
    icon: 'assets/items/clover.png', goal: { type: 'clear', scenario: 'sweep' },
  },
  {
    id: 'full-job', name: 'The Full Job', desc: 'Clear The Cursed Relics Job.',
    icon: 'assets/items/upgrade.png', goal: { type: 'clear', scenario: 'relics' },
  },
  {
    id: 'vault-breaker', name: 'Vault Breaker', desc: 'Clear Vault Breaker.',
    icon: 'assets/items/hourglass.png', goal: { type: 'clear', scenario: 'vault' },
  },
  {
    id: 'full-house', name: 'Full House', desc: 'Win a co-op contract (2+ heroes) with every active guildmate still standing.',
    icon: 'assets/items/heart.png', goal: { type: 'run', flag: 'fullHouse' },
  },
  {
    id: 'boss-hunter', name: 'Boss Hunter', desc: 'Defeat King Slime, Kitsune, Basilisk, Owlbear and Griffin across your contracts.',
    icon: 'assets/weapons/w12.png', goal: { type: 'bosses', count: 5 },
  },
  {
    id: 'curse-collector', name: 'Curse Collector', desc: 'Pick up Haunted Pan Flute and Cursed Mirror in a single contract.',
    icon: 'assets/items/mirror.png', goal: { type: 'run', flag: 'bothCurses' },
  },
  {
    id: 'cart-fiend', name: 'Cart Fiend', desc: 'Buy 3 weapons from The Fence across all contracts.',
    icon: 'assets/weapons/w11.png', goal: { type: 'lifetime', stat: 'weaponsBought', count: 3 },
  },
  {
    id: 'clean-paws', name: 'Clean Paws', desc: 'Win a contract without any guildmate ever going down.',
    icon: 'assets/items/feather.png', goal: { type: 'run', flag: 'noDowns' },
  },
  {
    id: 'first-wipe', name: 'Learning Experience', desc: 'Suffer your first team wipe.',
    icon: 'assets/items/panflute.png', goal: { type: 'wipes', count: 1 },
  },
  {
    id: 'coin-purse', name: 'Coin Purse', desc: 'Earn 500 coins across your contracts.',
    icon: 'assets/weapons/w10.png', goal: { type: 'lifetime', stat: 'coinsEarned', count: 500 },
  },
  {
    id: 'veteran', name: 'Guild Veteran', desc: 'Win 5 contracts.',
    icon: 'assets/items/scroll.png', goal: { type: 'wins', count: 5 },
  },
  {
    id: 'cartographer', name: 'Cartographer', desc: 'Clear every scenario on the Missions page at least once.',
    icon: 'assets/weapons/w1.png', goal: { type: 'allScenarios' },
  },
]

// Guild rank by contract wins; shown in the lobby, map and ledger.
export const GUILD_RANKS = [
  { wins: 0, title: 'Fresh Guild' },
  { wins: 1, title: 'Odd-Job Crew' },
  { wins: 2, title: 'Reliable Paws' },
  { wins: 4, title: 'Guild Regulars' },
  { wins: 7, title: 'Relic Hunters' },
  { wins: 10, title: 'Guild Legends' },
]

// Fallback room names; rooms.json names take precedence.
export const FLOOR_NAMES = { 1: 'The Overgrowth', 2: 'The Dry Oasis', 3: 'The Broken Temple', 4: 'The Vault' }

// Cursed relics per floor. Maps 1 and 4 keep the original pair; map 2 offers the
// v0.16 utility pair; map 3 is a four-relic cursed cache before the usual camp
// (Lead Boots, Loose Trigger, Dull Claws, Short Fuse). Positions can be
// overridden by a room's pickupSpawns.
// Curse pickups live in the guardian rooms (not the skirmish rooms).
export const FLOOR_PICKUP_KINDS = { 1: [1, 2], 2: [7, 8], 3: [3, 4, 5, 6], 4: [1, 2] }
export const FALLBACK_PICKUP_SPAWNS = {
  1: [[118, 92], [204, 92]],
  2: [[118, 92], [204, 92]],
  3: [[104, 112], [216, 112], [64, 90], [256, 90]],
  4: [[118, 92], [204, 92]],
}

export const STATIC_IMAGES = [
  'assets/rooms/guild-map.png',
  APPRAISER_SPRITE, APPRAISER_FACE, CRATE_SPRITE, DOOR_SPRITE,
  ...PLAYER_SLOTS.flatMap((p) => [p.face, p.sheet]),
  ...Object.values(WEAPONS).map((w) => w.icon),
  ...Object.values(ABILITIES).map((a) => a.icon),
  ...Object.values(CURSES).map((c) => c.icon),
  ...Object.values(BLESSINGS).map((b) => b.icon),
]

export function decodeBlessingPack(pack) {
  const counts = {}
  for (let i = 0; i < 8; i++) {
    const n = (pack >> (i * 4)) & 0xf
    if (n > 0) counts[i + 1] = n
  }
  return counts
}

/** Blessings 9-12, packed into the high bits of the snapshot curse field. */
export function decodeExtraBlessingPack(pack) {
  const counts = {}
  for (let i = 0; i < 4; i++) {
    const n = (pack >> (i * 4)) & 0xf
    if (n > 0) counts[i + 9] = n
  }
  return counts
}

/** Blessings 13-16, in the high half of blessing_pack2 (exported by spike_blessing_hi). */
export function decodeThirdBlessingPack(pack) {
  const counts = {}
  for (let i = 0; i < 4; i++) {
    const n = (Number(pack) >>> (i * 4)) & 0xf
    if (n > 0) counts[i + 13] = n
  }
  return counts
}

export function formatTime(seconds) {
  const m = Math.floor(seconds / 60).toString().padStart(2, '0')
  const s = Math.floor(seconds % 60).toString().padStart(2, '0')
  return `${m}:${s}`
}

// Keep the re-export version-busted with the rest of the module graph so the
// browser does not fetch engine.js twice under two cache keys.
export { PHASE } from './engine.js?v=0.19.0'
