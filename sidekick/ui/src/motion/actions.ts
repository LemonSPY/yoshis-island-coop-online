// Svelte actions for press, hover_lift, art_parallax, title_reveal, skeleton, toast auto-hide, pulse and success.
// They use inline styles or the Web Animations API so they never block input and stop cleanly on destroy.
import { T, easeOut, reduced } from './timing';

type Destroy = { destroy: () => void };

/** press: scale 0.97 while pressed, back on release, 90 ms. */
export function press(node: HTMLElement): Destroy {
  node.style.transition = `transform ${T.press}ms ease-out`;
  const set = (v: string) => { node.style.transform = reduced() ? '' : v; };
  const down = () => set('scale(0.97)');
  const up = () => set('');
  node.addEventListener('pointerdown', down);
  for (const ev of ['pointerup', 'pointerleave', 'pointercancel'] as const) node.addEventListener(ev, up);
  return {
    destroy() {
      node.removeEventListener('pointerdown', down);
      for (const ev of ['pointerup', 'pointerleave', 'pointercancel'] as const) node.removeEventListener(ev, up);
    },
  };
}

/** hover_lift: covers lift 4 px on hover. The mint focus ring stays in the component's :focus-visible CSS. */
export function hoverLift(node: HTMLElement): Destroy {
  node.style.transition = `transform ${T.toast}ms ease-out`;
  const on = () => { if (!reduced()) node.style.transform = `translateY(-${T.lift}px)`; };
  const off = () => { node.style.transform = ''; };
  node.addEventListener('pointerenter', on);
  node.addEventListener('pointerleave', off);
  return {
    destroy() {
      node.removeEventListener('pointerenter', on);
      node.removeEventListener('pointerleave', off);
    },
  };
}

/** art_parallax: the art drifts toward the pointer by up to ±6 px. Use on the game page and hero only. */
export function artParallax(node: HTMLElement): Destroy {
  node.style.transition = 'transform 400ms ease-out';
  const move = (e: PointerEvent) => {
    if (reduced()) return;
    const r = node.getBoundingClientRect();
    const x = Math.max(-1, Math.min(1, ((e.clientX - r.left) / r.width - 0.5) * 2));
    const y = Math.max(-1, Math.min(1, ((e.clientY - r.top) / r.height - 0.5) * 2));
    node.style.transform = `translate3d(${(x * T.parallax).toFixed(2)}px, ${(y * T.parallax).toFixed(2)}px, 0)`;
  };
  const leave = () => { node.style.transform = ''; };
  node.addEventListener('pointermove', move);
  node.addEventListener('pointerleave', leave);
  return {
    destroy() {
      node.removeEventListener('pointermove', move);
      node.removeEventListener('pointerleave', leave);
    },
  };
}

/** title_reveal: letters fade in left to right over 400 ms. Reduce motion fades the whole title instead. Static text only. */
export function titleReveal(node: HTMLElement, { delay = 0 }: { delay?: number } = {}): Destroy {
  const text = node.textContent ?? '';
  if (reduced()) {
    node.animate([{ opacity: 0 }, { opacity: 1 }], { duration: T.fade, delay, fill: 'both' });
    return { destroy() {} };
  }
  const letters = [...text];
  node.setAttribute('aria-label', text);
  node.textContent = '';
  const step = letters.length > 1 ? (T.titleReveal - T.titleLetter) / (letters.length - 1) : 0;
  letters.forEach((ch, i) => {
    const span = document.createElement('span');
    span.textContent = ch;
    span.setAttribute('aria-hidden', 'true');
    span.style.display = 'inline-block';
    if (ch === ' ') span.style.whiteSpace = 'pre';
    node.append(span);
    span.animate(
      [{ opacity: 0, transform: 'translateX(-8px)' }, { opacity: 1, transform: 'none' }],
      { duration: T.titleLetter, delay: delay + i * step, fill: 'both', easing: 'ease-out' },
    );
  });
  return { destroy() {} };
}

/** skeleton: a glass shimmer sweeps across the placeholder. Static when reduced. */
export function skeleton(node: HTMLElement): Destroy {
  if (reduced()) return { destroy() {} };
  const anim = node.animate(
    [{ backgroundPosition: '0 0' }, { backgroundPosition: '-200% 0' }],
    { duration: T.shimmer, iterations: Infinity, easing: 'linear' },
  );
  return { destroy: () => anim.cancel() };
}

/** toast auto-hide: calls onHide after 5 s; hovering or focusing the toast keeps it. */
export function autoHide(node: HTMLElement, { onHide, ms = T.toastHide }: { onHide: () => void; ms?: number }): Destroy {
  let timer: ReturnType<typeof setTimeout> | undefined;
  const start = () => { clearTimeout(timer); timer = setTimeout(onHide, ms); };
  const hold = () => clearTimeout(timer);
  node.addEventListener('pointerenter', hold);
  node.addEventListener('focusin', hold);
  node.addEventListener('pointerleave', start);
  node.addEventListener('focusout', start);
  start();
  return {
    destroy() {
      clearTimeout(timer);
      node.removeEventListener('pointerenter', hold);
      node.removeEventListener('focusin', hold);
      node.removeEventListener('pointerleave', start);
      node.removeEventListener('focusout', start);
    },
  };
}

/** pulse: soft 2 s glow for live presence. Uses the mint token. */
export function pulse(node: HTMLElement): Destroy {
  if (reduced()) return { destroy() {} };
  const mint = getComputedStyle(document.documentElement).getPropertyValue('--mint').trim() || '#7be0a0';
  const anim = node.animate(
    [{ boxShadow: `0 0 0 0 ${mint}00` }, { boxShadow: `0 0 0 6px ${mint}55` }, { boxShadow: `0 0 0 0 ${mint}00` }],
    { duration: T.pulse, iterations: Infinity, easing: easeOut },
  );
  return { destroy: () => anim.cancel() };
}

/** success: the check draws itself (stroke) and a small mint ring bursts once. Pass the check <path>. */
export function success(node: SVGPathElement): Destroy {
  if (reduced() || typeof node.getTotalLength !== 'function') return { destroy() {} };
  const len = node.getTotalLength();
  const draw = node.animate(
    [{ strokeDasharray: `${len}`, strokeDashoffset: `${len}` }, { strokeDasharray: `${len}`, strokeDashoffset: '0' }],
    { duration: T.success, fill: 'both', easing: 'ease-out' },
  );
  const host = node.parentElement;
  let ring: HTMLElement | undefined;
  let burst: Animation | undefined;
  if (host) {
    if (getComputedStyle(host).position === 'static') host.style.position = 'relative';
    const mint = getComputedStyle(document.documentElement).getPropertyValue('--mint').trim() || '#7be0a0';
    ring = document.createElement('span');
    ring.setAttribute('aria-hidden', 'true');
    ring.style.cssText = `position:absolute;inset:0;border-radius:50%;border:2px solid ${mint};pointer-events:none;`;
    host.append(ring);
    burst = ring.animate(
      [{ transform: 'scale(0.6)', opacity: 0.9 }, { transform: 'scale(1.6)', opacity: 0 }],
      { duration: T.success, delay: T.success / 2, fill: 'both', easing: 'ease-out' },
    );
    burst.onfinish = () => ring?.remove();
  }
  return {
    destroy() {
      draw.cancel();
      burst?.cancel();
      ring?.remove();
    },
  };
}
