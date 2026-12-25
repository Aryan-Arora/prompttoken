import { useLayoutEffect, useRef, useState } from "react";

// Only wait for the first approach. Scrolling back never hides something
// someone is reading. Keyboard focus and reduced motion bypass the reveal.
export default function useEntrance(threshold = 0.12, focusScope) {
  const ref = useRef(null);
  const [phase, setPhase] = useState("waiting");
  useLayoutEffect(() => {
    const node = ref.current;
    const scope = focusScope?.current ?? node;
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)");
    if (reduced.matches || !window.IntersectionObserver || scope.matches(":focus-within")) {
      setPhase("instant");
      return;
    }
    // A short landscape viewport may show only part of a tall region.
    const minimum = Math.min(threshold, (window.innerHeight * 0.55) / Math.max(1, node.offsetHeight));
    const observer = new IntersectionObserver(
      (entries) => {
        if (entries.some((entry) => entry.isIntersecting && entry.intersectionRatio >= minimum)) {
          observer.disconnect();
          setPhase("entered");
        }
      },
      { rootMargin: "0px 0px -24px 0px", threshold: minimum },
    );
    function finish() {
      observer.disconnect();
      setPhase("instant");
    }
    observer.observe(node);
    reduced.addEventListener("change", finish);
    scope.addEventListener("focusin", finish);
    return () => {
      observer.disconnect();
      reduced.removeEventListener("change", finish);
      scope.removeEventListener("focusin", finish);
    };
  }, [threshold, focusScope]);
  return [ref, phase];
}
