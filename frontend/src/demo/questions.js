// What the demo has saved answers for. scripts/record-demo.mjs asks the real app these.
export const ASK = [
  ["Is Apple expensive by Graham's standards?", 'auto'],
  ['What is second-level thinking?', 'auto'],
  ['How does risk parity work?', 'auto'],
]
export const ASK_DOCUMENT = [
  ['How much debt is there in my document?', 'auto'],
  ["How does the company in my document look by Buffett's standards?", 'auto'],
]
export const COMPARE = [['Is it better to diversify widely or own a few things you know well?', ['buffett', 'dalio', 'lynch']]]
export const DEBATE = [['Should investors try to time the market cycle?', 'buffett', 'marks']]
export const HOLDINGS = [
  { company: 'ITC', shares: 400 },
  { company: 'TCS', shares: 60 },
  { company: 'Apple', shares: 10 },
  { company: 'Coca-Cola', shares: 25 },
]
