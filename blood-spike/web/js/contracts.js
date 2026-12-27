// Scenario route helpers. Kept DOM-free so Node can test them directly.
// Profile/purse/achievement persistence lives in profile.js.

// Route helpers. A scenario's `maps` is the ordered list of combat map ids;
// its last map's onward door closes the contract.
export function routeFor(contract) {
  return Array.isArray(contract?.maps) ? contract.maps : []
}

/** Zero-based position of a map in the route, or -1 when it is not on it. */
export function routePosition(contract, floor) {
  return routeFor(contract).indexOf(Number(floor))
}

export function isFinalMap(contract, floor) {
  const route = routeFor(contract)
  return route.length > 0 && route[route.length - 1] === Number(floor)
}

export function nextMap(contract, floor) {
  const route = routeFor(contract)
  const i = route.indexOf(Number(floor))
  return i >= 0 && i + 1 < route.length ? route[i + 1] : null
}

// ---------------------------------------------------------------------------
// Room stages (v0.19.0): every map in a route has two main combat rooms.
// v0.19.0 adds an optional side/treasure room reachable from the skirmish
// room; it is a branch, not part of the numbered main path.
// ---------------------------------------------------------------------------

/** The two main combat rooms each map visits, in order. */
export const ROOM_STAGES = ['skirmish', 'guardian']

/** Optional branch stage reachable from a cleared skirmish room. */
export const SIDE_STAGE = 'side'

/** Ordered main-path room stages for a contract, keeping `maps` as the map-level route. */
export function stagesFor(contract) {
  const stages = []
  for (const floor of routeFor(contract)) {
    ROOM_STAGES.forEach((stage, i) => {
      stages.push({ floor, stage, roomIndex: i + 1, roomCount: ROOM_STAGES.length })
    })
  }
  return stages
}

/** Zero-based overall stage position, or -1 when not on the route. */
export function stageIndex(contract, floor, stage) {
  return stagesFor(contract).findIndex((s) => s.floor === Number(floor) && s.stage === stage)
}

/** The optional side room for a map on the route, or null when it is not on it. */
export function sideRoomFor(contract, floor) {
  return routePosition(contract, floor) >= 0 ? { floor: Number(floor), stage: SIDE_STAGE } : null
}

/** The finish only happens after the final map's guardian room. */
export function isFinalStage(contract, floor, stage) {
  return stage === 'guardian' && isFinalMap(contract, floor)
}

/**
 * The next main-path combat stage: skirmish → guardian on the same map, then
 * the next map's skirmish room; null after the final map's guardian room. The
 * optional side room is a branch off the skirmish room and never finishes a
 * route; its right-hand exit leads to the same map's guardian room.
 */
export function nextStage(contract, floor, stage) {
  if (!ROOM_STAGES.includes(stage)) return null
  if (routePosition(contract, floor) < 0) return null
  if (stage === 'skirmish') return { floor: Number(floor), stage: 'guardian' }
  const next = nextMap(contract, floor)
  return next == null ? null : { floor: next, stage: 'skirmish' }
}
