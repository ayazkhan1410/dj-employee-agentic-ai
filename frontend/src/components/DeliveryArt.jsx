// Small 3D-style (oblique projection) drawings for the four delivery steps.
// Object colours are fixed on purpose: a cardboard box is brown in both themes.

function Shadow({ cx = 60, rx = 40 }) {
  return <ellipse className="art-shadow" cx={cx} cy="94" rx={rx} ry="5" />
}

function Parcel() {
  return (
    <g className="art-float">
      <polygon points="30,40 44,31 94,31 80,40" fill="#e8b878" />
      <rect x="30" y="40" width="50" height="45" fill="#c98f4f" />
      <polygon points="80,40 94,31 94,76 80,85" fill="#a87035" />
      <polygon points="52,40 66,31 72,31 58,40" fill="#f3dcae" />
      <rect x="52" y="40" width="6" height="45" fill="#e3c08a" />
      <rect x="35" y="62" width="13" height="14" rx="1" fill="#fbfaf6" />
      <path d="M37.5 66h8M37.5 69.5h8M37.5 73h5" stroke="#9ba1aa" strokeWidth="1.2" />
    </g>
  )
}

function Warehouse() {
  return (
    <g>
      <polygon points="88,48 102,39 102,79 88,88" fill="#aeb2ab" />
      <rect x="18" y="48" width="70" height="40" fill="#d9dcd6" />
      <polygon points="53,28 67,19 104,39 90,48" fill="#6b7079" />
      <polygon points="16,48 53,28 90,48" fill="#555b65" />
      <rect x="18" y="48" width="70" height="5" fill="#f5c518" />
      <rect x="24" y="58" width="10" height="8" fill="#8fb7d9" />
      <rect x="72" y="58" width="10" height="8" fill="#8fb7d9" />
      <rect x="40" y="62" width="26" height="26" fill="#2c3036" />
      <path d="M40 67h26M40 72h26M40 77h26" stroke="#454a52" strokeWidth="1.2" />
      <g className="art-conveyor">
        <polygon points="47,78 51,75.5 61,75.5 57,78" fill="#e8b878" />
        <rect x="47" y="78" width="10" height="9" fill="#c98f4f" />
        <polygon points="57,78 61,75.5 61,84.5 57,87" fill="#a87035" />
      </g>
    </g>
  )
}

function Truck() {
  return (
    <g className="art-truck">
      <g className="art-speed" stroke="currentColor" strokeWidth="2" strokeLinecap="round">
        <path d="M-4 44h10M-8 54h12M-2 64h8" />
      </g>
      <g className="art-body">
        <polygon points="10,34 24,25 80,25 66,34" fill="#ffffff" />
        <rect x="10" y="34" width="56" height="40" fill="#eceee9" />
        <rect x="10" y="56" width="56" height="5" fill="#f5c518" />
        <polygon points="86,46 100,37 110,49 96,58" fill="#e2b414" />
        <polygon points="66,46 80,37 100,37 86,46" fill="#f2cf45" />
        <polygon points="66,46 86,46 96,58 96,78 66,78" fill="#f5c518" />
        <polygon points="96,58 110,49 110,69 96,78" fill="#c99e10" />
        <polygon points="76,50 85,50 91,58 76,58" fill="#2c3036" />
        <rect x="10" y="74" width="86" height="6" fill="#2c3036" />
      </g>
      <g className="art-wheel">
        <circle cx="28" cy="82" r="8" fill="#1c1f24" />
        <circle cx="28" cy="82" r="3.5" fill="#9ba1aa" />
        <path d="M28 76v12" stroke="#555b65" strokeWidth="1.5" />
      </g>
      <g className="art-wheel">
        <circle cx="82" cy="82" r="8" fill="#1c1f24" />
        <circle cx="82" cy="82" r="3.5" fill="#9ba1aa" />
        <path d="M82 76v12" stroke="#555b65" strokeWidth="1.5" />
      </g>
    </g>
  )
}

function House() {
  return (
    <g>
      <polygon points="80,52 98,40 98,76 80,88" fill="#c8cbc4" />
      <rect x="24" y="52" width="56" height="36" fill="#f4f5f2" />
      <polygon points="52,28 70,16 102,40 84,52" fill="#8a4b3a" />
      <polygon points="20,52 52,28 84,52" fill="#e3e5e0" />
      <polygon points="20,52 52,28 54,29.5 23,53" fill="#6e3b2e" />
      <rect x="30" y="60" width="10" height="10" fill="#8fb7d9" />
      <rect x="52" y="64" width="14" height="24" fill="#2e7d4f" />
      <circle cx="63" cy="77" r="1.2" fill="#f5c518" />
      <g className="art-dropoff">
        <polygon points="68,79 71,77 79,77 76,79" fill="#e8b878" />
        <rect x="68" y="79" width="8" height="8" fill="#c98f4f" />
        <polygon points="76,79 79,77 79,85 76,87" fill="#a87035" />
      </g>
      <g className="art-check art-badge">
        <circle cx="100" cy="22" r="10" fill="#2e7d4f" />
        <path d="M95.5 22.5l3 3 6-6.5" fill="none" stroke="#fff" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" />
      </g>
    </g>
  )
}

