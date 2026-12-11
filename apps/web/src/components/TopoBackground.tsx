/**
 * Fixed, non-interactive topographic contour field behind the whole app.
 * Pure SVG — zero runtime cost, always renders (also the no-WebGL fallback look).
 */
export function TopoBackground() {
  return (
    <svg
      aria-hidden="true"
      className="pointer-events-none fixed inset-0 z-0 h-full w-full opacity-[0.55]"
      preserveAspectRatio="xMidYMid slice"
      viewBox="0 0 1440 900"
    >
      <defs>
        <radialGradient id="topo-fade" cx="72%" cy="38%" r="75%">
          <stop offset="0%" stopColor="#030303" stopOpacity="0" />
          <stop offset="70%" stopColor="#030303" stopOpacity="0.55" />
          <stop offset="100%" stopColor="#030303" stopOpacity="0.92" />
        </radialGradient>
      </defs>
      <g fill="none" stroke="#ece7db" strokeOpacity="0.055">
        {/* Main massif, upper right */}
        <path d="M1010 300c38-24 96-26 140-6 52 24 84 72 80 124-4 56-46 102-102 116-58 15-124-2-160-44-34-40-24-118 42-190z" />
        <path d="M950 250c60-42 150-44 216-12 78 38 124 112 116 190-8 84-70 152-150 172-84 21-180-6-230-68-48-60-30-178 48-282z" />
        <path d="M884 196c86-64 208-66 296-18 104 56 164 166 152 278-12 118-96 214-202 240-110 27-236-14-298-98-60-82-38-252 52-402z" />
        <path d="M812 138c114-90 270-92 384-24 134 80 210 230 192 380-18 156-128 282-266 314-142 33-304-26-380-134-74-106-48-322 70-536z" />
        {/* Secondary hill, lower left */}
        <path d="M120 690c26-16 66-16 94 2 32 20 48 58 38 92-11 37-48 60-88 56-38-4-70-34-74-70-3-30 8-62 30-80z" />
        <path d="M64 640c44-30 110-30 156 0 52 34 78 96 62 150-17 58-76 94-140 86-60-8-110-54-116-110-4-48 12-98 38-126z" />
        <path d="M4 584c66-46 164-44 230 4 76 55 112 148 90 230-22 84-104 140-198 130-88-9-162-76-172-158-8-72 16-152 50-206z" />
        {/* Ridge line, bottom right */}
        <path d="M980 820c60-26 140-24 196 6 40 21 66 56 74 94" />
        <path d="M940 860c76-38 176-36 248 0 52 26 86 72 96 122" />
      </g>
      <rect width="1440" height="900" fill="url(#topo-fade)" />
    </svg>
  );
}
