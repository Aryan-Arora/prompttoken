import { memo, useId, useLayoutEffect, useRef } from "react";

// Each leaf is projected onto the same oblique plane. Vary the twist along
// the stack and shift just the leaves as the visitor scrolls past the hero.
const leaves = Array.from({ length: 30 }, (_, i) => {
  const t = i / 29;
  return {
    x: 185 + t * 300,
    y: 288 - t * 118,
    angle: -12 + 106 * t,
    depth: t - 0.5,
    shine: 0.32 + 0.68 * Math.pow(Math.cos(t * 5.8 - 0.5), 2),
  };
}).reverse();

function Fold() {
  const id = useId();
  const art = useRef(null);

  useLayoutEffect(() => {
    const root = art.current;
    const motion = matchMedia("(prefers-reduced-motion: no-preference)");
    const stacked = matchMedia("(max-width: 900px)");
    const pointer = matchMedia("(hover: hover) and (pointer: fine)");
    const hero = root.closest(".premium-hero");
    const travel = root.querySelector(".fold-travel");
    const tilt = root.querySelector(".fold-tilt");
    const glint = root.querySelector(".fold-glint");
    const plates = root.querySelectorAll(".fold-leaf");
    const track = document.querySelector("#playground .play-signal");
    let frame, lastProgress, mouse;

    function update() {
      frame = null;
      const box = root.getBoundingClientRect();
      // Delay the handoff on stacked layouts until the sculpture is visible.
      const start = stacked.matches ? Math.max(0, box.top + window.scrollY - window.innerHeight * 0.48) : 0;
      const distance = Math.max(1, box.bottom + window.scrollY - start - 150);
      const progress = motion.matches ? Math.max(0, Math.min(1, (window.scrollY - start) / distance)) : 0;
      const close = Math.min(1, progress / 0.68);
      if (progress !== lastProgress) {
        lastProgress = progress;
        // Converge on the centre of the SVG. The front plate stays readable
        // until the stack slips behind the top edge of the playground.
        const dock = Math.max(0, (progress - 0.14) / 0.86);
        const slide = dock * dock * (3 - 2 * dock);
        const scale = 1 - 0.87 * slide;
        travel.style.transform = `translateY(${(slide * box.height) / 2}px) scale(${scale})`;
        travel.style.opacity = String(Math.min(1, (1 - progress) * 9));
        plates.forEach((plate, i) => {
          const { depth } = leaves[i];
          plate.style.transform = `translate(${-depth * 278 * close}px,${depth * 110 * close}px)`;
        });
        if (track) {
          const light = Math.max(0, (progress - 0.68) / 0.32);
          track.style.transform = `scaleX(${0.015 + 0.985 * light})`;
          track.style.opacity = String(Math.min(1, light * 4) * (1 - 0.62 * light));
        }
      }
      const point = mouse && motion.matches && pointer.matches && progress < 0.35;
      const x = point ? (2 * (mouse.x - box.left)) / box.width - 1 : 0;
      const y = point ? (2 * (mouse.y - box.top)) / box.height - 1 : 0;
      tilt.style.transform = `perspective(900px) rotateX(${-y * 9}deg) rotateY(${x * 12}deg)`;
      glint.style.transform = `translate(${x * 145}px, ${y * 80}px)`;
      glint.style.opacity = point ? "1" : "0";
    }
    function schedule() {
      if (frame == null) frame = requestAnimationFrame(update);
    }
    function aim(event) {
      if (!motion.matches || !pointer.matches || event.pointerType === "touch") return;
      mouse = { x: event.clientX, y: event.clientY };
      schedule();
    }
    function reset() {
      mouse = null;
      lastProgress = null;
      schedule();
    }
    const resize = new ResizeObserver(reset);
    resize.observe(hero);
    resize.observe(root);
    motion.addEventListener("change", reset);
    pointer.addEventListener("change", reset);
    root.addEventListener("pointermove", aim);
    root.addEventListener("pointerleave", reset);
    window.addEventListener("scroll", schedule, { passive: true });
    window.addEventListener("resize", reset);
    update();
    return () => {
      resize.disconnect();
      motion.removeEventListener("change", reset);
      pointer.removeEventListener("change", reset);
      root.removeEventListener("pointermove", aim);
      root.removeEventListener("pointerleave", reset);
      window.removeEventListener("scroll", schedule);
      window.removeEventListener("resize", reset);
      cancelAnimationFrame(frame);
    };
  }, []);

  const paint = (name) => `url(#${id}-${name})`;
  return (
    <div ref={art} className="fold-art" aria-hidden="true">
      <div className="fold-travel">
        <div className="fold-tilt">
          <svg viewBox="0 0 670 460" fill="none">
            <defs>
              <linearGradient id={id + "-rim"} x2=".42" y2="1">
                <stop stopColor="#626368" />
                <stop offset=".18" stopColor="#fcfcfc" />
                <stop offset=".34" stopColor="#77797f" />
                <stop offset=".52" stopColor="#f1f1ef" />
                <stop offset=".71" stopColor="#303034" />
                <stop offset=".9" stopColor="#b5b5b7" />
                <stop offset="1" stopColor="#3d3d42" />
              </linearGradient>
              <linearGradient id={id + "-side"} x2=".76" y2=".9">
                <stop stopColor="#a8a9ad" />
                <stop offset=".22" stopColor="#1c1d21" />
                <stop offset=".48" stopColor="#505156" />
                <stop offset=".78" stopColor="#09090b" />
                <stop offset="1" stopColor="#333438" />
              </linearGradient>
              <linearGradient id={id + "-face"} x2=".62" y2="1">
                <stop stopColor="#57585c" />
                <stop offset=".26" stopColor="#242528" />
                <stop offset=".68" stopColor="#0d0d10" />
                <stop offset="1" stopColor="#202024" />
              </linearGradient>
              <linearGradient id={id + "-metal"} x1=".1" y1="0" x2=".65" y2="1">
                <stop stopColor="#99999c" />
                <stop offset=".35" stopColor="white" />
                <stop offset=".68" stopColor="#c3c3c6" />
                <stop offset="1" stopColor="#fefefc" />
              </linearGradient>
              <linearGradient id={id + "-light"} x2="1" y2=".26">
                <stop stopColor="white" stopOpacity="0" />
                <stop offset=".46" stopColor="white" stopOpacity=".13" />
                <stop offset=".53" stopColor="white" stopOpacity=".21" />
                <stop offset=".65" stopColor="white" stopOpacity=".075" />
                <stop offset="1" stopColor="white" stopOpacity="0" />
              </linearGradient>
              <clipPath id={id + "-clip"}>
                <rect x="-132" y="-132" width="264" height="264" rx="35" />
              </clipPath>
              <rect id={id + "-leaf"} x="-132" y="-132" width="264" height="264" rx="35" />
              <path id={id + "-mark"} d="M18 59 59 18h30L70 37h12L43 76H18z M46 89l45-45h19v23l-43 43H38l21-21z" />
            </defs>
            {leaves.map(({ x, y, angle, depth, shine }, i) => {
              const front = i === leaves.length - 1;
              return (
                <g key={i} transform={`translate(${x} ${y})`}>
                  <g className="fold-leaf">
                    <g
                      className="fold-assemble"
                      style={{
                        "--start": `translate(${65 + 155 * depth}px,${-100 - 50 * depth}px) rotate(${depth * 40}deg)`,
                        animationDelay: `${Math.floor(i / 2) * 30}ms`,
                      }}
                    >
                      <g transform={`matrix(.68 .43 -.23 .88 0 0) rotate(${angle})`}>
                        <use
                          href={"#" + id + "-leaf"}
                          x="3"
                          y="-3"
                          fill="#0a0a0c"
                          stroke={paint("rim")}
                          strokeWidth="2"
                        />
                        <use
                          href={"#" + id + "-leaf"}
                          fill={paint(front ? "face" : "side")}
                          stroke={paint("rim")}
                          strokeWidth="3"
                        />
                        <use
                          href={"#" + id + "-leaf"}
                          fill="none"
                          stroke="white"
                          strokeOpacity={shine}
                          strokeWidth="1"
                        />
                        {front && (
                          <>
                            <g clipPath={paint("clip")}>
                              <rect
                                className="fold-glint"
                                x="-210"
                                y="-220"
                                width="420"
                                height="440"
                                fill={paint("light")}
                              />
                            </g>
                            <rect x="-126" y="-126" width="252" height="252" rx="30" stroke="#ffffff26" />
                            <use
                              href={"#" + id + "-mark"}
                              transform="translate(-84 -81) scale(1.31)"
                              fill="#000"
                              stroke="#474749"
                              strokeWidth="2"
                            />
                            <use
                              href={"#" + id + "-mark"}
                              transform="translate(-84 -84) scale(1.31)"
                              fill={paint("metal")}
                            />
                          </>
                        )}
                      </g>
                    </g>
                  </g>
                </g>
              );
            })}
          </svg>
        </div>
      </div>
    </div>
  );
}

export default memo(Fold);