function CancelledParcel() {
  return (
    <g>
      <g className="art-float">
        <polygon points="30,40 44,31 94,31 80,40" fill="#d8c4a6" />
        <rect x="30" y="40" width="50" height="45" fill="#b59a76" />
        <polygon points="80,40 94,31 94,76 80,85" fill="#94795a" />
        <polygon points="30,46 36,40 80,79 74,85" fill="#b3261e" />
        <polygon points="74,40 80,46 36,85 30,79" fill="#d0453b" />
      </g>
      <g className="art-cross art-badge">
        <circle cx="100" cy="22" r="10" fill="#b3261e" />
        <path d="M96 18l8 8M104 18l-8 8" stroke="#fff" strokeWidth="2.4" strokeLinecap="round" />
      </g>
    </g>
  )
}

function OpenBox() {
  return (
    <g className="art-float">
      <polygon points="44,41 94,41 99,27 49,27" fill="#d9a566" />
      <polygon points="30,50 44,41 31,29 17,38" fill="#e8b878" />
      <polygon points="30,50 44,41 94,41 80,50" fill="#6e4a26" />
      <polygon points="80,50 94,41 107,50 93,59" fill="#b97f40" />
      <rect x="30" y="50" width="50" height="38" fill="#c98f4f" />
      <polygon points="80,50 94,41 94,79 80,88" fill="#a87035" />
      <polygon points="30,50 80,50 74,60 24,60" fill="#e8b878" />
    </g>
  )
}

function ChatBubble() {
  return (
    <g className="art-float">
      <rect x="30" y="19" width="66" height="46" rx="10" fill="#c99e10" />
      <polygon points="44,72 42,86 58,72" fill="#c99e10" />
      <rect x="20" y="26" width="66" height="46" rx="10" fill="#f5c518" />
      <polygon points="34,71 32,86 48,71" fill="#f5c518" />
      <circle className="art-dot" cx="40" cy="49" r="4" fill="#1c1f24" />
      <circle className="art-dot" cx="53" cy="49" r="4" fill="#1c1f24" style={{ '--d': 1 }} />
      <circle className="art-dot" cx="66" cy="49" r="4" fill="#1c1f24" style={{ '--d': 2 }} />
    </g>
  )
}

const DRAWINGS = {
  parcel: { Art: Parcel, shadow: { cx: 62, rx: 36 } },
  warehouse: { Art: Warehouse, shadow: { cx: 60, rx: 44 } },
  truck: { Art: Truck, shadow: { cx: 60, rx: 50 } },
  house: { Art: House, shadow: { cx: 60, rx: 42 } },
  cancelled: { Art: CancelledParcel, shadow: { cx: 62, rx: 36 } },
  openbox: { Art: OpenBox, shadow: { cx: 60, rx: 42 } },
  chat: { Art: ChatBubble, shadow: { cx: 56, rx: 34 } },
}

const STEP_DRAWINGS = ['parcel', 'warehouse', 'truck', 'house']
const STATUS_DRAWINGS = {
  pending: 'parcel',
  processing: 'warehouse',
  shipped: 'truck',
  delivered: 'house',
  cancelled: 'cancelled',
}

// `live` turns on the looping motion; without it the drawing is still.
export function Drawing({ name, live = false, className = '' }) {
  const { Art, shadow } = DRAWINGS[name]
  return (
    <svg className={`art art-${name} ${live ? 'is-live' : ''} ${className}`} viewBox="-10 0 130 100" aria-hidden="true">
      <Shadow {...shadow} />
      <Art />
    </svg>
  )
}

export function StepArt({ index, live }) {
  return <Drawing name={STEP_DRAWINGS[index]} live={live} className="step-art" />
}

export function StatusArt({ status }) {
  const name = STATUS_DRAWINGS[status]
  return name ? <Drawing name={name} className="status-art" /> : null
}

export function Loading({ children }) {
  return (
    <p className="loading" role="status">
      <Drawing name="truck" live className="loading-art" />
      {children}
    </p>
  )
}

export function EmptyState({ art = 'openbox', children }) {
  return (
    <div className="empty">
      <Drawing name={art} live className="empty-art" />
      <div>{children}</div>
    </div>
  )
}

// The truck hauls parcels from the warehouse to a house, on a loop.
export function DeliveryScene() {
  return (
    <svg className="art scene is-live" viewBox="0 0 520 130" aria-hidden="true">
      <path className="scene-road" d="M10 116H510" />
      <g transform="translate(0 20)">
        <Shadow cx={60} rx={44} />
        <Warehouse />
      </g>
      <g transform="translate(400 20)">
        <Shadow cx={60} rx={42} />
        <House />
      </g>
      <g transform="translate(116 22)">
        <g className="scene-drive">
          <Shadow cx={60} rx={50} />
          <Truck />
        </g>
      </g>
    </svg>
  )
}
