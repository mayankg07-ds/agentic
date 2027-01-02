// The guided walk through the demo. Each step can open a page and start something there, then
// waits for what it points at before showing its note.
import { driver } from 'driver.js'
import 'driver.js/dist/driver.css'
import './tour.css'
import { ASK, COMPARE, DEBATE } from './questions'

const QUESTION = ASK[0][0]

// `open` is [page, what to run there]. It runs when the step is reached going forward.
const STEPS = [
  {
    page: 'ask', at: '.shelf', side: 'bottom',
    title: 'Six investors on a shelf',
    text: 'Each book is one investor. The thicker it is, the more of their letters, memos and books the app has read. Take one down, or let the app choose.',
  },
  {
    page: 'ask', at: '.ask-box', side: 'top',
    title: 'Ask in your own words',
    text: `We'll ask: “${QUESTION}” Press Next and watch it work.`,
  },
  {
    page: 'ask', run: { question: QUESTION }, at: '.live-trace, .answer-text', side: 'bottom',
    title: 'It plans before it writes',
    text: 'It picks the investor, decides what to look up, searches their texts and fetches live figures if it needs them. You see each step as it happens.',
  },
  {
    page: 'ask', at: '.answer-text', side: 'top',
    title: 'Every claim carries a number',
    text: 'The answer uses only what that investor wrote, and live figures. A yellow number shows where each statement comes from.',
  },
  {
    page: 'ask', at: '.margin', side: 'left',
    title: 'The page it came from',
    text: 'The sources sit in the margin, with the book and page. Click one to read the passage yourself.',
  },
  {
    page: 'ask', at: '.support', side: 'top',
    title: 'Then it checks itself',
    text: 'A second pass compares every sentence with the sources. Anything unsupported is rewritten once, and flagged if doubt remains.',
  },
  {
    page: 'ask', at: '.documents-button', side: 'bottom',
    title: 'Bring your own PDF',
    text: 'Add a company report, then ask what it says or how an investor would see it. The demo has a sample report from a made-up spice company.',
  },
  {
    page: 'compare', run: { question: COMPARE[0][0], ids: COMPARE[0][1] }, at: '.compare-summary', side: 'bottom',
    title: 'One question, three answers',
    text: 'Each investor answers from their own writing. A short summary says where they agree and differ, without picking a winner.',
  },
  {
    page: 'debate', run: { topic: DEBATE[0][0], a: DEBATE[0][1], b: DEBATE[0][2] }, at: '.debate-rebuttal', side: 'top',
    title: 'Or let them argue',
    text: 'Both make their case, then answer each other. A neutral judge sums up at the end.',
  },
  {
    page: 'checklist', run: { company: 'AAPL', persona: 'graham' }, at: '.checklist-result h3', side: 'bottom',
    title: 'Their tests, without any AI',
    text: "Graham's own rules against Apple's accounts, by plain arithmetic. Each rule is quoted in the margin, and you're told when a cutoff is ours and not the book's.",
  },
  {
    page: 'portfolio', run: {}, at: '.portfolio-table', side: 'top',
    title: 'A whole portfolio at once',
    text: 'Every holding against every checklist. Click any row of marks to see the reasons.',
  },
  {
    page: 'portfolio', at: '.demo-bar', side: 'bottom',
    title: 'Your turn',
    text: 'Look around as long as you like: everything here is clickable. Leave the demo from this bar when you want to ask your own questions.',
  },
]

const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
const visible = (selector) => [...document.querySelectorAll(selector)].filter((el) => el.offsetParent).at(-1)
let active = null

export function stopTour() {
  active?.destroy()
  active = null
}

// `go(page, run)` opens a page and, with `run`, starts something on it.
export function startTour(go) {
  stopTour()
  let moving = false
  let furthest = -1 // what has been run already isn't run again when going back

  const tour = driver({
    popoverClass: 'oracle-tour',
    showProgress: true,
    progressText: '{{current}} of {{total}}',
    nextBtnText: 'Next',
    prevBtnText: 'Back',
    doneBtnText: 'Finish',
    overlayColor: '#17223b',
    overlayOpacity: 0.5,
    stagePadding: 6,
    stageRadius: 4,
    smoothScroll: !matchMedia('(prefers-reduced-motion: reduce)').matches,
    steps: STEPS.map((s) => ({
      element: () => visible(s.at) || document.body,
      popover: { title: s.title, description: s.text, side: s.side, align: 'start' },
    })),
    onNextClick: () => move(tour.getActiveIndex() + 1),
    onPrevClick: () => move(tour.getActiveIndex() - 1),
    onDestroyed: () => {
      if (active === tour) active = null
    },
  })

  const move = async (i) => {
    if (moving || i < 0) return
    if (i >= STEPS.length) return tour.destroy()
    moving = true
    const step = STEPS[i]
    go(step.page, i > furthest ? step.run : undefined)
    furthest = Math.max(furthest, i)
    await sleep(150) // let the page change
    for (let n = 0; n < 150 && active === tour && !visible(step.at); n++) await sleep(100)
    moving = false
    if (active !== tour) return
    if (tour.isActive()) tour.moveTo(i)
    else tour.drive(i)
  }

  active = tour
  move(0)
}
