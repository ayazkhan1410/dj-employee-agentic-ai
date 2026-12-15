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
      <g className="art-check">
        <circle cx="100" cy="22" r="10" fill="#2e7d4f" />
        <path d="M95.5 22.5l3 3 6-6.5" fill="none" stroke="#fff" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" />
      </g>
    </g>
  )
}

const DRAWINGS = [
  { Art: Parcel, kind: 'parcel', shadow: { cx: 62, rx: 36 } },
  { Art: Warehouse, kind: 'warehouse', shadow: { cx: 60, rx: 44 } },
  { Art: Truck, kind: 'truck', shadow: { cx: 60, rx: 50 } },
  { Art: House, kind: 'house', shadow: { cx: 60, rx: 42 } },
]

export default function StepArt({ index }) {
  const { Art, kind, shadow } = DRAWINGS[index]
  return (
    <svg className={`step-art art-${kind}`} viewBox="-10 0 130 100" aria-hidden="true">
      <Shadow {...shadow} />
      <Art />
    </svg>
  )
}
