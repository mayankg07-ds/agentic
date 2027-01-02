// How each investor looks wherever they appear. Height only varies so the shelf reads as books;
// thickness comes from how many of their texts are indexed.
const LOOK = {
  buffett: ['#7b2230', 212],
  graham: ['#243b73', 212],
  lynch: ['#1f5c40', 209],
  marks: ['#553a73', 199],
  dalio: ['#8a5410', 214],
  ackman: ['#155e6b', 205],
}
export const cloth = (id) => LOOK[id]?.[0] || '#4b566b'
export const tall = (id) => LOOK[id]?.[1] || 205
export const thick = (texts) => Math.round(44 + 7 * Math.sqrt(texts))

// "A", "A and B", "A, B and C"
export const list = (names) => names.join(', ').replace(/, ([^,]*)$/, ' and $1')
