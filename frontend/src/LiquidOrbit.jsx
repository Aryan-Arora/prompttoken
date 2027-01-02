import { memo, useId } from "react";

// Both halves share an oblique plane. The far edge passes behind the
// sculpture and the near edge runs across the tips of the plates.
const back = "M-324 0 C-324-78-190-148-28-144 C87-142 162-115 228-105 C292-95 324-52 324 0 L307 0 C307-46 269-79 218-89 C111-111 72-139-30-138 C-180-136-311-74-311 0Z";
const front = "M-324-1 C-327 47-280 107-175 133 C-114 148-36 134 33 130 C118 125 182 141 266 93 C306 70 325 37 324-1 L307-1 C308 49 251 61 227 80 C185 114 115 119 33 121 C-46 123-99 128-164 109 C-232 90-217 67-273 46 C-297 37-311 23-311-1Z";

function LiquidOrbit({ near = false }) {
  const id = useId();
  const url = name => `url(#${id}-${name})`;
  const shape = near ? front : back;

  return (
    <g className="liquid-orbit">
      <defs>
        <linearGradient id={id + "-pearl"} gradientUnits="userSpaceOnUse" x1="-322" y1="54" x2="323" y2="-34">
          <stop stopColor="#e8e9ed" />
          <stop offset=".042" stopColor="white" />
          <stop offset=".15" stopColor="#bcbfc6" />
          <stop offset=".26" stopColor="white" />
          <stop offset=".41" stopColor="#8d9095" />
          <stop offset=".57" stopColor="#fefefe" />
          <stop offset=".73" stopColor="#b8babe" />
          <stop offset=".83" stopColor="white" />
          <stop offset=".89" stopColor="#c6c7ca" />
          <stop offset=".96" stopColor="white" />
          <stop offset="1" stopColor="#e8e9ed" />
        </linearGradient>
        <radialGradient id={id + "-bead"} cx=".32" cy=".24" r=".8">
          <stop stopColor="white" />
          <stop offset=".38" stopColor="#f7f7f8" />
          <stop offset=".72" stopColor="#b3b5ba" />
          <stop offset=".92" stopColor="#565860" />
          <stop offset="1" stopColor="#f6f6f8" />
        </radialGradient>
        <clipPath id={id + "-stream"}><path d={shape} /></clipPath>
      </defs>
      <g transform="translate(335 230) rotate(-24)">
        <g className="liquid-response">
          <g className="liquid-tide">
            <path d={shape} fill={url("pearl")} />
            {!near && (
              <path d="M204-108Q308-104 322-14C303-79 252-89 204-108" fill="#3d4149" opacity=".42" />
            )}
            {near && <>
              <path d="M-321 14Q-293 97-151 125C-81 137-32 124 34 125Q-142 159-244 101Q-309 68-321 14" fill="#17191e" opacity=".48" />
              <path d="M-303 36C-241 60-242 94-165 114C-240 103-260 78-303 36M145 119Q249 110 299 49Q271 103 145 119" fill="white" />
              <path d="M-255 112C-211 156-124 168-61 145Q-182 164-255 112M172 133Q250 118 306 68Q276 114 172 133" fill={url("pearl")} />
              <path d="M-288 73C-197 168-73 125 33 129M88 128Q267 139 315 33" stroke="white" strokeWidth="1.5" />
            </>}
            <g clipPath={url("stream")}>
              <g className="liquid-reflection" fill="white">
                <path d="M-80-170H80Q-67 21-10 170H-170Q-77 3-80-170Z" opacity=".75" />
                <path d="M95-170H118Q4-20 28 170Q-15-7 95-170" />
              </g>
            </g>
            {near && (
              // Flatten a circular sweep into the same plane as the ring. Undo
              // the squash on the head of the wave to give the water some depth.
              <g transform="scale(1 .41)">
                <g className="liquid-wave">
                  <path d="M282 139Q311 75 300 7C299-40 341-55 341 0Q340 73 282 139" fill={url("bead")} />
                  <path d="M316 33Q322 70 276 135Q328 87 333 29Z" fill="white" />
                  <path d="M256 223Q307 167 325 94Q317 170 256 223" fill="white" />
                  <g transform="scale(1 2.44)">
                    <circle cx="321" cy="-2" r="18" fill={url("bead")} />
                    <circle cx="350" cy="-14" r="6" fill={url("bead")} />
                    <circle cx="361" cy="10" r="3" fill="white" />
                    <circle cx="305" cy="68" r="7" fill={url("bead")} />
                  </g>
                </g>
              </g>
            )}
            {(near ? [[-279, 104, 9], [-257, 119, 3], [205, 145, 13], [231, 125, 5], [270, 126, 3]]
              : [[-210, -160, 10], [-185, -164, 4], [277, -106, 9], [292, -92, 3]]).map(([x, y, r], i) => (
              <g key={i} transform={`translate(${x} ${y})`}>
                <g className="liquid-drop" style={{ animationDelay: `${i * 70}ms`, "--splash": `${x * .05}px ${y * .12}px` }}>
                  <circle r={r} fill={url("bead")} />
                  <ellipse cx={-r * .27} cy={-r * .42} rx={r * .34} ry={r * .17} fill="white" />
                </g>
              </g>
            ))}
          </g>
        </g>
      </g>
    </g>
  );
}

export default memo(LiquidOrbit);
